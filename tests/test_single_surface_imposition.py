import json
import xml.etree.ElementTree as ET

import pytest
from imposition.single_surface import write_single_surface
from tests.test_independent_artwork_assets import bundle

from scripts.dpx3300_convert import _materialize_neutral_layers, _neutral_context


def test_same_native_surface_places_on_two_sheets_without_resizing(tmp_path):
    source = bundle(tmp_path / "source")
    before = (source.parent / "surfaces/paper.svg").read_bytes()
    for name, orientation, xy, expected in (
        ("letter", "landscape", None, (119.7, 92.95)),
        ("a4", "portrait", (10, 25), (10, 25)),
    ):
        out = write_single_surface(
            source,
            "paper",
            tmp_path / name,
            sheet=name,
            orientation=orientation,
            position_mm=xy,
            mm_per_unit=1,
            margin_mm=4,
        )
        artwork = out / "sheet.svg"
        audit = json.loads((out / "sheet.imposition.json").read_text())
        placement = audit["placement"]
        assert (placement["x_mm"], placement["y_mm"]) == pytest.approx(expected)
        assert (placement["width_mm"], placement["height_mm"]) == (40, 30)
        assert (out / "source/surfaces/paper.svg").read_bytes() == before
        assert (out / "source/design.json").read_bytes() == source.read_bytes()
        root = ET.parse(artwork).getroot()
        assert root.get("data-plotter-workflow-orientation") == orientation
        assert [layer.id for layer in _neutral_context(artwork)[0].layers] == ["curve", "fill"]
        assert "curve" in _materialize_neutral_layers(artwork)
        assert any(n.get("data-viz-path-id") == "ca:seed" for n in root.iter())


def test_rejects_oversize_and_tampered_source_without_publishing(tmp_path):
    source = bundle(tmp_path / "source")
    out = tmp_path / "out"
    with pytest.raises(ValueError, match="does not fit"):
        write_single_surface(source, "paper", out, mm_per_unit=10)
    assert not out.exists()
    with (source.parent / "surfaces/paper.svg").open("ab") as file:
        file.write(b" ")
    with pytest.raises(ValueError, match="SHA-256"):
        write_single_surface(source, "paper", out)
    assert not out.exists()
