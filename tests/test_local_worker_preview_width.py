"""Physical preview math is independent of transport and pen plans."""

import runpy
from pathlib import Path


def test_physical_preview_width_contract():
    root = Path(__file__).resolve().parents[1]
    check = runpy.run_path(
        str(root / "tests/local_worker_contracts/plotter-width/check.py")
    )["check"]
    check(root / "examples/local_worker/preview_width.py")
