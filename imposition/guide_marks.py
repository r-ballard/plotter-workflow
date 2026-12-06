"""Bounded physical guide vertex marks.

Exposes ``vertex_mark_segments(segments, length_mm=1.0)``, which replaces each
input edge with the two short guide-mark stubs at its endpoints.
"""

import math

__all__ = ["vertex_mark_segments"]

_MAX_ABS = 1000000.0


def _is_plain_number(value):
    # Reject bools and every numeric subclass by exact type identity.
    return type(value) is int or type(value) is float


def _to_finite_coord(value):
    if not _is_plain_number(value):
        raise ValueError("coordinates must be plain int/float values")
    # Bound-check on the native value first: safe for huge ints, and any
    # value beyond the bound is invalid before float conversion.
    if abs(value) > _MAX_ABS:
        raise ValueError("coordinates must satisfy abs(value) <= 1000000")
    result = float(value)
    if not math.isfinite(result):
        raise ValueError("coordinates must be finite")
    return result


def _to_endpoint(endpoint):
    if type(endpoint) not in (list, tuple):
        raise ValueError("each endpoint must be a list or tuple")
    if len(endpoint) != 2:
        raise ValueError("each endpoint must have exactly two coordinates")
    return (_to_finite_coord(endpoint[0]), _to_finite_coord(endpoint[1]))


def _to_length(value):
    if not _is_plain_number(value):
        raise ValueError("length_mm must be a plain int/float value")
    if not (0 < value <= 5):
        raise ValueError("length_mm must satisfy 0 < length_mm <= 5")
    length = float(value)
    if not math.isfinite(length):
        raise ValueError("length_mm must be finite")
    return length


def vertex_mark_segments(segments, length_mm=1.0):
    """Return two guide-mark stubs per nonzero input edge.

    The result is a flat tuple of ``(start, end)`` two-point tuples of float
    coordinate pairs: for every canonical edge A->B the stub ``(A, A+d*u)``
    comes first, followed by ``(B-d*u, B)``, where ``u`` is the unit direction
    of the edge and ``d = min(length_mm, L/2)``. The output is stable under
    input-order and endpoint-order reversal.
    """
    if type(segments) not in (list, tuple):
        raise ValueError("segments must be a list or tuple")
    if len(segments) > 8192:
        raise ValueError("at most 8192 segments are allowed")
    length = _to_length(length_mm)

    seen = set()
    edges = []
    for segment in segments:
        if type(segment) not in (list, tuple):
            raise ValueError("each segment must be a list or tuple")
        if len(segment) != 2:
            raise ValueError("each segment must have exactly two endpoints")
        point_a = _to_endpoint(segment[0])
        point_b = _to_endpoint(segment[1])
        if point_a == point_b:
            continue  # zero-length edge; ignored
        # Canonicalize: lexicographic sort of the endpoints.
        if point_b < point_a:
            point_a, point_b = point_b, point_a
        key = (point_a, point_b)
        if key in seen:
            continue  # reversed/duplicate edge
        seen.add(key)
        edges.append(key)

    edges.sort()

    marks = []
    for point_a, point_b in edges:
        dx = point_b[0] - point_a[0]
        dy = point_b[1] - point_a[1]
        span = math.hypot(dx, dy)
        stub = min(length, span / 2.0)
        ux = dx / span
        uy = dy / span
        ox = stub * ux
        oy = stub * uy
        start = (point_a[0] + ox, point_a[1] + oy)
        end = (point_b[0] - ox, point_b[1] - oy)
        # A nonzero stub whose offset vanishes at an edge endpoint under
        # floating-point rounding is unresolvable: raise rather than emit a
        # degenerate segment.
        if start == point_a or end == point_b:
            raise ValueError("a nonzero guide mark is unresolvable at float precision")
        marks.append((point_a, start))
        marks.append((end, point_b))

    return tuple(marks)
