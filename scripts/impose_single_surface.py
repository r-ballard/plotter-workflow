"""Place an audited neutral surface on a standard sheet."""

import argparse
import sys
from pathlib import Path

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from imposition.single_surface import write_single_surface

from scripts.booklet_impose import SHEET_SIZES_MM


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest", type=Path)
    parser.add_argument("surface_id")
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--sheet", choices=tuple(SHEET_SIZES_MM), default="letter")
    parser.add_argument("--orientation", choices=("landscape", "portrait"), default="landscape")
    parser.add_argument("--mm-per-unit", type=float, default=1)
    parser.add_argument("--position-mm", nargs=2, type=float, metavar=("X", "Y"))
    parser.add_argument("--margin-mm", type=float, default=0)
    args = parser.parse_args(argv)
    try:
        out = write_single_surface(
            args.manifest,
            args.surface_id,
            args.output_dir,
            sheet=args.sheet,
            orientation=args.orientation,
            mm_per_unit=args.mm_per_unit,
            position_mm=args.position_mm,
            margin_mm=args.margin_mm,
        )
    except (ValueError, OSError) as exc:
        parser.error(str(exc))
    print(out / "sheet.svg")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
