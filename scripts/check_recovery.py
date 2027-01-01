"""Interrupt a disposable offline worker, wait for its lease and resume with the installed CLI."""

import argparse
import multiprocessing as mp
import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path

from evalspindle import AgentSpec, Engine, Gate, Plan, Report, Store, builtin
from evalspindle.reports.export import EXTENSIONS, render
from evalspindle.storage.database import LEASE_SECONDS, RunConflict

CHECKPOINT = 17
RUN = "recovery"
EXPECTED = {"reference": 36, "quick": 31, "legacy": 23}


def interrupted(path: Path, plan: Plan, baseline: str) -> None:
    if mp.parent_process() is None:
        raise RuntimeError("The crash fixture must only run in its own child process")

    def on_saved(tick):
        if tick.completed == CHECKPOINT:
            # Simulate a lost worker after commit, without running application shutdown handlers.
            os._exit(23)

    with Store(path) as db:
        Engine(db).run(plan, run_id=RUN, progress=on_saved, baseline=Report.read(db, baseline))


def verify(root: Path, repeats: int) -> None:
    path = root / "test.sqlite"
    plan = Plan(
        suite=builtin("core"),
        agents=[AgentSpec.local(name) for name in EXPECTED],
        repeats=repeats,
        concurrency=8,
        gate=Gate(max_drop=0),
    )
    (root / "plan.json").write_bytes(plan.model_dump_json().encode("utf-8"))
    with Store(path) as db:
        baseline = Engine(db).run(Plan(suite=plan.suite))

    worker = mp.get_context("spawn").Process(target=interrupted, args=(path, plan, baseline.id))
    worker.start()
    worker.join(180)
    if worker.is_alive():
        worker.terminate()
        worker.join()
        raise TimeoutError("Local fixture did not reach its checkpoint")
    if worker.exitcode != 23:
        raise RuntimeError("The child did not stop at its checkpoint")
    with Store(path) as db:
        original = db.results(RUN)
        assert len(original) == db.progress(RUN)["completed"] == CHECKPOINT
        try:
            Engine(db).run(plan, resume=RUN, baseline=baseline)
        except RunConflict as exc:
            assert "active worker" in str(exc)
        else:
            raise RuntimeError("Lease did not prevent an early restart")
        print(
            f"Stopped after {CHECKPOINT} trials. Waiting for the {LEASE_SECONDS}s lease.",
            flush=True,
        )
        end = time.monotonic() + LEASE_SECONDS + 10
        while db.progress(RUN)["status"] == "running":
            if time.monotonic() >= end:
                raise TimeoutError("The interrupted lease did not expire")
            time.sleep(0.5)
        assert db.progress(RUN)["status"] == "paused"

    # The negative controls should fail their release gates despite a completed run.
    command = [
        sys.executable,
        "-I",
        "-X",
        "utf8",
        "-m",
        "evalspindle",
        "--db",
        path,
        "run",
        "--quiet",
        "--config",
        "plan.json",
        "--baseline",
        baseline.id,
        "--resume",
        RUN,
        "-o",
        "results",
    ]
    result = subprocess.run(command, cwd=root, capture_output=True, timeout=600)
    if result.returncode != 1 or b"Gate failed:" not in result.stderr:
        raise RuntimeError(f"Expected quality exit 1, got {result.returncode}")

    with Store(path) as db:
        report = Report.read(db, RUN)
        report.require_complete()
        assert report.total == len(db.done(RUN)) == plan.total
        assert not report.summary["errors"] and report.summary["cost_usd"] == 0
        assert report.manifest["baseline"]["id"] == baseline.id
        assert {name: gate["passed"] for name, gate in report.gates.items()} == {
            "reference": True,
            "quick": False,
            "legacy": False,
        }
        for agent, expected in EXPECTED.items():
            assert report.summary["agents"][agent]["passed"] == expected * plan.repeats
        stored = {(r.agent, r.task_id, r.trial): r for r in db.results(RUN)}
        assert all(stored[r.agent, r.task_id, r.trial] == r for r in original)
        engine = Engine(db)
        for r in report.results:
            assert engine.replay(RUN, r.agent, r.task_id, r.trial) == r
        for fmt, ext in EXTENSIONS.items():
            assert (root / "results" / f"report.{ext}").read_bytes() == render(report, fmt).encode()
        print(f"Recovered {report.completed} trials with {report.summary['passed']} passes.")
        print("Original checkpoints, all replays, six files and the failed quality gate verified.")


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Run without Python optimization to retain the assertions")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repeats", type=int, default=2, choices=range(1, 11))
    args = parser.parse_args()
    with tempfile.TemporaryDirectory(prefix="evalspindle-recovery-") as tmp:
        verify(Path(tmp), args.repeats)
