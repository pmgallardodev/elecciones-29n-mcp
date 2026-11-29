# SPDX-License-Identifier: MIT
"""MCP tools of the elecciones29n server.

Defines the MCP server instance, the instructions resource and the tools:
1. elecciones29n_get_status
2. elecciones29n_search_scopes
3. elecciones29n_get_scope_results
4. elecciones29n_get_winners_map
5. elecciones29n_get_party_breakdown (one candidacy in every province, Congreso)
6. elecciones29n_list_parties
7. elecciones29n_get_polling_stations
8. elecciones29n_get_tally_sheet (plus the PDF resource template elecciones29n://tally-sheet/...)
9. elecciones29n_get_elected

The server is stateless (MCP 2026-07-28): tools are chained through the
explicit 'scope_id' values that the search returns.
"""

import asyncio
import base64
import binascii
import hashlib
from contextvars import ContextVar
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Annotated, Any, Optional

import httpx
from mcp.server.caching import CacheHint
from mcp.server.mcpserver import MCPServer
from mcp.server.mcpserver.exceptions import ResourceError, ResourceNotFoundError, ToolError
from mcp.types import CallToolResult, ResourceLink, TextContent, ToolAnnotations

from . import __version__
from .cache import TTLCache
from .client import UnexpectedContentError, api_get_timed, api_get_versioned_timed, handle_api_error
from .config import (
    BASE_URL,
    CATALOG_TTL,
    CHAMBERS,
    CONFIG_TTL,
    COUNT_PROBE_FROM,
    CURRENT_CALL,
    NATIONAL_SCOPE_ID,
    PHASE_MOMENT,
    PREVIOUS_CALL,
    SCOPE_DATA_TTL,
    WEB_URL,
    Chamber,
    instruction_text,
)
from .models import (
    CIRCUNSCRIPCIONES,
    ElectedOutput,
    GetElectedInput,
    GetPartyBreakdownInput,
    GetPollingStationsInput,
    GetScopeResultsInput,
    GetTallySheetInput,
    GetWinnersMapInput,
    LevelInfo,
    ListPartiesInput,
    ListPartiesOutput,
    PartyBreakdownOutput,
    PartyFocus,
    PollingStationsOutput,
    ScopeHeader,
    ScopeMatch,
    ScopeResultsOutput,
    SearchScopesInput,
    SearchScopesOutput,
    SourceAttribution,
    StatusOutput,
    TallySheetOutput,
    UnavailableBreakdown,
    WinnersMapOutput,
)
from .utils import (
    DATA_SOURCE_LABELS,
    InvalidConfigError,
    NomenclatorIndex,
    PartyCatalog,
    build_children,
    build_constitution,
    build_count,
    build_downloads,
    build_downloads_note,
    build_party_territory,
    build_polling_stations,
    build_status_fields,
    build_elected_senators,
    build_turnout,
    build_winners,
    constituency_relation,
    is_populated_apertura,
    default_sort_order,
    map_entry_ref,
    needs_island_breakdown,
    official_scope_url,
    parse_polling_station_code,
    phase_label,
    pick,
    sort_breakdown,
    sort_children,
    sort_winners,
    tally_elected,
    tally_winners,
    to_int,
)

# ---------------------------------------------------------------------------
# API paths
# ---------------------------------------------------------------------------

CONFIG_PATH = "/backend-difu/web/getConfig"
NOMENCLATOR_PATH = "/backend-difu/nomenclator/getNomenclator"
PARTIES_PATH = "/backend-difu/nomenclator/getPartidosColorAgrup"
_SCOPE_DATA = "/backend-difu/scope/data"


def scope_data_path(scope_id: str, chamber: Chamber, moment: int, level: Optional[int] = None) -> str:
    """Path of the scope data of one territory, with an optional children map level."""
    base = f"{_SCOPE_DATA}/getScopeData/{scope_id}/{chamber.order}/{chamber.elec}/{moment}"
    return f"{base}/0" if level is None else f"{base}/1/{level}"


def local_polling_stations_path(scope_id: str, chamber: Chamber) -> str:
    """Path of the polling stations (mesas) of a polling place (local)."""
    return f"{_SCOPE_DATA}/getScopesLocalMesa/{scope_id}/{chamber.elec}"


def tally_sheet_path(mesa_code: str, chamber: Chamber) -> str:
    """Path of the tally sheet image of a polling station (identified by its code, not a scopeId)."""
    return f"{_SCOPE_DATA}/getImagen/{mesa_code}/{chamber.elec}"


def home_path(chamber: Chamber) -> str:
    """Home payload of a chamber: España with its children and every candidacy (the website home request)."""
    return f"{_SCOPE_DATA}/getHome/{chamber.elec}"


# Children level of the Congreso home payload: the provinces (constituencies) of España.
HOME_CHILDREN_LEVEL = 30


def full_children_path(scope_id: str, chamber: Chamber, level: int) -> str:
    """Night data of a scope with every candidacy of each child.

    For the provinces of España in the Congreso it is the home payload, which the website requests
    (warm in the CDN) and which also carries the constitution and turnout updates; otherwise the
    full children route (contract name getScopeDataWithMap), which the website does not use at night.
    """
    if chamber.key == "congreso" and scope_id == NATIONAL_SCOPE_ID and level == HOME_CHILDREN_LEVEL:
        return home_path(chamber)
    return scope_data_path(scope_id, chamber, PHASE_MOMENT[2], level)


def _is_home(path: str) -> bool:
    return f"{_SCOPE_DATA}/getHome/" in path


def _as_scope_payload(payload: Any) -> Any:
    """The home payload (a scope object with 'mapa') in the {'scope', 'mapa'} shape of the scope routes."""
    if isinstance(payload, dict) and "scope" not in payload and isinstance(payload.get("escrutinio"), dict):
        return {"scope": payload, "mapa": payload.get("mapa")}
    return payload


def _is_summary_map(path: str) -> bool:
    """True for the night winners routes, which list only the top 3 candidacies of each child."""
    return "TopPartidosGanadores/" in path


def winners_path(scope_id: str, chamber: Chamber, level: Any) -> str:
    """Path of the winners map of the children of a scope (night data only)."""
    if level == CIRCUNSCRIPCIONES:
        return f"{_SCOPE_DATA}/getScopeDataCircunsTopPartidosGanadores/{scope_id}/{chamber.order}/{chamber.elec}/1/1"
    return f"{_SCOPE_DATA}/getScopeDataTopPartidosGanadores/{scope_id}/{chamber.order}/{chamber.elec}/1/1/{level}"


# ---------------------------------------------------------------------------
# Server instance
# ---------------------------------------------------------------------------

# tools/list and the resource lists never change while the server runs: clients may cache them.
_STATIC_HINT = CacheHint(ttl_ms=3_600_000, scope="public")
# resources/read also serves tally sheets, which the website may resend: keep them fresher.
_READ_HINT = CacheHint(ttl_ms=300_000, scope="public")

mcp = MCPServer(
    "elecciones29n_mcp",
    title="29N election results (Spain)",
    instructions=instruction_text,
    website_url=WEB_URL,
    version=__version__,
    cache_hints={
        "tools/list": _STATIC_HINT,
        "resources/list": _STATIC_HINT,
        "resources/templates/list": _STATIC_HINT,
        "resources/read": _READ_HINT,
    },
    # The server publishes no change notifications.
    subscriptions=False,
)


def _annotations(title: str) -> ToolAnnotations:
    return ToolAnnotations(
        title=title,
        read_only_hint=True,
        destructive_hint=False,
        idempotent_hint=True,
        open_world_hint=True,
    )


@mcp.resource(
    "elecciones29n://instructions",
    name="instructions",
    title="elecciones29n MCP user guide",
    description="How to use the elecciones29n tools: flow, identifiers, phases, attribution rules.",
    mime_type="text/markdown",
)
def get_instructions() -> str:
    """Return the instruction manual of the elecciones29n MCP server."""
    return instruction_text


# ---------------------------------------------------------------------------
# Shared loaders
# ---------------------------------------------------------------------------


class CatalogCache:
    """Search structures built from the cached nomenclator and candidacies payloads.

    They are rebuilt only when the client hands over a different payload
    (a new version announced by the config, or an expired cache entry).
    """

    def __init__(self) -> None:
        self._nomenclator: Any = None
        self._indexes: dict[str, NomenclatorIndex] = {}
        self._parties_payload: Any = None
        self._parties: Optional[PartyCatalog] = None

    def indexes(self, payload: dict) -> dict[str, NomenclatorIndex]:
        if payload is not self._nomenclator:
            self._nomenclator = payload
            self._indexes = {key: NomenclatorIndex(payload, chamber.elec) for key, chamber in CHAMBERS.items()}
        return self._indexes

    def parties(self, payload: dict) -> PartyCatalog:
        if payload is not self._parties_payload or self._parties is None:
            self._parties_payload = payload
            self._parties = PartyCatalog(payload)
        return self._parties


CATALOGS = CatalogCache()


# Upstream reads of the current tool call: API path -> retrieval time (epoch seconds).
# Each tool call runs in its own context, so concurrent calls never share it.
_READS: ContextVar[Optional[dict[str, float]]] = ContextVar("elecciones29n_reads", default=None)


def _begin_reads() -> None:
    """Starts recording the upstream reads of a tool call."""
    _READS.set({})


def _record_read(path: str, fetched_at: float) -> None:
    reads = _READS.get()
    if reads is None:
        reads = {}
        _READS.set(reads)
    reads[path] = min(fetched_at, reads.get(path, fetched_at))


async def _fetch(path: str, ttl: float) -> Any:
    """GET through the shared client, turning failures into actionable tool errors."""
    try:
        payload, fetched_at = await api_get_timed(path, ttl=ttl)
    except ToolError:
        raise
    except Exception as e:
        raise ToolError(handle_api_error(e)) from e
    _record_read(path, fetched_at)
    return payload


async def _fetch_versioned(path: str, version_key: str, expected_version: Any) -> Any:
    try:
        payload, fetched_at = await api_get_versioned_timed(path, CATALOG_TTL, version_key, expected_version)
    except ToolError:
        raise
    except Exception as e:
        raise ToolError(handle_api_error(e)) from e
    _record_read(path, fetched_at)
    return payload


async def _load_config() -> dict:
    """Web configuration, validated: the phase and data source decide which data is read."""
    config = await _fetch(CONFIG_PATH, CONFIG_TTL)
    if not isinstance(config, dict) or not config:
        raise ToolError("The results website returned an empty configuration. Please try again in a moment.")
    try:
        build_status_fields(config)
    except InvalidConfigError as e:
        raise ToolError(
            f"The results website returned an incomplete configuration ({e}). This is usually a "
            "transient publication glitch: call the tool again in about 10 seconds. Do not assume a phase."
        ) from e
    return config


async def _load_indexes(config: dict) -> dict[str, NomenclatorIndex]:
    payload = await _fetch_versioned(NOMENCLATOR_PATH, "ver", config.get("versionNomenclator"))
    if not isinstance(payload, dict):
        raise ToolError("The results website returned an empty nomenclator. Please try again in a moment.")
    return CATALOGS.indexes(payload)


async def _load_parties(config: dict) -> PartyCatalog:
    payload = await _fetch_versioned(PARTIES_PATH, "version", config.get("versionPartidosColor"))
    if not isinstance(payload, dict):
        raise ToolError("The results website returned an empty candidacies catalog. Please try again in a moment.")
    return CATALOGS.parties(payload)


def _scope_ttl(config: dict) -> float:
    """Scope data lifetime: the website polling interval, or SCOPE_DATA_TTL."""
    interval_ms = to_int((config.get("polling") or {}).get("interval_MS"))
    return max(5.0, interval_ms / 1000) if interval_ms else SCOPE_DATA_TTL


def _resolve_source(choice: str, status: dict) -> str:
    return status["active_data_source"] if choice == "auto" else choice


def _utcnow() -> datetime:
    """Current UTC time (a function so tests can pin the clock)."""
    return datetime.now(timezone.utc)


def _night_probe_due(phase: int) -> bool:
    """True when the night count must be probed although the config announces phase 0/1."""
    return phase in (0, 1) and _utcnow() >= COUNT_PROBE_FROM


async def _probe(path: str, ttl: float) -> Any:
    """Best-effort read (through the same cache) of night data: None if it cannot be read."""
    try:
        return await _fetch(path, ttl)
    except ToolError:
        return None


def _phase_lag_note(status: dict) -> str:
    return (
        f"The website configuration still announces phase {status['phase']} ({status['phase_label']}), "
        "but the selected data source already publishes count figures: they are reported here. "
        "Call 'elecciones29n_get_status' again shortly; the configuration usually catches up."
    )


COUNT_TIMING = (
    "Votes are counted after polls close: the first results are usually published from 21:00 "
    "peninsular time, when polls close in the Canary Islands."
)


def _iso(epoch: float) -> str:
    return datetime.fromtimestamp(epoch, timezone.utc).isoformat(timespec="seconds")


def _fetched_at(paths: list[str]) -> str:
    """Oldest retrieval time of the given API paths (the call time if none was read)."""
    reads = _READS.get() or {}
    times = [reads[p] for p in paths if p in reads]
    return _iso(min(times)) if times else datetime.now(timezone.utc).isoformat(timespec="seconds")


def _source(
    official_url: str,
    paths: list[str],
    phase: Optional[int] = None,
    chamber: Optional[str] = None,
    data_source: Optional[str] = None,
) -> SourceAttribution:
    return SourceAttribution(
        website=WEB_URL,
        official_url=official_url,
        api_endpoints=[f"{BASE_URL}{p}" for p in paths],
        chamber=chamber,
        call=CURRENT_CALL,
        data_source=data_source,
        phase=phase,
        phase_label=phase_label(phase) if phase is not None else None,
        fetched_at=_fetched_at(paths),
    )


def _official_url(phase: int, chamber: str, scope_id: Optional[str], indexes: dict[str, NomenclatorIndex]) -> str:
    """Official website page of a scope (phases 0-1 are published under the Congreso).

    The website has no page per polling place (level 110): their page is the one of the
    municipality that holds them.
    """
    route_chamber = "congreso" if phase in (0, 1) else chamber
    route_index = indexes[route_chamber]
    node = route_index.get(scope_id) if scope_id else None
    if node is not None and to_int(node.get("l")) == LOCAL_LEVEL:
        municipality = _municipality_of(route_index, node)
        scope_id = str(municipality["c"]) if municipality is not None else None
    index = route_index.index_of(scope_id) if scope_id else None
    return official_scope_url(WEB_URL, phase, CHAMBERS[route_chamber].slug, index)


def _municipality_of(index: NomenclatorIndex, node: dict) -> Optional[dict]:
    """Municipality (level 90) that holds a scope, or None."""
    return next((p for p in index.parents(node) if to_int(p.get("l")) == MUNICIPALITY_LEVEL), None)


def _local_results_unpublished(index: NomenclatorIndex, node: dict) -> ToolError:
    """Error for the results of a polling place, which the website does not publish (HTTP 403)."""
    municipality = _municipality_of(index, node)
    where = (
        f"'elecciones29n_get_scope_results' with the scope_id of its municipality '{municipality.get('n')}' "
        f"({municipality.get('c')})"
        if municipality is not None
        else "'elecciones29n_get_scope_results' with the scope_id of its municipality (see 'parents')"
    )
    return ToolError(
        f"The official website does not publish results per polling place: its API answers 403 for "
        f"'{node.get('n')}' (level 110), even to the website itself, so changing the User-Agent does not "
        f"help. Call 'elecciones29n_get_polling_stations' for its polling stations and "
        f"'elecciones29n_get_tally_sheet' for their tally sheets, and {where} for results."
    )


def _is_not_published(error: Optional[BaseException]) -> bool:
    """True for the answer the website gives to data it has not published yet (404).

    A successful answer that is not JSON (an HTML page) is not treated as "not published":
    it can be a firewall challenge or a maintenance page, see '_web_page_error'.
    """
    return isinstance(error, httpx.HTTPStatusError) and error.response.status_code == 404


def _web_page_error(error: Optional[BaseException], what: str) -> Optional[ToolError]:
    """Distinct error for a successful answer with a web page instead of data, else None."""
    if not isinstance(error, UnexpectedContentError):
        return None
    return ToolError(
        f"The results website answered the request for {what} with a web page "
        f"({error.content_type or 'unknown content type'}) instead of data. It may be a firewall "
        "challenge, a maintenance page or a route that is not served yet: this does not prove the data "
        "is unpublished. Try again in a few minutes and do not report the data as missing."
    )


def _unexpected_shape(what: str) -> ToolError:
    return ToolError(
        f"The results website returned {what} with an unexpected structure (no list of territories). "
        "This is not an empty result: try again in a moment, and check the phase with "
        "'elecciones29n_get_status'."
    )


def _scope_node(index: NomenclatorIndex, scope_id: str, chamber: str) -> dict:
    node = index.get(scope_id)
    if node is None:
        raise ToolError(
            f"Unknown scope_id '{scope_id}' for the {CHAMBERS[chamber].name}. Call "
            "'elecciones29n_search_scopes' with the territory name (and the same chamber) and use one "
            "of the scope_id values it returns."
        )
    return node


def _levels_text(index: NomenclatorIndex, levels: list[int]) -> str:
    return ", ".join(f"{lvl} ({index.level_label(lvl)})" for lvl in levels)


def _validate_child_level(index: NomenclatorIndex, node: dict, level: int, extra: str = "") -> None:
    valid = index.child_levels(node)
    if level in valid:
        return
    name = node.get("n")
    if valid:
        raise ToolError(
            f"Level {level} ({index.level_label(level)}) is not available as children of '{name}'. "
            f"Valid values: {_levels_text(index, valid)}{extra}."
        )
    hint = " For the Senado, level='circunscripciones' on España lists every Senate constituency." if extra else ""
    raise ToolError(
        f"'{name}' has no child levels that can be broken down. Search the smaller territories "
        f"directly with 'elecciones29n_search_scopes'.{hint}"
    )


async def _party_focus(config: dict, chamber: Chamber, query: Optional[str]) -> Optional[PartyFocus]:
    """Candidacy group requested with 'party', resolved before any scope data is read."""
    if query is None:
        return None
    parties = await _load_parties(config)
    try:
        return parties.resolve_group(chamber.elec, CURRENT_CALL, query)
    except LookupError as e:
        raise ToolError(str(e)) from e


def _sorted(rows: list, sorter, sort_by: Optional[str], order: Optional[str]) -> list:
    """Rows ordered by 'sort_by' (unchanged without it); a key no row carries is a clear error."""
    if sort_by is None:
        return rows
    try:
        return sorter(rows, sort_by, order)
    except ValueError as e:
        raise ToolError(f"{e} Choose another sort key, or call again once it is published.") from e


def _party_note(focus: Optional[PartyFocus], where: str, summary_map: bool) -> Optional[str]:
    """Guidance for the 'party_result' of every territory."""
    if focus is None:
        return None
    label = focus.acronym or focus.code
    note = f"'party_result' of each {where} gives the figures of {label} (codes {', '.join(focus.codes)}) there"
    if summary_map:
        note += (
            "; the night summary map lists only the top 3 candidacies of each territory, so null means "
            f"{label} is not among them (or has no figures yet), not zero votes"
        )
    return note + "."


# ---------------------------------------------------------------------------
# Tool 1: status (getConfig)
# ---------------------------------------------------------------------------


@mcp.tool(
    name="elecciones29n_get_status",
    title="Get 29N results publication status",
    annotations=_annotations("Get 29N results publication status"),
)
async def elecciones29n_get_status() -> StatusOutput:
    """
    Use this tool FIRST for any question about Spain's general election of 29 November 2026
    (29N): turnout, polling stations, votes, seats, winners, elected senators. It tells you what
    the Ministerio del Interior has published so far. Never answer such questions from memory.

    WHEN TO USE IT:
    At the start of every conversation about 29N results, and again later to know whether new
    data (a new turnout update, the start of the count, definitive results) is available.

    INPUT PARAMETERS (What it receives):
    None.

    WHAT IT RETURNS:
    - phase / phase_label: 0 constitution of polling stations, 1 voter turnout updates,
      2 vote count (scrutiny). Party votes and seats exist only in phase 2.
    - turnout_update: turnout update announced by the website configuration (1 = 14:00,
      2 = 18:00). It is only indicative: it can lag behind the published data. The latest
      turnout to report is 'turnout.latest_published' of 'elecciones29n_get_scope_results'.
    - active_data_source: 'pro' (provisional, election night) or 'def' (definitive).
    - is_open, polling_active, polling_interval_seconds: publication state of the website.
    - alert: official alert message in Spanish, if one is active. Relay it to the user.
    - downloads: official download files once the website publishes them (empty until then):
      group ('resultados' = 'Resultados de mesa', the official per-polling-station results
      files; 'dossier'; 'electron' = results app), title, chamber, data_source ('pro'/'def'),
      constituency_code (per-constituency files), format and url.
    - downloads_note: 'not published yet' when there are no downloads, else the website's notice.
    - versions: data versions announced by the website.
    - next_step: what to call next.
    - source: attribution (official website, URL, phase, fetch time). Always cite it.

    OPERATING NOTES:
    - The figures change during election night: re-check the status before reporting a final result.
    - The download files are for the user to open; these tools do not read their contents.
    - Then use 'elecciones29n_search_scopes' to find the territory the user asks about."""
    _begin_reads()
    config = await _load_config()
    fields = build_status_fields(config)
    phase = fields["phase"]
    source_label = DATA_SOURCE_LABELS[fields["active_data_source"]]
    if phase == 0:
        step = (
            "Polling stations are being constituted: there are no turnout figures or votes yet. "
            "Find the territory with 'elecciones29n_search_scopes', then call "
            "'elecciones29n_get_scope_results' to report how many polling stations opened."
        )
    elif phase == 1:
        step = (
            f"The website configuration announces turnout update {fields['turnout_update']}, but this "
            "number can lag behind the published data. Find the territory with "
            "'elecciones29n_search_scopes', then call 'elecciones29n_get_scope_results' and report the "
            "turnout of 'turnout.latest_published' (with the 2023 comparison). "
            f"{COUNT_TIMING} Do not report party results unless 'elecciones29n_get_scope_results' "
            "returns 'count_published': true (the configuration can lag behind the count)."
        )
    else:
        step = (
            f"The vote count is published ({source_label} data). Find the territory with "
            "'elecciones29n_search_scopes', then call 'elecciones29n_get_scope_results' for votes and "
            "seats, or 'elecciones29n_get_winners_map' for the winner of every child territory. Always "
            "state the percentage counted."
        )
    if fields["alert"]:
        step = f"Relay the official alert to the user. {step}"
    downloads = build_downloads(config.get("downloads"), WEB_URL)
    if any(f.group == "resultados" for f in downloads):
        step = (
            f"{step} The 'Resultados de mesa' files in 'downloads' (group 'resultados') are the "
            "official per-polling-station results files: give the user their URLs when they ask for "
            "polling-station detail or the raw results files."
        )
    return StatusOutput(
        **fields,
        downloads=downloads,
        downloads_note=build_downloads_note(config.get("downloads"), downloads),
        next_step=step,
        source=_source(
            official_scope_url(WEB_URL, phase, CHAMBERS["congreso"].slug, None),
            [CONFIG_PATH],
            phase=phase,
            data_source=fields["active_data_source"],
        ),
    )


# ---------------------------------------------------------------------------
# Tool 2: scope search (getNomenclator)
# ---------------------------------------------------------------------------


@mcp.tool(
    name="elecciones29n_search_scopes",
    title="Search 29N territories",
    annotations=_annotations("Search 29N territories"),
)
async def elecciones29n_search_scopes(params: SearchScopesInput) -> SearchScopesOutput:
    """
    Use this tool to find the territory (scope) the user asks about: the whole country (España),
    an autonomous community, a province, an island, a municipality, a municipal district or a
    polling place. Every other results tool needs the 'scope_id' it returns.

    WHEN TO USE IT:
    After 'elecciones29n_get_status', whenever the user names a place, and to disambiguate
    homonyms (e.g. Madrid the community, the province and the city).

    INPUT PARAMETERS (What it receives):
    - params.queries (list[str], 1-15 terms): names or official territory codes, searched in ONE call. Include
      alternative spellings and official names (e.g. ['Alicante', 'Alacant'], ['Gerona', 'Girona']).
      Matching ignores accents, case, articles and word order. Numeric terms match official territory codes.
    - params.chamber ('congreso' default | 'senado'): the scope tree of that chamber.
    - params.level (optional, number or name): 1 nacional, 20 comunidad, 30 provincia, 70 isla,
      90 municipio, 100 distrito, 110 local.
    - params.parent_scope_id (optional): only the territories directly below that scope. With a
      municipality's scope_id and level 110 it lists its polling places; 'queries' may then be
      omitted. Polling places hang from municipalities, not from municipal districts.
    - params.limit (1-100, default 20).

    WHAT IT RETURNS:
    - scopes: matches ordered by exactness and level. Each has 'scope_id' (pass it to the other
      tools), 'code' (official territory code), 'name', 'level'/'level_label', 'parents' (enclosing territories
      from the country down), 'child_levels' (levels accepted as 'children_level' or winners map
      'level'), 'polling_places' (number of polling places of a municipality), 'is_constituency'
      (electoral constituency of the chamber), 'matched_queries' and 'official_url'.
    - total_matches / truncated: refine the terms or add 'level' when truncated.
    - next_step and source.

    OPERATING NOTES:
    - Read 'parents' to pick the right homonym; ask the user if it is still ambiguous.
    - Polling places (level 110 'local') feed 'elecciones29n_get_polling_stations'.
      The website publishes no results and no page per polling place ('official_url' is null).
    - Never build a scope_id yourself."""
    _begin_reads()
    config = await _load_config()
    phase = build_status_fields(config)["phase"]
    indexes = await _load_indexes(config)
    index = indexes[params.chamber]
    if not len(index):
        raise ToolError("The nomenclator has no territories for this chamber yet. Please try again in a moment.")
    parent = None
    if params.parent_scope_id is not None:
        parent = index.get(params.parent_scope_id)
        if parent is None:
            raise ToolError(
                f"The parent_scope_id '{params.parent_scope_id}' is not a territory of the {params.chamber} "
                "nomenclator. Use a scope_id returned by 'elecciones29n_search_scopes'."
            )
    results, total = index.search(params.queries, level=params.level, limit=params.limit, parent=parent)
    scopes = [
        ScopeMatch(
            scope_id=str(node["c"]),
            code=node.get("co"),
            name=str(node.get("n") or ""),
            level=to_int(node.get("l")) or 0,
            level_label=index.level_label(node.get("l")),
            parents=[index.to_ref(p) for p in index.parents(node)],
            child_levels=[index.level_info(lvl) for lvl in index.child_levels(node)],
            polling_places=len(index.children(node, LOCAL_LEVEL)) or None,
            is_constituency=index.is_constituency(node),
            constituency_relation=constituency_relation(node.get("ic")),
            matched_queries=matched,
            official_url=(
                None
                if to_int(node.get("l")) == LOCAL_LEVEL
                else _official_url(phase, params.chamber, str(node["c"]), indexes)
            ),
        )
        for node, matched in results
    ]
    if not scopes and parent is not None:
        step = (
            f"'{parent.get('n')}' has no territories{' of that level' if params.level is not None else ''} "
            "directly below it in the nomenclator. Polling places (level 110) hang from the municipality, "
            "not from municipal districts: use the parent municipality's scope_id (see its 'parents')."
        )
    elif not scopes:
        step = (
            "No territory matched. Retry with other spellings, the official or co-official name "
            "(e.g. 'Illes Balears', 'Valencia/València', 'A Coruña') or the official territory code, and "
            "without the level filter. If nothing matches, tell the user the territory was not found."
        )
    else:
        step = (
            "Pick the scope the user means (check 'parents' for homonyms) and call "
            "'elecciones29n_get_scope_results' with its scope_id (add 'children_level' from "
            "'child_levels' to break it down), or 'elecciones29n_get_winners_map' for the winner of "
            "each child territory."
        )
        if any(scope.polling_places for scope in scopes):
            step += (
                " To list the polling places of a municipality, call 'elecciones29n_search_scopes' again "
                "with parent_scope_id=<its scope_id> and level=110 (queries are optional)."
            )
        if any(scope.level == 110 for scope in scopes):
            step += (
                " For a polling place (level 110), call 'elecciones29n_get_polling_stations' to list its "
                "polling stations."
            )
        if total > len(scopes):
            step += f" Only {len(scopes)} of {total} matches are shown: refine the terms or add 'level'."
    return SearchScopesOutput(
        chamber=params.chamber,
        queries=params.queries,
        level=params.level,
        parent_scope_id=params.parent_scope_id,
        total_matches=total,
        truncated=total > len(scopes),
        scopes=scopes,
        next_step=step,
        source=_source(
            _official_url(phase, params.chamber, None, indexes),
            [CONFIG_PATH, NOMENCLATOR_PATH],
            phase=phase,
            chamber=params.chamber,
        ),
    )


# ---------------------------------------------------------------------------
# Tool 3: scope results (getScopeData)
# ---------------------------------------------------------------------------


@mcp.tool(
    name="elecciones29n_get_scope_results",
    title="Get 29N results of a territory",
    annotations=_annotations("Get 29N results of a territory"),
)
async def elecciones29n_get_scope_results(params: GetScopeResultsInput) -> ScopeResultsOutput:
    """
    Use this tool to get the official 29N figures of ONE territory: polling stations constituted,
    turnout updates compared with 2023 and, once counting has started, votes, percentages and
    seats of every candidacy (and Senate candidates).

    WHEN TO USE IT:
    After 'elecciones29n_search_scopes' returned the scope_id of the territory the user asks about.

    INPUT PARAMETERS (What it receives):
    - params.scope_id (str, required): 24-hex scope_id from 'elecciones29n_search_scopes'.
    - params.chamber ('congreso' default | 'senado'): must match the chamber used in the search.
    - params.data_source ('auto' default | 'pro' | 'def'): provisional or definitive figures;
      'auto' uses the source the website marks as active.
    - params.children_level (optional, number or name): also summarize every child territory of
      that level. It must be one of the scope 'child_levels'.
    - params.children_limit (1-500, default 60): applied after the sort, so it keeps the top N.
    - params.children_sort_by (optional): 'name', 'turnout_pct', 'delta_turnout_pct',
      'census_counted_pct', 'total_votes', 'leader_votes_pct', 'party_votes_pct' (needs
      children_party), 'party_delta_pct' (needs children_party and children_detail='full') or
      'last_seat_votes_short' (counted Congreso provinces). Children without the
      value come last; a key no child has yet is an error that says when it is published.
    - params.children_order ('asc' | 'desc'): default 'asc' for 'name' and 'last_seat_votes_short'
      (closest last-seat races first), 'desc' otherwise.
    - params.children_party (optional): code, acronym or name words of a candidacy ('PP', 'PSOE').
      It is resolved to its group (agrupación), so regional brands count (PSOE includes PSC).
    - params.children_detail ('summary' default | 'full'): at night, 'full' reads every candidacy of
      each child with its 2023 share and change, plus census, polling stations counted and totals.
      It is several times larger: combine it with children_party and a small children_limit.
      For the Congreso provinces of España it is read from the website home payload (one request
      that also carries the constitution and turnout); for one candidacy in every province,
      'elecciones29n_get_party_breakdown' is shorter.

    WHAT IT RETURNS:
    - scope: name, official territory code, level, census, polling stations, parents and child_levels.
    - constitution: polling stations opened/suspended (absolute and %).
    - turnout: turnout updates (time, votes, %), each with 'published' and the 2023 figure at the
      same time ('previous', with deltas). 'latest_published' is the one to report.
    - count (phase 2): totals (votes, valid, blank, null, abstention, turnout), 'counted_pct',
      'seats_at_stake', 'parties' (code, acronym, name, color, votes, votes_pct, seats and the
      2023 counterpart with deltas), 'candidates' (Senado: votes and elected flag), 'previous'
      totals of 2023 and 'change_vs_previous'. 'started' is false until counting begins.
      Senado votes are cast per candidate ('votes_per_candidate' true): its 'parties' carry seats
      only (votes, votes_pct and vote deltas null, never 0) and the votes are in 'candidates'.
      'withdrawn_previous': 2023 candidacies that do not run again (Congreso). No official pairing of
      2023 and 29N Senate candidacies exists: a Senado party 'previous' is always null (not comparable,
      never a new candidacy), its 2023 candidacies come in 'previous_unpaired' (no deltas; do not call
      them withdrawn nor match them by name) and 'previous_call' is the whole 2023 Senate count as a
      separate table ('comparable' false: seats per 2023 candidacy, votes and elected flag per 2023
      candidate), as the website shows it.
      'last_seat' (Congreso provinces, as the website publishes it): 'holder' (candidacy that
      wins the last seat), 'challenger' (closest candidacy to it), 'challenger_votes_short' /
      'challenger_pct_short' (votes and points it lacks) and 'margin_level' (the website rating:
      'very_tight', 'tight' or 'comfortable'); null when not published.
    - children / children_total / children_truncated: per-child summary when 'children_level'
      was given: turnout, or count progress ('census_counted_pct' = share of the census counted,
      'polling_stations_counted_pct' = share of polling stations counted, when reported) and
      the leading party with 'leader_basis' (same decision as the winners map: official winner,
      else the leader; none on a tie or without party rows), the 2023 turnout to compare with
      ('previous_turnout_pct': same time of day on day maps, final 2023 turnout at night;
      'previous_provisional_turnout_pct'; 'delta_turnout_pct') and, for counted Congreso
      provinces, 'last_seat'. Day maps add each child's 'census' and 'polling_stations'; night
      children are percentage-only (never average them). With children_party every child carries
      'party_result' (code, acronym, rank, votes, votes_pct, seats); the night summary map lists only
      the top 3 candidacies of each child, so null there means 'not among them', not zero.
    - children_sort_by / children_order / children_party: the order applied and the resolved
      candidacy (its 'codes' are every candidacy of its group).
    - children_detail / children_warning: the detail returned. With 'full' each child adds
      'polling_stations_counted', 'totals' and 'parties' (code, acronym, votes, votes_pct, seats,
      previous_votes_pct, delta_votes_pct, delta_seats; replaced by 'party_result' with the same
      2023 fields when children_party is given). Full rows carry no website winner marker:
      'leader_basis' is 'inferred_leader' or 'tie' (two best rows sharing the most seats, the
      website rule). If the full route cannot be read the summary map is returned,
      'children_detail' is 'summary' and 'children_warning' says why.
    - website_shows_count: the website 'showEscrutinio' flag; when false the count is returned
      but 'count_published' stays false: do not present it as published.
    - next_step and source (cite it, including data_source and fetched_at = retrieval time).

    OPERATING NOTES:
    - Never report party results while 'count_published' is false or 'count.started' is false.
    - The website configuration can lag behind the data: from 20:00 on election day, in phases 0/1
      the night count is also read and returned when the selected source already shows current
      figures ('count_published' true, 'phase_note' set, 'phase' unchanged). First results are
      usually published from 21:00 peninsular time (polls close in the Canary Islands).
    - While counting, always say which percentage has been counted and that figures are provisional.
      The headline is 'count.census_counted_pct' (share of the census counted, the website
      "Totalizado"); 'counted_pct' (share of polling stations) is secondary.
    - Report figures exactly as returned; do not round seats or invent missing values.
    - During the count, constitution and turnout come from the day snapshot published under the
      Congreso (common to both chambers); the 2023 baseline is always the definitive count
      ('baseline_source'), which adds the vote from abroad (CERA) that election night leaves out:
      compare tonight's provisional figures with the 2023 provisional ones ('provisional_turnout_pct'
      and each party's 'provisional_*' fields; see 'count.cera_note').
    - Senate 'elected' is null until the selected source has started counting."""
    _begin_reads()
    config = await _load_config()
    status = build_status_fields(config)
    phase = status["phase"]
    source = _resolve_source(params.data_source, status)
    indexes = await _load_indexes(config)
    index = indexes[params.chamber]
    node = _scope_node(index, params.scope_id, params.chamber)
    if params.children_level is not None:
        _validate_child_level(index, node, params.children_level)

    chamber = CHAMBERS[params.chamber]
    focus = await _party_focus(config, chamber, params.children_party)
    ttl = _scope_ttl(config)
    fallback_path = None
    if params.children_level is not None:
        # The website reads the night data of a scope with its children from the winners route.
        night_path = winners_path(params.scope_id, chamber, params.children_level)
        if params.children_detail == "full":
            night_path, fallback_path = full_children_path(params.scope_id, chamber, params.children_level), night_path
    else:
        night_path = scope_data_path(params.scope_id, chamber, PHASE_MOMENT[2])
    parties = None
    lagging = False
    payload = None
    children_warning = None
    if _night_probe_due(phase):
        # The configuration can lag behind the count: read the night data too and use it only
        # when the selected source shows positive current count figures.
        probed, probed_path, probed_warning = await _night_read(night_path, fallback_path, ttl, best_effort=True)
        probed_scope = probed.get("scope") if isinstance(probed, dict) else None
        if isinstance(probed_scope, dict):
            parties = await _load_parties(config)
            probed_count = build_count(
                probed_scope.get("escrutinio"), probed_scope.get("escrutinioAnt"), source, parties, chamber.elec,
                probed_scope.get("flagVotaCandidato"),
            )
            shown = probed_scope.get("showEscrutinio") is not False
            if probed_count is not None and probed_count.started and shown:
                lagging = True
                payload, night_path, children_warning = probed, probed_path, probed_warning
    counting = phase == 2 or lagging
    if counting:
        path = night_path
    else:
        # Constitution and turnout (day data) are only published under the Congreso.
        path = scope_data_path(params.scope_id, CHAMBERS["congreso"], PHASE_MOMENT[phase], params.children_level)
    if payload is None:
        try:
            if counting:
                payload, path, children_warning = await _night_read(night_path, fallback_path, ttl)
            else:
                payload = await _fetch(path, ttl)
        except ToolError as e:
            forbidden = isinstance(e.__cause__, httpx.HTTPStatusError) and e.__cause__.response.status_code == 403
            if forbidden and to_int(node.get("l")) == LOCAL_LEVEL:
                raise _local_results_unpublished(index, node) from e
            raise
    scope = payload.get("scope") if isinstance(payload, dict) else None
    if not isinstance(scope, dict):
        raise ToolError(
            "The results website returned no data for this territory yet. Check the phase with "
            "'elecciones29n_get_status' and try again in a few minutes."
        )
    if parties is None:
        parties = await _load_parties(config)

    header = ScopeHeader(
        scope_id=params.scope_id,
        code=node.get("co"),
        name=str(node.get("n") or scope.get("nombre") or ""),
        level=to_int(node.get("l")) or 0,
        level_label=index.level_label(node.get("l")),
        is_constituency=index.is_constituency(node),
        polling_stations=to_int(scope.get("numMesas")),
        census=to_int(scope.get("censoINE")),
        parents=[index.to_ref(p) for p in index.parents(node)],
        child_levels=[index.level_info(lvl) for lvl in index.child_levels(node)],
    )
    paths = [path]
    day_unavailable = False
    if not counting:
        constitution = build_constitution(scope.get("apertura"), source)
        turnout = build_turnout(scope.get("avances"), source)
    else:
        # Night payloads carry no turnout ('avances' is null) and the Senado ones only
        # placeholder zeros for the constitution: read both from the Congreso day snapshot.
        # The Congreso home payload carries both, so no other request is needed.
        day_path = scope_data_path(params.scope_id, CHAMBERS["congreso"], 0)
        home_day = _is_home(path) and is_populated_apertura(scope.get("apertura")) and isinstance(
            scope.get("avances"), dict
        )
        if home_day:
            day_scope, day_error = scope, None
        else:
            day_scope, day_error = await _day_snapshot(day_path, ttl)
            if day_scope is not None:
                paths.append(day_path)
        if day_scope is not None:
            constitution = build_constitution(day_scope.get("apertura"), source)
            turnout = build_turnout(day_scope.get("avances"), source)
        else:
            day_unavailable = day_error or "no data"
            apertura = scope.get("apertura")
            constitution = build_constitution(apertura, source) if is_populated_apertura(apertura) else None
            turnout = build_turnout(scope.get("avances"), source)
    count = build_count(
        scope.get("escrutinio"), scope.get("escrutinioAnt"), source, parties, chamber.elec,
        scope.get("flagVotaCandidato"),
    )

    children = []
    children_total = None
    children_detail = None
    children_level: Optional[LevelInfo] = None
    if params.children_level is not None:
        children_level = index.level_info(params.children_level)
        if not isinstance(payload.get("mapa"), list):
            raise _unexpected_shape("the child territories of this scope")
        children_detail = "full" if counting and not _is_summary_map(path) else "summary"
        all_children = build_children(
            payload.get("mapa"), source, parties, chamber.elec, index, party_codes=focus.codes if focus else None,
            full=children_detail == "full",
        )
        all_children = _sorted(all_children, sort_children, params.children_sort_by, params.children_order)
        children_total = len(all_children)
        children = all_children[: params.children_limit]

    shows_count = scope.get("showEscrutinio") if isinstance(scope.get("showEscrutinio"), bool) else None
    count_published = bool(counting and count is not None and count.started and shows_count is not False)
    steps = []
    if lagging:
        steps.append(_phase_lag_note(status))
    if not counting and phase == 0:
        steps.append(
            "Report the constitution of polling stations ('constitution'). Turnout updates are published "
            "at 14:00 and 18:00: call 'elecciones29n_get_status' later."
        )
    elif not counting and phase == 1:
        latest = turnout.latest_published if turnout else None
        if latest is not None:
            previous = latest.previous
            comparison = (
                f" ({previous.turnout_pct}% at the same time in {PREVIOUS_CALL})"
                if previous and previous.turnout_pct is not None else ""
            )
            steps.append(f"Report the turnout of {latest.turnout_pct}% at {latest.time}{comparison}.")
        else:
            steps.append("No turnout update has been published yet for this territory.")
        steps.append(f"{COUNT_TIMING} The count is not published yet: do not report party results yet.")
    elif count is not None and count.started and shows_count is False:
        steps.append(
            "The official website does not display the count of this territory (showEscrutinio=false): "
            "do not present these figures as published results. Call this tool again later."
        )
    elif count is None or not count.started:
        steps.append(
            "The vote count has not started yet for this territory: do not report party results. "
            "Call this tool again in a few minutes."
        )
    else:
        if count.census_counted_pct is not None:
            # The website headline ("Totalizado") is the share of the census counted.
            stations = (
                f" ({count.counted_pct}% of polling stations, secondary)" if count.counted_pct is not None else ""
            )
            progress = (
                f"{count.census_counted_pct}% of the census counted{stations}. Give the census share "
                "('census_counted_pct') as the headline percentage counted, as the website does."
            )
        else:
            progress = f"{count.counted_pct}% of polling stations counted."
        if count.votes_per_candidate:
            steps.append(
                f"{progress} Senate votes are cast per candidate: report seats from 'count.parties' (their "
                "votes are null, not zero) and votes from 'count.candidates', as "
                f"{DATA_SOURCE_LABELS[source]} results, stating the percentage counted."
            )
        else:
            steps.append(
                f"{progress} Report votes, percentages and seats from 'count.parties' as "
                f"{DATA_SOURCE_LABELS[source]} results, stating the percentage counted."
            )
        if count.candidates:
            steps.append("'count.candidates' lists Senate candidates; elected=true marks the elected senators.")
        if count.previous_call is not None:
            steps.append(
                f"The {count.previous_call.call} Senate results are a separate table ('count.previous_call', "
                "not comparable): no official pairing with the 29N candidacies exists, so give no change per "
                "candidacy and never call a candidacy new because its 'previous' is null."
            )
    if params.children_level is not None:
        if children_warning:
            steps.append(children_warning)
        elif children_detail == "full" and focus is None:
            steps.append(
                "Each child lists every candidacy ('parties') with its 2023 share and change: pass children_party "
                "to keep one candidacy and a small children_limit to keep the answer short."
            )
        steps.append("Use the scope_id of any child to drill down.")
        party_note = _party_note(focus, "child", summary_map=counting and _is_summary_map(path))
        if party_note:
            steps.append(party_note)
        if params.children_sort_by is not None:
            sort_order = params.children_order or default_sort_order(params.children_sort_by)
            steps.append(
                f"Children are sorted by '{params.children_sort_by}' ({sort_order}); children without that value "
                "come last."
            )
        if children_total and children_total > len(children):
            steps.append(f"Only {len(children)} of {children_total} children are shown: raise children_limit.")
    elif header.child_levels:
        steps.append(
            "To break it down, pass children_level (one of "
            f"{_levels_text(index, index.child_levels(node))}) or call 'elecciones29n_get_winners_map'."
        )
    if params.chamber == "senado" and not counting:
        steps.append("Polling stations and turnout are common to both chambers and are published under the Congreso.")
    if day_unavailable:
        steps.append(
            f"The election-day turnout snapshot could not be read now ({day_unavailable}): report no "
            "turnout updates and call this tool again later for them."
        )

    return ScopeResultsOutput(
        chamber=params.chamber,
        phase=phase,
        phase_label=status["phase_label"],
        data_source=source,
        scope=header,
        constitution=constitution,
        turnout=turnout,
        count=count,
        children_level=children_level,
        children_total=children_total,
        children_truncated=bool(children_total and children_total > len(children)),
        children_sort_by=params.children_sort_by,
        children_order=(
            params.children_order or default_sort_order(params.children_sort_by)
            if params.children_sort_by is not None else None
        ),
        children_party=focus,
        children_detail=children_detail,
        children_warning=children_warning,
        children=children,
        count_published=count_published,
        website_shows_count=shows_count,
        phase_note=_phase_lag_note(status) if lagging else None,
        next_step=" ".join(steps),
        source=_source(
            _official_url(2 if counting else phase, params.chamber, params.scope_id, indexes),
            paths,
            phase=phase,
            chamber=params.chamber,
            data_source=source,
        ),
    )


def _failure_class(error: ToolError) -> str:
    """Short class of a tool error (e.g. "Error 403", "Network error (ConnectError)")."""
    return str(error).split(":", 1)[0].strip()[:80] or type(error).__name__


async def _night_read(
    path: str, fallback: Optional[str], ttl: float, best_effort: bool = False
) -> tuple[Any, str, Optional[str]]:
    """(payload, path read, warning) of the night data, falling back from the full children route.

    The website itself never reads the full children route at night, so it may be refused or
    slow under load: on any failure the summary map ('fallback') is read instead and the
    warning says so. With 'best_effort' a failure of the last route gives a None payload.
    """
    warning = None
    if fallback is not None:
        try:
            payload = await _fetch(path, ttl)
            return (_as_scope_payload(payload) if _is_home(path) else payload), path, None
        except ToolError as e:
            warning = (
                f"The full children data could not be read now ({_failure_class(e)}): the summary map is returned "
                "instead (top 3 candidacies per child, no 2023 party figures). Try children_detail='full' again "
                "in a few minutes."
            )
            path = fallback
    if best_effort:
        return await _probe(path, ttl), path, warning
    return await _fetch(path, ttl), path, warning


async def _day_snapshot(day_path: str, ttl: float) -> tuple[Optional[dict], Optional[str]]:
    """(scope of the Congreso day data, None) or (None, short reason) if it cannot be read."""
    try:
        payload = await _fetch(day_path, ttl)
    except ToolError as e:
        # Keep the failure class (e.g. "Error 403", "Error 503", "Network error (ConnectError)").
        return None, _failure_class(e)
    scope = payload.get("scope") if isinstance(payload, dict) else None
    if not isinstance(scope, dict):
        return None, "no scope in the answer"
    return scope, None


# ---------------------------------------------------------------------------
# Tool 4: winners map (getScopeDataTopPartidosGanadores)
# ---------------------------------------------------------------------------


@mcp.tool(
    name="elecciones29n_get_winners_map",
    title="Get 29N winners by territory",
    annotations=_annotations("Get 29N winners by territory"),
)
async def elecciones29n_get_winners_map(params: GetWinnersMapInput) -> WinnersMapOutput:
    """
    Use this tool to know which candidacy won (or leads) in EVERY child territory of a scope:
    e.g. the winner in each province of Spain, or in each municipality of a province, with the
    seats it obtained there and how much has been counted.

    WHEN TO USE IT:
    During or after the vote count (phase 2), for questions like "who won in each province",
    "how many provinces did X win", or to draw a winners map.

    INPUT PARAMETERS (What it receives):
    - params.scope_id (str, required): parent territory from 'elecciones29n_search_scopes'
      (España is '00000000000000000000000b').
    - params.chamber ('congreso' default | 'senado').
    - params.level (number or name, required): level of the children, one of the scope
      'child_levels' (e.g. 30 'provincia' for España). For the Senado, 'circunscripciones' returns
      every Senate constituency (provinces and islands); it is only offered on España.
    - params.data_source ('auto' default | 'pro' | 'def').
    - params.limit (1-1000, default 200): applied after the sort (top N); 'tally' counts all.
    - params.sort_by (optional): 'name', 'census_counted_pct', 'turnout_pct', 'winner_votes_pct',
      'winner_seats', 'party_votes_pct' (needs party) or 'last_seat_votes_short'.
    - params.order ('asc' | 'desc'): default 'asc' for 'name' and 'last_seat_votes_short'.
    - params.party (optional): candidacy to follow in every territory ('party_result'), resolved
      to its group (agrupación) like in 'elecciones29n_get_scope_results'.

    WHAT IT RETURNS:
    - territories: per child: scope_id, code, name, 'count_started', 'winner_basis' ('official'
      winner marked by the website, 'inferred_leader' computed from seats then votes, 'tie' when
      the website marks a tie by seats (placeholder winner '0', 'numParEmpatadosCargos' >= 2) or the
      two best rows are equal, 'no_party_data' when counting started without candidacy rows, or
      'not_started'), 'winner' (code, acronym, name, color, votes, votes_pct, seats; null while
      not started or tied; for the Senado votes and votes_pct are null, as its votes are cast per
      candidate), 'official_winner', 'inferred_leader', 'winner_seats',
      'seats_at_stake', 'census_counted_pct', 'turnout_pct', the reported ties and 'last_seat'
      (counted Congreso provinces: holder, challenger, votes/points short and 'margin_level') and,
      with 'party', 'party_result' (null when the party is not among the top 3 of the territory).
    - tally: territories won and seats per candidacy, most territories first (ties excluded).
    - count_started, total, truncated, next_step and source.

    OPERATING NOTES:
    - Before the count is published it returns no territories and explains why: winners do not
      exist until votes are counted. Never infer winners from turnout. From 20:00 on election day
      the night map is also read in phases 0/1, and returned when the selected source already shows
      counted territories ('count_published' true, 'phase_note' set, 'phase' unchanged).
    - Seats in 'tally' are the seats won by each territory's winner only, not each party's total:
      use 'elecciones29n_get_scope_results' on the parent scope for national seat totals."""
    _begin_reads()
    config = await _load_config()
    status = build_status_fields(config)
    phase = status["phase"]
    source = _resolve_source(params.data_source, status)
    indexes = await _load_indexes(config)
    index = indexes[params.chamber]
    node = _scope_node(index, params.scope_id, params.chamber)
    chamber = CHAMBERS[params.chamber]

    if params.level == CIRCUNSCRIPCIONES:
        if params.chamber != "senado":
            raise ToolError(
                "level='circunscripciones' is only available for the Senado. For the Congreso the "
                "constituencies are the provinces (plus Ceuta and Melilla): use level=30 on España."
            )
        if to_int(node.get("l")) != 1:
            # The official website only offers the Senate constituencies view on the national scope.
            valid = index.child_levels(node)
            alternative = f" For '{node.get('n')}' use one of: {_levels_text(index, valid)}." if valid else ""
            raise ToolError(
                "level='circunscripciones' is only offered on España (scope_id "
                f"'{NATIONAL_SCOPE_ID}') for the Senado.{alternative}"
            )
        level_label = "CIRCUNSCRIPCIONES"
    else:
        extra = ", or 'circunscripciones' (Senate constituencies)" if params.chamber == "senado" else ""
        _validate_child_level(index, node, params.level, extra)
        level_label = index.level_label(params.level)

    focus = await _party_focus(config, chamber, params.party)
    scope_ref = index.to_ref(node)
    path = winners_path(params.scope_id, chamber, params.level)
    payload = None
    if phase == 2:
        payload = await _fetch(path, _scope_ttl(config))
    elif _night_probe_due(phase):
        # The configuration can lag behind the count: probe the night map (best effort).
        payload = await _probe(path, _scope_ttl(config))
    entries = []
    parties = None
    mapa = payload.get("mapa") if isinstance(payload, dict) else None
    if phase == 2 and not isinstance(mapa, list):
        raise _unexpected_shape("the winners map")
    if isinstance(mapa, list):
        parties = await _load_parties(config)
        entries = build_winners(mapa, source, parties, chamber.elec, index, party_codes=focus.codes if focus else None)
    started = any(e.count_started for e in entries)
    lagging = phase != 2 and started
    official_url = _official_url(2 if phase == 2 or lagging else phase, params.chamber, params.scope_id, indexes)
    if phase != 2 and not lagging:
        return WinnersMapOutput(
            chamber=params.chamber,
            phase=phase,
            phase_label=status["phase_label"],
            data_source=source,
            scope=scope_ref,
            level=params.level,
            level_label=level_label,
            count_started=False,
            total=0,
            truncated=False,
            next_step=(
                f"The vote count has not started (current phase: {status['phase_label']}). {COUNT_TIMING} "
                "Do not guess winners. Use 'elecciones29n_get_scope_results' for turnout meanwhile and "
                "call this tool or 'elecciones29n_get_status' again later."
            ),
            source=_source(
                official_url,
                [path] if payload is not None else [CONFIG_PATH],
                phase=phase,
                chamber=params.chamber,
                data_source=source,
            ),
        )

    sort_order = params.order or default_sort_order(params.sort_by) if params.sort_by is not None else None
    shown = _sorted(entries, sort_winners, params.sort_by, params.order)[: params.limit]
    if not entries:
        step = "No child territories were returned for this level. Check the scope and level and try again later."
    elif not started:
        step = (
            "Counting has not produced results for these territories yet: do not report winners. "
            "Call this tool again in a few minutes."
        )
    else:
        step = (
            f"Report each winner with its 'census_counted_pct' ({DATA_SOURCE_LABELS[source]} results) and say "
            "whether it is the official winner or only the current leader ('winner_basis'); for 'tie' and "
            "'no_party_data' (counted figures without candidacy rows yet) report no winner. 'tally' sums "
            "the territories won by each candidacy. For seat totals call 'elecciones29n_get_scope_results' "
            "on the parent scope."
        )
        party_note = _party_note(focus, "territory", summary_map=True)
        if party_note:
            step += f" {party_note}"
        if params.sort_by is not None:
            step += (
                f" Territories are sorted by '{params.sort_by}' ({sort_order}); those without that value come last."
            )
        if len(entries) > len(shown):
            step += f" Only {len(shown)} of {len(entries)} territories are shown: raise 'limit'."
        if lagging:
            step = f"{_phase_lag_note(status)} {step}"
    return WinnersMapOutput(
        chamber=params.chamber,
        phase=phase,
        phase_label=status["phase_label"],
        data_source=source,
        scope=scope_ref,
        level=params.level,
        level_label=level_label,
        count_started=started,
        total=len(entries),
        truncated=len(entries) > len(shown),
        sort_by=params.sort_by,
        order=sort_order,
        party=focus,
        territories=shown,
        tally=tally_winners(entries),
        count_published=started,
        phase_note=_phase_lag_note(status) if lagging else None,
        next_step=step,
        source=_source(official_url, [path], phase=phase, chamber=params.chamber, data_source=source),
    )


# ---------------------------------------------------------------------------
# Tool 5: party breakdown by province (getHome)
# ---------------------------------------------------------------------------


@mcp.tool(
    name="elecciones29n_get_party_breakdown",
    title="Get one 29N party in every province",
    annotations=_annotations("Get one 29N party in every province"),
)
async def elecciones29n_get_party_breakdown(params: GetPartyBreakdownInput) -> PartyBreakdownOutput:
    """
    Use this tool to get ONE candidacy's Congreso results in España and in every province (plus
    Ceuta and Melilla) at once: votes, percentage, seats, rank and the change vs 2023 in each.

    WHEN TO USE IT:
    During or after the vote count, for questions like "how is PSOE doing in each province",
    "where did Vox gain most", "in which provinces did PP win seats". It reads a single request
    (the one the website home makes), so prefer it to one 'elecciones29n_get_scope_results' call
    per province.

    INPUT PARAMETERS (What it receives):
    - params.party (str, required): code, acronym or name words ('PP', 'PSOE', 'Vox'). It is
      resolved to its group (agrupación): PSOE includes PSC, PSdeG-PSOE, PSE-EE (PSOE)...
    - params.chamber ('congreso' default): the Senado is not supported (votes per candidate).
    - params.data_source ('auto' default | 'pro' | 'def').
    - params.sort_by (optional): 'name', 'votes_pct', 'seats', 'delta_votes_pct' or
      'census_counted_pct'; params.order ('asc' | 'desc', default 'desc' except 'name').

    WHAT IT RETURNS:
    - party: the resolved candidacy and the 'codes' of its group.
    - national and territories[]: per territory 'census_counted_pct', 'seats_at_stake' and
      'result' (the brand of the group that runs there: code, acronym, votes, votes_pct, seats,
      rank, previous_votes_pct = 2023 share from the definitive count, delta_votes_pct,
      delta_seats); 'result' is null where the group has no votes or seats.
    - count_started, count_published, total, next_step and source.

    OPERATING NOTES:
    - Always state the percentage counted ('census_counted_pct') with each figure.
    - Before the count is published it returns no territories: never infer results from turnout."""
    _begin_reads()
    config = await _load_config()
    status = build_status_fields(config)
    phase = status["phase"]
    source = _resolve_source(params.data_source, status)
    if params.chamber != "congreso":
        raise ToolError(
            "The party breakdown is only available for the Congreso: the Senado publishes votes per candidate, "
            "not per party. For Senate seats per constituency call 'elecciones29n_get_scope_results' on España "
            "with chamber='senado', children_level=30 and children_party, or 'elecciones29n_get_winners_map' "
            "with level='circunscripciones'."
        )
    chamber = CHAMBERS["congreso"]
    focus = await _party_focus(config, chamber, params.party)
    indexes = await _load_indexes(config)
    index = indexes["congreso"]
    path = home_path(chamber)
    ttl = _scope_ttl(config)
    payload = None
    if phase == 2:
        payload = await _fetch(path, ttl)
    elif _night_probe_due(phase):
        # The configuration can lag behind the count: probe the home payload (best effort).
        payload = await _probe(path, ttl)
    mapa = payload.get("mapa") if isinstance(payload, dict) else None
    if phase == 2 and not isinstance(mapa, list):
        raise _unexpected_shape("the national results by province")
    national = None
    territories = []
    if isinstance(mapa, list):
        parties = await _load_parties(config)
        national = build_party_territory(payload, source, parties, chamber.elec, index, focus.codes)
        territories = [
            build_party_territory(item, source, parties, chamber.elec, index, focus.codes)
            for item in mapa if isinstance(item, dict)
        ]
    started = bool(national and national.count_started) or any(t.count_started for t in territories)
    lagging = phase != 2 and started
    shown = not (isinstance(payload, dict) and payload.get("showEscrutinio") is False)
    official_url = _official_url(2 if phase == 2 or lagging else phase, "congreso", NATIONAL_SCOPE_ID, indexes)
    common = {
        "chamber": "congreso",
        "phase": phase,
        "phase_label": status["phase_label"],
        "data_source": source,
        "party": focus,
    }
    if phase != 2 and not lagging:
        return PartyBreakdownOutput(
            **common,
            count_started=False,
            total=0,
            next_step=(
                f"The vote count has not started (current phase: {status['phase_label']}). {COUNT_TIMING} "
                "Do not guess party results; call this tool or 'elecciones29n_get_status' again later."
            ),
            source=_source(
                official_url, [path] if payload is not None else [CONFIG_PATH],
                phase=phase, chamber="congreso", data_source=source,
            ),
        )
    sort_order = params.order or default_sort_order(params.sort_by) if params.sort_by is not None else None
    territories = _sorted(territories, sort_breakdown, params.sort_by, params.order)
    label = focus.acronym or focus.code
    if not started:
        step = "Counting has not produced results yet: do not report party results. Call this tool again later."
    else:
        step = (
            f"Report {label} in each province with its 'census_counted_pct' ({DATA_SOURCE_LABELS[source]} results). "
            "'result.code' is the brand of the group that runs there; 'previous_votes_pct' is the 2023 share "
            "(definitive count) and 'delta_votes_pct' / 'delta_seats' the changes as published. A null 'result' "
            "means no candidacy of the group has votes or seats there, not zero."
        )
        if not shown:
            step = (
                "The official website does not display this count (showEscrutinio=false): do not present these "
                f"figures as published results. {step}"
            )
        if params.sort_by is not None:
            step += f" Provinces are sorted by '{params.sort_by}' ({sort_order}); those without it come last."
        if lagging:
            step = f"{_phase_lag_note(status)} {step}"
    return PartyBreakdownOutput(
        **common,
        count_started=started,
        count_published=started and shown,
        national=national,
        total=len(territories),
        sort_by=params.sort_by,
        order=sort_order,
        territories=territories,
        phase_note=_phase_lag_note(status) if lagging else None,
        next_step=step,
        source=_source(official_url, [path], phase=phase, chamber="congreso", data_source=source),
    )


# ---------------------------------------------------------------------------
# Tool 6: candidacies (getPartidosColorAgrup)
# ---------------------------------------------------------------------------


@mcp.tool(
    name="elecciones29n_list_parties",
    title="List 29N candidacies",
    annotations=_annotations("List 29N candidacies"),
)
async def elecciones29n_list_parties(params: ListPartiesInput) -> ListPartiesOutput:
    """
    Use this tool to list the candidacies (parties and coalitions) of the 29N call with their
    official name, acronym and color, or to resolve how a party appears in the results.

    WHEN TO USE IT:
    When the user asks which parties run, or uses a name/acronym you need to match with the
    'code' or 'acronym' of the results.

    INPUT PARAMETERS (What it receives):
    - params.chamber ('congreso' default | 'senado'): candidacies differ between chambers.
    - params.query (optional str): words matched against name and acronym, ignoring accents and
      case (e.g. 'psoe', 'sumar', 'compromis').

    WHAT IT RETURNS:
    - parties: code, acronym, name, color and group (agrupación) of each candidacy.
    - total, call ('11-26'), next_step and source.

    OPERATING NOTES:
    - Candidacies that run under different names in some territories share the same 'group'.
    - This catalog does not contain votes: use 'elecciones29n_get_scope_results' for results."""
    _begin_reads()
    config = await _load_config()
    phase = build_status_fields(config)["phase"]
    catalog = await _load_parties(config)
    chamber = CHAMBERS[params.chamber]
    rows = catalog.search(chamber.elec, CURRENT_CALL, params.query)
    if rows:
        step = (
            "Use these acronyms and names when presenting results; 'code' matches the 'code' of the "
            "parties in 'elecciones29n_get_scope_results'."
        )
    else:
        step = (
            f"No candidacy matched '{params.query}'. Retry with the acronym or another word of the name, "
            "or omit 'query' to list every candidacy."
        )
    return ListPartiesOutput(
        chamber=params.chamber,
        call=CURRENT_CALL,
        query=params.query,
        total=len(rows),
        parties=rows,
        next_step=step,
        source=_source(
            official_scope_url(WEB_URL, phase, chamber.slug, None),
            [CONFIG_PATH, PARTIES_PATH],
            phase=phase,
            chamber=params.chamber,
        ),
    )


# ---------------------------------------------------------------------------
# Tool 7: polling stations of a polling place (getScopesLocalMesa)
# ---------------------------------------------------------------------------

# Level of the polling places (locales) in the nomenclator.
LOCAL_LEVEL = 110
MUNICIPALITY_LEVEL = 90


@mcp.tool(
    name="elecciones29n_get_polling_stations",
    title="List 29N polling stations of a polling place",
    annotations=_annotations("List 29N polling stations of a polling place"),
)
async def elecciones29n_get_polling_stations(params: GetPollingStationsInput) -> PollingStationsOutput:
    """
    Use this tool to list the polling stations (mesas) of ONE polling place (local electoral):
    their codes, the short label the official website shows and whether each one has been
    counted. The codes are the input of 'elecciones29n_get_tally_sheet'.

    WHEN TO USE IT:
    When the user asks about a specific polling place or polling station, or wants the tally
    sheet (acta) of a polling station.

    INPUT PARAMETERS (What it receives):
    - params.scope_id (str, required): scope_id of a polling place (level 110), found with
      'elecciones29n_search_scopes' and level=110 (or 'local').
    - params.chamber ('congreso' default | 'senado').
    - params.data_source ('auto' default | 'pro' | 'def'): source of the 'scrutinized' flags.

    WHAT IT RETURNS:
    - local and parents: the polling place and its enclosing territories.
    - polling_stations: code (e.g. '2807903650A'), label ('03-650-A': district-section-letter),
      name, scope_id, municipality_code, district, section, letter and 'scrutinized'.
    - total, scrutinized_count, tally_sheets_available, next_step and source.

    OPERATING NOTES:
    - The website publishes this list late (often only after the count); until then the tool
      says it is not published yet. This endpoint is inferred from the website code and has
      not been validated live yet.
    - It contains no votes: use 'elecciones29n_get_scope_results' for results."""
    _begin_reads()
    config = await _load_config()
    status = build_status_fields(config)
    phase = status["phase"]
    source = _resolve_source(params.data_source, status)
    indexes = await _load_indexes(config)
    index = indexes[params.chamber]
    node = _scope_node(index, params.scope_id, params.chamber)
    if to_int(node.get("l")) != LOCAL_LEVEL:
        raise ToolError(
            f"'{node.get('n')}' is a {index.level_label(node.get('l'))}, not a polling place (level 110 "
            "LOCAL). Call 'elecciones29n_search_scopes' with level=110 and the name of the polling place "
            "(school, civic centre...) or of its municipality, and pass one of the scope_id values it returns."
        )
    chamber = CHAMBERS[params.chamber]
    path = local_polling_stations_path(params.scope_id, chamber)
    not_published = (
        f"The polling stations of '{node.get('n')}' are not published yet by the results website. "
        "They usually appear during or after the vote count: call 'elecciones29n_get_status' and try "
        "again later."
    )
    try:
        payload = await _fetch(path, _scope_ttl(config))
    except ToolError as e:
        if _is_not_published(e.__cause__):
            raise ToolError(not_published) from e.__cause__
        page_error = _web_page_error(e.__cause__, "these polling stations")
        if page_error is not None:
            raise page_error from e.__cause__
        raise
    if isinstance(payload, list):
        # Accept a bare list of polling stations as well as the documented {'mapa': [...]}.
        mapa = payload
    elif isinstance(payload, dict) and ("mapa" in payload or not payload):
        mapa = payload.get("mapa")
    elif payload is None:
        mapa = None
    else:
        raise ToolError(
            f"The results website returned the polling stations of '{node.get('n')}' with an unexpected "
            "structure (no 'mapa' list). This is not proof that they are unpublished: try again in a moment."
        )
    stations = build_polling_stations(mapa, source)
    if not stations:
        raise ToolError(not_published)

    available = status["scrutiny_records_available"]
    scrutinized = sum(1 for station in stations if station.scrutinized)
    unknown = sum(1 for station in stations if station.scrutinized is None)
    if available is True:
        step = (
            "Call 'elecciones29n_get_tally_sheet' with the 'code' of a scrutinized polling station to get "
            "its tally sheet (acta) as a resource."
        )
    elif available is False:
        step = (
            "Tally sheets (actas) are not published yet (the website reports scrutinyRecordsAvailable="
            "false): call 'elecciones29n_get_status' later."
        )
    else:
        step = (
            "The website configuration does not say whether tally sheets (actas) are published "
            "(scrutinyRecordsAvailable is missing): 'elecciones29n_get_tally_sheet' can be tried for a "
            "scrutinized polling station."
        )
    if unknown:
        step += (
            f" The scrutiny state of {unknown} of {len(stations)} polling stations is unknown: "
            f"'scrutinized_count' ({scrutinized}) only counts the known ones."
        )
    return PollingStationsOutput(
        chamber=params.chamber,
        data_source=source,
        local=index.to_ref(node),
        parents=[index.to_ref(p) for p in index.parents(node)],
        total=len(stations),
        scrutinized_count=scrutinized,
        scrutiny_unknown_count=unknown,
        polling_stations=stations,
        tally_sheets_available=available,
        next_step=step,
        source=_source(
            _official_url(phase, params.chamber, params.scope_id, indexes),
            [path],
            phase=phase,
            chamber=params.chamber,
            data_source=source,
        ),
    )


# ---------------------------------------------------------------------------
# Tool 8: tally sheet of a polling station (getImagen) and its PDF resource
# ---------------------------------------------------------------------------

# Largest decoded tally sheet accepted (bytes).
MAX_TALLY_SHEET_BYTES = 10 * 1024 * 1024
# Tally sheets kept in memory, and for how long (seconds): at most 4 x 10 MB.
TALLY_SHEET_CACHE_ENTRIES = 4
TALLY_SHEET_TTL = 300
TALLY_SHEET_URI = "elecciones29n://tally-sheet/{chamber}/{mesa_code}"


@dataclass(frozen=True)
class TallySheet:
    """A decoded tally sheet with the metadata reported by the API."""

    chamber: str
    mesa_code: str
    path: str
    fetched_at: float
    content: bytes
    mime_type: str
    record_id: Optional[str]
    scope_id: Optional[str]
    sent_at: Optional[str]
    processing_state: Optional[str]
    processing_date: Optional[str]
    document_type: Optional[int]


def new_tally_sheet_cache() -> TTLCache:
    return TTLCache(max_entries=TALLY_SHEET_CACHE_ENTRIES)


TALLY_SHEETS = new_tally_sheet_cache()


def _tally_sheet_uri(chamber: str, mesa_code: str) -> str:
    return TALLY_SHEET_URI.format(chamber=chamber, mesa_code=mesa_code)


# File signatures of the formats accepted for a tally sheet, and their MIME types.
TALLY_SHEET_SIGNATURES: tuple[tuple[bytes, str], ...] = (
    (b"%PDF-", "application/pdf"),
    (b"\xff\xd8\xff", "image/jpeg"),
    (b"\x89PNG\r\n\x1a\n", "image/png"),
    (b"II*\x00", "image/tiff"),
    (b"MM\x00*", "image/tiff"),
)


def _sniff_mime_type(content: bytes) -> Optional[str]:
    return next((mime for magic, mime in TALLY_SHEET_SIGNATURES if content.startswith(magic)), None)


def _decode_tally_sheet(encoded: Any, mesa_code: str) -> tuple[bytes, str]:
    """Decodes the base64 tally sheet: (bytes, MIME type), enforcing the size cap and the file signature.

    The endpoint is not validated live, so URL-safe and unpadded base64 are tolerated and PDF,
    JPEG, PNG and TIFF documents are accepted (detected by their signature).
    """
    text = "".join(str(encoded).split())
    if text.startswith("data:") and "," in text:
        text = text.split(",", 1)[1]
    if len(text) * 3 // 4 > MAX_TALLY_SHEET_BYTES + 2:
        raise ToolError(
            f"The tally sheet of polling station {mesa_code} is too large (over "
            f"{MAX_TALLY_SHEET_BYTES // (1024 * 1024)} MB) to be served by this server."
        )
    text = text.replace("-", "+").replace("_", "/").rstrip("=")
    text += "=" * (-len(text) % 4)
    try:
        content = base64.b64decode(text, validate=True)
    except (binascii.Error, ValueError) as e:
        raise ToolError(
            f"The results website returned a tally sheet for polling station {mesa_code} that is not valid "
            "base64. Please try again later."
        ) from e
    if len(content) > MAX_TALLY_SHEET_BYTES:
        raise ToolError(
            f"The tally sheet of polling station {mesa_code} is too large ({len(content)} bytes) to be served "
            "by this server."
        )
    mime_type = _sniff_mime_type(content)
    if mime_type is None:
        raise ToolError(
            f"The results website returned a tally sheet for polling station {mesa_code} that is not a PDF "
            "or image (JPEG, PNG, TIFF) document."
        )
    return content, mime_type


async def _load_tally_sheet(chamber_key: str, mesa_code: str) -> TallySheet:
    """Tally sheet of a polling station, from the short-lived cache or the results website."""
    config = await _load_config()
    # Only an explicit false stops the request: a missing flag is unknown, not false.
    if build_status_fields(config)["scrutiny_records_available"] is False:
        raise ToolError(
            "Tally sheets (actas) are not published yet: the results website reports "
            "scrutinyRecordsAvailable=false. Call 'elecciones29n_get_status' later and retry when "
            "'scrutiny_records_available' is true."
        )
    cached = TALLY_SHEETS.get((chamber_key, mesa_code), TALLY_SHEET_TTL)
    if cached is not None:
        _record_read(cached.path, cached.fetched_at)
        return cached
    chamber = CHAMBERS[chamber_key]
    path = tally_sheet_path(mesa_code, chamber)
    not_published = (
        f"The tally sheet of polling station {mesa_code} is not published yet for the {chamber.name}. Only "
        "polling stations already counted have one: check 'scrutinized' with "
        "'elecciones29n_get_polling_stations' and try again later."
    )
    try:
        # No JSON cache: tally sheets are large; the decoded PDF is cached below instead.
        payload = await _fetch(path, 0)
    except ToolError as e:
        if _is_not_published(e.__cause__):
            raise ToolError(not_published) from e.__cause__
        page_error = _web_page_error(e.__cause__, f"the tally sheet of polling station {mesa_code}")
        if page_error is not None:
            raise page_error from e.__cause__
        raise
    if not isinstance(payload, dict) or not payload.get("encodingBinary"):
        raise ToolError(not_published)
    content, mime_type = _decode_tally_sheet(payload["encodingBinary"], mesa_code)
    identity = payload.get("scopeId") if isinstance(payload.get("scopeId"), dict) else {}
    processing = payload.get("procesamiento") if isinstance(payload.get("procesamiento"), dict) else {}
    sheet = TallySheet(
        chamber=chamber_key,
        mesa_code=mesa_code,
        path=path,
        fetched_at=(_READS.get() or {}).get(path, datetime.now(timezone.utc).timestamp()),
        content=content,
        mime_type=mime_type,
        record_id=str(payload["id"]) if payload.get("id") is not None else None,
        scope_id=str(identity["scopeId"]) if identity.get("scopeId") else None,
        sent_at=str(payload["sendDate"]) if payload.get("sendDate") else None,
        processing_state=str(processing["estado"]) if processing.get("estado") is not None else None,
        processing_date=str(processing["fecha"]) if processing.get("fecha") else None,
        document_type=to_int(payload.get("tipo")),
    )
    TALLY_SHEETS.set((chamber_key, mesa_code), sheet, ttl=TALLY_SHEET_TTL)
    return sheet


@mcp.tool(
    name="elecciones29n_get_tally_sheet",
    title="Get the 29N tally sheet of a polling station",
    annotations=_annotations("Get the 29N tally sheet of a polling station"),
)
async def elecciones29n_get_tally_sheet(
    params: GetTallySheetInput,
) -> Annotated[CallToolResult, TallySheetOutput]:
    """
    Use this tool to get the official tally sheet (acta de escrutinio) of ONE polling station:
    the scanned PDF that the polling station sent after counting its votes.

    WHEN TO USE IT:
    When the user asks to see or check the tally sheet of a specific polling station, after
    'elecciones29n_get_polling_stations' returned its code.

    INPUT PARAMETERS (What it receives):
    - params.mesa_code (str, required): polling station 'code' from
      'elecciones29n_get_polling_stations', e.g. '2807903650A'.
    - params.chamber ('congreso' default | 'senado').

    WHAT IT RETURNS:
    - Metadata only (never the file contents): mesa_code, label, election_code, record_id,
      scope_id, sent_at, processing_state, processing_date, document_type, mime_type,
      size_bytes and sha256 of the PDF.
    - resource_uri: 'elecciones29n://tally-sheet/{chamber}/{mesa_code}'. Read that resource
      (resources/read) to get the PDF; the result also carries it as a resource link.
    - next_step and source.

    OPERATING NOTES:
    - Tally sheets exist only when the website reports 'scrutiny_records_available' (see
      'elecciones29n_get_status') and only for polling stations already counted.
    - This endpoint is inferred from the website code and has not been validated live yet.
    - The figures of a tally sheet are not machine-read: use 'elecciones29n_get_scope_results'
      for results."""
    _begin_reads()
    sheet = await _load_tally_sheet(params.chamber, params.mesa_code)
    config = await _load_config()
    phase = build_status_fields(config)["phase"]
    chamber = CHAMBERS[params.chamber]
    uri = _tally_sheet_uri(params.chamber, params.mesa_code)
    output = TallySheetOutput(
        chamber=params.chamber,
        mesa_code=params.mesa_code,
        **(parse_polling_station_code(params.mesa_code) or {}),
        election_code=chamber.elec,
        record_id=sheet.record_id,
        scope_id=sheet.scope_id,
        sent_at=sheet.sent_at,
        processing_state=sheet.processing_state,
        processing_date=sheet.processing_date,
        document_type=sheet.document_type,
        mime_type=sheet.mime_type,
        size_bytes=len(sheet.content),
        sha256=hashlib.sha256(sheet.content).hexdigest(),
        resource_uri=uri,
        next_step=(
            f"Read the resource '{uri}' to get the document ({sheet.mime_type}, {len(sheet.content)} bytes). "
            "Present it as the official tally sheet of the polling station; do not transcribe figures from "
            "it as results."
        ),
        source=_source(
            official_scope_url(WEB_URL, phase, chamber.slug, None),
            [sheet.path],
            phase=phase,
            chamber=params.chamber,
        ),
    )
    link = ResourceLink(
        name=f"tally-sheet-{params.chamber}-{params.mesa_code}",
        title=f"Tally sheet of polling station {params.mesa_code} ({chamber.name})",
        uri=uri,
        mime_type=sheet.mime_type,
        size=len(sheet.content),
    )
    return CallToolResult(
        content=[TextContent(type="text", text=output.model_dump_json(indent=2)), link],
        structured_content=output.model_dump(mode="json"),
    )


@mcp.resource(
    TALLY_SHEET_URI,
    name="tally-sheet",
    title="29N polling station tally sheet (PDF)",
    description=(
        "Official tally sheet (acta de escrutinio) of one polling station as a PDF. Get the URI from "
        "'elecciones29n_get_tally_sheet'."
    ),
    mime_type="application/pdf",
)
async def read_tally_sheet(chamber: str, mesa_code: str) -> bytes:
    """Return the PDF tally sheet of a polling station."""
    if chamber not in CHAMBERS:
        raise ResourceNotFoundError(f"Unknown chamber '{chamber}': use 'congreso' or 'senado'.")
    if parse_polling_station_code(mesa_code) is None:
        raise ResourceNotFoundError(
            f"'{mesa_code}' is not a polling station code. Use a 'code' returned by "
            "'elecciones29n_get_polling_stations' (e.g. '2807903650A')."
        )
    try:
        sheet = await _load_tally_sheet(chamber, mesa_code)
    except ToolError as e:
        raise ResourceError(str(e)) from e
    return sheet.content


# ---------------------------------------------------------------------------
# Tool 9: elected members (Senate full maps: getScopeData with map)
# ---------------------------------------------------------------------------

PROVINCE_LEVEL = 30
ISLAND_LEVEL = 70
# Upper bound of island maps read per call: the website has 3 provinces made of island
# constituencies (Illes Balears, Las Palmas, Santa Cruz de Tenerife).
MAX_ISLAND_BREAKDOWNS = 4


async def _island_map(path: str, ttl: float) -> tuple[Optional[list], Optional[str]]:
    """(island constituency entries, None) or (None, short reason) when they cannot be read."""
    try:
        payload = await _fetch(path, ttl)
    except ToolError as e:
        return None, _failure_class(e)
    mapa = payload.get("mapa") if isinstance(payload, dict) else None
    if not isinstance(mapa, list) or not mapa:
        return None, "no island constituencies in the answer"
    return mapa, None


def _congreso_names_unpublished(common: dict, phase: int, source: str) -> ElectedOutput:
    return ElectedOutput(
        **common,
        names_published=False,
        next_step=(
            "The official results website does not publish the names of the elected deputies of the Congreso "
            "(its candidacy lists carry no candidates), so this tool lists none: never invent or guess names. "
            "For the seats won by each candidacy call 'elecciones29n_get_scope_results' with chamber "
            f"'congreso' on España (scope_id '{NATIONAL_SCOPE_ID}') or on a province; "
            "'elecciones29n_get_winners_map' gives the winner of every province."
        ),
        source=_source(
            official_scope_url(WEB_URL, phase, CHAMBERS["congreso"].slug, None),
            [CONFIG_PATH],
            phase=phase,
            chamber="congreso",
            data_source=source,
        ),
    )


@mcp.tool(
    name="elecciones29n_get_elected",
    title="List the elected 29N senators",
    annotations=_annotations("List the elected 29N senators"),
)
async def elecciones29n_get_elected(params: GetElectedInput) -> ElectedOutput:
    """
    Use this tool to list EVERY elected senator of the 29N Senate election in one call: name,
    candidacy, votes and constituency, with the senators per candidacy and the counting progress
    of every Senate constituency (provinces, Ceuta, Melilla and islands). For the Congreso it says
    that the names of elected deputies are not published.

    WHEN TO USE IT:
    During or after the vote count (phase 2), for questions like "who are the elected senators",
    "how many senators does X get" or "who was elected senator for Mallorca". No scope_id is needed.

    INPUT PARAMETERS (What it receives):
    - params.chamber ('senado' | 'congreso', required).
    - params.data_source ('auto' default | 'pro' | 'def').

    WHAT IT RETURNS:
    - elected: per senator: name, code, party_code, party_acronym, votes, votes_pct, ballot_order
      and constituency (scope_id, code, name, level). Null until counting starts, and for the Congreso.
    - elected_total and seats_at_stake (senators elected by the voters in all constituencies).
    - parties: listed senators per candidacy (code, acronym, name, color, group), most first.
    - constituencies: every Senate constituency with count_started, seats_at_stake, elected_count
      (null until it counts), census_counted_pct, polling_stations_counted_pct and an optional note.
    - unavailable_breakdowns: provinces whose island constituencies could not be read now.
    - names_published (false for the Congreso), count_started, count_published, next_step and source.

    OPERATING NOTES:
    - While counting goes on the 'elected' flags follow the current count and can change: present
      them as provisional, with each constituency's 'census_counted_pct'.
    - A constituency that has not started counting in the selected source names nobody.
    - Senators designated by the regional parliaments are not part of these results.
    - Eivissa and Formentera elect one senator each in 2026 but formed one constituency in 2023:
      their 'note' says the 2023 baseline differs.
    - Congreso: the website publishes no names of elected deputies; never invent them. Use
      'elecciones29n_get_scope_results' for the seats per candidacy.
    - From 20:00 on election day the count is also read in phases 0/1, and returned when the
      selected source already shows counted constituencies ('phase_note' set, 'phase' unchanged)."""
    _begin_reads()
    config = await _load_config()
    status = build_status_fields(config)
    phase = status["phase"]
    source = _resolve_source(params.data_source, status)
    common = {"chamber": params.chamber, "phase": phase, "phase_label": status["phase_label"], "data_source": source}
    if params.chamber == "congreso":
        return _congreso_names_unpublished(common, phase, source)

    chamber = CHAMBERS["senado"]
    ttl = _scope_ttl(config)
    map_path = full_children_path(NATIONAL_SCOPE_ID, chamber, PROVINCE_LEVEL)
    payload = None
    if phase == 2:
        payload = await _fetch(map_path, ttl)
    elif _night_probe_due(phase):
        # The configuration can lag behind the count: probe the night map (best effort).
        payload = await _probe(map_path, ttl)
    mapa = payload.get("mapa") if isinstance(payload, dict) else None
    if phase == 2 and not isinstance(mapa, list):
        raise _unexpected_shape("the Senate constituencies")
    provinces = [item for item in mapa or [] if isinstance(item, dict)]
    parties = await _load_parties(config) if provinces or phase == 2 else None
    lagging = False
    if phase != 2:
        lagging = parties is not None and any(
            c.count_started for c in build_elected_senators(provinces, source, parties)[1]
        )
        if not lagging:
            return ElectedOutput(
                **common,
                names_published=True,
                count_started=False,
                next_step=(
                    f"The vote count has not started (current phase: {status['phase_label']}). {COUNT_TIMING} "
                    "Senators are only known once votes are counted: do not name any. Call this tool or "
                    "'elecciones29n_get_status' again later."
                ),
                source=_source(
                    official_scope_url(WEB_URL, phase, chamber.slug, None),
                    [map_path] if payload is not None else [CONFIG_PATH],
                    phase=phase,
                    chamber=params.chamber,
                    data_source=source,
                ),
            )

    # Provinces made of island constituencies carry no candidates: read their islands map.
    above = [item for item in provinces if needs_island_breakdown(item)]
    refs = [map_entry_ref(item) for item in above[:MAX_ISLAND_BREAKDOWNS]]
    to_read = [(ref, full_children_path(ref.scope_id, chamber, ISLAND_LEVEL)) for ref in refs]
    # At most MAX_ISLAND_BREAKDOWNS concurrent reads, through the shared client (cache, single flight).
    results = await asyncio.gather(*(_island_map(path, ttl) for _, path in to_read))
    islands: dict[str, list] = {}
    unavailable: list[UnavailableBreakdown] = []
    paths = [map_path]
    for (ref, path), (entries, reason) in zip(to_read, results):
        if entries is None:
            unavailable.append(UnavailableBreakdown(**ref.model_dump(), reason=reason or "unknown"))
        else:
            islands[ref.scope_id] = entries
            paths.append(path)
    for item in above[MAX_ISLAND_BREAKDOWNS:]:
        unavailable.append(UnavailableBreakdown(
            **map_entry_ref(item).model_dump(),
            reason=f"not read: more than {MAX_ISLAND_BREAKDOWNS} provinces made of island constituencies",
        ))
    constituency_entries = []
    for item in provinces:
        if needs_island_breakdown(item):
            constituency_entries.extend(islands.get(map_entry_ref(item).scope_id, []))
        else:
            constituency_entries.append(item)

    senators, constituencies = build_elected_senators(constituency_entries, source, parties)
    started = any(c.count_started for c in constituencies)
    scope = payload.get("scope") if isinstance(payload.get("scope"), dict) else {}
    shows_count = scope.get("showEscrutinio") if isinstance(scope.get("showEscrutinio"), bool) else None
    national = scope.get("escrutinio") if isinstance(scope.get("escrutinio"), dict) else {}
    seats = to_int(pick(national.get("cargos"), source))

    steps = [_phase_lag_note(status)] if lagging else []
    if not started:
        steps.append(
            "Counting has not started in any Senate constituency yet: 'elected' is null. Do not name senators. "
            "Call this tool again in a few minutes."
        )
    else:
        named = f"{len(senators)} of the {seats}" if seats else f"{len(senators)}"
        steps.append(
            f"{named} senators elected by the voters are marked elected so far ({DATA_SOURCE_LABELS[source]} "
            "results). While counting goes on the 'elected' flags follow the current count and can change: "
            "present them as provisional, with each constituency's 'census_counted_pct'. Constituencies with "
            "'elected_count' null have not started counting. 'parties' sums the listed senators per candidacy."
        )
    if started and shows_count is False:
        steps.append(
            "The official website does not display this count (showEscrutinio=false): do not present these "
            "senators as published results. Call this tool again later."
        )
    if unavailable:
        failures = ", ".join(f"{u.name} ({u.reason})" for u in unavailable)
        steps.append(
            f"The island constituencies of {failures} could not be read now: their senators are missing from "
            "'elected'. Call this tool again later."
        )
    if any(c.note for c in constituencies):
        steps.append("Eivissa and Formentera carry a 'note': their 2023 baseline differs (one constituency in 2023).")

    return ElectedOutput(
        **common,
        names_published=True,
        count_started=started,
        count_published=started and shows_count is not False,
        seats_at_stake=seats,
        elected_total=len(senators) if started else None,
        elected=senators if started else None,
        parties=tally_elected(senators, parties) if started else [],
        constituencies=constituencies,
        unavailable_breakdowns=unavailable,
        phase_note=_phase_lag_note(status) if lagging else None,
        next_step=" ".join(steps),
        source=_source(
            official_scope_url(WEB_URL, 2, chamber.slug, None),
            paths,
            phase=phase,
            chamber=params.chamber,
            data_source=source,
        ),
    )
