"""Read independent collections with archived source proofs, without producer handoffs."""

import hashlib
import re
from pathlib import Path

from logical_layer_contract import load_logical_layer_manifest, validate_surface_against_manifest

from .artwork_export import validate_layout
from .artwork_io import json_bytes, parse_json_bytes, read_json, read_json_bytes
from .artwork_layout import parse_layout
from .independent_svg import validate_independent_svg
from .native_artwork import digest


def is_independent_collection(bundle):
    return (
        read_json(Path(bundle) / "design.json")
        .get("adapter_provenance", {})
        .get("preparation_mode")
        == "independent"
    )


def collection_provenance(bundle):
    bundle = Path(bundle)
    audit = read_json(bundle / "design.json")
    provenance = audit.get("adapter_provenance", {})
    result = {"source_manifest_sha256": digest(bundle / "design.json")}
    if provenance.get("preparation_mode") == "independent":
        result.update(preparation_mode="independent", layout_sha256=provenance["layout_sha256"])
    else:
        result.update(
            handoff_sha256=digest(bundle / "layout-handoff.json"),
            producer_design_sha256=digest(bundle / "producer-design.json"),
        )
    return result


def load_independent_collection(bundle):
    bundle = Path(bundle).resolve()
    audit = read_json(bundle / "design.json")
    provenance = audit.get("adapter_provenance", {})
    layout_data = read_json_bytes(bundle / "layout.json")
    layout = parse_layout(parse_json_bytes(layout_data))
    validate_layout(layout)
    if (
        audit.get("schema") != "plotter-workflow/assembled-artwork-assets/v1"
        or type(audit.get("schema_version")) is not int
        or audit["schema_version"] != 1
        or provenance.get("preparation_mode") != "independent"
        or provenance.get("layout_sha256") != hashlib.sha256(layout_data).hexdigest()
        or provenance.get("layout_profile") != layout.profile_id
        or provenance.get("validation_status") != layout.validation_status
    ):
        raise ValueError("independent collection layout/provenance mismatch")
    manifest = load_logical_layer_manifest(bundle / "design.json")
    if json_bytes(manifest.raw) != json_bytes(audit):
        raise ValueError("independent collection changed while reading")
    ids = {p.panel_id for p in layout.panels}
    proofs = audit.get("source_assets")
    if not isinstance(proofs, dict) or set(proofs) != ids or len(manifest.surfaces) != len(ids):
        raise ValueError("independent collection requires exactly the selected panel inventory")
    records = {s.raw.get("surface_id"): s for s in manifest.surfaces}
    if set(records) != ids:
        raise ValueError("independent surface identity differs from panel inventory")
    archives = {}
    for panel in layout.panels:
        record, proof = records[panel.panel_id], proofs[panel.panel_id]
        if (
            record.raw.get("domain_id") != panel.panel_id
            or record.path != f"surfaces/{panel.panel_id}.svg"
            or not isinstance(proof, dict)
        ):
            raise ValueError("independent surface correspondence mismatch")
        sha = proof.get("manifest_sha256", "")
        if not isinstance(sha, str) or not re.fullmatch("[0-9a-f]{64}", sha):
            raise ValueError("invalid source audit digest")
        name = f"source-manifests/{sha}.json"
        if proof.get("manifest_path") != name:
            raise ValueError("source audit path differs from digest")
        archive = (bundle / name).resolve()
        if not archive.is_relative_to(bundle):
            raise ValueError("source audit escapes collection")
        if sha not in archives:
            data = read_json_bytes(archive)
            if hashlib.sha256(data).hexdigest() != sha:
                raise ValueError("source audit hash mismatch")
            original = parse_json_bytes(data)
            if original.get("logical_layer_contract") != audit[
                "logical_layer_contract"
            ] or json_bytes(original.get("logical_layers")) != json_bytes(audit["logical_layers"]):
                raise ValueError("source audit catalog mismatch")
            archives[sha] = original
        original = archives[sha]
        selected = [
            s
            for s in original.get("surfaces", [])
            if s.get("surface_id") == proof.get("surface_id")
        ]
        if (
            len(selected) != 1
            or selected[0].get("domain_id") != proof.get("domain_id")
            or selected[0].get("path") != proof.get("source_path")
            or selected[0].get("sha256") != proof.get("surface_sha256")
            or record.sha256 != proof.get("surface_sha256")
        ):
            raise ValueError("source audit correspondence mismatch")
        source = (bundle / record.path).resolve()
        if not source.is_relative_to(bundle):
            raise ValueError("independent source escapes collection")
        validate_surface_against_manifest(source, manifest)
        validate_independent_svg(source.read_bytes(), source)
    return layout, manifest
