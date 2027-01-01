"""Validate curated metadata and data-only definitions without importing catalog code."""

from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict

from evalspindle import load_suite
from evalspindle.core.definitions import decode
from evalspindle.core.models import Id, Text, safe_path

ROOT = Path(__file__).resolve().parents[1]


class Entry(BaseModel):
    model_config = ConfigDict(extra="forbid")
    id: Id
    name: Text
    kind: Literal["suite", "task", "adapter", "tool", "grader", "dataset", "template"]
    version: Id
    path: Text
    license: Text
    origin: Text
    requires: list[Id]


class Catalog(BaseModel):
    model_config = ConfigDict(extra="forbid")
    version: Literal[1]
    entries: list[Entry]


def verify(root=ROOT):
    data = Catalog.model_validate(
        decode((root / "marketplace/index.yaml").read_text(encoding="utf8"))
    )
    names = {e.id for e in data.entries}
    if len(names) != len(data.entries):
        raise ValueError("Duplicate marketplace ID")
    for entry in data.entries:
        path = (root / safe_path(entry.path)).resolve(strict=True)
        if (
            not path.is_relative_to(root)
            or not set(entry.requires) <= names
            or entry.id in entry.requires
        ):
            raise ValueError(f"Invalid path or dependency for {entry.id}")
        if entry.kind in ("task", "suite"):
            paths = sorted(path.glob("*.yaml")) if path.is_dir() else [path]
            suites = [load_suite(s) for s in paths]
            if not suites:
                raise ValueError("Empty suite")
            if entry.kind == "task" and [t.id for s in suites for t in s.tasks] != [entry.id]:
                raise ValueError(f"Task ID mismatch for {entry.id}")
        elif entry.kind == "dataset" and not isinstance(
            decode(path.read_text(encoding="utf8")), list
        ):
            raise ValueError(f"Expected a list of examples for {entry.id}")
    return data


if __name__ == "__main__":
    print(f"Verified {len(verify().entries)} catalog entries")
