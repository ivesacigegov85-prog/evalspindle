"""Verify built artifacts contain the runtime and reproducibility material and no local state."""

import argparse
import hashlib
import json
import subprocess
import tarfile
import tomllib
from pathlib import Path
from zipfile import ZipFile

from packaging.version import Version


def check(root=Path("."), tag=None):
    metadata = tomllib.loads((root / "pyproject.toml").read_text("utf-8"))["project"]
    version = metadata["version"]
    web = json.loads((root / "web/package.json").read_text("utf-8"))
    if Version(web["version"]) != Version(version) or (tag and tag != f"v{version}"):
        raise ValueError("Expected matching Python, Studio and release tag versions")
    dist = root / "dist"
    wheel = dist / f"evalspindle-{version}-py3-none-any.whl"
    source = dist / f"evalspindle-{version}.tar.gz"
    with ZipFile(wheel) as bundle:
        installed = set(bundle.namelist())
        if bundle.testzip():
            raise ValueError("Wheel integrity check failed")
        if f'__version__ = "{version}"'.encode() not in bundle.read("evalspindle/__init__.py"):
            raise ValueError("Runtime version does not match metadata")
    with tarfile.open(source) as archive:
        files = {n.partition("/")[2] for n in archive.getnames()}
    if (root / ".git").exists():
        # In a checkout, fail closed if a local file slipped through the packaging rules.
        tracked = set(
            subprocess.check_output(["git", "ls-files", "-z"], cwd=root).decode().split("\0")
        )
        unexpected = {
            path
            for path in files - tracked - {"PKG-INFO"}
            if not path.startswith("evalspindle/static/")
        }
        if unexpected:
            raise ValueError(
                f"Source distribution contains {len(unexpected)} untracked files. "
                "Review the archive and rebuild from a clean checkout."
            )
    for listing in (installed, files):
        for item in (
            "evalspindle/cli/commands.py",
            "evalspindle/core/analysis.py",
            "evalspindle/core/reliability.py",
            "evalspindle/reports/reliability.py",
            "evalspindle/core/divergence.py",
            "evalspindle/reports/decision.py",
            "evalspindle/reports/review.py",
            "evalspindle/core/models.py",
            "evalspindle/py.typed",
            "evalspindle/static/index.html",
            "evalspindle/static/NOTICE.txt",
        ):
            if item not in listing:
                raise ValueError(f"Missing package file {item}")
        if not any(
            n.startswith("evalspindle/static/assets/") and n.endswith(".js") for n in listing
        ):
            raise ValueError("Missing Studio bundle")
        if (
            len(
                [
                    n
                    for n in listing
                    if n.startswith("evalspindle/benchmarks/tasks/") and n.endswith(".yaml")
                ]
            )
            < 12
        ):
            raise ValueError("Missing task definitions")
        for name in listing:
            if any(
                segment in name.split("/")
                for segment in (
                    ".venv",
                    ".tools",
                    "node_modules",
                    ".evalspindle",
                    ".git",
                    ".env",
                    "artifacts",
                    "test-results",
                    "__pycache__",
                )
            ) or name.endswith((".key", ".sqlite", ".sqlite3", ".db", ".pyc", ".pem")):
                raise ValueError(f"Unexpected local state in distribution {name}")
    required = {
        "README.md",
        "README.en.md",
        "README.zh-CN.md",
        "docs/stability.md",
        "examples/repeats.py",
        "tests/test_stability.py",
        "web/src/Stability.tsx",
        "LICENSE",
        "uv.lock",
        "web/pnpm-lock.yaml",
        "Dockerfile",
        ".dockerignore",
        "compose.yaml",
        "compose.postgres.yaml",
        ".github/workflows/ci.yml",
        ".github/workflows/release.yml",
        "docs/schemas/task.schema.json",
        "scripts/check_catalog.py",
        "scripts/check_controls.py",
        "scripts/check_concurrency.py",
        "scripts/check_recovery.py",
        "scripts/check_local_protocols.py",
        "scripts/review_reports.py",
        "tests/test_review.py",
        "scripts/check_report.py",
        "marketplace/index.yaml",
        "marketplace/templates/gallery.py",
        "marketplace/templates/gallery.css",
        "web/public/mark.svg",
        "tests/test_examples.py",
        "tests/test_gallery.py",
        "tests/test_check_report.py",
        "examples/total.yaml",
        "examples/llama-cpp.yaml",
        "examples/judge-pair.yaml",
        "docs/evidence/ollama-current.json",
        "docs/evidence/llama-cpp.json",
        "docs/evidence/local-protocols.json",
        "docs/quickstart.md",
        "docs/quickstart.zh-CN.md",
        "docs/verification.md",
        "docs/readiness.md",
        "docs/analysis.md",
        "docs/walkthrough.md",
        "docs/images/difference.png",
        "docs/images/local-difference.png",
        "docs/evidence/rc2-local.json",
        "docs/evidence/rc2-loopback.json",
        "docs/evidence/rc2-contrast.md",
        "docs/evidence/rc2-profile.json",
        "docs/evidence/rc2-load.json",
        "docs/evidence/rc3-stability.md",
        "docs/evidence/rc3-profile.json",
        "docs/evidence/rc3-archives.json",
        "docs/images/stability.png",
        "docs/images/stability-zh-mobile.png",
        "web/tests/stability.spec.ts",
        "web/tests/inspection.spec.ts",
        "docs/images/walkthrough.mp4",
        "docs/pilot.md",
        "tests/test_differences.py",
        "tests/test_analysis.py",
        "web/tests/decision.spec.ts",
        "web/tests/first-run.spec.ts",
        "web/public/NOTICE.txt",
    }
    if required - files:
        raise ValueError(f"Missing source files {required - files}")
    sums = [
        hashlib.sha256(path.read_bytes()).hexdigest() + "  " + path.name for path in (wheel, source)
    ]
    (dist / "SHA256SUMS").write_text("\n".join(sums) + "\n", encoding="utf8", newline="\n")
    return sums


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--tag")
    print(*check(tag=parser.parse_args().tag), sep="\n")
