import json
import xml.etree.ElementTree as E

import pytest
from imposition.artwork_io import json_bytes
from tests.test_independent_artwork_assets import bundle


def config(tmp_path, blank=False):
    source = bundle(tmp_path / "source", blank=blank)
    path = tmp_path / "grid.json"
    path.write_bytes(
        json_bytes(
            dict(
                schema_version=1,
                items=[
                    dict(
                        id=f"art-{i:02}",
                        label=f"Artwork {i}",
                        manifest="source/design.json",
                        surface_id="paper",
                    )
                    for i in range(16)
                ],
            )
        )
    )
    return path, source


def test_letter_centres_preserved_layers_references_and_converter(tmp_path):
    from imposition.neutral_grid import write_neutral_grid

    from scripts.dpx3300_convert import _materialize_neutral_layers, _neutral_context

    path, _ = config(tmp_path)
    out = write_neutral_grid(path, tmp_path / "out")
    root = E.parse(out / "surfaces/sheet.svg").getroot()
    assert list(map(float, root.get("viewBox").split())) == [0, 0, 816, 1056]
    assert root.get("data-plotter-workflow-orientation") == "portrait"
    assert not any(n.tag.endswith(("text", "image")) for n in root.iter())
    ids = [n.get("id") for n in root.iter() if n.get("id")]
    assert len(ids) == len(set(ids))
    audit = json.loads((out / "grid.json").read_text())
    assert len(audit["items"]) == 16
    for i, item in enumerate(audit["items"]):
        a, b, c, d, x, y = item["matrix"]
        assert a == d and b == c == 0
        assert x + a * 20 == pytest.approx(24 + (i % 4) * 195 + 91.5)
        assert y + a * 15 == pytest.approx(24 + (i // 4) * 255 + 121.5)
    assert [v.id for v in _neutral_context(out / "surfaces/sheet.svg")[0].layers] == [
        "curve",
        "fill",
    ]
    assert _materialize_neutral_layers(out / "surfaces/sheet.svg")["curve"] is not None
    assert any(n.tag.endswith("text") for n in E.parse(out / "review.svg").getroot().iter())


@pytest.mark.parametrize(
    "kind", ["count", "scale", "nan", "unknown", "duplicate", "hash", "catalog"]
)
def test_rejects_invalid_sources_and_manifest_without_publication(tmp_path, kind):
    from imposition.neutral_grid import write_neutral_grid

    path, source = config(tmp_path)
    data = json.loads(path.read_text())
    if kind == "count":
        data["items"].pop()
    if kind == "scale":
        data["items"][0]["scale"] = 1.01
    if kind == "nan":
        data["items"][0]["scale"] = "nan"
    if kind == "unknown":
        data["unexpected"] = True
    if kind == "duplicate":
        data["items"][1]["id"] = data["items"][0]["id"]
    if kind == "hash":
        (source.parent / "surfaces/paper.svg").write_text("tampered")
    if kind == "catalog":
        other = bundle(tmp_path / "other")
        raw = json.loads(other.read_text())
        raw["logical_layers"][1]["label"] = "Changed"
        other.write_bytes(json_bytes(raw))
        data["items"][1]["manifest"] = "other/design.json"
    path.write_bytes(json_bytes(data))
    with pytest.raises(ValueError):
        write_neutral_grid(path, tmp_path / "out")
    assert not (tmp_path / "out").exists()


def test_blank_registration_scale_and_no_overwrite(tmp_path):
    from imposition.neutral_grid import write_neutral_grid

    path, _ = config(tmp_path, blank=True)
    data = json.loads(path.read_text())
    data["items"][0]["scale"] = 0.5
    path.write_bytes(json_bytes(data))
    out = write_neutral_grid(path, tmp_path / "out")
    audit = json.loads((out / "grid.json").read_text())
    assert len(audit["items"]) == 16 and not any(v["ink"] for v in audit["items"])
    assert audit["items"][0]["matrix"][0] == pytest.approx(audit["items"][1]["matrix"][0] / 2)
    original = (out / "surfaces/sheet.svg").read_bytes()
    with pytest.raises(ValueError, match="exists"):
        write_neutral_grid(path, out)
    assert (out / "surfaces/sheet.svg").read_bytes() == original


@pytest.mark.parametrize("kind", ["source", "output", "vertices"])
def test_budgets_refuse_before_publication(tmp_path, monkeypatch, kind):
    from imposition import neutral_grid as grid

    path, _ = config(tmp_path)
    monkeypatch.setattr(
        grid,
        {"source": "MAX_SOURCE_BYTES", "output": "MAX_OUTPUT_BYTES", "vertices": "MAX_VERTICES"}[
            kind
        ],
        1,
    )
    with pytest.raises(ValueError, match="budget"):
        grid.write_neutral_grid(path, tmp_path / "out")
    assert not (tmp_path / "out").exists()


def test_verified_bytes_survive_source_change_during_render(tmp_path, monkeypatch):
    from imposition import neutral_grid as grid

    path, source = config(tmp_path)
    original = grid.booklet._neutral_fragments

    def mutate(*args, **kwargs):
        (source.parent / "surfaces/paper.svg").write_text("changed after snapshot")
        return original(*args, **kwargs)

    monkeypatch.setattr(grid.booklet, "_neutral_fragments", mutate)
    out = grid.write_neutral_grid(path, tmp_path / "out")
    assert b"M 1 2 L 3 4" in (out / "surfaces/sheet.svg").read_bytes()


def test_invalid_xml_label_rejected(tmp_path):
    from imposition.neutral_grid import write_neutral_grid

    path, _ = config(tmp_path)
    raw = json.loads(path.read_text())
    raw["items"][0]["label"] = "invalid\ud800"
    path.write_text(json.dumps(raw))
    with pytest.raises(ValueError, match="label"):
        write_neutral_grid(path, tmp_path / "out")


def test_nonzero_viewport_origin_has_honest_original_coordinate_matrix(tmp_path):
    import hashlib

    from imposition.neutral_grid import write_neutral_grid

    path, source = config(tmp_path)
    svg = source.parent / "surfaces/paper.svg"
    tree = E.parse(svg)
    root = tree.getroot()
    root.set("viewBox", "10 20 40 30")
    root.set("data-viz-canvas-polygon", "10,20 50,20 50,50 10,50")
    for node in root.iter():
        if node.tag.endswith("rect"):
            node.set("x", "10")
            node.set("y", "20")
        if node.tag.endswith("path"):
            node.set("d", "M 11 22 L 13 24")
    svg.write_bytes(E.tostring(root))
    raw = json.loads(source.read_text())
    raw["surfaces"][0]["sha256"] = hashlib.sha256(svg.read_bytes()).hexdigest()
    source.write_bytes(json_bytes(raw))
    out = write_neutral_grid(path, tmp_path / "out")
    audit = json.loads((out / "grid.json").read_text())
    scale, _, _, _, x, y = audit["items"][0]["matrix"]
    assert x + 30 * scale == pytest.approx(115.5)
    assert y + 35 * scale == pytest.approx(145.5)
