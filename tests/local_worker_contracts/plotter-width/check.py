"""Labeled v2 numeric acceptance, followed by the immutable original gate."""

import math
import runpy
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent


def check(candidate):
    fn = runpy.run_path(str(candidate))["stroke_width_du"]
    identity = [1, 0, 0, 1, 0, 0]

    class Number(float):
        pass

    valid = [
        ("large-scale", 1, [1e200, 0, 0, 1e200, 0, 0], 1e-200),
        ("tiny-scale", 1e-200, [1e-200, 0, 0, 1e-200, 0, 0], 1.0),
        ("subnormal-scale", 5e-324, [5e-324, 0, 0, 5e-324, 0, 0], 1.0),
        ("extreme-rotation", 1, [0, 1e200, -1e200, 0, 1e308, -1e308], 1e-200),
    ]
    for name, width, matrix, expected in valid:
        try:
            actual = fn(width, matrix)
        except Exception as exc:
            raise AssertionError(
                f"{name}: valid input raised {type(exc).__name__}"
            ) from exc
        assert type(actual) is float and math.isclose(
            actual, expected, rel_tol=1e-12, abs_tol=0
        ), f"{name}: expected {expected}, got {actual!r}"
    invalid = [
        ("width-subclass", Number(0.3), identity),
        ("matrix-subclass", 0.3, [Number(1), 0, 0, 1, 0, 0]),
        ("oversized-width-int", 10**1000, identity),
        ("oversized-matrix-int", 0.3, [10**1000, 0, 0, 1, 0, 0]),
        ("result-underflow", 5e-324, [1e308, 0, 0, 1e308, 0, 0]),
        ("large-shear", 1, [1e200, 0, 6e199, 8e199, 0, 0]),
    ]
    for name, width, matrix in invalid:
        try:
            actual = fn(width, matrix)
        except ValueError:
            continue
        except Exception as exc:
            raise AssertionError(
                f"{name}: expected ValueError, got {type(exc).__name__}"
            ) from exc
        raise AssertionError(f"{name}: expected ValueError, got {actual!r}")
    runpy.run_path(str(HERE / "legacy_check.py"))["check"](candidate)
    print(
        "PASS v2: plain types, extreme scales, normalized dot, errors and v1 regressions"
    )


if __name__ == "__main__":
    check(Path(sys.argv[1]))
