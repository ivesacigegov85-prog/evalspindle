"""Stress a shared daily budget across OS processes using only disposable SQLite rows."""

import argparse
import multiprocessing
from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter

from evalspindle import Store
from evalspindle.core.safety import PolicyViolation

# Deliberately tiny, simulated integer amounts. No providers or credentials are used.
HOLD = 100
CAP = 2_300
ATTEMPTS = 32


def compete(index: int, db: Path, start, settle, results) -> None:
    run = f"test-{index}"
    with Store(db) as store:
        owner = store.begin(run, "Concurrency check", "local", {}, ATTEMPTS)
        start.wait(timeout=120)
        entries = []
        denied = 0
        for n in range(ATTEMPTS):
            try:
                entry = store.reserve(run, owner, str(n), HOLD, HOLD, ATTEMPTS * HOLD, CAP)
            except PolicyViolation as exc:
                if "Daily" not in str(exc):
                    raise
                denied += 1
            else:
                entries.append(entry)
        # No hold is released before all reservation attempts have completed.
        settle.wait(timeout=120)
        for entry in entries:
            if not store.settle(entry, HOLD // 2):
                raise RuntimeError("Unexpected settlement overrun")
        results.put((len(entries), denied))


def check(workers: int = 4) -> dict:
    if not 2 <= workers <= 16:
        raise ValueError("Choose 2 to 16 workers")
    ctx = multiprocessing.get_context("spawn")
    start = ctx.Barrier(workers)
    settle = ctx.Barrier(workers + 1)
    results = ctx.Queue()
    begin = perf_counter()
    with TemporaryDirectory(prefix="spindle-budget-") as work:
        path = Path(work) / "budget.sqlite"
        children = [
            ctx.Process(target=compete, args=(i, path, start, settle, results))
            for i in range(workers)
        ]
        try:
            for process in children:
                process.start()
            settle.wait(timeout=180)
            for process in children:
                process.join(timeout=120)
                if process.exitcode != 0:
                    raise RuntimeError(f"Worker exited with status {process.exitcode}")
            rows = [results.get(timeout=10) for _ in children]
            allowed = sum(n for n, _ in rows)
            denied = sum(n for _, n in rows)
            with Store(path) as store:
                exposure = store.exposure()
                if exposure != {"settled": CAP / 2e9, "held": 0.0}:
                    raise RuntimeError(f"Inconsistent ledger {exposure}")
            if allowed * HOLD != CAP or allowed + denied != workers * ATTEMPTS:
                raise RuntimeError("A reservation was lost or overspent")
            return {
                "processes": workers,
                "accepted": allowed,
                "denied": denied,
                "unresolved": 0,
                "wall_s": round(perf_counter() - begin, 3),
            }
        finally:
            for process in children:
                if process.is_alive():
                    process.terminate()
                    process.join(timeout=10)
            results.close()
            results.join_thread()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workers", type=int, default=4)
    print(check(parser.parse_args().workers))
