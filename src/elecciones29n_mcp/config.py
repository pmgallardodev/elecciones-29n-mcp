# SPDX-License-Identifier: MIT
"""Configuration and shared constants for the elecciones29n MCP server."""

import importlib.resources
import os
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

# ---------------------------------------------------------------------------
# MCP transport
# ---------------------------------------------------------------------------

# Transport: "stdio" or "http" (streamable-http). Overridden with the MCP_TRANSPORT env var.
MCP_TRANSPORT = os.getenv("MCP_TRANSPORT", "stdio")
# HTTP bind address and port. Overridden with the MCP_HOST / MCP_PORT env vars.
# Loopback by default: set MCP_HOST=0.0.0.0 only to expose the server on purpose
# (e.g. inside a container behind a reverse proxy).
DEFAULT_HTTP_HOST = "127.0.0.1"
HTTP_HOST = os.getenv("MCP_HOST", DEFAULT_HTTP_HOST)
HTTP_PORT_RAW = os.getenv("MCP_PORT", "8000")

# ---------------------------------------------------------------------------
# Data source (official results website of the Ministerio del Interior)
# ---------------------------------------------------------------------------

DEFAULT_BASE_URL = "https://resultados.29neleccionesgenerales.com"
# Origin of the results API. Overridden with the ELECCIONES29N_BASE_URL env var.
BASE_URL = (os.getenv("ELECCIONES29N_BASE_URL") or DEFAULT_BASE_URL).strip().rstrip("/")
# Public website shown to users in the 'source' attribution (same origin as the API).
WEB_URL = BASE_URL

# The CloudFront WAF in front of the API answers 403 to non-browser User-Agents,
# so a regular desktop browser UA is sent by default. Overridden with the
# ELECCIONES29N_USER_AGENT env var.
DEFAULT_USER_AGENT = (
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/158.0.0.0 Safari/537.36"
)
USER_AGENT = (os.getenv("ELECCIONES29N_USER_AGENT") or "").strip() or DEFAULT_USER_AGENT
USER_AGENT_ENV_VAR = "ELECCIONES29N_USER_AGENT"

# ---------------------------------------------------------------------------
# Cache lifetimes (seconds)
# ---------------------------------------------------------------------------

# Web configuration (phase, active data source, versions): the website polls it every 30 s.
CONFIG_TTL = 10
# Scope results: matches the website polling interval (config.polling.interval_MS).
SCOPE_DATA_TTL = 30
# Nomenclator (scope tree) and parties catalog: long-lived, but also invalidated
# whenever the config reports a newer version.
CATALOG_TTL = 6 * 3600

# ---------------------------------------------------------------------------
# Election constants
# ---------------------------------------------------------------------------

# Election call codes (MM-YY) used by the API.
CURRENT_CALL = "11-26"
PREVIOUS_CALL = "07-23"
ELECTION_DATE = "2026-11-29"
# From this moment (20:00 Europe/Madrid on election day, when polls close in the
# peninsula) the night count data is also probed while the website configuration
# still announces phase 0 or 1, because the configuration can lag behind the data.
# The first results are usually published from 21:00, when polls close in the Canary Islands.
COUNT_PROBE_FROM = datetime(2026, 11, 29, 19, 0, tzinfo=timezone.utc)

# scopeId of the whole country (España).
NATIONAL_SCOPE_ID = "00000000000000000000000b"


@dataclass(frozen=True)
class Chamber:
    """API identifiers of one chamber (election) of the 29N general election."""

    key: str
    name: str
    elec: int  # election code in the API ('elec' / 'electionCode')
    order: int  # presentation order in the API ('ord' / 'order')
    slug: str  # election slug used by the official website routes


CHAMBERS: dict[str, Chamber] = {
    "congreso": Chamber("congreso", "Congreso de los Diputados", elec=2, order=1, slug="congreso"),
    "senado": Chamber("senado", "Senado", elec=3, order=2, slug="senado"),
}

# Electoral phases reported by config.numeroDeFase.
PHASE_LABELS: dict[int, str] = {
    0: "constitution of polling stations",
    1: "voter turnout updates",
    2: "vote count (scrutiny)",
}
# Electoral moment of the scope data endpoints: 0 = day (phases 0-1), 1 = night (phase 2).
PHASE_MOMENT: dict[int, int] = {0: 0, 1: 0, 2: 1}
# Section of the official website that shows each phase.
PHASE_WEB_SECTION: dict[int, str] = {0: "mesas", 1: "avances", 2: "escrutinio"}

# Fallback names of the scope levels (the nomenclator 'levels' list is authoritative).
LEVEL_LABELS: dict[int, str] = {
    1: "NACIONAL",
    20: "COMUNIDAD",
    30: "PROVINCIA",
    70: "ISLA",
    90: "MUNICIPIO",
    100: "DISTRITO MUNICIPAL",
    110: "LOCAL",
    150: "MESA",
}

# ---------------------------------------------------------------------------
# Instructions
# ---------------------------------------------------------------------------

INSTRUCTIONS_FILE = "elecciones29n_mcp_instructions.md"
_FALLBACK_INSTRUCTIONS = (
    "Use the elecciones29n tools to query the official 29N election results. "
    "Never invent figures: report only what the tools return and cite the 'source'."
)


def load_instructions() -> str:
    """Loads the instruction manual shown to the MCP client.

    Tries, in order: the Markdown resource embedded in the installed package,
    the same file in the project root (local development), and finally a
    one-line fallback text.
    """
    try:
        return (
            importlib.resources.files("elecciones29n_mcp")
            .joinpath("Resources", INSTRUCTIONS_FILE)
            .read_text(encoding="utf-8")
        )
    except Exception:
        # Local development: navigate up from src/elecciones29n_mcp/ to the root /Resources.
        try:
            project_root = Path(__file__).resolve().parents[2]
            return (project_root / "Resources" / INSTRUCTIONS_FILE).read_text(encoding="utf-8")
        except Exception:
            return _FALLBACK_INSTRUCTIONS


instruction_text = load_instructions()
