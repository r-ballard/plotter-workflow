"""Place sixteen audited neutral surfaces on a centred portrait Letter sheet."""

import argparse
import sys
from pathlib import Path

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from imposition.neutral_grid import write_neutral_grid


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest", type=Path)
    parser.add_argument("--output-dir", required=True, type=Path)
    args = parser.parse_args()
    try:
        out = write_neutral_grid(args.manifest, args.output_dir)
    except (OSError, ValueError, TypeError) as exc:
        parser.error(str(exc))
    print("Plot:", out / "surfaces/sheet.svg")
    print("Review:", out / "review.svg")


if __name__ == "__main__":
    main()
