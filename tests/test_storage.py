"""Concurrent schema initialization must not replay database writes."""

import sqlite3
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from unittest.mock import Mock

import pytest

from evalspindle import Store
from evalspindle.storage import database


def test_wal_upgrade_handles_shared_lock(tmp_path, monkeypatch):
    path = tmp_path / "locked.sqlite"
    # Hold a reader on the old rollback journal until the writer backs off.
    with sqlite3.connect(path, timeout=0) as reader, sqlite3.connect(path, timeout=0) as writer:
        reader.execute("CREATE TABLE example(id)")
        reader.execute("BEGIN")
        reader.execute("SELECT * FROM example").fetchall()
        backoff = Mock(side_effect=lambda _: reader.rollback())
        monkeypatch.setattr(database, "time", Mock(monotonic=lambda: 0, sleep=backoff))
        database._enable_wal(writer)
        backoff.assert_called_once_with(0.01)
        assert writer.execute("PRAGMA journal_mode").fetchone() == ("wal",)
    reader.close()
    writer.close()


def test_wal_deadline_and_non_lock_errors(monkeypatch):
    clock = Mock(monotonic=Mock(side_effect=[0, 31, 32, 33]))
    monkeypatch.setattr(database, "time", clock)
    connection = Mock()
    busy = sqlite3.OperationalError("busy")
    busy.sqlite_errorcode = sqlite3.SQLITE_BUSY
    connection.execute.side_effect = [busy, sqlite3.OperationalError("bad path")]
    for message in ("busy", "bad path"):
        with pytest.raises(sqlite3.OperationalError, match=message):
            database._enable_wal(connection)
    connection.execute.side_effect = None
    connection.execute.return_value.fetchone.return_value = ("delete",)
    with pytest.raises(sqlite3.OperationalError, match="enable WAL"):
        database._enable_wal(connection)
    clock.sleep.assert_not_called()


def test_simultaneous_first_open_and_write(tmp_path):
    path = tmp_path / "new.sqlite"
    barrier = Barrier(6)

    def worker(i):
        barrier.wait(timeout=20)
        with Store(path) as store:
            store.put("prompt", "draft", str(i), {"text": str(i)})

    with ThreadPoolExecutor(6) as pool:
        list(pool.map(worker, range(6)))
    with Store(path) as store:
        assert {r["version"] for r in store.items("prompt")} == set("012345")
