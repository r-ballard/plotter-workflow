"""Construction-guide visibility policy, independent of artwork and placement."""

import math

from .model import Guide


def validate_guide_options(mode="full", mark_mm=1.0):
    if not isinstance(mode, str) or mode not in ("full", "minimal", "off"):
        raise ValueError("guide_mode must be full, minimal or off")
    try:
        valid = (
            type(mark_mm) in (int, float)
            and math.isfinite(mark_mm)
            and 0 < mark_mm <= 5
        )
    except OverflowError:
        valid = False
    if not valid:
        raise ValueError("guide_mark_mm must be finite and 0 < length <= 5 mm")
    return mode, float(mark_mm)


def select_guides(guides, mode="full", mark_mm=1.0):
    mode, mark_mm = validate_guide_options(mode, mark_mm)
    if mode == "off":
        return ()
    if mode == "full":
        return tuple(guides)
    from .guide_marks import vertex_mark_segments

    by_kind = {}
    count = 0
    for guide in guides:
        if guide.kind not in ("cut", "fold"):
            continue
        pairs = zip(
            guide.points, guide.points[1:] + (guide.points[:1] if guide.closed else ())
        )
        for edge in pairs:
            count += 1
            if count > 8192:
                raise ValueError("minimal guides exceed 8192 input segments")
            by_kind.setdefault(guide.kind, []).append(edge)
    return tuple(
        Guide(kind, points)
        for kind, segments in by_kind.items()
        for points in vertex_mark_segments(segments, mark_mm)
    )
