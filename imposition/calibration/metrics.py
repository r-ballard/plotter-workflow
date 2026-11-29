"""Canvas-based physical scale, nib comparison and actual HP-GL reference checks."""

import math

import numpy as np
import vpype

from scripts import booklet_impose as booklet

from ..artwork_layout import MM_TO_PX, finite


def booklet_matrix(width, height, *, page, sheet_name, margin_mm):
    cx, cy = width / 2, height / 2
    lines = vpype.LineCollection(
        [
            np.array([complex(cx, cy), complex(cx + 1, cy)]),
            np.array([complex(cx, cy), complex(cx, cy + 1)]),
        ]
    )
    sw, sh = booklet.SHEET_SIZES_MM[sheet_name]
    booklet._render_single(
        lines,
        width,
        height,
        page=page,
        cell_width=sw * MM_TO_PX / 4,
        cell_height=sh * MM_TO_PX / 2,
        margin=margin_mm * MM_TO_PX,
        fit="contain",
    )
    origin, x, y = lines[0][0], lines[0][-1], lines[1][-1]
    u, v = x - origin, y - origin
    e = origin.real - u.real * cx - v.real * cy
    f = origin.imag - u.imag * cx - v.imag * cy
    return tuple(z / MM_TO_PX for z in (u.real, u.imag, v.real, v.imag, e, f))


def assess_spacing(
    *, scale_mm_per_unit, spacing_units, clearance_units, nominal_width_mm, measured_width_mm=None
):
    values = [
        finite(v, "calibration dimension")
        for v in (scale_mm_per_unit, spacing_units, clearance_units, nominal_width_mm)
    ]
    scale, spacing, clearance, nominal = values
    if min(scale, nominal) <= 0 or min(spacing, clearance) < 0:
        raise ValueError("calibration dimensions must be positive/nonnegative")
    measured = None if measured_width_mm is None else finite(measured_width_mm, "measured width")
    if measured is not None and measured <= 0:
        raise ValueError("measured line width must be positive")
    result = {
        "source_to_mm": scale,
        "hatch_spacing_mm": spacing * scale,
        "requested_clearance_mm": clearance * scale,
        "nominal_width_mm": nominal,
        "measured_width_mm": measured,
        "measurement_status": "pending" if measured is None else "provided",
        "hatch_gap_nominal_mm": spacing * scale - nominal,
        "boundary_clearance_nominal_mm": clearance * scale - nominal / 2,
        "outline_gap_nominal_mm": clearance * scale - nominal,
    }
    if measured is not None:
        result.update(
            hatch_gap_measured_mm=spacing * scale - measured,
            boundary_clearance_measured_mm=clearance * scale - measured / 2,
            outline_gap_measured_mm=clearance * scale - measured,
        )
    return result


def reference_audit(segments, *, expected_points_mm, unit_mm, tolerance_units=2.0):
    unit = finite(unit_mm, "plotter unit")
    tolerance = finite(tolerance_units, "rounding tolerance")
    if unit <= 0 or tolerance < 0 or len(expected_points_mm) != 2:
        raise ValueError("invalid reference measurement controls")
    points = [p for a, b, down, _ in segments if down for p in (a, b)]
    if not points:
        raise ValueError("reference control has no HP-GL drawing")
    expected = tuple(
        tuple(finite(v, "reference coordinate") / unit for v in p) for p in expected_points_mm
    )
    length = math.dist(*expected_points_mm)
    if length <= 0:
        raise ValueError("reference bar must have positive length")
    start, end = expected_points_mm
    direction = ((end[0] - start[0]) / length, (end[1] - start[1]) / length)
    intervals = []
    for a, b, down, _ in segments:
        if not down:
            continue
        projected = []
        for point in (a, b):
            dx, dy = point[0] * unit - start[0], point[1] * unit - start[1]
            along = dx * direction[0] + dy * direction[1]
            across = abs(dx * direction[1] - dy * direction[0])
            projected.append((along, across))
        if max(p[1] for p in projected) <= tolerance * unit + 1e-10:
            lo, hi = sorted(p[0] for p in projected)
            if hi > lo and hi >= 0 and lo <= length:
                intervals.append((lo, hi))
    reach = None
    for lo, hi in sorted(intervals):
        if reach is None:
            if lo > tolerance * unit + 1e-10:
                break
            reach = hi
        elif lo > reach + 1e-10:
            break
        else:
            reach = max(reach, hi)
    if reach is None or reach < length - tolerance * unit - 1e-10:
        raise ValueError("reference bar lacks continuous collinear pen-down coverage")
    actual = [min(points, key=lambda p: math.dist(p, e)) for e in expected]
    error = max(math.dist(a, e) * unit for a, e in zip(actual, expected, strict=True))
    if error > tolerance * unit + 1e-10:
        raise ValueError(f"reference endpoint error {error:g} mm exceeds profile rounding envelope")
    return {
        "expected_length_mm": math.dist(*expected_points_mm),
        "length_mm": math.dist(*actual) * unit,
        "endpoint_error_mm": error,
        "endpoint_tolerance_mm": tolerance * unit,
        "length_tolerance_mm": 2 * tolerance * unit,
        "physical_measurement_status": "pending",
    }
