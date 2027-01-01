"""Open trusted complete export directories in a temporary, local-only Studio session."""

import argparse
from pathlib import Path

from evalspindle.reports.review import InconsistentReport, ReviewStore, checked_reports

__all__ = ["InconsistentReport", "ReviewStore", "checked_reports", "main"]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--check", action="store_true", help="Verify the workspace without serving")
    args = parser.parse_args()
    if not 1 <= args.port <= 65535:
        parser.error("Choose a port from 1 to 65535")
    with ReviewStore() as store:
        try:
            count, total = store.load(args.folder)
        except (ValueError, TypeError, OSError, KeyError, AttributeError, IndexError):
            parser.error("Cannot verify this set. Check each export and its original baseline.")
        print(f"Verified in memory · reports {count} · trials {total}", flush=True)
        if args.check:
            return
        try:
            import uvicorn

            from evalspindle.api.app import create_app
        except ImportError:
            parser.error("Install the web extra and build or install the bundled Studio")
        print(
            "Local review only. Model dispatch is disabled. Session data is temporary.", flush=True
        )
        uvicorn.run(
            create_app(store=store, allow_models=False),
            host="127.0.0.1",
            port=args.port,
            access_log=False,
        )


if __name__ == "__main__":
    main()
