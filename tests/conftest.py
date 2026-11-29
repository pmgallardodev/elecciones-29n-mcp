# SPDX-License-Identifier: EUPL-1.2
"""Pytest configuration: makes the package under src/ importable without installing it
and exposes the trimmed live API samples stored in tests/fixtures/."""

import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

FIXTURES_DIR = Path(__file__).resolve().parent / "fixtures"


def read_fixture(name: str):
    """Returns a fresh copy of the decoded fixture 'name' (without the .json suffix)."""
    return json.loads((FIXTURES_DIR / f"{name}.json").read_text(encoding="utf-8"))


@pytest.fixture
def load_fixture():
    """Loader of the trimmed live samples (each call returns a fresh, mutable copy)."""
    return read_fixture
