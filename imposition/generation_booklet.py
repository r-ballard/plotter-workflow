"""Explicit audited generation-series selection through normal booklet imposition."""

import copy
import hashlib
import re
import xml.etree.ElementTree as ET
from pathlib import Path, PurePosixPath

from scripts import booklet_impose as booklet
from scripts.dpx3300_convert import _neutral_context

from .artwork_bindings import apply_layout_bindings
from .artwork_io import (
    atomic_directory,
    check_destination,
    json_bytes,
    parse_json_bytes,
    read_json_bytes,
)
from .artwork_layout import ArtworkLayout, PanelLayout, bounds, finite, rect
from .independent_assets import SurfaceAsset, _read_source, prepare_independent_assets
from .prepared_assets import MAX_PREPARED_BYTES
from .source import parse_intrinsic_canvas


def _digest(data):
    return hashlib.sha256(data).hexdigest()


def _inventory(path):
    data = read_json_bytes(path)
    series = parse_json_bytes(data)
    if (
        not isinstance(series, dict)
        or type(series.get("schema_version")) is not int
        or series["schema_version"] != 1
        or not isinstance(series.get("pass_id"), str)
        or not series["pass_id"]
        or type(series.get("seed")) is not int
        or not isinstance(series.get("pages"), list)
        or not 1 <= len(series["pages"]) <= 10000
    ):
        raise ValueError("expected a version-1 audited generation series")
    pages = {}
    for index, page in enumerate(series["pages"], 1):
        if (
            not isinstance(page, dict)
            or set(page) != {"index", "generation", "path", "audit_sha256"}
            or type(page["index"]) is not int
            or page["index"] != index
            or type(page["generation"]) is not int
            or page["generation"] < 0
            or page["generation"] in pages
        ):
            raise ValueError("series pages require unambiguous generation/index entries")
        name, digest = page["path"], page["audit_sha256"]
        if (
            not isinstance(name, str)
            or not name
            or "\\" in name
            or ":" in name
            or PurePosixPath(name).is_absolute()
            or ".." in PurePosixPath(name).parts
            or str(PurePosixPath(name)) != name
            or not isinstance(digest, str)
            or not re.fullmatch("[0-9a-f]{64}", digest)
        ):
            raise ValueError("unsafe series path or audit hash")
        directory = (path.parent / name).resolve()
        if directory == path.parent or not directory.is_relative_to(path.parent):
            raise ValueError("series page path escapes source directory")
        audit_path = (directory / "design.json").resolve()
        if not audit_path.is_relative_to(path.parent):
            raise ValueError("series generation audit escapes source directory")
        pages[page["generation"]] = audit_path, digest
    return series, data, pages


def _assignments(value, inventory):
    if not isinstance(value, (list, tuple)) or len(value) != 8:
        raise ValueError("assign all eight physical pages explicitly")
    rows = parse_json_bytes(json_bytes(value))
    seen = set()
    for row in rows:
        if (
            not isinstance(row, dict)
            or set(row) - {"page", "generation", "surface_id", "blank"}
            or not {"page", "generation", "surface_id"} <= row.keys()
            or type(row["page"]) is not int
            or row["page"] not in range(1, 9)
            or row["page"] in seen
            or type(row["generation"]) is not int
            or row["generation"] not in inventory
            or not isinstance(row["surface_id"], str)
            or not row["surface_id"]
            or type(row.get("blank", False)) is not bool
        ):
            raise ValueError("invalid, duplicate, incomplete or foreign physical assignment")
        seen.add(row["page"])
    return rows


def _blank(stage, row, original, audit_bytes, svg, record):
    """A dimensioned explicit blank, with its referenced original audit retained."""
    root = ET.fromstring(svg)
    for child in list(root):
        if child.tag.rsplit("}", 1)[-1] not in {"defs", "metadata", "title", "desc"}:
            root.remove(child)
    data = ET.tostring(root, encoding="utf-8", xml_declaration=True)
    source = stage / "blank-sources" / f"page-{row['page']}"
    (source / "surfaces").mkdir(parents=True)
    (source / "surfaces/blank.svg").write_bytes(data)
    digest = _digest(audit_bytes)
    archive = f"series-audits/{digest}.json"
    (stage / "series-audits").mkdir(exist_ok=True)
    (stage / archive).write_bytes(audit_bytes)
    blank_audit = {
        "logical_layer_contract": original.raw["logical_layer_contract"],
        "logical_layers": copy.deepcopy(original.raw["logical_layers"]),
        "surfaces": [
            {
                **copy.deepcopy(record),
                "surface_id": "blank",
                "domain_id": "blank",
                "path": "surfaces/blank.svg",
                "sha256": _digest(data),
                "logical_layer_ids": [],
            }
        ],
        "blank_reference": {
            **row,
            "manifest_sha256": digest,
            "manifest_path": archive,
            "surface_sha256": record["sha256"],
        },
    }
    encoded = json_bytes(blank_audit)
    (source / "design.json").write_bytes(encoded)
    return SurfaceAsset(source / "design.json", "blank"), _digest(encoded), archive


def write_generation_booklet(
    *,
    series_manifest,
    assignments,
    output_dir,
    sheet_size="letter",
    fit="contain",
    margin_mm=0.0,
    overwrite=False,
    protected=(),
):
    """Atomically prepare explicit page sources and render an audited plotting sheet."""
    path = Path(series_manifest).resolve()
    protected = (path.parent, *protected)
    check_destination(output_dir, protected)
    margin = finite(margin_mm, "page margin")
    if sheet_size not in booklet.SHEET_SIZES_MM or fit not in booklet.FIT_MODES or margin < 0:
        raise ValueError("unsupported booklet sheet/fit/margin")
    series, series_bytes, inventory = _inventory(path)
    rows = _assignments(assignments, inventory)
    cache, selections, catalog, total = {}, [], None, len(series_bytes)
    for row in rows:
        audit_path, expected = inventory[row["generation"]]
        source = SurfaceAsset(audit_path, row["surface_id"])
        manifest, audit, svg, record = _read_source(source, cache)
        if _digest(audit) != expected:
            raise ValueError("series source audit hash mismatch")
        diagnostics = manifest.raw.get("generation_audit", {})
        diagnostics = (
            diagnostics.get(series["pass_id"], {}) if isinstance(diagnostics, dict) else None
        )
        generations = diagnostics.get("generations", []) if isinstance(diagnostics, dict) else None
        if (
            type(manifest.raw.get("seed")) is not int
            or manifest.raw["seed"] != series["seed"]
            or not isinstance(generations, list)
            or not generations
            or any(
                not isinstance(g, dict)
                or type(g.get("visible_generation")) is not int
                or g["visible_generation"] != row["generation"]
                for g in generations
            )
        ):
            raise ValueError("source audit generation/seed differs from selected series")
        current = json_bytes(manifest.raw["logical_layers"])
        if catalog is not None and current != catalog:
            raise ValueError("generation series requires identical complete catalogs")
        catalog = current
        total += len(svg) + len(audit)
        if total > MAX_PREPARED_BYTES:
            raise ValueError("selected sources exceed workflow size limit")
        selections.append((source, manifest, audit, svg, record))

    def build(stage):
        assets, expected_hashes, proofs, panels = {}, {}, [], []
        for row, (source, manifest, audit, svg, record) in zip(rows, selections, strict=True):
            panel_id = f"page-{row['page']}"
            expected = _digest(audit)
            archive = f"assets/source-manifests/{expected}.json"
            if row.get("blank", False):
                source, expected, archive = _blank(stage, row, manifest, audit, svg, record)
            assets[panel_id] = source
            expected_hashes[panel_id] = expected
            canvas = parse_intrinsic_canvas(ET.fromstring(svg))
            polygon = rect(*bounds(canvas.polygon))
            panels.append(
                PanelLayout(
                    panel_id,
                    polygon,
                    polygon,
                    (1, 0, 0, 1, 0, 0),
                    {"kind": "booklet-page", "page": row["page"]},
                )
            )
            proofs.append(
                {
                    **row,
                    "source_manifest_sha256": _digest(audit),
                    "source_manifest_path": archive,
                    "source_surface_sha256": record["sha256"],
                }
            )
        corners = [p for panel in panels for p in panel.canvas_polygon]
        x0, y0, x1, y1 = bounds(corners)
        layout = ArtworkLayout(
            "generation-booklet-pages",
            "svg-px",
            (x0, y0, x1 - x0, y1 - y0),
            tuple(panels),
            "validated",
            {},
        )
        normalized = prepare_independent_assets(
            layout=layout, assets=assets, output_dir=stage / "assets"
        )
        normalized_audit = parse_json_bytes(read_json_bytes(normalized / "design.json"))
        if any(
            normalized_audit["source_assets"][k]["manifest_sha256"] != v
            for k, v in expected_hashes.items()
        ):
            raise ValueError("series source audit changed during preparation")
        patch = parse_json_bytes(read_json_bytes(normalized / "bindings.json"))
        for row in patch["entries"]:
            row["source"] = "assets/" + row["source"]
        physical = {
            "schema_version": 1,
            "layout": "pocketmod8",
            "pages": [
                {
                    "page": r["page"],
                    "source": "placeholder.svg",
                    "fit": fit,
                    "margin_mm": margin,
                    "gutter_mm": 0.0,
                }
                for r in rows
            ],
        }
        physical = apply_layout_bindings(physical, patch)
        (stage / "booklet.json").write_bytes(json_bytes(physical))
        entries = booklet.load_manifest(
            stage,
            stage / "booklet.json",
            default_fit=fit,
            default_margin_mm=margin,
            default_gutter_mm=0.0,
        )
        _, audit_path, _ = booklet.render_booklet(
            entries,
            stage / "booklet.svg",
            sheet_name=sheet_size,
            quantization_mm=0.01,
            write_guides=True,
            overwrite=False,
        )
        imposed = parse_json_bytes(read_json_bytes(audit_path))
        imposed["source_manifest_path"] = "assets/design.json"
        audit_path.write_bytes(json_bytes(imposed))
        _neutral_context(stage / "booklet.svg")
        preview = ET.parse(stage / "booklet.svg").getroot()
        preview.set("data-imposition-artifact", "diagnostic-not-for-plotting")
        (stage / "preview.svg").write_bytes(
            ET.tostring(preview, encoding="utf-8", xml_declaration=True)
        )
        (stage / "series.json").write_bytes(series_bytes)
        (stage / "assignments.json").write_bytes(
            json_bytes({"schema_version": 1, "assignments": rows})
        )
        (stage / "validation.json").write_bytes(
            json_bytes(
                {
                    "schema_version": 1,
                    "artifact_type": "generation-booklet",
                    "series_sha256": _digest(series_bytes),
                    "assignments": proofs,
                    "sheet_size": sheet_size,
                    "fit": fit,
                    "margin_mm": margin,
                }
            )
        )
        if sum(p.stat().st_size for p in stage.rglob("*") if p.is_file()) > MAX_PREPARED_BYTES:
            raise ValueError("generation booklet exceeds cumulative workflow size limit")

    return atomic_directory(output_dir, build, overwrite=overwrite, protected=protected)
