import hashlib
import json
import threading
import xml.etree.ElementTree as E
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace

import pytest
from imposition.artwork_io import atomic_directory, json_bytes
from imposition.artwork_layout import layout_dict, resolve_booklet_spread
from tests.test_independent_artwork_assets import bundle, prepare


@pytest.mark.parametrize("inside", ["layout", "assets"])
def test_cli_cannot_overwrite_explicit_input_files(tmp_path, inside):
    from scripts.prepare_independent_assets import main

    out = prepare(tmp_path)
    layout = resolve_booklet_spread(sheet_size="letter", pages=(8, 1), margin_mm=0.0, gutter_mm=0.0)
    layout_path = (out if inside == "layout" else tmp_path) / "layout-input.json"
    inputs = (out if inside == "assets" else tmp_path) / "inputs.json"
    layout_path.write_bytes(json_bytes(layout_dict(layout)))
    inputs.write_bytes(
        json_bytes(
            {
                "schema_version": 1,
                "assets": [
                    {
                        "panel_id": p.panel_id,
                        "manifest": str(tmp_path / "g0/design.json"),
                        "surface_id": "paper",
                    }
                    for p in layout.panels
                ],
            }
        )
    )
    before = {p.relative_to(out): p.read_bytes() for p in out.rglob("*") if p.is_file()}
    with pytest.raises(SystemExit):
        main(
            [
                "--layout",
                str(layout_path),
                "--assets",
                str(inputs),
                "--output-dir",
                str(out),
                "--overwrite",
            ]
        )
    assert before == {p.relative_to(out): p.read_bytes() for p in out.rglob("*") if p.is_file()}


def test_destination_created_during_staging_is_not_replaced(tmp_path):
    destination = tmp_path / "published"
    second_started, first_finished = threading.Event(), threading.Event()

    def first():
        def build(stage):
            (stage / "design.json").write_text("first")
            assert second_started.wait(5)

        try:
            return atomic_directory(destination, build)
        finally:
            first_finished.set()

    def second():
        def build(stage):
            (stage / "design.json").write_text("second")
            second_started.set()
            assert first_finished.wait(5)

        return atomic_directory(destination, build)

    with ThreadPoolExecutor(max_workers=2) as pool:
        a, b = pool.submit(first), pool.submit(second)
        assert a.result(timeout=10) == destination
        with pytest.raises((ValueError, FileExistsError)):
            b.result(timeout=10)
    assert (destination / "design.json").read_text() == "first"
    assert not list(tmp_path.glob(".artwork-*"))


@pytest.mark.parametrize("blank", [False, True])
@pytest.mark.parametrize("bad", ["width", "viewbox", "polygon", "reference"])
def test_unusable_intrinsic_or_reference_is_rejected(tmp_path, blank, bad):
    first, second = bundle(tmp_path / "a"), bundle(tmp_path / "b", blank=blank)
    path = second.parent / "surfaces/paper.svg"
    root = E.parse(path).getroot()
    if bad == "width":
        root.set("width", "0")
    elif bad == "viewbox":
        root.set("viewBox", "0 0 0 0")
    elif bad == "polygon":
        root.set("data-viz-canvas-polygon", "0,0 1,0 2,0")
    else:
        root.set("clip-path", "url(#missing)")
    data = E.tostring(root)
    path.write_bytes(data)
    audit = json.loads(second.read_text())
    audit["surfaces"][0]["sha256"] = hashlib.sha256(data).hexdigest()
    second.write_bytes(json_bytes(audit))
    with pytest.raises(ValueError):
        prepare(tmp_path, sources=[first, second])
    assert not (tmp_path / "assets").exists()


def test_unused_catalog_metadata_comparison_preserves_json_types(tmp_path):
    first, second = bundle(tmp_path / "a", blank=True), bundle(tmp_path / "b", blank=True)
    for path, value in ((first, True), (second, 1)):
        audit = json.loads(path.read_text())
        audit["logical_layers"][1]["metadata"] = {"flag": value}
        path.write_bytes(json_bytes(audit))
    with pytest.raises(ValueError, match="catalog"):
        prepare(tmp_path, sources=[first, second])


def test_nested_layout_metadata_roundtrips(tmp_path):
    layout = resolve_booklet_spread(sheet_size="letter", pages=(8, 1), margin_mm=0.0, gutter_mm=0.0)
    panels = tuple(
        replace(p, binding={**p.binding, "notes": {"values": [True, 1]}}) for p in layout.panels
    )
    layout = replace(layout, panels=panels, settings={**layout.settings, "nested": {"a": [1, 2]}})
    out = prepare(tmp_path, layout=layout)
    saved = json.loads((out / "layout.json").read_text())
    assert saved["settings"]["nested"] == {"a": [1, 2]}
    assert saved["panels"][0]["binding"]["notes"] == {"values": [True, 1]}


def test_returned_surface_id_must_correspond_to_its_domain_and_path(tmp_path):
    from imposition.artwork_return import prepare_layout_assets
    from tests.test_artwork_layout_return import producer_fixture

    _, export, producer = producer_fixture(tmp_path)
    path = producer / "design.json"
    audit = json.loads(path.read_text())
    a, b = audit["surfaces"]
    a["surface_id"], b["surface_id"] = b["surface_id"], a["surface_id"]
    path.write_bytes(json_bytes(audit))
    with pytest.raises(ValueError, match="surface|panel"):
        prepare_layout_assets(
            producer_bundle=producer,
            handoff=export / "layout-handoff.json",
            output_dir=tmp_path / "bad",
        )


@pytest.mark.parametrize(
    "name",
    [
        "../outside.json",
        "/absolute.json",
        "C:/outside.json",
        "a\\escape.json",
        "design.json",
        "surfaces/extra.json",
    ],
)
def test_common_publisher_rejects_unsafe_supplemental_names(tmp_path, name):
    from imposition.prepared_assets import publish_prepared_assets

    source = bundle(tmp_path / "source")
    audit = json.loads(source.read_text())
    layout = resolve_booklet_spread(sheet_size="letter", pages=(8, 1), margin_mm=0.0, gutter_mm=0.0)
    data = (source.parent / "surfaces/paper.svg").read_bytes()
    prepared = [
        (
            f"surfaces/{p.panel_id}.svg",
            data,
            {
                **audit["surfaces"][0],
                "surface_id": p.panel_id,
                "domain_id": p.panel_id,
                "path": f"surfaces/{p.panel_id}.svg",
            },
        )
        for p in layout.panels
    ]
    with pytest.raises(ValueError, match="supplemental|reserved|relative"):
        publish_prepared_assets(
            layout=layout,
            prepared=prepared,
            catalog=audit["logical_layers"],
            contract=audit["logical_layer_contract"],
            provenance={},
            source_files={name: b"bad"},
            panel_records=[],
            output_dir=tmp_path / "bad",
        )


def test_independent_exact_size_jcard_uses_the_real_native_renderer(tmp_path):
    from imposition.independent_assets import SurfaceAsset, prepare_independent_assets
    from imposition.jcard_artwork import resolve_jcard_layout
    from imposition.jcard_impose import impose_jcard
    from imposition.jcard_native import NativeFaceRequest, prepare_native_face
    from tests.test_jcard_artwork import configuration
    from tests.test_jcard_impose import assets

    config = configuration(tmp_path)
    original = assets(tmp_path, config, "front")
    layout = resolve_jcard_layout(config, "front")
    independent = prepare_independent_assets(
        layout=layout,
        assets={
            p.panel_id: SurfaceAsset(original / "design.json", p.panel_id) for p in layout.panels
        },
        output_dir=tmp_path / "independent",
    )
    result = impose_jcard(
        config, assets_by_face={"front": independent}, output_dir=tmp_path / "sheet"
    )
    recipe = config.front_artwork

    def native(path):
        return prepare_native_face(
            NativeFaceRequest(
                config.profile, "front", path, recipe.template, recipe.mode, recipe.blank_panels
            )
        )

    assert native(original).fragments == native(independent).fragments
    audit = json.loads((result / "front/design.json").read_text())
    assert len(audit["panels"]) == 8
    assert audit["preparation_mode"] == "independent" and "handoff_sha256" not in audit


def test_independent_exact_size_kaleidocycle_uses_the_real_renderer_and_packer(tmp_path):
    from imposition.artwork_return import prepare_layout_assets
    from imposition.independent_assets import SurfaceAsset, prepare_independent_assets
    from imposition.kaleidocycle_artwork import resolve_kaleidocycle_state
    from imposition.kaleidocycle_impose import write_kaleidocycle
    from imposition.kaleidocycle_native import KaleidocycleRequest, prepare_native_kaleidocycle
    from tests.test_artwork_layout_return import producer_fixture

    states = {}
    for state in "ABCD":
        folder = tmp_path / state
        folder.mkdir()
        layout = resolve_kaleidocycle_state(state, width_mm=180.0, tetrahedron_count=6)
        _, export, producer = producer_fixture(folder, layout=layout)
        original = prepare_layout_assets(
            producer_bundle=producer,
            handoff=export / "layout-handoff.json",
            output_dir=folder / "original",
        )
        independent = prepare_independent_assets(
            layout=layout,
            assets={
                p.panel_id: SurfaceAsset(original / "design.json", p.panel_id)
                for p in layout.panels
            },
            output_dir=folder / "independent",
        )
        states[state] = str(independent.relative_to(tmp_path))
    config = tmp_path / "config.json"
    config.write_bytes(json_bytes(dict(schema_version=1, width_mm=180.0, states=states)))
    output = write_kaleidocycle(config, tmp_path / "net")
    assert len(json.loads((output / "design.imposition.json").read_text())["panels"]) == 24
    native = prepare_native_kaleidocycle(
        KaleidocycleRequest(180.0, tuple((s, tmp_path / p) for s, p in states.items()))
    )
    assert len(native.panel_audit) == 24 and native.fragments


@pytest.mark.parametrize("field", ["layout", "archive", "proof", "identity"])
def test_independent_native_reader_rejects_tampered_provenance(tmp_path, field):
    from imposition.prepared_sources import load_independent_collection

    out = prepare(tmp_path)
    audit = json.loads((out / "design.json").read_text())
    if field == "layout":
        path = out / "layout.json"
        path.write_bytes(path.read_bytes() + b" ")
    elif field == "archive":
        path = next((out / "source-manifests").glob("*.json"))
        path.write_bytes(path.read_bytes() + b" ")
    else:
        if field == "proof":
            next(iter(audit["source_assets"].values()))["source_path"] = "foreign.svg"
        else:
            audit["surfaces"][0]["domain_id"] = "foreign"
        (out / "design.json").write_bytes(json_bytes(audit))
    with pytest.raises(ValueError):
        load_independent_collection(out)


def test_final_commit_cannot_replace_a_late_directory(tmp_path, monkeypatch):
    from imposition import artwork_io

    target = tmp_path / "published"
    rename = artwork_io._rename_no_replace

    def late_publish(source, destination):
        destination.mkdir()
        (destination / "design.json").write_text("late")
        return rename(source, destination)

    monkeypatch.setattr(artwork_io, "_rename_no_replace", late_publish)
    with pytest.raises(FileExistsError):
        atomic_directory(target, lambda stage: (stage / "design.json").write_text("ours"))
    assert (target / "design.json").read_text() == "late"
    assert not list(tmp_path.glob(".artwork-*"))
