"""Review regressions beyond the worker's original protected gate."""

import pytest

from imposition.guide_marks import vertex_mark_segments


class ListSubclass(list):
    pass


@pytest.mark.parametrize(
    "segments",
    [
        ListSubclass([[(0, 0), (1, 0)]]),
        [ListSubclass([(0, 0), (1, 0)])],
        [[ListSubclass([0, 0]), (1, 0)]],
    ],
)
def test_builtin_collection_contract_rejects_subclasses(segments):
    with pytest.raises(ValueError):
        vertex_mark_segments(segments)
