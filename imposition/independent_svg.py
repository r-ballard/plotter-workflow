"""Validate copied independent SVGs, including blank canvas and reference structure."""

import copy
import xml.etree.ElementTree as ET

from shapely.geometry import Polygon

from scripts import booklet_impose as booklet

from .artwork_layout import bounds
from .native_artwork import _validate_viewport
from .source import parse_intrinsic_canvas


def validate_independent_svg(data, source):
    if b"<!DOCTYPE" in data.upper() or b"<!ENTITY" in data.upper():
        raise ValueError("unsupported SVG declarations")
    root = ET.fromstring(data)
    booklet._validate_neutral_renderables(root, source)
    canvas = parse_intrinsic_canvas(root, source=source)
    if canvas is None:
        raise ValueError("independent artwork requires an explicit intrinsic canvas")
    polygon = Polygon(canvas.polygon)
    if not polygon.is_valid or polygon.is_empty or polygon.area <= 0:
        raise ValueError("independent artwork requires a valid nondegenerate canvas")
    _validate_viewport(source, bounds(canvas.polygon))
    if canvas.clip_id and not any(
        node.tag.rsplit("}", 1)[-1] == "clipPath" and node.get("id") == canvas.clip_id
        for node in root.iter()
    ):
        raise ValueError("intrinsic canvas clip must reference a clipPath")
    booklet._namespace_neutral_fragment(copy.deepcopy(root), "validation", source)
