"""Small synchronous persistence layer. Transactions never span an agent call."""

from __future__ import annotations

import os
import sqlite3
import threading
import time
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Self
from uuid import uuid4

from sqlalchemy import (
    JSON,
    BigInteger,
    Column,
    Float,
    Integer,
    MetaData,
    String,
    Table,
    create_engine,
    event,
    func,
    insert,
    select,
    text,
    update,
)
from sqlalchemy.engine import URL, Connection
from sqlalchemy.pool import StaticPool

from ..core.models import Result, canonical, utcnow
from ..core.safety import PolicyViolation

LEASE_SECONDS = 45


def _enable_wal(connection: sqlite3.Connection) -> None:
    """A concurrent first open can lose a shared-to-exclusive lock upgrade.

    SQLite may return BUSY immediately for this PRAGMA even with busy_timeout.
    Retry only this idempotent initialization step, never a ledger transaction.
    """
    deadline = time.monotonic() + 30
    delay = 0.01
    while True:
        try:
            mode = connection.execute("PRAGMA journal_mode=WAL").fetchone()[0]
        except sqlite3.OperationalError as exc:
            code = getattr(exc, "sqlite_errorcode", 0) & 0xFF
            if (
                code not in (sqlite3.SQLITE_BUSY, sqlite3.SQLITE_LOCKED)
                or time.monotonic() >= deadline
            ):
                raise
            time.sleep(delay)
            delay = min(0.25, delay * 2)
        else:
            if mode != "wal":
                raise sqlite3.OperationalError("Could not enable WAL for this SQLite file")
            return


def public_run(record: dict) -> dict:
    """Expose an abandoned lease as resumable without modifying a live writer."""
    record.pop("owner", None)
    pulse = record.pop("heartbeat")
    if record["status"] == "running" and time.time() - pulse >= LEASE_SECONDS:
        record.update(status="paused", error="Worker lease expired")
    return record


metadata = MetaData()
runs = Table(
    "runs",
    metadata,
    Column("id", String(40), primary_key=True),
    Column("label", String(160), nullable=False),
    Column("created", String(40), index=True),
    Column("finished", String(40)),
    Column("signature", String(64), nullable=False),
    Column("status", String(24), index=True),
    Column("owner", String(40)),
    Column("heartbeat", Float),
    Column("total", Integer),
    Column("completed", Integer, default=0),
    Column("manifest", JSON, nullable=False),
    Column("summary", JSON),
    Column("error", String(512)),
)
cells = Table(
    "cells",
    metadata,
    Column("run_id", String(40), primary_key=True),
    Column("cell", String(200), primary_key=True),
    Column("ordinal", Integer),
    Column("result", JSON, nullable=False),
)
ledger = Table(
    "reservations",
    metadata,
    Column("id", String(40), primary_key=True),
    Column("day", String(10), index=True),
    Column("run_id", String(40), index=True),
    Column("cell", String(200)),
    Column("amount", BigInteger, nullable=False),
    Column("state", String(12), nullable=False),
)
library = Table(
    "library",
    metadata,
    Column("kind", String(24), primary_key=True),
    Column("name", String(100), primary_key=True),
    Column("version", String(80), primary_key=True),
    Column("created", String(40)),
    Column("data", JSON, nullable=False),
)


class RunConflict(ValueError):
    pass


class Store:
    def __init__(self, database: str | Path | None = None):
        db = str(database or os.environ.get("EVALSPINDLE_DB", ".evalspindle/studio.sqlite3"))
        self._lock = threading.RLock()
        self.memory = db in {":memory:", "sqlite://", "sqlite:///:memory:"}
        self.postgres = db.startswith(("postgres://", "postgresql://", "postgresql+psycopg://"))
        if self.postgres:
            self.engine = create_engine(
                "postgresql+psycopg://" + db.split("://", 1)[1], pool_pre_ping=True
            )
        else:
            if not self.memory and "://" in db:
                raise ValueError("Use a SQLite file path or PostgreSQL DSN")
            if not self.memory:
                Path(db).expanduser().resolve().parent.mkdir(parents=True, exist_ok=True)
            self.engine = create_engine(
                URL.create(
                    "sqlite",
                    database=":memory:" if self.memory else str(Path(db).expanduser().resolve()),
                ),
                connect_args={"check_same_thread": False, "timeout": 30},
                **({"poolclass": StaticPool} if self.memory else {}),
            )

            @event.listens_for(self.engine, "connect")
            def setup(connection, _):
                connection.execute("PRAGMA busy_timeout=30000")
                if not self.memory:
                    _enable_wal(connection)

        with self._transaction(write=True) as conn:
            metadata.create_all(conn)

    @contextmanager
    def _transaction(self, write: bool = False) -> Iterator[Connection]:
        # Serialize a shared in-memory SQLite handle. Persistent databases also
        # coordinate independent processes with a DB transaction lock.
        with self._lock, self.engine.connect() as conn:
            if write:
                if self.postgres:
                    conn.execute(text("SELECT pg_advisory_xact_lock(185617201)"))
                else:
                    conn.exec_driver_sql("BEGIN IMMEDIATE")
            yield conn
            conn.commit()

    def close(self) -> None:
        self.engine.dispose()

    def __enter__(self) -> Self:
        return self

    def __exit__(self, *args) -> None:
        self.close()

    @staticmethod
    def _check_resume_spend(db: Connection, run_id: str) -> None:
        """Check every cell while holding the same write lock used to claim the lease."""
        entries = select(ledger.c.id).where(ledger.c.run_id == run_id).limit(1)
        if db.scalar(entries.where(ledger.c.state == "held")) is not None:
            raise PolicyViolation(
                "An unresolved hold prevents redispatch. Reconcile with the provider before starting a new run"
            )
        # A crash between settlement and saving the trial leaves no checkpoint to skip.
        # Inspect the ledger itself so priced plugins receive the same protection.
        saved = (
            select(cells.c.cell)
            .where(cells.c.run_id == run_id, cells.c.cell == ledger.c.cell)
            .exists()
        )
        partial = entries.where(ledger.c.state == "settled", ledger.c.amount > 0, ~saved)
        if db.scalar(partial) is not None:
            raise PolicyViolation(
                "A partial trial has settled charges. Automatic redispatch denied"
            )

    def begin(
        self,
        run_id: str,
        label: str,
        signature: str,
        manifest: dict,
        total: int,
        *,
        resume: bool = False,
    ) -> str:
        owner = uuid4().hex
        with self._transaction(True) as db:
            row = db.execute(select(runs).where(runs.c.id == run_id)).mappings().first()
            if row:
                if not resume or signature != row["signature"]:
                    raise RunConflict("Run exists or differs from the original plan and versions")
                if row["manifest"].get("baseline") != manifest.get("baseline"):
                    raise RunConflict("Resume requires the same baseline report and agent pairing")
                self._check_resume_spend(db, run_id)
                if row["status"] == "completed":
                    raise RunConflict("This run has already completed")
                if row["status"] == "running" and time.time() - row["heartbeat"] < LEASE_SECONDS:
                    raise RunConflict("An active worker owns this run")
                db.execute(
                    update(runs)
                    .where(runs.c.id == run_id)
                    .values(
                        status="running",
                        heartbeat=time.time(),
                        owner=owner,
                        finished=None,
                        error=None,
                    )
                )
            elif resume:
                raise KeyError(run_id)
            else:
                db.execute(
                    insert(runs).values(
                        id=run_id,
                        label=label,
                        signature=signature,
                        manifest=manifest,
                        total=total,
                        completed=0,
                        status="running",
                        owner=owner,
                        created=utcnow(),
                        heartbeat=time.time(),
                    )
                )
        return owner

    @staticmethod
    def _active(run_id: str, owner: str):
        return (runs.c.id == run_id) & (runs.c.owner == owner) & (runs.c.status == "running")

    def _touch(self, db: Connection, run_id: str, owner: str, **updates: Any) -> None:
        changed = db.execute(
            update(runs).where(self._active(run_id, owner)).values(heartbeat=time.time(), **updates)
        )
        if not changed.rowcount:
            raise RunConflict("The worker lost its run lease")

    def heartbeat(self, run_id: str, owner: str) -> None:
        with self._transaction(True) as db:
            self._touch(db, run_id, owner)

    def done(self, run_id: str) -> set[str]:
        with self._transaction() as db:
            return set(db.scalars(select(cells.c.cell).where(cells.c.run_id == run_id)))

    def save(self, run_id: str, owner: str, cell: str, index: int, result: Result) -> None:
        with self._transaction(True) as db:
            self._touch(db, run_id, owner, completed=runs.c.completed + 1)
            db.execute(
                insert(cells).values(
                    run_id=run_id, cell=cell, ordinal=index, result=result.model_dump(mode="json")
                )
            )

    def finish(
        self,
        run_id: str,
        owner: str,
        status: str,
        summary: dict,
        error: str | None = None,
        *,
        manifest: dict | None = None,
    ) -> None:
        with self._transaction(True) as db:
            self._touch(
                db,
                run_id,
                owner,
                status=status,
                summary=summary,
                finished=utcnow(),
                error=error,
                **({"manifest": manifest} if manifest is not None else {}),
            )

    def get(self, run_id: str) -> dict:
        with self._transaction() as db:
            row = db.execute(select(runs).where(runs.c.id == run_id)).mappings().first()
            if not row:
                raise KeyError(run_id)
            return public_run(dict(row))

    def progress(self, run_id: str) -> dict:
        """Polling only needs counters. Avoid decoding task data and model configuration."""
        q = select(
            runs.c.id, runs.c.status, runs.c.completed, runs.c.total, runs.c.error, runs.c.heartbeat
        ).where(runs.c.id == run_id)
        with self._transaction() as db:
            row = db.execute(q).mappings().first()
            if not row:
                raise KeyError(run_id)
            return public_run(dict(row))

    def recent(self, limit: int = 100, offset: int = 0) -> list[dict]:
        q = (
            select(
                runs.c.id,
                runs.c.label,
                runs.c.created,
                runs.c.finished,
                runs.c.status,
                runs.c.heartbeat,
                runs.c.total,
                runs.c.completed,
                runs.c.summary,
                runs.c.error,
            )
            .order_by(runs.c.created.desc(), runs.c.id.desc())
            .limit(limit)
            .offset(offset)
        )
        with self._transaction() as db:
            return [public_run(dict(r)) for r in db.execute(q).mappings()]

    def results(self, run_id: str, *, agent_task: tuple[str, str] | None = None) -> list[Result]:
        q = select(cells.c.result).where(cells.c.run_id == run_id).order_by(cells.c.ordinal)
        if agent_task is not None:
            agent, task = agent_task
            q = q.where(cells.c.cell.startswith(f"{agent}:{task}:", autoescape=True))
        with self._transaction() as db:
            rows = [Result.model_validate(r) for r in db.scalars(q)]
        if agent_task is None:
            return rows
        # SQLite LIKE can match case variants of an identifier.
        return [row for row in rows if (row.agent, row.task_id) == agent_task]

    def reserve(
        self,
        run_id: str,
        owner: str,
        cell: str,
        amount: int,
        task_cap: int,
        run_cap: int,
        day_cap: int,
    ) -> str:
        """Atomic nanodollar holds protect all three scopes against parallel workers."""
        if amount <= 0:
            raise PolicyViolation("Missing positive budget reservation")
        entry = uuid4().hex
        with self._transaction(True) as db:
            today = utcnow()[:10]
            self._touch(db, run_id, owner)
            for match, cap, level in (
                ((ledger.c.run_id == run_id) & (ledger.c.cell == cell), task_cap, "Task"),
                (ledger.c.run_id == run_id, run_cap, "Run"),
                (ledger.c.day == today, day_cap, "Daily"),
            ):
                current = db.scalar(select(func.sum(ledger.c.amount)).where(match)) or 0
                if int(current) + amount > cap:
                    raise PolicyViolation(f"{level} budget would be exceeded")
            db.execute(
                insert(ledger).values(
                    id=entry, run_id=run_id, cell=cell, day=today, amount=amount, state="held"
                )
            )
        return entry

    def settle(self, entry: str, actual: int) -> bool:
        if actual < 0:
            raise ValueError("Negative spend")
        with self._transaction(True) as db:
            amount = db.scalar(
                select(ledger.c.amount).where(ledger.c.id == entry, ledger.c.state == "held")
            )
            if amount is None:
                raise RunConflict("Hold already settled or missing")
            db.execute(
                update(ledger).where(ledger.c.id == entry).values(amount=actual, state="settled")
            )
            return actual <= amount

    def exposure(self, *, run_id: str | None = None, cell: str | None = None) -> dict[str, float]:
        q = select(ledger.c.state, func.sum(ledger.c.amount)).group_by(ledger.c.state)
        if run_id:
            q = q.where(ledger.c.run_id == run_id)
            if cell:
                q = q.where(ledger.c.cell == cell)
        else:
            q = q.where(ledger.c.day == utcnow()[:10])
        data = {"settled": 0.0, "held": 0.0}
        with self._transaction() as db:
            for state, amount in db.execute(q):
                data[state] = int(amount) / 1_000_000_000
        return data

    def put(self, kind: str, name: str, version: str, data: dict) -> dict:
        """Immutable versions make saved prompts and suites safe to reference."""
        with self._transaction(True) as db:
            key = (
                (library.c.kind == kind) & (library.c.name == name) & (library.c.version == version)
            )
            old = db.scalar(select(library.c.data).where(key))
            if old is not None:
                # Python equality conflates JSON booleans with numbers.
                if canonical(old) != canonical(data):
                    raise RunConflict("Version already exists with different content")
                return old
            db.execute(
                insert(library).values(
                    kind=kind, name=name, version=version, data=data, created=utcnow()
                )
            )
        return data

    def items(self, kind: str) -> list[dict]:
        with self._transaction() as db:
            return [
                dict(row)
                for row in db.execute(
                    select(library)
                    .where(library.c.kind == kind)
                    .order_by(library.c.created.desc(), library.c.name, library.c.version)
                ).mappings()
            ]

    def item(self, kind: str, name: str, version: str) -> dict:
        with self._transaction() as db:
            row = db.scalar(
                select(library.c.data).where(
                    library.c.kind == kind, library.c.name == name, library.c.version == version
                )
            )
            if row is None:
                raise KeyError(name)
            return row
