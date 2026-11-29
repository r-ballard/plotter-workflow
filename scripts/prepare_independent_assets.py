#!/usr/bin/env python3
"""Prepare explicitly assigned audited surfaces without generating or fitting artwork."""

import argparse
import sys
from pathlib import Path

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from imposition.artwork_io import check_destination, read_json
from imposition.artwork_layout import parse_layout
from imposition.independent_assets import SurfaceAsset, prepare_independent_assets


def read_asset_map(path):
    value = read_json(path)
    if (
        not isinstance(value, dict)
        or set(value) != {"schema_version", "assets"}
        or type(value["schema_version"]) is not int
        or value["schema_version"] != 1
        or not isinstance(value["assets"], list)
        or not value["assets"]
    ):
        raise ValueError("asset map requires schema_version 1 and a nonempty assets list")
    assets = {}
    for row in value["assets"]:
        if (
            not isinstance(row, dict)
            or set(row) != {"panel_id", "manifest", "surface_id"}
            or any(not isinstance(v, str) or not v for v in row.values())
        ):
            raise ValueError("asset entries require panel_id, manifest and surface_id strings")
        if row["panel_id"] in assets:
            raise ValueError("duplicate panel assignment")
        manifest = Path(row["manifest"])
        if not manifest.is_absolute():
            manifest = Path(path).resolve().parent / manifest
        assets[row["panel_id"]] = SurfaceAsset(manifest, row["surface_id"])
    return assets


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--layout", type=Path, required=True, help="resolved ArtworkLayout JSON")
    parser.add_argument("--assets", type=Path, required=True, help="versioned asset assignment map")
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--overwrite", action="store_true")
    args = parser.parse_args(argv)
    try:
        check_destination(args.output_dir, (args.layout, args.assets))
        result = prepare_independent_assets(
            layout=parse_layout(read_json(args.layout)),
            assets=read_asset_map(args.assets),
            output_dir=args.output_dir,
            overwrite=args.overwrite,
        )
    except (ValueError, OSError, TypeError, KeyError) as error:
        parser.error(str(error))
    print(result / "design.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
