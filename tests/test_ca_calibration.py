"""CA coupon recipes and physical-scale evidence reuse native placement contracts."""

import math
from pathlib import Path

import pytest
from imposition.artwork_layout import affine
from imposition.jcard_artwork import resolve_jcard_layout
from imposition.jcard_config import load_jcard_config


def layout(tmp_path):
    recipe = tmp_path / "recipe.json"
    recipe.write_text("{}")
    config = load_jcard_config(
        {
            "schema_version": 1,
            "sheet": "a3",
            "faces": "front",
            "front_artwork": {"template": str(recipe), "mode": "independent"},
        },
        base_dir=tmp_path,
    )
    return resolve_jcard_layout(config, "front")


def test_recipes_cover_controls_ladders_holes_branches_stochastic_and_blank(tmp_path):
    from imposition.calibration.recipes import calibration_recipe

    template, controls = calibration_recipe(layout(tmp_path))
    assert len(controls) == 8
    assert [c["id"] for c in controls] == [
        "scale-orientation",
        "cell-ladder",
        "hatch-ladder",
        "outline-hole",
        "filled-hole",
        "causal-branches",
        "stochastic",
        "blank-delta",
    ]
    assert len(controls[1]["cell_sizes_units"]) == 3
    assert len(controls[2]["hatch_spacings_units"]) == 3
    assert controls[0]["generation"] == 0 and controls[-1]["generation"] == 1
    assert controls[-1]["empty_delta"]
    assert template["passes"][-1]["parameters"]["mode"] == "delta"
    assert template["passes"][-1]["parameters"]["rule"]["table"] == {}
    assert all(len(p["target_domain_ids"]) == 1 for p in template["passes"])


def test_pen_inventory_uses_user_nominal_sizes_and_separate_reviewed_passes():
    from imposition.calibration.recipes import INVENTORY, pen_plan

    profile = (
        Path(__file__).resolve().parents[1] / "examples/penplans/micron-eight-software.penplan.json"
    )
    import json

    spec = pen_plan(json.loads(profile.read_text()))
    assert [p["nominal_width_mm"] for p in INVENTORY[:9]] == [
        0.15,
        0.20,
        0.25,
        0.30,
        0.35,
        0.45,
        0.50,
        0.60,
        0.70,
    ]
    assert [p["id"] for p in spec["passes"]] == ["pen-003", "pen-02", "pen-08", "pen-12"]
    assert [p["assignments"][0]["physical_slot"] for p in spec["passes"]] == [1, 2, 3, 4]
    assert spec["pen_force"]["default_gf"] == 65
    assert set(spec["repeated_layers"]) == {"ca-controls", "ca-fill", "ca-branches"}


@pytest.mark.parametrize("page", range(1, 9))
def test_booklet_scale_comes_from_canvas_even_for_blank(page):
    from imposition.calibration.metrics import booklet_matrix

    m = booklet_matrix(100.0, 200.0, page=page, sheet_name="letter", margin_mm=3.0)
    origin = affine(m, (0.0, 0.0))
    x = affine(m, (1.0, 0.0))
    y = affine(m, (0.0, 1.0))
    expected = min((279.4 / 4 - 6) / 100, (215.9 / 2 - 6) / 200)
    assert math.dist(origin, x) == pytest.approx(expected)
    assert math.dist(origin, y) == pytest.approx(expected)
    assert abs(m[0] * m[3] - m[1] * m[2]) == pytest.approx(expected**2)


def test_nominal_residual_is_not_measured_clearance():
    from imposition.calibration.metrics import assess_spacing

    value = assess_spacing(
        scale_mm_per_unit=0.25, spacing_units=2.0, clearance_units=1.0, nominal_width_mm=0.3
    )
    assert value["hatch_gap_nominal_mm"] == pytest.approx(0.2)
    assert value["boundary_clearance_nominal_mm"] == pytest.approx(0.1)
    assert value["outline_gap_nominal_mm"] == pytest.approx(-0.05)
    assert value["measurement_status"] == "pending" and value["measured_width_mm"] is None
    measured = assess_spacing(
        scale_mm_per_unit=0.25,
        spacing_units=2.0,
        clearance_units=1.0,
        nominal_width_mm=0.3,
        measured_width_mm=0.4,
    )
    assert measured["hatch_gap_measured_mm"] == pytest.approx(0.1)


def test_hpgl_reference_endpoint_audit_uses_profile_quantization():
    from imposition.calibration.metrics import reference_audit

    segments = [((0, 0), (400, 0), True, 1)]
    audit = reference_audit(segments, expected_points_mm=((0.0, 0.0), (10.0, 0.0)), unit_mm=0.025)
    assert audit["length_mm"] == 10.0 and audit["endpoint_error_mm"] == 0.0
    with pytest.raises(ValueError, match="reference"):
        reference_audit(segments, expected_points_mm=((0.0, 0.0), (11.0, 0.0)), unit_mm=0.025)


def test_offline_pack_uses_same_sources_and_keeps_hardware_confirmation_pending(tmp_path):
    import hashlib
    import json
    import os

    producer = os.environ.get("CA_CALIBRATION_PRODUCER")
    python = os.environ.get("CA_CALIBRATION_PYTHON")
    if not producer or not python:
        pytest.skip(
            "set CA_CALIBRATION_PRODUCER and CA_CALIBRATION_PYTHON for actual cross-repo pack"
        )
    from imposition.calibration.pack import build_calibration_pack

    from scripts.job_preflight import run_job_preflight

    out = build_calibration_pack(
        producer_root=Path(producer), producer_python=Path(python), output_dir=tmp_path / "pack"
    )
    manifest = json.loads((out / "validation.json").read_text())
    assert manifest["software_status"] == "validated" and not manifest["hardware_accepted"]
    assert len(manifest["plot_passes"]) == 8
    assert len(manifest["controls"]) == 8 and manifest["controls"][-1]["source_path_count"] == 0
    for panel in range(1, 9):
        assert (out / f"jcard-assets/surfaces/front-panel-{panel}.svg").read_bytes() == (
            out / f"booklet/assets/surfaces/page-{panel}.svg"
        ).read_bytes()
    for name, digest in manifest["files"].items():
        assert hashlib.sha256((out / name).read_bytes()).hexdigest() == digest
    for item in manifest["plot_passes"]:
        report, _ = run_job_preflight(out / item["hpgl"], config_path=out / "profile/vpype.toml")
        assert report.placement_status == "pass" and not report.ready_to_send
        assert report.force_confirmation_status == "required-before-send"
        assert item["reference"]["endpoint_error_mm"] <= 0.05
    from imposition.calibration.pack import verify_calibration_pack

    baseline = (out / "validation.json").read_bytes()
    for change in ("missing_hash", "missing_pass", "duplicate_pass"):
        changed = json.loads(baseline)
        if change == "missing_hash":
            changed["files"].pop("RUN-SHEET.md")
        elif change == "missing_pass":
            changed["plot_passes"].pop()
        else:
            changed["plot_passes"][-1] = changed["plot_passes"][0]
        (out / "validation.json").write_text(json.dumps(changed))
        with pytest.raises(ValueError, match="calibration|manifest|pass|artifact"):
            verify_calibration_pack(out)
    (out / "validation.json").write_bytes(baseline)


def test_empty_manifest_cannot_claim_verified_calibration(tmp_path):
    import json

    from imposition.calibration.pack import verify_calibration_pack

    (tmp_path / "validation.json").write_text(json.dumps({"files": {}, "plot_passes": []}))
    with pytest.raises(ValueError, match="calibration|manifest|passes"):
        verify_calibration_pack(tmp_path)


def test_reference_endpoints_without_continuous_bar_fail():
    from imposition.calibration.metrics import reference_audit

    ticks = [((0.0, -10.0), (0.0, 0.0), True, 1), ((400.0, 0.0), (400.0, 10.0), True, 1)]
    with pytest.raises(ValueError, match="reference|continuous"):
        reference_audit(ticks, expected_points_mm=((0.0, 0.0), (10.0, 0.0)), unit_mm=0.025)


def test_reference_allows_reversed_collinear_subdivisions():
    from imposition.calibration.metrics import reference_audit

    segments = [((400.0, 0.0), (200.0, 0.0), True, 1), ((0.0, 0.0), (200.0, 0.0), True, 1)]
    assert (
        reference_audit(segments, expected_points_mm=((0.0, 0.0), (10.0, 0.0)), unit_mm=0.025)[
            "length_mm"
        ]
        == 10.0
    )


def test_published_validation_failure_restores_previous_pack(tmp_path, monkeypatch):
    import os

    from imposition.calibration import pack

    producer = os.environ.get("CA_CALIBRATION_PRODUCER")
    python = os.environ.get("CA_CALIBRATION_PYTHON")
    if not producer or not python:
        pytest.skip("actual producer environment required")
    out = tmp_path / "old"
    out.mkdir()
    (out / "validation.json").write_text('{"previous":"verified pack"}')
    (out / "operator-kept.txt").write_text("previous")
    before = {p.name: p.read_bytes() for p in out.iterdir()}

    def failed(root):
        raise ValueError("final verification failure")

    monkeypatch.setattr(pack, "verify_calibration_pack", failed)
    with pytest.raises(ValueError, match="final verification"):
        pack.build_calibration_pack(
            producer_root=Path(producer),
            producer_python=Path(python),
            output_dir=out,
            overwrite=True,
        )
    assert before == {p.name: p.read_bytes() for p in out.iterdir() if p.is_file()}


def test_failed_first_publication_validation_leaves_no_pack(tmp_path):
    from imposition.artwork_io import atomic_directory

    target = tmp_path / "new-pack"

    def build(stage):
        (stage / "validation.json").write_text("{}")

    def invalid(published):
        assert (published / "validation.json").is_file()
        raise ValueError("published checks failed")

    with pytest.raises(ValueError, match="published checks"):
        atomic_directory(target, build, validate_published=invalid)
    assert not target.exists() and not list(tmp_path.glob(".artwork-*"))
