"""Child entry point for explicitly trusted, importable Python agents."""

import importlib
import json
import sys
from types import CoroutineType


def main() -> None:
    module, attribute = sys.argv[1].split(":", 1)
    sys.path.insert(0, sys.argv[2])
    function = getattr(importlib.import_module(module), attribute)
    response = function(json.loads(sys.stdin.buffer.read()))
    if isinstance(response, CoroutineType):
        # Synchronous agents start a fresh interpreter every turn.
        import asyncio

        response = asyncio.run(response)
    if hasattr(response, "model_dump"):
        response = response.model_dump(mode="json")
    sys.stdout.buffer.write(json.dumps(response, ensure_ascii=False, allow_nan=False).encode())


if __name__ == "__main__":
    main()
