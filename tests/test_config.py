# SPDX-License-Identifier: EUPL-1.2
"""Tests of the environment configuration (each read in a fresh interpreter)."""

import os
import subprocess
import sys
from pathlib import Path

SRC = str(Path(__file__).resolve().parents[1] / "src")


def _read_config(attribute: str, **env: str) -> str:
    clean = {k: v for k, v in os.environ.items() if not k.startswith(("MCP_", "ELECCIONES29N_"))}
    clean.update(env)
    clean["PYTHONPATH"] = SRC
    code = f"import elecciones29n_mcp.config as c; print(c.{attribute})"
    return subprocess.run(
        [sys.executable, "-c", code], env=clean, capture_output=True, text=True, check=True
    ).stdout.strip()


def test_http_transport_binds_to_localhost_by_default():
    assert _read_config("HTTP_HOST") == "127.0.0.1"


def test_http_bind_address_can_be_overridden():
    assert _read_config("HTTP_HOST", MCP_HOST="0.0.0.0") == "0.0.0.0"
