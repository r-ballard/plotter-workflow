"""Validated immutable native J-card fragments, independent of sheet placement."""

import hashlib
import xml.etree.ElementTree as ET
from dataclasses import dataclass
from pathlib import Path
from types import SimpleNamespace

from scripts import booklet_impose as booklet

from .artwork_io import json_bytes, read_json
from .artwork_layout import MM_TO_PX, _freeze, bounds, layout_dict
from .artwork_replay_v1 import replay_v1_job
from .artwork_return import _load_handoff, matches_producer_request
from .jcard_artwork import resolve_jcard_layout
from .jcard_profiles import get_jcard_profile
from .native_artwork import (
    NativeFragment,
    PreparedNativeFace,
    _retained_vertices,
    _validate_viewport,
    digest,
)
from .prepared_sources import (
    collection_provenance,
    is_independent_collection,
    load_independent_collection,
)
from .source import inspect_svg_source


@dataclass(frozen=True)
class NativeFaceRequest:
    profile: str
    face: str
    assets: Path
    template: Path
    mode: str
    blank_panels: tuple = ()

    def __post_init__(self):
        p = get_jcard_profile(self.profile)
        if self.face not in ("front", "back") or self.mode not in (
            "independent",
            "continuous",
        ):
            raise ValueError("invalid native face/mode")
        if (
            not isinstance(self.blank_panels, (tuple, list))
            or any(not isinstance(v, str) for v in self.blank_panels)
            or len(set(self.blank_panels)) != len(self.blank_panels)
            or any(
                v not in {f"{self.face}-panel-{i}" for i in range(1, p.panel_count + 1)}
                for v in self.blank_panels
            )
        ):
            raise ValueError("invalid native blank panels")
        object.__setattr__(self, "blank_panels", tuple(self.blank_panels))
        object.__setattr__(self, "assets", Path(self.assets).resolve())
        object.__setattr__(self, "template", Path(self.template).resolve())


def prepare_native_face(request):
    face = request.face
    recipe = SimpleNamespace(
        template=request.template, mode=request.mode, blank_panels=request.blank_panels
    )
    config = SimpleNamespace(
        profile=request.profile, selected_faces=(face,), **{f"{face}_artwork": recipe}
    )
    bundle = request.assets
    bundle = Path(bundle).resolve()
    independent = is_independent_collection(bundle)
    if independent:
        if request.mode != "independent":
            raise ValueError("independent assets require independent native placement")
        layout, _ = load_independent_collection(bundle)
    else:
        report, layout = _load_handoff(bundle / "layout-handoff.json")
    expected = resolve_jcard_layout(config, face)
    if json_bytes(layout_dict(layout)) != json_bytes(layout_dict(expected)):
        raise ValueError("Prepared face/profile differs from selected native layout")
    recipe = getattr(config, f"{face}_artwork")
    if not independent:
        template = read_json(recipe.template)
        if report["schema_version"] == 1:
            matches = replay_v1_job(expected, template) == report["producer_request"]
        else:
            matches = hashlib.sha256(json_bytes(template)).hexdigest() == report["template_sha256"]
        if not matches:
            raise ValueError("Prepared artwork is stale relative to selected recipe")
    entries = [SimpleNamespace(source=bundle / f"surfaces/{p.panel_id}.svg") for p in layout.panels]
    mode, manifest = booklet._inspect_sources(entries)
    if mode != "neutral" or manifest is None:
        raise ValueError("J-card requires a prepared neutral bundle")
    if not independent:
        provenance = manifest.raw.get("adapter_provenance", {})
        if (
            manifest.raw.get("schema") != "plotter-workflow/assembled-artwork-assets/v1"
            or provenance.get("handoff_sha256") != digest(bundle / "layout-handoff.json")
            or provenance.get("producer_design_sha256") != digest(bundle / "producer-design.json")
        ):
            raise ValueError("Prepared bundle provenance/hash mismatch")
        producer = read_json(bundle / "producer-design.json")
        if (
            not matches_producer_request(report["producer_request"], producer)
            or producer.get("logical_layers") != manifest.raw["logical_layers"]
        ):
            raise ValueError("Producer recipe/catalog differs from prepared bundle")
    if {r["domain_id"] for r in manifest.raw["surfaces"]} != {
        p.panel_id for p in layout.panels
    } or len(manifest.raw["surfaces"]) != len(layout.panels):
        raise ValueError("Prepared bundle requires exactly the selected profile's panels")
    records = []
    fragments = []
    for number, (panel, entry) in enumerate(zip(layout.panels, entries), 1):
        source = entry.source
        intrinsic = inspect_svg_source(source)
        expected_bounds = bounds(panel.canvas_polygon)
        if (
            intrinsic is None
            or len(intrinsic.polygon) != 4
            or any(
                abs(v - q) / MM_TO_PX > 1e-6
                for point, expected_point in zip(intrinsic.polygon, panel.canvas_polygon)
                for v, q in zip(point, expected_point)
            )
        ):
            raise ValueError("Source canvas dimensions differ from exact panel size")
        x0, y0, x1, y1 = expected_bounds
        _validate_viewport(source, expected_bounds)
        for layer_id, geometry, width, height in booklet._neutral_fragments(
            source, number, 0.05 * MM_TO_PX
        ):
            if (
                abs(width - (x1 - x0)) / MM_TO_PX > 1e-6
                or abs(height - (y1 - y0)) / MM_TO_PX > 1e-6
            ):
                raise ValueError("Source viewport differs from exact panel size")
            geometry.crop(x0, y0, x1, y1)
            if panel.panel_id in recipe.blank_panels:
                continue
            geometry.translate(panel.assembled_matrix[4], panel.assembled_matrix[5])
            if not booklet._line_collection_empty(geometry.lines):
                fragments.append(
                    NativeFragment(
                        layer_id,
                        panel.panel_id,
                        ET.tostring(geometry.svg, encoding="utf-8"),
                        _retained_vertices(geometry, width, height),
                    )
                )
        records.append(
            {
                "slot": panel.panel_id,
                "physical_panel_id": panel.binding["physical_panel_id"],
                "source": f"surfaces/{panel.panel_id}.svg",
                "source_sha256": digest(source),
                "blank": panel.panel_id in recipe.blank_panels,
                "native_matrix_px": list(panel.assembled_matrix),
            }
        )
    profile = get_jcard_profile(request.profile)
    w, h = profile.trim_size_mm
    return PreparedNativeFace(
        request.profile,
        face,
        w,
        h,
        tuple(_freeze(v) for v in manifest.raw["logical_layers"]),
        tuple(fragments),
        tuple(_freeze(v) for v in records),
        _freeze(collection_provenance(bundle)),
    )
