"""Normalize explicitly selected independent neutral surfaces without generation or fitting."""

import copy
import hashlib
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path

from logical_layer_contract import load_logical_layer_manifest, validate_surface_against_manifest

from .artwork_export import validate_layout
from .artwork_io import MAX_BYTES, check_destination, json_bytes, parse_json_bytes, read_json_bytes
from .artwork_layout import layout_dict
from .independent_svg import validate_independent_svg
from .prepared_assets import MAX_PREPARED_BYTES, publish_prepared_assets


@dataclass(frozen=True)
class SurfaceAsset:
    manifest: Path
    surface_id: str

    def __post_init__(self):
        object.__setattr__(self, "manifest", Path(self.manifest))
        if not isinstance(self.surface_id, str) or not self.surface_id:
            raise ValueError("source surface_id must be a nonempty string")


def _read_source(source, cache):
    path = source.manifest.resolve()
    if path not in cache:
        data = read_json_bytes(path)
        parsed = parse_json_bytes(data)
        manifest = load_logical_layer_manifest(path)
        if json_bytes(manifest.raw) != json_bytes(parsed):
            raise ValueError("source manifest changed while reading")
        cache[path] = manifest, data
    manifest, audit = cache[path]
    matches = [s for s in manifest.surfaces if s.raw.get("surface_id") == source.surface_id]
    if len(matches) != 1:
        raise ValueError("source surface must belong unambiguously to its declared manifest")
    record = matches[0]
    svg = (path.parent / record.path).resolve()
    if not svg.is_relative_to(path.parent) or not svg.is_file() or svg.stat().st_size > MAX_BYTES:
        raise ValueError("unsafe/oversized source surface")
    validate_surface_against_manifest(svg, manifest)
    data = svg.read_bytes()
    if len(data) > MAX_BYTES or hashlib.sha256(data).hexdigest() != record.sha256:
        raise ValueError("source surface changed after validation")
    validate_independent_svg(data, svg)
    return manifest, audit, data, record.raw


def prepare_independent_assets(*, layout, assets, output_dir, overwrite=False):
    """Copy audited independent surfaces into one collection with layout bindings.

    Exact assignments cover the selected layout, which may itself cover only
    part of an object. Source SVG bytes/frames remain unchanged; the existing
    object consumer owns fitting and physical placement.
    """
    validate_layout(layout)
    if (
        not isinstance(assets, Mapping)
        or set(assets) != {p.panel_id for p in layout.panels}
        or any(not isinstance(v, SurfaceAsset) for v in assets.values())
    ):
        raise ValueError("asset assignments must match layout panels exactly")
    protected = tuple(v.manifest.resolve().parent for v in assets.values())
    check_destination(output_dir, protected)
    cache, prepared, source_files, proofs = {}, [], {}, {}
    catalog = None
    total = 0
    for panel in layout.panels:
        source = assets[panel.panel_id]
        manifest, audit, data, original = _read_source(source, cache)
        if catalog is None:
            catalog = copy.deepcopy(manifest.raw["logical_layers"])
        elif json_bytes(manifest.raw["logical_layers"]) != json_bytes(catalog):
            raise ValueError("independent assets require identical complete logical-layer catalogs")
        digest = hashlib.sha256(audit).hexdigest()
        audit_name = f"source-manifests/{digest}.json"
        if audit_name not in source_files:
            source_files[audit_name] = audit
            total += len(audit)
        total += len(data)
        if total > MAX_PREPARED_BYTES:
            raise ValueError("prepared bundle exceeds cumulative size limit")
        relative = f"surfaces/{panel.panel_id}.svg"
        record = {
            **copy.deepcopy(original),
            "surface_id": panel.panel_id,
            "domain_id": panel.panel_id,
            "path": relative,
        }
        prepared.append((relative, data, record))
        proofs[panel.panel_id] = dict(
            manifest_path=audit_name,
            manifest_sha256=digest,
            surface_id=source.surface_id,
            domain_id=original.get("domain_id"),
            source_path=original["path"],
            surface_sha256=original["sha256"],
        )
    source_files["layout.json"] = json_bytes(layout_dict(layout))
    return publish_prepared_assets(
        layout=layout,
        prepared=prepared,
        catalog=catalog,
        contract="viz-logical-layers/v1",
        provenance=dict(
            preparation_mode="independent",
            layout_profile=layout.profile_id,
            validation_status=layout.validation_status,
            layout_sha256=hashlib.sha256(source_files["layout.json"]).hexdigest(),
        ),
        source_files=source_files,
        panel_records=proofs,
        output_dir=output_dir,
        overwrite=overwrite,
        protected=protected,
        extra_manifest={"source_assets": proofs},
        preserve_placement=True,
    )
