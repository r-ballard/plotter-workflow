#!/usr/bin/env python3
"""Prepare explicit generation-series page assignments and impose a neutral booklet."""

import argparse
import sys
from pathlib import Path

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from imposition.artwork_io import read_json
from imposition.generation_booklet import write_generation_booklet


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--series", type=Path, required=True)
    parser.add_argument("--assignments", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--sheet-size", choices=("letter", "a4", "a3"), default="letter")
    parser.add_argument("--fit", choices=("contain", "cover"), default="contain")
    parser.add_argument("--page-margin-mm", type=float, default=0.0)
    parser.add_argument("--overwrite", action="store_true")
    args = parser.parse_args(argv)
    try:
        value = read_json(args.assignments)
        if (
            not isinstance(value, dict)
            or set(value) != {"schema_version", "assignments"}
            or type(value["schema_version"]) is not int
            or value["schema_version"] != 1
        ):
            raise ValueError("expected version-1 explicit assignments")
        out = write_generation_booklet(
            series_manifest=args.series,
            assignments=value["assignments"],
            output_dir=args.output_dir,
            sheet_size=args.sheet_size,
            fit=args.fit,
            margin_mm=args.page_margin_mm,
            overwrite=args.overwrite,
            protected=(args.assignments,),
        )
    except (ValueError, OSError, TypeError, KeyError) as error:
        parser.error(str(error))
    print(out / "booklet.svg")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
