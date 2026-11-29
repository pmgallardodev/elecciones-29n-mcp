# SPDX-License-Identifier: EUPL-1.2
"""Pytest configuration: makes the package under src/ importable without installing it."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
