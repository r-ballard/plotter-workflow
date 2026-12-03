"""A fixed Letter 4x4 review grid for audited independent neutral surfaces."""

import copy
import hashlib
import math
import re
import xml.etree.ElementTree as E
from pathlib import Path

from logical_layer_contract import load_logical_layer_manifest, validate_surface_against_manifest

from scripts import booklet_impose as booklet

from .artwork_io import atomic_directory, check_destination, json_bytes, read_json
from .artwork_layout import MM_TO_PX
from .independent_assets import SurfaceAsset, _read_source
from .native_artwork import _retained_vertices

SVG = "{http://www.w3.org/2000/svg}"
MAX_SOURCE_BYTES = 32 * 1024 * 1024
MAX_OUTPUT_BYTES = 64 * 1024 * 1024
MAX_VERTICES = 1_000_000
ART_SIZE = 44 * MM_TO_PX


def _items(path):
    config = read_json(path)
    if not isinstance(config, dict) or set(config) != {"schema_version", "items"}:
        raise ValueError("grid requires schema_version and items")
    if type(config["schema_version"]) is not int or config["schema_version"] != 1:
        raise ValueError("grid requires schema_version 1")
    if not isinstance(config["items"], list) or len(config["items"]) != 16:
        raise ValueError("Letter grid requires exactly 16 explicit items")
    seen = set()
    for item in config["items"]:
        if (
            not isinstance(item, dict)
            or set(item) - {"id", "label", "manifest", "surface_id", "scale"}
            or not {"id", "label", "manifest", "surface_id"} <= item.keys()
        ):
            raise ValueError("invalid grid item fields")
        if (
            not isinstance(item["id"], str)
            or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]{0,63}", item["id"])
            or item["id"].casefold() in seen
        ):
            raise ValueError("grid item IDs must be unique and safe")
        seen.add(item["id"].casefold())
        if (
            not isinstance(item["label"], str)
            or not item["label"].strip()
            or len(item["label"]) > 160
            or any(
                not (
                    32 <= ord(c) <= 0xD7FF
                    or 0xE000 <= ord(c) <= 0xFFFD
                    or 0x10000 <= ord(c) <= 0x10FFFF
                )
                for c in item["label"]
            )
        ):
            raise ValueError("grid labels require printable text up to160 characters")
        if not isinstance(item["manifest"], str) or not item["manifest"]:
            raise ValueError("grid item requires a source manifest")
        scale = item.get("scale", 1.0)
        if type(scale) not in (int, float) or not math.isfinite(scale) or not 0 < scale <= 1:
            raise ValueError("per-item scale must be greater than0 and at most1")
    return config["items"]


def write_neutral_grid(config_path, output_dir):
    """Validate sources, fit declared viewports, and publish artwork/preview/audit.

    One catalog union is authoritative. An ID collision must have identical
    metadata apart from source ordinal; no physical pen inference takes place.
    """
    config_path = Path(config_path).resolve()
    items = _items(config_path)
    sources = [
        SurfaceAsset((config_path.parent / i["manifest"]).resolve(), i["surface_id"]) for i in items
    ]
    protected = (config_path, *(s.manifest.parent for s in sources))
    check_destination(output_dir, protected)
    cache = {}
    loaded = []
    catalog = {}
    source_bytes = 0
    estimate = 0
    for item, source in zip(items, sources, strict=True):
        manifest, audit, data, record = _read_source(source, cache)
        source_bytes += len(audit) + len(data)
        estimate += len(data) * max(1, len(manifest.layers))
        if source_bytes > MAX_SOURCE_BYTES or estimate > MAX_OUTPUT_BYTES:
            raise ValueError("grid cumulative source/copy bytes budget exceeded")
        for layer in manifest.raw["logical_layers"]:
            metadata = {k: v for k, v in layer.items() if k != "ordinal"}
            if layer["id"] in catalog and catalog[layer["id"]] != metadata:
                raise ValueError("conflicting logical-layer metadata for grid catalog")
            catalog[layer["id"]] = metadata
        if len(catalog) > 64:
            raise ValueError("grid catalog exceeds64 layers")
        loaded.append((item, source, manifest, audit, data, record))
    layers = [dict(value, ordinal=index) for index, value in enumerate(catalog.values(), 1)]
    root = E.Element(
        SVG + "svg",
        {
            "width": "215.9mm",
            "height": "279.4mm",
            "viewBox": "0 0 816 1056",
            "data-plotter-workflow-layout": "preserve",
            "data-plotter-workflow-page-size": "letter",
            "data-plotter-workflow-orientation": "portrait",
            "data-viz-layer-contract": "viz-logical-layers/v1",
        },
    )
    groups = {
        v["id"]: E.SubElement(
            root,
            SVG + "g",
            {
                "id": f"grid-layer-{v['ordinal']}",
                "data-viz-layer-id": v["id"],
                "data-viz-layer-ordinal": str(v["ordinal"]),
                "data-viz-layer-label": v["label"],
                "fill": "none",
                "stroke": "black",
            },
        )
        for v in layers
    }
    records = []
    vertices = 0
    copies_bytes = 0
    for index, (item, source, manifest, audit, data, record) in enumerate(loaded):
        path = manifest.path.parent / record["path"]
        source_root = E.fromstring(data)
        vx, vy, w, h = map(float, source_root.get("viewBox").split())
        # Native independent validation requires canonical pixel viewports.
        # read_svg normalizes the viewport to 0,0, including a nonzero source viewBox.
        scale = min(ART_SIZE / w, ART_SIZE / h) * item.get("scale", 1.0)
        x = 24 + (index % 4) * 195 + (183 - w * scale) / 2
        y = 24 + (index // 4) * 255 + (243 - h * scale) / 2
        ink = False
        for layer, geometry, gw, gh in booklet._neutral_fragments(path, index + 1, 0.05, data=data):
            vertices += _retained_vertices(geometry, gw, gh)
            if vertices > MAX_VERTICES:
                raise ValueError("grid vertex budget exceeded")
            if not geometry.lines:
                continue
            ink = True
            geometry.scale(scale)
            geometry.translate(x, y)
            wrapper = E.SubElement(groups[layer], SVG + "g", {"data-grid-item": item["id"]})
            for node in geometry.svg.iter():
                pid = node.get("data-viz-path-id")
                if pid is not None:
                    node.set("data-source-viz-path-id", pid)
                    node.set("data-viz-path-id", f"grid-{index + 1}:{pid}")
            copies_bytes += len(E.tostring(geometry.svg))
            if copies_bytes > MAX_OUTPUT_BYTES:
                raise ValueError("grid copied bytes budget exceeded")
            wrapper.append(geometry.svg)
        records.append(
            dict(
                id=item["id"],
                label=item["label"],
                row=index // 4 + 1,
                column=index % 4 + 1,
                source_manifest=str(source.manifest),
                source_manifest_sha256=hashlib.sha256(audit).hexdigest(),
                surface_id=source.surface_id,
                source_sha256=record["sha256"],
                source_viewbox=[vx, vy, w, h],
                matrix=[scale, 0, 0, scale, x - vx * scale, y - vy * scale],
                source_to_paper_mm_per_unit=scale / MM_TO_PX,
                ink=ink,
            )
        )
    for group in groups.values():
        if not len(group):
            root.remove(group)
    svg = E.tostring(root, encoding="utf-8", xml_declaration=True)
    used = [v["id"] for v in layers if len(groups[v["id"]])]
    design = dict(
        schema_version=1,
        logical_layer_contract="viz-logical-layers/v1",
        logical_layers=layers,
        surfaces=[
            dict(
                surface_id="sheet",
                domain_id="sheet",
                path="surfaces/sheet.svg",
                sha256=hashlib.sha256(svg).hexdigest(),
                logical_layer_ids=used,
            )
        ],
    )
    design_bytes = json_bytes(design)
    audit = dict(
        schema_version=1,
        source_mode="neutral",
        logical_layer_contract="viz-logical-layers/v1",
        source_manifest_path="../design.json",
        source_manifest_sha256=hashlib.sha256(design_bytes).hexdigest(),
        logical_layers=layers,
        logical_layer_ids=used,
        sheet=dict(name="letter", orientation="portrait", width_mm=215.9, height_mm=279.4),
        items=records,
    )
    preview = copy.deepcopy(root)
    for key in list(preview.attrib):
        if key.startswith("data-"):
            del preview.attrib[key]
    preview.set("data-artifact-purpose", "review-preview-not-plot-input")
    background = E.Element(SVG + "rect", {"width": "816", "height": "1056", "fill": "white"})
    preview.insert(0, background)
    for index, item in enumerate(items):
        x, y = 24 + (index % 4) * 195, 24 + (index // 4) * 255
        E.SubElement(
            preview,
            SVG + "rect",
            dict(
                x=str(x),
                y=str(y),
                width="183",
                height="243",
                fill="none",
                stroke="#bbb",
                **{"stroke-width": ".4"},
            ),
        )
        label = E.SubElement(
            preview,
            SVG + "text",
            dict(
                x=str(x + 4),
                y=str(y + 235),
                **{"font-size": "7", "font-family": "sans-serif", "fill": "#333"},
            ),
        )
        label.text = f"{index + 1:02} {item['label'][:38]}"
    files = {
        "design.json": design_bytes,
        "surfaces/sheet.svg": svg,
        "surfaces/sheet.imposition.json": json_bytes(audit),
        "grid.json": json_bytes(audit),
        "review.svg": E.tostring(preview, encoding="utf-8", xml_declaration=True),
        "input.json": config_path.read_bytes(),
    }
    for index, (_, _, _, a, data, record) in enumerate(loaded):
        files[f"sources/{index + 1:02}/design.json"] = a
        files[f"sources/{index + 1:02}/{record['path']}"] = data
    files["replay.json"] = json_bytes(
        dict(
            schema_version=1,
            items=[
                {**item, "manifest": f"sources/{index + 1:02}/design.json"}
                for index, item in enumerate(items)
            ],
        )
    )
    if sum(map(len, files.values())) > MAX_OUTPUT_BYTES:
        raise ValueError("grid output byte budget exceeded")
    files["inventory.json"] = json_bytes(
        dict(files={k: hashlib.sha256(v).hexdigest() for k, v in files.items()})
    )

    def write(stage):
        for name, data in files.items():
            target = stage / name
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(data)
        authoritative = load_logical_layer_manifest(stage / "design.json")
        validate_surface_against_manifest(stage / "surfaces/sheet.svg", authoritative)

    return atomic_directory(output_dir, write, protected=protected)
