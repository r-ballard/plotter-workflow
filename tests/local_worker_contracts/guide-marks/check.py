"""Protected independent geometry oracle; run inside the no-egress worker sandbox."""

import importlib.util
import math
import sys
import unittest
from pathlib import Path

path = Path(sys.argv.pop(1))
spec = importlib.util.spec_from_file_location("candidate", path)
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)
marks = module.vertex_mark_segments


class Checks(unittest.TestCase):
    def test_axis_and_diagonal(self):
        self.assertEqual(
            marks([[(0, 0), (10, 0)]]),
            (((0.0, 0.0), (1.0, 0.0)), ((9.0, 0.0), (10.0, 0.0))),
        )
        out = marks([[(0, 0), (3, 4)]], 2)
        for actual, expected in zip(out, (((0, 0), (1.2, 1.6)), ((1.8, 2.4), (3, 4)))):
            for a, b in zip(actual, expected):
                for x, y in zip(a, b):
                    self.assertAlmostEqual(x, y)

    def test_short_and_zero_edges(self):
        self.assertEqual(
            marks([[(0, 0), (0.5, 0)], [(2, 2), (2, 2)]]),
            (((0.0, 0.0), (0.25, 0.0)), ((0.25, 0.0), (0.5, 0.0))),
        )
        self.assertEqual(marks([]), ())

    def test_canonical_dedup_and_no_mutation(self):
        edges = [[[10, 0], [0, 0]], [[0, 0], [10, 0]], [[2, 2], [2, 6]]]
        before = repr(edges)
        out = marks(edges)
        self.assertEqual(out, marks([e[::-1] for e in edges[::-1]]))
        self.assertEqual(len(out), 4)
        self.assertEqual(before, repr(edges))
        self.assertIs(type(out), tuple)
        self.assertTrue(all(type(v) is float for s in out for p in s for v in p))

    def test_endpoint_containment_and_length(self):
        for a, b in [
            ((2, 3), (19, 11)),
            ((-10, 4), (1, -20)),
            ((1e6, 1e6), (999990, 999990)),
        ]:
            ends = sorted((a, b))
            out = marks([[a, b]], 0.7)
            self.assertEqual(out[0][0], tuple(map(float, ends[0])))
            self.assertEqual(out[1][1], tuple(map(float, ends[1])))
            for segment in out:
                self.assertAlmostEqual(
                    math.dist(*segment), min(0.7, math.dist(a, b) / 2), places=8
                )
                for p in segment:
                    for i in range(2):
                        self.assertLessEqual(min(a[i], b[i]) - 1e-9, p[i])
                        self.assertLessEqual(p[i], max(a[i], b[i]) + 1e-9)

    def test_validation(self):
        class N(float):
            pass

        bad = [
            None,
            "x",
            iter([]),
            [[[0, 0]]],
            [[[0, 0], [1, 2, 3]]],
            [[[True, 0], [1, 1]]],
            [[[N(0), 0], [1, 1]]],
            [[[float("nan"), 0], [1, 1]]],
            [[[0, 0], [float("inf"), 1]]],
            [[[0, 0], [1000001, 1]]],
            [[[0, 0], [10**1000, 1]]],
            [[[999999, 0], [1000000, 0]]] * 8193,
        ]
        for value in bad:
            with (
                self.subTest(value=type(value).__name__),
                self.assertRaises(ValueError),
            ):
                marks(value)
        for length in [
            True,
            None,
            "1",
            0,
            -1,
            5.1,
            float("nan"),
            float("inf"),
            10**1000,
            N(1),
        ]:
            with self.subTest(length=str(length)[:30]), self.assertRaises(ValueError):
                marks([], length)

    def test_unresolvable_stub_rejected(self):
        with self.assertRaises(ValueError):
            marks([[(999999, 0), (1000000, 0)]], 1e-300)

    def test_implementation_budget(self):
        raw = path.read_bytes()
        self.assertLessEqual(len(raw), 12000)
        self.assertLessEqual(len(raw.splitlines()), 150)


if __name__ == "__main__":
    unittest.main()
