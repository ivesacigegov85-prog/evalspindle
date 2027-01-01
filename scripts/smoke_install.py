"""Check an installed distribution and its actual console script in a fresh workspace."""

import argparse
import json
import os
import subprocess
import sys
import tempfile
from importlib.util import find_spec
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def check(core_only: bool = False):
    spec = find_spec("evalspindle")
    if (
        not spec
        or not spec.origin
        or Path(spec.origin).resolve().is_relative_to(ROOT / "evalspindle")
    ):
        raise RuntimeError("Use a non-editable installation and python -I to test the distribution")
    installed = Path(spec.origin).parent
    assert (installed / "static/index.html").is_file()
    assert (installed / "static/NOTICE.txt").is_file()
    if core_only:
        for extra in ("fastapi", "uvicorn", "openai", "agents", "psycopg"):
            assert find_spec(extra) is None, f"Unexpected dependency in clean install: {extra}"
    executable = Path(sys.executable).with_name(
        "evalspindle.exe" if os.name == "nt" else "evalspindle"
    )
    with tempfile.TemporaryDirectory(prefix="spindle-install-") as work:
        cwd = Path(work)
        summary = cwd / "summary.md"
        env = {
            k: v
            for k, v in os.environ.items()
            if k in {"PATH", "SYSTEMROOT", "WINDIR", "PATHEXT", "TEMP", "TMP", "LANG"}
        }
        env.update(PYTHONUTF8="1", GITHUB_STEP_SUMMARY=str(summary))
        env["EVALSPINDLE_DB"] = ":memory:"

        def command(*args: str, folder: Path = cwd, expected: int = 0) -> str:
            result = subprocess.run(
                [str(executable), *args],
                cwd=folder,
                env=env,
                timeout=120,
                capture_output=True,
                encoding="utf-8",
            )
            if result.returncode != expected:
                raise RuntimeError(
                    f"{args[0]} exited {result.returncode}, expected {expected}. "
                    f"{result.stdout[-400:]} {result.stderr[-400:]}"
                )
            return result.stdout

        diagnostics = json.loads(command("doctor", "--json"))
        assert diagnostics["ok"] and diagnostics["starter_tasks"] == 10
        if core_only:
            assert not diagnostics["web_packages"] and not diagnostics["agents_sdk"]
        baseline = cwd / "reference/report.json"
        for name, expected, code in (("reference", 36, 0), ("quick", 31, 1)):
            args = [
                str(executable),
                "--db",
                ":memory:",
                "run",
                "core",
                "-a",
                name,
                "--quiet",
                "--min-success",
                "0.90",
                "--max-cost-growth",
                "0.30",
                "--github-summary",
                "-o",
                name,
            ]
            if name == "quick":
                args.extend(["--baseline", str(baseline), "--max-drop", "0"])
            result = subprocess.run(args, env=env, cwd=cwd, timeout=120, check=False)
            assert result.returncode == code, f"{name} unexpected exit {result.returncode}"
            report = json.loads((cwd / name / "report.json").read_bytes())
            assert report["completed"] == 36 and report["summary"]["passed"] == expected
            assert report["summary"]["errors"] == 0
            assert report["gates"][name]["passed"] == (code == 0)
            assert len(list((cwd / name).glob("report.*"))) == 6
            assert report["id"] in summary.read_text(encoding="utf-8")
        assert "tag-scan" in " ".join(report["gates"]["quick"]["failures"])
        command("verify", "quick", "--baseline", str(baseline))
        assert "reports 2" in command("review", ".", "--check")
        review = json.loads(
            command("stability", str(baseline), "-f", "json", "--enforce", expected=1)
        )
        assert review["decision"] == "review" and review["insufficient"] == 36
        command("run", "tag-scan", "--repeats", "3", "--quiet", "-o", "repeated")
        repeated = json.loads(
            command("stability", "repeated/report.json", "-f", "json", "--enforce")
        )
        assert repeated["decision"] == "pass" and repeated["groups"][0]["agreement"] == 1
        decision = json.loads(
            command(
                "analyze",
                str(baseline),
                "quick/report.json",
                "--format",
                "json",
                "--enforce",
                expected=1,
            )
        )
        assert decision["decision"] == "block" and len(decision["regressions"]) == 5
        assert all(loss["difference"] for loss in decision["regressions"])

        project = cwd / "agent check"
        command("init", project.name)
        command("init", project.name, expected=2)
        args = ["run", "-c", "plan.yaml", "--quiet"]
        command(*args, "-o", "before", folder=project, expected=1)
        for name, before, after in (
            ("alert_agent.py", "value >", "value >="),
            ("plan.yaml", "revision: '1'", "revision: '2'"),
        ):
            path = project / name
            source = path.read_text(encoding="utf-8")
            assert source.count(before) == 1
            path.write_text(source.replace(before, after), encoding="utf-8")
        original = "before/report.json"
        command(*args, "--baseline", original, "-o", "after", folder=project)
        command("verify", "after", "--baseline", original, folder=project)
        fixed = json.loads(
            command(
                "analyze", original, "after/report.json", "-f", "json", "--enforce", folder=project
            )
        )
        assert fixed["decision"] == "pass" and fixed["improvements"] == ["boundary"]
        assert fixed["candidate"]["mean_usd"] is None
    print("Installed CLI verified. Reference 36/36, Quick 31/36, exit codes 0 and 1.")
    print("Diagnostics, archive checks, paired decisions and editable project verified.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--core-only", action="store_true")
    check(parser.parse_args().core_only)
