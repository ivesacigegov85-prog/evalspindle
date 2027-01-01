"""Check repository links, fenced snippets and offline examples in a trusted checkout."""

import argparse
import ast
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path
from urllib.parse import unquote, urlsplit

from evalspindle import Engine, Plan, Store, parse_suite

ROOT = Path(__file__).resolve().parents[1]
LINK = re.compile(r"!?\[[^\]\n]*\]\(([^)\s]+)\)")
FENCE = re.compile(r"^\x60{3}(\w+)[^\n]*\n(.*?)^\x60{3}\s*$", re.M | re.S)
EXECUTABLE = {
    "README.md",
    "README.en.md",
    "docs/stability.md",
    "docs/sdk.md",
    "docs/scorers.md",
    "docs/adapters.md",
    "docs/analysis.md",
}


def heading_ids(markdown: str) -> set[str]:
    """Check the simple ATX headings used by this repository, including duplicate titles."""
    headings: set[str] = set()
    prose = re.sub(r"^\x60{3}[^\n]*\n.*?^\x60{3}[ \t]*$", "", markdown, flags=re.M | re.S)
    for title in re.findall(r"^#{1,6}[ \t]+(.+)$", prose, re.M):
        title = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", title)
        slug = re.sub(r"[^\w -]", "", title.strip().lower()).replace(" ", "-")
        unique = slug
        index = 0
        while unique in headings:
            index += 1
            unique = f"{slug}-{index}"
        headings.add(unique)
    return headings


def verify(exercise=False):
    files = list(ROOT.glob("*.md"))
    for sub in ("docs", "marketplace", ".github", "examples"):
        files.extend((ROOT / sub).rglob("*.md"))
    errors = []
    links = snippets = executed = fragments = 0
    headings: dict[Path, set[str]] = {}
    with tempfile.TemporaryDirectory() as tmp:
        env = {
            k: v
            for k, v in os.environ.items()
            if k in {"PATH", "SYSTEMROOT", "WINDIR", "PATHEXT", "TEMP", "TMP", "LANG"}
        }
        env.update(PYTHONUTF8="1", PYTHONPATH=str(ROOT), EVALSPINDLE_DB=":memory:")
        for f in sorted(files):
            location = f.relative_to(ROOT).as_posix()
            data = f.read_text(encoding="utf-8")
            for link in LINK.findall(data):
                dest = urlsplit(link)
                if dest.scheme or dest.netloc or not (dest.path or dest.fragment):
                    continue
                links += 1
                target = (f.parent / unquote(dest.path)).resolve() if dest.path else f
                if not target.is_relative_to(ROOT) or not target.exists():
                    errors.append(f"{location} links to missing {link}")
                elif dest.fragment and target.suffix.lower() == ".md" and target.is_file():
                    fragments += 1
                    if target not in headings:
                        headings[target] = heading_ids(target.read_text(encoding="utf-8"))
                    if unquote(dest.fragment) not in headings[target]:
                        errors.append(f"{location} links to missing heading {link}")
            for kind, snippet in FENCE.findall(data):
                snippets += 1
                if kind == "python":
                    ast.parse(snippet, filename=location)
                    if exercise and location in EXECUTABLE:
                        subprocess.run(
                            [sys.executable, "-c", snippet],
                            env=env,
                            cwd=tmp,
                            timeout=60,
                            stdout=subprocess.DEVNULL,
                            check=True,
                        )
                        executed += 1
                elif kind == "yaml" and location == "docs/authoring.md":
                    plan = Plan(suite=parse_suite(snippet))
                    with Store(":memory:") as db:
                        if Engine(db).run(plan).summary["success"] != 1:
                            errors.append("Authoring example failed")
                        executed += 1
    if errors:
        raise ValueError("\n".join(errors))
    print(
        f"{len(files)} documents, {links} local links ({fragments} heading links), "
        f"{snippets} snippets, {executed} exercised"
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--exercise",
        action="store_true",
        help="Run the curated Python blocks from a trusted checkout.",
    )
    verify(parser.parse_args().exercise)
