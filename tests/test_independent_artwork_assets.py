import copy
import hashlib
import json
import subprocess
import sys
import xml.etree.ElementTree as E

import pytest
from imposition.artwork_io import json_bytes
from imposition.artwork_layout import ArtworkLayout, PanelLayout, rect, resolve_booklet_spread
from logical_layer_contract import load_logical_layer_manifest, validate_surface_against_manifest


def bundle(root, *, generation=0, blank=False):
    root.mkdir()
    (root / "surfaces").mkdir()
    svg = E.Element(
        "{http://www.w3.org/2000/svg}svg",
        {
            "viewBox": "0 0 40 30",
            "width": "40",
            "height": "30",
            "data-viz-layer-contract": "viz-logical-layers/v1",
            "data-viz-canvas-version": "1",
            "data-viz-canvas-shape": "rectangle",
            "data-viz-canvas-coordinate-system": "svg-y-down",
            "data-viz-canvas-up-anchor": "edge:0",
            "data-viz-canvas-up-vector": "0,-1",
            "data-viz-canvas-polygon": "0,0 40,0 40,30 0,30",
            "data-viz-canvas-clip-id": "crop",
        },
    )
    defs = E.SubElement(svg, "{http://www.w3.org/2000/svg}defs")
    clip = E.SubElement(defs, "{http://www.w3.org/2000/svg}clipPath", {"id": "crop"})
    E.SubElement(
        clip,
        "{http://www.w3.org/2000/svg}rect",
        {"x": "0", "y": "0", "width": "40", "height": "30"},
    )
    if not blank:
        group = E.SubElement(
            svg,
            "{http://www.w3.org/2000/svg}g",
            {
                "id": "curve",
                "data-viz-layer-id": "curve",
                "data-viz-layer-ordinal": "1",
                "data-viz-layer-label": "Curve",
                "clip-path": "url(#crop)",
                "fill": "none",
                "stroke": "black",
            },
        )
        E.SubElement(
            group,
            "{http://www.w3.org/2000/svg}path",
            {
                "d": "M 1 2 L 3 4",
                "data-viz-path-id": "ca:seed",
                "data-viz-domain-id": "paper",
                "data-viz-feature-role": "outline",
                "data-viz-attr-visible_5Fgeneration": str(generation),
            },
        )
    data = E.tostring(svg)
    (root / "surfaces/paper.svg").write_bytes(data)
    audit = {
        "logical_layer_contract": "viz-logical-layers/v1",
        "logical_layers": [
            {"id": "curve", "ordinal": 1, "label": "Curve"},
            {"id": "fill", "ordinal": 2, "label": "Fill", "metadata": {"calibration": "a"}},
        ],
        "surfaces": [
            {
                "surface_id": "paper",
                "domain_id": "paper",
                "path": "surfaces/paper.svg",
                "sha256": hashlib.sha256(data).hexdigest(),
                "logical_layer_ids": [] if blank else ["curve"],
            }
        ],
    }
    (root / "design.json").write_bytes(json_bytes(audit))
    return root / "design.json"


def prepare(tmp_path, *, sources=None, layout=None, **kwargs):
    from imposition.independent_assets import SurfaceAsset, prepare_independent_assets

    layout = layout or resolve_booklet_spread(
        sheet_size="letter", pages=(8, 1), margin_mm=3.0, gutter_mm=2.0
    )
    if sources is None:
        sources = [bundle(tmp_path / "g0"), bundle(tmp_path / "g1", generation=1, blank=True)]
    assets = {
        p.panel_id: SurfaceAsset(manifest, "paper")
        for p, manifest in zip(layout.panels, sources, strict=True)
    }
    return prepare_independent_assets(
        layout=layout, assets=assets, output_dir=tmp_path / "assets", **kwargs
    )


def test_multiple_paper_sources_become_one_authoritative_inventory_without_refit(tmp_path):
    first = bundle(tmp_path / "first")
    second = bundle(tmp_path / "second", generation=1, blank=True)
    originals = [p.parent.joinpath("surfaces/paper.svg").read_bytes() for p in (first, second)]
    out = prepare(tmp_path, sources=[first, second])
    manifest = load_logical_layer_manifest(out / "design.json")
    assert [p.raw["surface_id"] for p in manifest.surfaces] == ["page-8", "page-1"]
    for record, original in zip(manifest.surfaces, originals, strict=True):
        assert (out / record.path).read_bytes() == original
        validate_surface_against_manifest(out / record.path, manifest)
    audit = manifest.raw
    for panel, source in zip(("page-8", "page-1"), (first, second), strict=True):
        proof = audit["source_assets"][panel]
        assert proof["surface_id"] == "paper"
        assert (out / proof["manifest_path"]).read_bytes() == source.read_bytes()
        assert proof["manifest_sha256"] == hashlib.sha256(source.read_bytes()).hexdigest()
    patch = json.loads((out / "bindings.json").read_text())
    assert not patch["complete"] and patch["remaining_assignments"] == [
        "page-2",
        "page-3",
        "page-4",
        "page-5",
        "page-6",
        "page-7",
    ]
    assert patch["preserve_placement"] is True
    assert all(set(v) == {"page", "source"} for v in patch["entries"])


def test_explicit_repeated_source_stays_byte_identical_and_deduplicates_audit(tmp_path):
    source = bundle(tmp_path / "source")
    out = prepare(tmp_path, sources=[source, source])
    assert len(list((out / "source-manifests").glob("*.json"))) == 1
    assert (out / "surfaces/page-1.svg").read_bytes() == (out / "surfaces/page-8.svg").read_bytes()


@pytest.mark.parametrize("change", ["label", "metadata", "order"])
def test_conflicting_complete_catalog_rejected_even_for_blank_assets(tmp_path, change):
    first = bundle(tmp_path / "a", blank=True)
    second = bundle(tmp_path / "b", blank=True)
    audit = json.loads(second.read_text())
    if change == "order":
        audit["logical_layers"].reverse()
    elif change == "metadata":
        audit["logical_layers"][1]["metadata"]["calibration"] = "b"
    else:
        audit["logical_layers"][1]["label"] = "Other"
    second.write_bytes(json_bytes(audit))
    with pytest.raises(ValueError):
        prepare(tmp_path, sources=[first, second])
    assert not (tmp_path / "assets").exists()


@pytest.mark.parametrize("bad", ["hash", "foreign", "escape", "ambiguous"])
def test_corrupt_or_foreign_inputs_cannot_publish(tmp_path, bad):
    first = bundle(tmp_path / "a")
    second = bundle(tmp_path / "b")
    audit = json.loads(second.read_text())
    if bad == "hash":
        (second.parent / "surfaces/paper.svg").write_text("changed")
    elif bad == "foreign":
        audit["surfaces"][0]["surface_id"] = "not-paper"
    elif bad == "escape":
        audit["surfaces"][0]["path"] = "../outside.svg"
    else:
        audit["surfaces"].append(copy.deepcopy(audit["surfaces"][0]))
    second.write_bytes(json_bytes(audit))
    with pytest.raises(ValueError):
        prepare(tmp_path, sources=[first, second])
    assert not (tmp_path / "assets").exists()


def test_missing_or_unknown_panel_assignment_rejected(tmp_path):
    from imposition.independent_assets import SurfaceAsset, prepare_independent_assets

    source = SurfaceAsset(bundle(tmp_path / "source"), "paper")
    layout = resolve_booklet_spread(sheet_size="letter", pages=(8, 1), margin_mm=0.0, gutter_mm=0.0)
    for mapping in ({"page-8": source}, {"page-8": source, "foreign": source}):
        with pytest.raises(ValueError, match="assignment"):
            prepare_independent_assets(
                layout=layout, assets=mapping, output_dir=tmp_path / "assets"
            )


def test_existing_destination_and_sources_are_preserved_on_invalid_overwrite(tmp_path):
    first = bundle(tmp_path / "a")
    second = bundle(tmp_path / "b")
    out = prepare(tmp_path, sources=[first, second])
    before = {p.relative_to(out): p.read_bytes() for p in out.rglob("*") if p.is_file()}
    with pytest.raises(ValueError, match="exists"):
        prepare(tmp_path, sources=[first, second])
    original = first.read_bytes()
    second.write_text("invalid")
    with pytest.raises(ValueError):
        prepare(tmp_path, sources=[first, second], overwrite=True)
    assert before == {p.relative_to(out): p.read_bytes() for p in out.rglob("*") if p.is_file()}
    assert first.read_bytes() == original


def test_complete_eight_page_collection_is_accepted_by_actual_booklet_consumer(tmp_path):
    from scripts.booklet_impose import PageEntry, render_booklet

    polygon = rect(0, 0, 40, 30)
    panels = tuple(
        PanelLayout(
            f"page-{i}", polygon, polygon, (1, 0, 0, 1, 0, 0), {"kind": "booklet-page", "page": i}
        )
        for i in range(1, 9)
    )
    layout = ArtworkLayout("independent-booklet", "svg-px", (0, 0, 40, 30), panels, "validated", {})
    sources = [bundle(tmp_path / f"g{i}", generation=i, blank=(i == 3)) for i in range(8)]
    out = prepare(tmp_path, sources=sources, layout=layout)
    entries = [
        PageEntry((i,), out / f"surfaces/page-{i}.svg", "contain", 0.0, 0.0) for i in range(1, 9)
    ]
    svg, _, _ = render_booklet(
        entries,
        tmp_path / "imposed.svg",
        sheet_name="letter",
        quantization_mm=0.01,
        write_guides=False,
        overwrite=False,
    )
    root = E.parse(svg).getroot()
    paths = [p for p in root.iter() if p.get("data-viz-path-id") == "ca:seed"]
    assert len(paths) == 7
    assert {p.get("data-viz-attr-visible_5Fgeneration") for p in paths} == {
        str(i) for i in range(8) if i != 3
    }
    assert json.loads((out / "bindings.json").read_text())["complete"]


def test_staging_validation_failure_keeps_previous_destination(tmp_path, monkeypatch):
    from imposition import prepared_assets

    first, second = bundle(tmp_path / "a"), bundle(tmp_path / "b")
    out = prepare(tmp_path, sources=[first, second])
    before = {p.relative_to(out): p.read_bytes() for p in out.rglob("*") if p.is_file()}
    actual = prepared_assets.inspect_svg_source
    calls = 0

    def fail_second(path):
        nonlocal calls
        calls += 1
        if calls == 2:
            raise ValueError("injected staged validation failure")
        return actual(path)

    monkeypatch.setattr(prepared_assets, "inspect_svg_source", fail_second)
    with pytest.raises(ValueError, match="injected"):
        prepare(tmp_path, sources=[first, second], overwrite=True)
    assert before == {p.relative_to(out): p.read_bytes() for p in out.rglob("*") if p.is_file()}
    assert not list(tmp_path.glob(".artwork-*"))


def test_source_directory_cannot_be_replaced(tmp_path):
    from imposition.independent_assets import SurfaceAsset, prepare_independent_assets

    source = bundle(tmp_path / "source")
    layout = resolve_booklet_spread(sheet_size="letter", pages=(8, 1), margin_mm=0.0, gutter_mm=0.0)
    with pytest.raises(ValueError, match="overlap"):
        prepare_independent_assets(
            layout=layout,
            assets={p.panel_id: SurfaceAsset(source, "paper") for p in layout.panels},
            output_dir=source.parent,
            overwrite=True,
        )
    assert source.exists()


def test_real_cli_publishes_one_authoritative_bundle(tmp_path):
    from imposition.artwork_layout import layout_dict

    source = bundle(tmp_path / "source")
    layout = resolve_booklet_spread(sheet_size="letter", pages=(8, 1), margin_mm=3.0, gutter_mm=2.0)
    (tmp_path / "layout.json").write_bytes(json_bytes(layout_dict(layout)))
    (tmp_path / "inputs.json").write_bytes(
        json_bytes(
            {
                "schema_version": 1,
                "assets": [
                    {
                        "panel_id": p.panel_id,
                        "manifest": "source/design.json",
                        "surface_id": "paper",
                    }
                    for p in layout.panels
                ],
            }
        )
    )
    result = subprocess.run(
        [
            sys.executable,
            "scripts/prepare_independent_assets.py",
            "--layout",
            str(tmp_path / "layout.json"),
            "--assets",
            str(tmp_path / "inputs.json"),
            "--output-dir",
            str(tmp_path / "prepared"),
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0, result.stderr
    assert len(load_logical_layer_manifest(tmp_path / "prepared/design.json").surfaces) == 2
    assert source.exists()


@pytest.mark.parametrize(
    "value",
    [
        {"schema_version": True, "assets": []},
        {
            "schema_version": 1,
            "assets": [
                {"panel_id": "page-1", "manifest": "source/design.json", "surface_id": "paper"}
            ]
            * 2,
        },
        {"schema_version": 1, "assets": [{"panel_id": "page-1", "manifest": "a", "typo": "paper"}]},
    ],
)
def test_invalid_asset_map_rejected_before_preparation(tmp_path, value):
    from scripts.prepare_independent_assets import read_asset_map

    path = tmp_path / "inputs.json"
    path.write_bytes(json_bytes(value))
    with pytest.raises(ValueError):
        read_asset_map(path)


def test_independent_patch_preserves_existing_individual_page_fit_settings(tmp_path):
    from imposition.artwork_bindings import apply_layout_bindings

    out = prepare(tmp_path)
    patch = json.loads((out / "bindings.json").read_text())
    original = {
        "pages": [
            {
                "page": i,
                "source": f"old-{i}.svg",
                "fit": "cover",
                "margin_mm": 3.0,
                "gutter_mm": 0.0,
            }
            for i in range(1, 9)
        ]
    }
    result = apply_layout_bindings(original, patch)
    assert original["pages"][0]["source"] == "old-1.svg"
    assert result["pages"][0] == {**original["pages"][0], "source": "surfaces/page-1.svg"}
    assert result["pages"][7] == {**original["pages"][7], "source": "surfaces/page-8.svg"}


def test_independent_sources_do_not_silently_reinterpret_an_existing_spread(tmp_path):
    from imposition.artwork_bindings import apply_layout_bindings

    patch = json.loads((prepare(tmp_path) / "bindings.json").read_text())
    with pytest.raises(ValueError, match="individual page"):
        apply_layout_bindings(
            {
                "pages": [
                    {"spread": [8, 1], "source": "spread.svg", "margin_mm": 3.0, "gutter_mm": 2.0}
                ]
            },
            patch,
        )


@pytest.mark.parametrize("family", ["jcard", "kaleidocycle"])
def test_independent_collection_reuses_object_bindings_without_assembly_transform(tmp_path, family):
    if family == "jcard":
        from imposition.jcard_artwork import resolve_jcard_layout
        from tests.test_jcard_artwork import configuration

        layout = resolve_jcard_layout(configuration(tmp_path), "front")
    else:
        from imposition.kaleidocycle_artwork import resolve_kaleidocycle_state

        layout = resolve_kaleidocycle_state("A", width_mm=100.0, tetrahedron_count=6)
    source = bundle(tmp_path / "source")
    original = (source.parent / "surfaces/paper.svg").read_bytes()
    out = prepare(tmp_path, layout=layout, sources=[source] * len(layout.panels))
    patch = json.loads((out / "bindings.json").read_text())
    assert patch["kind"] == family and patch["preserve_placement"]
    assert len(patch["entries"]) == len(layout.panels)
    for entry in patch["entries"]:
        assert (out / entry["source"]).read_bytes() == original
        assert "rotation_degrees" not in entry and "margin_mm" not in entry
    assert patch["complete"] == (family == "jcard")


@pytest.mark.parametrize("unsafe", ["script", "event", "doctype"])
def test_audited_but_unsupported_svg_does_not_publish(tmp_path, unsafe):
    first, second = bundle(tmp_path / "a"), bundle(tmp_path / "b")
    svg = second.parent / "surfaces/paper.svg"
    data = svg.read_bytes()
    root = E.fromstring(data)
    if unsafe == "script":
        E.SubElement(root, "{http://www.w3.org/2000/svg}script").text = "unsupported"
    elif unsafe == "event":
        root.set("onload", "unsupported")
    data = E.tostring(root)
    if unsafe == "doctype":
        data = b'<!DOCTYPE svg [<!ENTITY x "test">]>' + data
    svg.write_bytes(data)
    audit = json.loads(second.read_text())
    audit["surfaces"][0]["sha256"] = hashlib.sha256(data).hexdigest()
    second.write_bytes(json_bytes(audit))
    with pytest.raises(ValueError):
        prepare(tmp_path, sources=[first, second])
    assert not (tmp_path / "assets").exists()


def test_aggregate_byte_limit_rejects_before_publication(tmp_path, monkeypatch):
    from imposition import independent_assets

    first, second = bundle(tmp_path / "a"), bundle(tmp_path / "b", generation=1)
    one_size = len(first.read_bytes()) + (first.parent / "surfaces/paper.svg").stat().st_size
    monkeypatch.setattr(independent_assets, "MAX_PREPARED_BYTES", one_size + 1)
    with pytest.raises(ValueError, match="cumulative size"):
        prepare(tmp_path, sources=[first, second])
    assert not (tmp_path / "assets").exists()
