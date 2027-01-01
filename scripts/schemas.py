"""Export validation schemas for editors. The runtime also enforces cross-field policies."""

import argparse
import json
from pathlib import Path

from jsonschema import Draft202012Validator

from evalspindle import Plan, Reply, Suite, Task, Turn

ROOT = Path(__file__).resolve().parents[1]


def generate(write=False):
    folder = ROOT / "docs/schemas"
    for model in (Task, Suite, Plan, Turn, Reply):
        schema = {
            "$schema": "https://json-schema.org/draft/2020-12/schema",
            **model.model_json_schema(),
        }
        Draft202012Validator.check_schema(schema)
        source = folder / (model.__name__.lower() + ".schema.json")
        content = json.dumps(schema, ensure_ascii=False, indent=2, sort_keys=True) + "\n"
        if write:
            folder.mkdir(parents=True, exist_ok=True)
            source.write_text(content, encoding="utf-8", newline="\n")
        elif source.read_text(encoding="utf-8") != content:
            raise ValueError(
                f"Stale schema {source}. Run python scripts/schemas.py --write using locked dependencies"
            )
        print(source.relative_to(ROOT))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true")
    generate(parser.parse_args().write)
