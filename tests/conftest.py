# SPDX-License-Identifier: MIT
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


# Candidacies of the live 11-26 Congreso catalog missing from the trimmed fixture:
# code -> (acronym, group). PSOE runs under regional brands that share its group '1'.
EXTRA_CONGRESO_PARTIES = {
    "6": ("VOX", "6"),
    "7": ("PP", "7"),
    "46": ("PP", "7"),
    "54": ("PSdeG-PSOE", "1"),
    "56": ("BNG", "109"),
    "68": ("PSE-EE (PSOE)", "1"),
    "133": ("EH BILDU", "133"),
}


def catalog_payload(extra=None, elec=2):
    """Fixture candidacies catalog plus the given 11-26 candidacies (code -> (acronym, group))."""
    payload = read_fixture("partidos_color_agrup")
    for election in payload["elecciones"]:
        if election["eleccion"] == elec:
            block = election["convocatoria"]["11-26"]["partidos"]
            for code, (acronym, group) in (extra or EXTRA_CONGRESO_PARTIES).items():
                block[code] = {"siglas": acronym, "nombre": f"NAME OF {acronym}", "agrupacion": group, "color": "#000"}
    return payload
