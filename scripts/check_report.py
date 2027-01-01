"""Check six exported files and reconstruct the recorded decisions without running an agent."""

import argparse
from pathlib import Path

from evalspindle.reports.archive import InconsistentReport, load_archive, verify

__all__ = ["InconsistentReport", "load_archive", "verify", "main"]


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path, help="Directory with all six report files")
    parser.add_argument("--baseline", type=Path, help="Matching external baseline report.json")
    args = parser.parse_args(argv)
    try:
        count, passed = verify(args.directory, args.baseline)
    except InconsistentReport as error:
        parser.exit(1, f"{error}\n")
    except (
        OSError,
        ValueError,
        LookupError,
        TypeError,
        ArithmeticError,
        AttributeError,
        RecursionError,
    ):
        parser.exit(1, "Could not check the archive. Review file access, version and structure.\n")
    unit = "trial" if count == 1 else "trials"
    print(
        f"Verified {count} {unit} and six files. Recorded quality gate {'passed' if passed else 'failed'}."
    )


if __name__ == "__main__":
    main()
