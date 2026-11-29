#!/usr/bin/env python3
"""Prepare or verify a CA calibration pack offline; no hardware transport."""

import argparse
import subprocess
import sys
from pathlib import Path

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from imposition.calibration.pack import build_calibration_pack, verify_calibration_pack


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--producer-root", type=Path)
    parser.add_argument("--producer-python", type=Path)
    parser.add_argument("--output-dir", type=Path)
    parser.add_argument("--overwrite", action="store_true")
    parser.add_argument(
        "--verify", type=Path, help="Revalidate artifact hashes, references and offline preflight"
    )
    args = parser.parse_args(argv)
    try:
        if args.verify:
            if args.producer_root or args.producer_python or args.output_dir or args.overwrite:
                raise ValueError("verification cannot be combined with generation options")
            value = verify_calibration_pack(args.verify)
            print(
                f"Offline checks pass for {len(value['plot_passes'])} passes; "
                "physical acceptance pending"
            )
        else:
            if not all((args.producer_root, args.producer_python, args.output_dir)):
                raise ValueError("provide --producer-root, --producer-python and --output-dir")
            out = build_calibration_pack(
                producer_root=args.producer_root,
                producer_python=args.producer_python,
                output_dir=args.output_dir,
                overwrite=args.overwrite,
            )
            print(out / "RUN-SHEET.md")
    except (ValueError, OSError, subprocess.SubprocessError) as error:
        parser.error(str(error))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
