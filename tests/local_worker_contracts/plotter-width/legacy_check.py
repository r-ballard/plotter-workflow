"""Independent deterministic acceptance; candidate loaded without owner imports."""

import math
import runpy
import sys
from pathlib import Path


def check(candidate):
    source = Path(candidate).read_bytes()
    assert len(source) <= 8192 and len(source.splitlines()) <= 120, "component budget"
    fn = runpy.run_path(str(candidate))["stroke_width_du"]
    cases = [
        ([0.5, 0, 0, 0.5, 10, 10], [0.6, 1.2, 1.8]),
        ([0, 0.5, -0.5, 0, 10, 20], [0.6, 1.2, 1.8]),
        ([-0.5, 0, 0, 0.5, 0, 0], [0.6, 1.2, 1.8]),
        ([2, 0, 0, 2, -100, 2], [0.15, 0.3, 0.45]),
        ([0.3, 0.4, -0.4, 0.3, 0, 0], [0.6, 1.2, 1.8]),
    ]
    for matrix, expected in cases:
        original = matrix[:]
        for width, value in zip([0.3, 0.6, 0.9], expected):
            result = fn(width, matrix)
            assert type(result) is float and math.isclose(result, value, rel_tol=1e-12)
            assert fn(width, tuple(matrix)) == result and fn(width, matrix) == result
        assert matrix == original, "input mutated"
    # Inside/outside the documented tolerances; second-column scale is not the divisor.
    assert math.isclose(fn(0.3, [0.5, 0, 0, 0.5 * (1 + 5e-10), 0, 0]), 0.6)
    assert math.isclose(fn(0.3, [1, 0, 5e-10, 1, 0, 0]), 0.3)
    assert math.isclose(fn(0.3, [1e-8, 0, 0, 1e-8, 0, 0]), 30000000.0)
    assert math.isclose(fn(0.3, [1e-6, 0, 0, 1e-6 + 5e-13, 0, 0]), 300000.0)
    identity = [1, 0, 0, 1, 0, 0]
    invalid = [
        (w, identity)
        for w in [True, False, "0.3", None, 0, -1, float("inf"), float("nan")]
    ]
    invalid += [
        (0.3, m)
        for m in [
            None,
            "1,0,0,1,0,0",
            [1] * 5,
            [1] * 7,
            [True, 0, 0, 1, 0, 0],
            [1, 0, 0, 1, False, 0],
            [1, 0, 0, 1, "0", 0],
            [1, 0, 0, 1, float("inf"), 0],
            [0, 0, 0, 0, 0, 0],
            [1, 0, 0, 2, 0, 0],
            [1, 0, 0.1, 1, 0, 0],
            [1e308, 1e308, 1e308, 1e308, 0, 0],
            [1, 0, 0, 1 + 2e-9, 0, 0],
            [1, 0, 2e-9, 1, 0, 0],
            [1e-6, 0, 0, 1e-6 + 2e-12, 0, 0],
            [float("nan"), 0, 0, 1, 0, 0],
        ]
    ]
    invalid += [
        (1e308, [1e-308, 0, 0, 1e-308, 0, 0]),
        (5e-324, [1e308, 0, 0, 1e308, 0, 0]),
    ]
    for width, matrix in invalid:
        try:
            fn(width, matrix)
        except ValueError:
            continue
        raise AssertionError("invalid inputs must raise ValueError")
    print("PASS: uniform transforms, units, determinism and invalid inputs")


if __name__ == "__main__":
    check(Path(sys.argv[1]))
