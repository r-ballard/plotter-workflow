"""Live cases are optional locally; the explicit acceptance gate requires them."""

import os
from pathlib import Path

import pytest

from .support import Producer


@pytest.fixture(scope="session")
def producer(tmp_path_factory):
    root = os.environ.get("ARTWORK_PRODUCER_ROOT")
    python = os.environ.get("ARTWORK_PRODUCER_PYTHON")
    if not root and not python:
        pytest.skip("set ARTWORK_PRODUCER_ROOT and ARTWORK_PRODUCER_PYTHON for live contracts")
    if not root or not python:
        pytest.fail("both external producer settings are required")
    root, python = Path(root).resolve(), Path(python).resolve()
    if not (root / "viz_virtualserver/cli/domain_bundle.py").is_file() or not python.is_file():
        pytest.fail("external producer checkout/environment is missing")
    return Producer(root, python, tmp_path_factory.mktemp("live-artwork"))
