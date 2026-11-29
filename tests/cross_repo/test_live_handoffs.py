"""Durable cross-repository acceptance using real CLI output and downstream consumers."""

import copy
import hashlib
import shutil
import subprocess
import xml.etree.ElementTree as ET

import pytest
from imposition.artwork_export import build_artwork_job, write_layout_export
from imposition.artwork_io import json_bytes
from imposition.artwork_layout import ArtworkLayout, PanelLayout, bounds, rect
from imposition.artwork_return import prepare_layout_assets
from imposition.independent_assets import SurfaceAsset, prepare_independent_assets
from imposition.jcard_impose import impose_jcard
from logical_layer_contract import load_logical_layer_manifest, validate_surface_against_manifest

from scripts import booklet_impose as booklet
from scripts.dpx3300_convert import _neutral_context

from .support import GENERATORS, RECIPES, ROOT, dump, impose_booklet, read, semantic, sha, spread


def assert_inventory(root):
    manifest = load_logical_layer_manifest(root / "design.json")
    for record in manifest.surfaces:
        path = root / record.path
        assert sha(path) == record.raw["sha256"]
        validate_surface_against_manifest(path, manifest)
    return manifest


@pytest.mark.parametrize("generator", GENERATORS)
def test_shared_composition_restore_once_and_booklet(producer, generator, tmp_path):
    _, layout, export, bundle, assets, _ = producer.case(generator, "shared")
    request = read(export / "artwork-job.json")
    assert request["passes"][0]["parameters"] == RECIPES[generator]["passes"][0]["parameters"]
    assert request["passes"][0]["composition"]["mode"] == "shared"
    source, returned = assert_inventory(bundle), assert_inventory(assets)
    assert source.raw["logical_layers"] == returned.raw["logical_layers"]
    bindings = read(assets / "bindings.json")
    assert not bindings["complete"]  # a two-page reading spread is a partial eight-page binding
    assert {r["page"] for r in bindings["entries"]} == {8, 1}
    for panel in layout.panels:
        a = bundle / "surfaces" / (panel.panel_id + ".svg")
        b = assets / "surfaces" / a.name
        assert semantic(a) == semantic(b)
        # Compare sampled geometry from the real producer with restored geometry.
        # This catches loss of the crop offset as well as accidental double restoration.
        before = list(booklet._neutral_fragments(a, panel.binding["page"], 0.01))
        after = list(booklet._neutral_fragments(b, panel.binding["page"], 0.01))
        x, y, _, _ = bounds(panel.crop_polygon)
        assert len(before) == len(after)
        for (_, old, _, _), (_, new, w, h) in zip(before, after, strict=True):
            assert (w, h) == pytest.approx(bounds(panel.canvas_polygon)[2:])
            assert len(old.lines) == len(new.lines)
            for old_line, new_line in zip(old.lines, new.lines, strict=True):
                assert new_line == pytest.approx(old_line + complex(x, y), abs=1e-7)
    svg = impose_booklet(assets, tmp_path / "booklet.svg")
    contract, _ = _neutral_context(svg)
    assert [v.id for v in contract.layers] == [v.id for v in returned.layers]
    assert len(read(svg.with_suffix(".imposition.json"))["pages"]) == 8


@pytest.mark.parametrize("generator", GENERATORS)
def test_independent_native_jcard_all_eight_slots(producer, generator, tmp_path):
    _, layout, export, bundle, assets, config = producer.case(generator, "independent")
    request = read(export / "artwork-job.json")
    assert request["passes"][0]["composition"] == {"mode": "independent"}
    assert len(layout.panels) == len(assert_inventory(assets).surfaces) == 8
    for panel in layout.panels:
        assert semantic(bundle / "surfaces" / (panel.panel_id + ".svg")) == semantic(
            assets / "surfaces" / (panel.panel_id + ".svg")
        )
    out = impose_jcard(config, assets_by_face={"front": assets}, output_dir=tmp_path / "jcard")
    contract, _ = _neutral_context(out / "front/design.svg")
    assert [v.id for v in contract.layers] == [v.id for v in assert_inventory(assets).layers]
    assert b'data-plotter-workflow-layout="preserve"' in (out / "front/design.svg").read_bytes()


@pytest.mark.parametrize("generator", GENERATORS)
def test_direct_audited_aggregation_invokes_no_generator(
    producer, generator, tmp_path, monkeypatch
):
    _, layout, _, bundle, _, _ = producer.case(generator, "independent")
    calls = producer.calls

    def forbidden(*args, **kwargs):
        pytest.fail("direct aggregation invoked the producer")

    monkeypatch.setattr(producer, "run", forbidden)
    monkeypatch.setattr(subprocess, "Popen", forbidden)
    sources = {p.panel_id: SurfaceAsset(bundle / "design.json", p.panel_id) for p in layout.panels}
    out = prepare_independent_assets(layout=layout, assets=sources, output_dir=tmp_path / "assets")
    for panel in layout.panels:
        filename = "surfaces/" + panel.panel_id + ".svg"
        assert (out / filename).read_bytes() == (bundle / filename).read_bytes()
    assert_inventory(out)
    contract, _ = _neutral_context(impose_booklet(out, tmp_path / "direct.svg"))
    assert contract.mode.value == "neutral"
    assert producer.calls == calls


def test_archived_v1_live_replay_and_v2_migration(producer, tmp_path):
    archive = ROOT / "tests/fixtures/artwork-handoffs/booklet-v1.json"
    # Pin repository content while permitting Git's platform newline conversion.
    assert hashlib.sha256(archive.read_text(encoding="utf-8").encode()).hexdigest() == (
        "e1743ecbe6170b48db1179b33f537e38fa1838619ddb3172ce2e472d64c76417"
    ), "historical fixture changed; preserve the archived handoff"
    payload = read(archive)
    request = payload["producer_request"]
    job = dump(tmp_path / "legacy.json", request)
    bundle = tmp_path / "legacy-producer"
    producer.generate(job, bundle)
    assert hashlib.sha256(json_bytes(request)).hexdigest() == payload["job_sha256"]
    assets = prepare_layout_assets(
        producer_bundle=bundle, handoff=archive, output_dir=tmp_path / "legacy-assets"
    )
    assert_inventory(assets)
    assert (assets / "layout-handoff.json").read_bytes() == archive.read_bytes()
    assert (assets / "producer-design.json").read_bytes() == (bundle / "design.json").read_bytes()
    # Migration removes historical consumer-supplied Truchet flags; the producer owns defaults.
    modern = build_artwork_job(spread(), RECIPES["truchet"])
    assert modern["passes"][0]["parameters"] == RECIPES["truchet"]["passes"][0]["parameters"]
    assert read(archive) == payload


def test_new_object_profile_needs_no_producer_algorithm_change(producer, tmp_path):
    canvas = rect(0, 0, 80, 100)
    layout = ArtworkLayout(
        "contract-folded-pair",
        "svg-px",
        (0, 0, 160, 100),
        (
            PanelLayout(
                "page-8",
                canvas,
                rect(3, 5, 75, 95),
                (1, 0, 0, 1, 0, 0),
                {"kind": "booklet-page", "page": 8},
            ),
            PanelLayout(
                "page-1",
                canvas,
                rect(3, 5, 75, 95),
                (-1, 0, 0, 1, 160, 0),
                {"kind": "booklet-page", "page": 1},
            ),
        ),
        "provisional",
        {"layout": "contract-folded-pair"},
    )
    export = write_layout_export(layout, RECIPES["ball-stick"], tmp_path / "export")
    producer.generate(export / "artwork-job.json", tmp_path / "producer")
    assets = prepare_layout_assets(
        producer_bundle=tmp_path / "producer",
        handoff=export / "layout-handoff.json",
        output_dir=tmp_path / "assets",
    )
    assert len(assert_inventory(assets).surfaces) == 2
    assert (
        _neutral_context(impose_booklet(assets, tmp_path / "object.svg"))[0].mode.value == "neutral"
    )


def test_new_generator_registry_extension_needs_no_imposition_change(producer, tmp_path):
    recipe = copy.deepcopy(RECIPES["cellular-automata"])
    recipe["passes"].append(
        {
            "id": "probe",
            "algorithm": "contract-probe",
            "target_domain_ids": [],
            "parameters": {"opaque_extension_setting": "retained"},
            "logical_layers": [{"id": "probe", "label": "Registry extension"}],
        }
    )
    export = write_layout_export(spread(), recipe, tmp_path / "export")
    producer.generate(
        export / "artwork-job.json",
        tmp_path / "producer",
        driver=ROOT / "tests/cross_repo/producer_extension.py",
    )
    assets = prepare_layout_assets(
        producer_bundle=tmp_path / "producer",
        handoff=export / "layout-handoff.json",
        output_dir=tmp_path / "assets",
    )
    manifest = assert_inventory(assets)
    assert manifest.layers[-1].id == "probe"
    for surface in manifest.surfaces:
        paths = semantic(assets / surface.path)
        assert any(p.get("data-viz-feature-role") == "contract-probe" for p in paths)
    contract, _ = _neutral_context(impose_booklet(assets, tmp_path / "extended.svg"))
    assert contract.layers[-1].id == "probe"


@pytest.mark.parametrize("fault", ["algorithm", "parameters", "unsupported-shared"])
def test_recipe_errors_belong_to_producer(producer, tmp_path, fault):
    recipe = copy.deepcopy(RECIPES["cellular-automata"])
    if fault == "algorithm":
        recipe["passes"][0]["algorithm"] = "not-registered"
    elif fault == "parameters":
        recipe["passes"][0]["parameters"]["rows"] = -1
    else:
        recipe["passes"][0].update(
            algorithm="prism-columns", parameters={}, logical_layers=[{"id": "outline"}]
        )
    export = write_layout_export(spread(), recipe, tmp_path / "export")
    out = tmp_path / "rejected"
    result = producer.generate(export / "artwork-job.json", out, success=False)
    assert "error" in result.stderr.lower()
    assert not out.exists()


def test_empty_ca_seed_preserves_registration_and_complete_catalog(producer, tmp_path):
    recipe = copy.deepcopy(RECIPES["cellular-automata"])
    recipe["passes"][0]["parameters"].update(
        generations=0, initial={"mode": "explicit", "cells": []}
    )
    layout = spread()
    export = write_layout_export(layout, recipe, tmp_path / "export")
    producer.generate(export / "artwork-job.json", tmp_path / "producer")
    assets = prepare_layout_assets(
        producer_bundle=tmp_path / "producer",
        handoff=export / "layout-handoff.json",
        output_dir=tmp_path / "assets",
    )
    manifest = assert_inventory(assets)
    assert [v.id for v in manifest.layers] == [
        v["id"] for v in recipe["passes"][0]["logical_layers"]
    ]
    for panel in layout.panels:
        path = assets / "surfaces" / (panel.panel_id + ".svg")
        assert not semantic(path)
        root = ET.parse(path).getroot()
        assert list(map(float, root.get("viewBox").split())) == pytest.approx(
            [0, 0, *bounds(panel.canvas_polygon)[2:]]
        )
    # Registration is valid; the ordinary converter still refuses entirely inkless artwork.
    from scripts.booklet_impose import ImpositionError

    with pytest.raises(
        ImpositionError, match="(?i)(empty|no .*geometry|no .*artwork|no .*paths|no .*lines)"
    ):
        impose_booklet(assets, tmp_path / "blank.svg")


@pytest.mark.parametrize("fault", ["hash", "catalog", "foreign-request"])
def test_return_errors_belong_to_consumer_and_publish_nothing(producer, tmp_path, fault):
    _, _, export, original, _, _ = producer.case("cellular-automata", "shared")
    bundle = tmp_path / "corrupt"
    shutil.copytree(original, bundle)
    audit = read(bundle / "design.json")
    if fault == "hash":
        with (bundle / audit["surfaces"][0]["path"]).open("ab") as stream:
            stream.write(b" ")
    elif fault == "catalog":
        audit["logical_layers"][0]["ordinal"] = 2
    else:
        audit["seed"] += 1
    dump(bundle / "design.json", audit)
    out = tmp_path / "rejected"
    with pytest.raises(ValueError):
        prepare_layout_assets(
            producer_bundle=bundle, handoff=export / "layout-handoff.json", output_dir=out
        )
    assert not out.exists()


@pytest.mark.parametrize("mode", ["snapshot", "delta"])
def test_real_ca_generation_series_zero_through_seven(producer, tmp_path, mode):
    from imposition.generation_booklet import write_generation_booklet

    recipe = copy.deepcopy(RECIPES["cellular-automata"])
    recipe["domains"] = [{"id": "paper", "vertices": [[0, 0], [160, 0], [160, 120], [0, 120]]}]
    ca = recipe["passes"][0]
    ca["target_domain_ids"] = ["paper"]
    ca["parameters"].update(generations=7, mode=mode)
    if mode == "delta":
        ca["parameters"]["rule"]["table"] = {}
    job = dump(tmp_path / "series-job.json", recipe)
    series = tmp_path / "series"
    producer.run(
        [
            "examples/cellular-automata/generation_pages.py",
            job,
            "--pass-id",
            "art",
            "--generations",
            *range(8),
            "--output-dir",
            series,
        ]
    )
    inventory = read(series / "manifest.json")
    assert [p["generation"] for p in inventory["pages"]] == list(range(8))
    mapping = [
        dict(page=p, generation=g, surface_id="paper")
        for g, p in enumerate((8, 1, 2, 3, 4, 5, 6, 7))
    ]
    out = write_generation_booklet(
        series_manifest=series / "manifest.json",
        assignments=mapping,
        output_dir=tmp_path / "booklet",
    )
    for row, assignment in zip(inventory["pages"], mapping, strict=True):
        audit_path = series / row["path"] / "design.json"
        assert sha(audit_path) == row["audit_sha256"]
        source = audit_path.parent / "surfaces/paper.svg"
        returned = out / "assets/surfaces" / ("page-" + str(assignment["page"]) + ".svg")
        assert source.read_bytes() == returned.read_bytes()
        paths = semantic(returned)
        if mode == "delta" and row["generation"] > 0:
            assert paths == []
        else:
            assert paths
            keys = set().union(*(p.keys() for p in paths))
            assert any("generation" in k for k in keys)
            assert any("birth" in k for k in keys)
            assert any("motif" in k for k in keys)
        assert_inventory(audit_path.parent)
    assert_inventory(out / "assets")
    assert _neutral_context(out / "booklet.svg")[0].mode.value == "neutral"
