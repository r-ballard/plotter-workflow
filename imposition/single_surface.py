"""Place one audited native surface on a standard sheet without implicit fitting."""

import hashlib
import math
import xml.etree.ElementTree as ET

from logical_layer_contract import NEUTRAL_CONTRACT, inspect_svg_contract

from scripts import booklet_impose as booklet

from .artwork_io import atomic_directory, check_destination, json_bytes
from .artwork_layout import MM_TO_PX
from .independent_assets import SurfaceAsset, _read_source
from .native_artwork import _retained_vertices

SVG = "{http://www.w3.org/2000/svg}"


def write_single_surface(
    manifest_path,
    surface_id,
    output_dir,
    *,
    sheet="letter",
    orientation="landscape",
    mm_per_unit=1.0,
    position_mm=None,
    margin_mm=0.0,
):
    """Publish an imposed SVG and its consumer audit, retaining the selected source."""
    if sheet not in booklet.SHEET_SIZES_MM or orientation not in ("landscape", "portrait"):
        raise ValueError("unsupported sheet or orientation")
    if (
        not math.isfinite(mm_per_unit)
        or mm_per_unit <= 0
        or not math.isfinite(margin_mm)
        or margin_mm < 0
    ):
        raise ValueError("expected a positive scale and a nonnegative margin")
    source = SurfaceAsset(manifest_path, surface_id)
    protected = (source.manifest.resolve().parent,)
    check_destination(output_dir, protected)
    manifest, audit_bytes, data, record = _read_source(source, {})
    source_path = manifest.path.parent / record["path"]
    viewbox = tuple(map(float, ET.fromstring(data).attrib["viewBox"].split()))
    vx, vy, width, height = viewbox
    sheet_w, sheet_h = booklet.SHEET_SIZES_MM[sheet]
    if orientation == "portrait":
        sheet_w, sheet_h = sheet_h, sheet_w
    placed_w, placed_h = width * mm_per_unit, height * mm_per_unit
    x, y = (
        position_mm
        if position_mm is not None
        else ((sheet_w - placed_w) / 2, (sheet_h - placed_h) / 2)
    )
    if (
        not all(map(math.isfinite, (x, y, placed_w, placed_h)))
        or min(placed_w, placed_h) <= 0
        or x < margin_mm
        or y < margin_mm
        or x + placed_w > sheet_w - margin_mm
        or y + placed_h > sheet_h - margin_mm
    ):
        raise ValueError("surface does not fit the sheet at the requested scale and placement")

    root = ET.Element(
        SVG + "svg",
        {
            "width": f"{sheet_w:g}mm",
            "height": f"{sheet_h:g}mm",
            "viewBox": f"0 0 {sheet_w * MM_TO_PX:.6f} {sheet_h * MM_TO_PX:.6f}",
            "data-plotter-workflow-layout": "preserve",
            "data-plotter-workflow-page-size": sheet,
            "data-plotter-workflow-orientation": orientation,
            "data-viz-layer-contract": NEUTRAL_CONTRACT,
        },
    )
    catalog = manifest.raw["logical_layers"]
    metadata = {layer["id"]: layer for layer in catalog}
    if len(data) * len(catalog) > 64 * 1024 * 1024:
        raise ValueError("single-surface layer copy budget exceeded")
    vertices = 0
    for layer_id, geometry, gw, gh in booklet._neutral_fragments(source_path, 1, 0.05, data=data):
        if not (math.isclose(gw, width, abs_tol=1e-8) and math.isclose(gh, height, abs_tol=1e-8)):
            raise ValueError("source viewport does not use canonical document units")
        vertices += _retained_vertices(geometry, gw, gh)
        if vertices > 1_000_000:
            raise ValueError("single-surface vertex budget exceeded")
        if not geometry.lines:
            continue
        geometry.scale(mm_per_unit * MM_TO_PX)
        geometry.translate(x * MM_TO_PX, y * MM_TO_PX)
        layer = metadata[layer_id]
        group = ET.SubElement(
            root,
            SVG + "g",
            {
                "data-viz-layer-id": layer_id,
                "data-viz-layer-ordinal": str(layer["ordinal"]),
                "data-viz-layer-label": layer["label"],
                "fill": "none",
                "stroke": "black",
            },
        )
        group.append(geometry.svg)

    def build(stage):
        assets = stage / "source"
        archived = assets / record["path"]
        archived.parent.mkdir(parents=True)
        archived.write_bytes(data)
        (assets / manifest.path.name).write_bytes(audit_bytes)
        artwork = stage / "sheet.svg"
        ET.ElementTree(root).write(artwork, encoding="utf-8", xml_declaration=True)
        contract = inspect_svg_contract(artwork, catalog=manifest.layers)
        layers = [layer.id for layer in contract.layers]
        (stage / "sheet.imposition.json").write_bytes(
            json_bytes(
                dict(
                    schema_version=1,
                    source_mode="neutral",
                    logical_layer_contract=NEUTRAL_CONTRACT,
                    source_manifest_path=f"source/{manifest.path.name}",
                    source_manifest_sha256=hashlib.sha256(audit_bytes).hexdigest(),
                    source_surface_id=surface_id,
                    source_surface_sha256=record["sha256"],
                    logical_layers=catalog,
                    logical_layer_ids=layers,
                    sheet=dict(
                        name=sheet, orientation=orientation, width_mm=sheet_w, height_mm=sheet_h
                    ),
                    placement=dict(
                        x_mm=x,
                        y_mm=y,
                        width_mm=placed_w,
                        height_mm=placed_h,
                        mm_per_unit=mm_per_unit,
                        margin_mm=margin_mm,
                        source_viewbox=list(viewbox),
                        matrix_mm=[
                            mm_per_unit,
                            0,
                            0,
                            mm_per_unit,
                            x - vx * mm_per_unit,
                            y - vy * mm_per_unit,
                        ],
                    ),
                )
            )
        )

    return atomic_directory(output_dir, build, protected=protected)
