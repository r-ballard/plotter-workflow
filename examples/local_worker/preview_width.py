"""Compute uniform plotter preview stroke width in DU from mm."""

import math


def _plain_finite(value):
    """Return float for plain int/float, else None."""
    if type(value) is bool:
        return None
    if type(value) is int:
        try:
            return float(value)
        except OverflowError:
            return None
    if type(value) is float and math.isfinite(value):
        return value
    return None


def stroke_width_du(width_mm, source_to_mm):
    """Return stroke width in DU for a uniform SVG affine transform.

    Parameters
    ----------
    width_mm : int | float
        Positive finite plain numeric width in millimetres.
    source_to_mm : list | tuple
        Six plain finite numeric values [a, b, c, d, e, f] describing an
        SVG affine transform from DU to mm.

    Returns
    -------
    float
        Stroke width in DU (positive, finite).

    Raises
    ------
    ValueError
        On invalid inputs or non-representable results.
    """
    # --- validate width ---
    w = _plain_finite(width_mm)
    if w is None:
        raise ValueError("width_mm must be a plain finite int/float")
    if not math.isfinite(w) or w <= 0:
        raise ValueError("width_mm must be positive and finite")

    # --- validate matrix container ---
    if type(source_to_mm) not in (list, tuple):
        raise ValueError("source_to_mm must be a list or tuple")
    if len(source_to_mm) != 6:
        raise ValueError("source_to_mm must have exactly 6 elements")

    # --- validate and extract matrix values ---
    vals = []
    for v in source_to_mm:
        fv = _plain_finite(v)
        if fv is None:
            raise ValueError("matrix entries must be plain finite int/float")
        vals.append(fv)

    a, b, c, d = vals[0], vals[1], vals[2], vals[3]

    # --- compute column scales (never form sx*sy before normalizing) ---
    try:
        sx = math.hypot(a, b)
        sy = math.hypot(c, d)
    except OverflowError:
        raise ValueError("matrix values too large for scale computation")

    if not math.isfinite(sx) or not math.isfinite(sy):
        raise ValueError("column scales must be finite")
    if sx <= 0 or sy <= 0:
        raise ValueError("column scales must be positive")

    # --- require equal scales (within tolerance) ---
    if not math.isclose(sx, sy, rel_tol=1e-9, abs_tol=1e-12):
        raise ValueError("x and y column scales differ (non-uniform transform)")

    # --- check shear via normalized dot product ---
    na, nb = a / sx, b / sx
    nc, nd = c / sy, d / sy
    dot = na * nc + nb * nd
    if abs(dot) > 1e-9:
        raise ValueError("columns are not orthogonal (shear detected)")

    # --- compute result ---
    try:
        result = w / sx
    except ZeroDivisionError:
        raise ValueError("scale is zero")

    if not math.isfinite(result):
        raise ValueError("result is not finite")
    if result <= 0:
        raise ValueError("result underflowed to zero or negative")

    return float(result)
