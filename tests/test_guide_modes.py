import copy
import io
import json
import xml.etree.ElementTree as ET
from itertools import pairwise

import pytest
import vpype

from imposition.guides import select_guides, validate_guide_options
from imposition.model import Guide


def ink_length(root):
    if root.tag != "{http://www.w3.org/2000/svg}svg":
        wrapper = ET.Element(
            "{http://www.w3.org/2000/svg}svg", {"width": "2000", "height": "2000"}
        )
        wrapper.append(copy.deepcopy(root))
        root = wrapper
    lines, _, _ = vpype.read_svg(
        io.StringIO(ET.tostring(root, encoding="unicode")), quantization=0.01
    )
    return sum(sum(abs(b - a) for a, b in pairwise(line)) for line in lines)


def test_policy_preserves_full_and_kinds_but_omits_glue_from_minimal():
    guides = (
        Guide("cut", ((0.0, 0.0), (10.0, 0.0))),
        Guide("fold", ((0.0, 0.0), (0.0, 10.0))),
        Guide("glue", ((0.0, 0.0), (2.0, 0.0), (2.0, 2.0)), True),
    )
    assert select_guides(guides) == guides
    assert all(a is b for a, b in zip(select_guides(guides), guides))
    assert select_guides(guides, "off") == ()
    minimal = select_guides(guides, "minimal", 0.75)
    assert [g.kind for g in minimal] == ["cut", "cut", "fold", "fold"]
    assert all(len(g.points) == 2 and not g.closed for g in minimal)
    assert all(
        abs(complex(*g.points[1]) - complex(*g.points[0])) == pytest.approx(0.75)
        for g in minimal
    )


@pytest.mark.parametrize("mode", [None, True, "none", "MINIMAL", [], {}])
def test_invalid_mode_is_explicit(mode):
    with pytest.raises(ValueError):
        validate_guide_options(mode, 1)


@pytest.mark.parametrize(
    "length", [None, True, 0, -1, "1", 5.1, float("nan"), float("inf"), 10**1000]
)
def test_invalid_length_even_when_off(length):
    with pytest.raises(ValueError):
        validate_guide_options("off", length)


@pytest.mark.parametrize("blank", [False, True])
def test_standalone_modes_leave_artwork_and_placement_identical(tmp_path, blank):
    from imposition.kaleidocycle_impose import write_kaleidocycle
    from tests.test_kaleidocycle_packing import states

    assets = states(tmp_path, 240, blank=blank)
    config = {
        "schema_version": 1,
        "tetrahedron_count": 8,
        "width_mm": 240,
        "states": assets,
    }
    files = {}
    audits = {}
    lengths = {}
    for mode in (None, "full", "minimal", "off"):
        value = dict(config)
        if mode is not None:
            value["guide_mode"] = mode
        p = tmp_path / f"{mode}.json"
        p.write_text(json.dumps(value))
        out = write_kaleidocycle(p, tmp_path / f"out-{mode}")
        files[mode] = (out / "design.svg").read_bytes()
        audits[mode] = json.loads((out / "design.imposition.json").read_text())
        lengths[mode] = ink_length(ET.parse(out / "guides.svg").getroot())
    assert len(set(files.values())) == 1
    assert (tmp_path / "out-None/guides.svg").read_bytes() == (
        tmp_path / "out-full/guides.svg"
    ).read_bytes()
    assert lengths["off"] == 0 < lengths["minimal"] < lengths["full"]
    assert all(
        a["placement_mm"] == audits[None]["placement_mm"]
        and a["panels"] == audits[None]["panels"]
        for a in audits.values()
    )


@pytest.mark.parametrize("angle", [0, 90])
def test_packed_modes_preserve_layers_artwork_and_footprints(tmp_path, angle):
    from imposition.sheet_packing.config import load_packing_config
    from imposition.sheet_packing.export import pack_impositions
    from scripts.dpx3300_convert import _materialize_neutral_layers
    from tests.test_kaleidocycle_packing import payload, states

    assets = states(tmp_path, 180)
    reports = {}
    art = {}
    lengths = {}
    for mode in ("full", "minimal", "off"):
        raw = payload(assets, 180, 1)
        raw["objects"][0].update(guide_mode=mode, rotations=[angle])
        raw["sheet_mm"] = [297, 420]
        c = load_packing_config(raw, base_dir=tmp_path)
        out = pack_impositions(c, output_dir=tmp_path / mode)
        reports[mode] = json.loads((out / "packing.json").read_text())
        groups = _materialize_neutral_layers(out / "sheet-001/front/design.svg")
        art[mode] = [ET.tostring(groups[k]) for k in ("curve", "fill")]
        lengths[mode] = sum(
            ink_length(g) for k, g in groups.items() if k.startswith("sheet-")
        )
    assert art["full"] == art["minimal"] == art["off"]
    assert (
        reports["full"]["placements"]
        == reports["minimal"]["placements"]
        == reports["off"]["placements"]
    )
    assert lengths["off"] == 0 < lengths["minimal"] < lengths["full"]


def test_invalid_packed_controls_and_unsupported_jcard(tmp_path):
    from imposition.sheet_packing.config import load_packing_config
    from tests.test_kaleidocycle_packing import payload
    from tests.test_sheet_packing_config import payload as jcard

    for extra in ({"guide_mode": "bad"}, {"guide_mark_mm": 0}):
        raw = payload({s: f"{s}/assets" for s in "ABCD"})
        raw["objects"][0].update(extra)
        with pytest.raises(ValueError):
            load_packing_config(raw, base_dir=tmp_path)
    raw = jcard()
    raw["objects"][0]["guide_mode"] = "minimal"
    with pytest.raises(ValueError, match="kaleidocycle"):
        load_packing_config(raw, base_dir=tmp_path)


@pytest.mark.parametrize("mode", ["full", "minimal", "off"])
def test_diagnostic_cli_modes(tmp_path, mode):
    from scripts.generate_kaleidocycle_orientation_fixture import main

    out = tmp_path / mode
    assert (
        main(["--output-dir", str(out), "--guide-mode", mode, "--guide-mark-mm", ".5"])
        == 0
    )
    guides = ET.parse(out / "panel-orientation/sheet/construction.svg").getroot()
    assert bool(list(guides)) == (mode != "off")
    record = json.loads((out / "validation.json").read_text())
    assert record["guide_mode"] == mode and record["guide_mark_mm"] == 0.5


def test_triangular_cli_forwards_explicit_mode(tmp_path, monkeypatch):
    import scripts.generate_triangular_kaleidocycle_samples as script

    observed = {}

    def generate(output, **kwargs):
        observed.update(kwargs)
        return output

    monkeypatch.setattr(script, "generate_samples", generate)
    assert (
        script.main(
            [
                "--viz-repo",
                str(tmp_path),
                "--output-dir",
                str(tmp_path / "out"),
                "--guide-mode",
                "minimal",
                "--guide-mark-mm",
                ".75",
            ]
        )
        == 0
    )
    assert observed["guide_mode"] == "minimal" and observed["guide_mark_mm"] == 0.75
