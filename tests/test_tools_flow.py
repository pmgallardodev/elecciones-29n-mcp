# SPDX-License-Identifier: MIT
"""Flow tests of the five tools with a fake results API (no network).

The fake API serves the trimmed live samples of tests/fixtures/ at the paths
listed in tests/fixtures/_manifest.json. The tool coroutines are called
directly, and also through the MCP SDK in-memory client.
"""

import asyncio
import base64
import hashlib
import json
from datetime import datetime, timezone

import httpx
import pytest
from conftest import EXTRA_CONGRESO_PARTIES, catalog_payload, read_fixture
from mcp import Client
from mcp.server.mcpserver.exceptions import ToolError
from mcp.shared.exceptions import MCPError
from mcp.types import INVALID_PARAMS, CallToolResult

from elecciones29n_mcp import tools
from elecciones29n_mcp.config import WEB_URL
from elecciones29n_mcp.models import (
    GetElectedInput,
    GetPartyBreakdownInput,
    GetPollingStationsInput,
    GetScopeResultsInput,
    GetTallySheetInput,
    GetWinnersMapInput,
    ListPartiesInput,
    SearchScopesInput,
)

SPAIN = "00000000000000000000000b"
MADRID_PROVINCE = "000000000000000000000b0e"
CONFIG_PATH = "/backend-difu/web/getConfig"
SCOPE_DATA = "/backend-difu/scope/data"
# Retrieval time reported by the fake API (2026-11-29T20:30:00Z).
FETCHED_AT = 1_795_984_200.0
# Wall clock of the tools: election afternoon (17:00 Europe/Madrid), before polls close.
AFTERNOON = datetime(2026, 11, 29, 16, 0, tzinfo=timezone.utc)
# Election evening (21:30 Europe/Madrid): the night data is probed even if the config lags.
EVENING = datetime(2026, 11, 29, 20, 30, tzinfo=timezone.utc)
NIGHT_SPAIN = f"/backend-difu/scope/data/getScopeData/{SPAIN}/1/2/1/0"
WINNERS_SPAIN_30 = f"/backend-difu/scope/data/getScopeDataTopPartidosGanadores/{SPAIN}/1/2/1/1/30"


class FakeApi:
    """Fake results API: records every call and serves the fixtures by path."""

    def __init__(self) -> None:
        manifest = read_fixture("_manifest")
        self.routes = {path: name.removesuffix(".json") for name, path in manifest["files"].items()}
        self.phase = 1
        self.overrides: dict[str, object] = {}
        self.failures: dict[str, Exception] = {}
        self.calls: list[str] = []
        self.ttls: dict[str, float] = {}
        self.versioned: list[tuple[str, object]] = []
        self.config_changes: dict[str, object] = {}

    async def get(self, path, ttl=0, retries=3):
        self.calls.append(path)
        self.ttls[path] = ttl
        if path in self.failures:
            raise self.failures[path]
        if path in self.overrides:
            return self.overrides[path]
        if path not in self.routes:
            raise AssertionError(f"unexpected path {path}")
        payload = read_fixture(self.routes[path])
        if path == CONFIG_PATH:
            payload["numeroDeFase"] = self.phase
            payload.update(self.config_changes)
        return payload

    async def get_timed(self, path, ttl=0, retries=3):
        return await self.get(path, ttl, retries), FETCHED_AT

    async def get_versioned_timed(self, path, ttl, version_key, expected_version):
        self.versioned.append((path, expected_version))
        return await self.get_timed(path, ttl)

    def scope_calls(self):
        return [c for c in self.calls if "/scope/data/" in c]


@pytest.fixture
def api(monkeypatch):
    fake = FakeApi()
    monkeypatch.setattr(tools, "api_get_timed", fake.get_timed)
    monkeypatch.setattr(tools, "api_get_versioned_timed", fake.get_versioned_timed)
    monkeypatch.setattr(tools, "CATALOGS", tools.CatalogCache())
    monkeypatch.setattr(tools, "TALLY_SHEETS", tools.new_tally_sheet_cache())
    monkeypatch.setattr(tools, "_utcnow", lambda: AFTERNOON)
    return fake


def run(coro):
    return asyncio.run(coro)


def html_error(status):
    request = httpx.Request("GET", f"https://example.org{CONFIG_PATH}")
    response = httpx.Response(status, request=request, headers={"content-type": "text/html"})
    return httpx.HTTPStatusError("error", request=request, response=response)


# ---------------------------------------------------------------------------
# Status
# ---------------------------------------------------------------------------


def test_status_reports_phase_source_and_next_step(api):
    status = run(tools.elecciones29n_get_status())
    assert (status.phase, status.turnout_update, status.active_data_source) == (1, 1, "pro")
    assert "elecciones29n_search_scopes" in status.next_step
    assert status.source.official_url == f"{WEB_URL}/avances"
    assert status.source.api_endpoints == [f"{tools.BASE_URL}{CONFIG_PATH}"]
    assert status.source.phase == 1
    assert status.source.fetched_at == "2026-11-29T20:30:00+00:00"


def test_status_says_the_turnout_update_number_is_only_indicative(api):
    status = run(tools.elecciones29n_get_status())
    assert "latest_published" in status.next_step
    assert "lag" in status.next_step


def test_status_says_the_official_downloads_are_not_published_yet(api):
    status = run(tools.elecciones29n_get_status())
    assert status.downloads == []
    assert "not published yet" in status.downloads_note.lower()
    assert "Resultados de mesa" not in status.next_step


def test_status_lists_the_official_downloads_once_they_are_published(api):
    api.phase = 2
    api.config_changes["downloads"] = read_fixture("synthetic_config_downloads")
    status = run(tools.elecciones29n_get_status())
    assert [(f.group, f.chamber, f.data_source) for f in status.downloads] == [
        ("dossier", None, "pro"), ("resultados", "congreso", "pro"), ("resultados", "senado", "pro"),
    ]
    assert all(f.url.startswith(f"{WEB_URL}/descargas/") for f in status.downloads)
    assert status.downloads_note == "Ficheros oficiales de resultados"
    assert "Resultados de mesa" in status.next_step
    assert "per-polling-station results files" in status.next_step


def test_status_does_not_announce_polling_station_files_for_other_downloads(api):
    downloads = read_fixture("synthetic_config_downloads")
    downloads["groups"] = [g for g in downloads["groups"] if g["id"] != "resultados"]
    api.config_changes["downloads"] = downloads
    status = run(tools.elecciones29n_get_status())
    assert [f.group for f in status.downloads] == ["dossier"]
    assert "Resultados de mesa" not in status.next_step


@pytest.mark.parametrize(
    "config", [{}, {"numeroDeFase": 9, "source": "pro"}, {"numeroDeFase": 2}]
)
def test_invalid_config_becomes_a_retriable_tool_error(api, config):
    api.overrides[CONFIG_PATH] = config
    with pytest.raises(ToolError) as info:
        run(tools.elecciones29n_get_status())
    assert "configuration" in str(info.value) and "again" in str(info.value)
    with pytest.raises(ToolError):
        run(tools.elecciones29n_get_scope_results(GetScopeResultsInput(scope_id=SPAIN)))
    assert api.scope_calls() == []


def test_waf_403_becomes_an_actionable_tool_error(api):
    api.failures[CONFIG_PATH] = html_error(403)
    with pytest.raises(ToolError) as info:
        run(tools.elecciones29n_get_status())
    assert "WAF" in str(info.value) and "ELECCIONES29N_USER_AGENT" in str(info.value)


# ---------------------------------------------------------------------------
# Search
# ---------------------------------------------------------------------------


def test_search_scopes_returns_ids_parents_and_child_levels(api):
    result = run(tools.elecciones29n_search_scopes(SearchScopesInput(queries=["madrid"])))
    assert [s.name for s in result.scopes] == ["Madrid", "MADRID", "Comunidad de Madrid"]
    province = result.scopes[0]
    assert province.scope_id == MADRID_PROVINCE
    assert [p.name for p in province.parents] == ["España", "Comunidad de Madrid"]
    # 'ma' announces [70, 90]; only municipalities exist in the province hierarchy.
    assert [lvl.level for lvl in province.child_levels] == [90]
    assert province.is_constituency is True
    assert province.official_url == f"{WEB_URL}/avances/3"
    assert "elecciones29n_get_scope_results" in result.next_step
    assert ("/backend-difu/nomenclator/getNomenclator", 14) in api.versioned


def test_search_scopes_without_matches_suggests_retrying(api):
    result = run(tools.elecciones29n_search_scopes(SearchScopesInput(queries=["Narnia"])))
    assert result.scopes == [] and result.total_matches == 0
    assert "spellings" in result.next_step


# ---------------------------------------------------------------------------
# Scope results
# ---------------------------------------------------------------------------


def test_scope_results_during_turnout_phase_with_children(api):
    result = run(tools.elecciones29n_get_scope_results(
        GetScopeResultsInput(scope_id=SPAIN, children_level="provincia")))
    assert api.scope_calls() == [f"/backend-difu/scope/data/getScopeData/{SPAIN}/1/2/0/1/30"]
    assert result.scope.name == "España" and result.scope.census == 35953542
    assert result.constitution.polling_stations_open_pct == 100.0
    assert result.turnout.latest_published.turnout_pct == 45.74
    assert result.count is None
    assert result.children_level.label == "PROVINCIA"
    assert len(result.children) == result.children_total == 4
    assert "party results" in result.next_step
    assert result.source.data_source == "pro"


def test_scope_results_during_count_uses_night_data(api):
    api.phase = 2
    result = run(tools.elecciones29n_get_scope_results(GetScopeResultsInput(scope_id=SPAIN)))
    assert api.scope_calls() == [
        f"/backend-difu/scope/data/getScopeData/{SPAIN}/1/2/1/0",
        f"/backend-difu/scope/data/getScopeData/{SPAIN}/1/2/0/0",
    ]
    assert result.count.seats_at_stake == 350
    assert result.count.started is False
    assert "not started" in result.next_step
    assert result.source.official_url == f"{WEB_URL}/escrutinio/congreso"


def test_scope_results_for_the_senate_include_candidates(api):
    api.phase = 2
    day_path = f"{SCOPE_DATA}/getScopeData/{MADRID_PROVINCE}/1/2/0/0"
    day = read_fixture("scope_day_provincia_map90")
    day["mapa"] = None
    api.overrides[day_path] = day
    result = run(tools.elecciones29n_get_scope_results(
        GetScopeResultsInput(scope_id=MADRID_PROVINCE, chamber="senado", data_source="def")))
    assert api.scope_calls() == [f"/backend-difu/scope/data/getScopeData/{MADRID_PROVINCE}/2/3/1/0", day_path]
    # Turnout and constitution come from the Congreso day snapshot, not from the Senate night placeholders.
    assert result.constitution.polling_stations_open == day["scope"]["apertura"]["mesasAbiertas"]["def"]
    assert result.constitution.polling_stations_open > 0
    assert result.turnout.latest_published is not None
    assert len(result.count.candidates) == 4
    assert result.data_source == "def" and result.source.chamber == "senado"
    assert result.source.official_url == f"{WEB_URL}/escrutinio/senado/3"


def test_invalid_children_level_lists_valid_levels_without_calling_the_api(api):
    with pytest.raises(ToolError) as info:
        run(tools.elecciones29n_get_scope_results(
            GetScopeResultsInput(scope_id=SPAIN, children_level=90)))
    assert "20 (COMUNIDAD)" in str(info.value) and "30 (PROVINCIA)" in str(info.value)
    assert api.scope_calls() == []


def test_unknown_scope_id_points_to_the_search_tool(api):
    with pytest.raises(ToolError) as info:
        run(tools.elecciones29n_get_scope_results(GetScopeResultsInput(scope_id="f" * 24)))
    assert "elecciones29n_search_scopes" in str(info.value)
    assert api.scope_calls() == []


def test_unpublished_scope_data_404_becomes_a_tool_error(api):
    path = f"/backend-difu/scope/data/getScopeData/{SPAIN}/1/2/0/0"
    api.failures[path] = html_error(404)
    with pytest.raises(ToolError) as info:
        run(tools.elecciones29n_get_scope_results(GetScopeResultsInput(scope_id=SPAIN)))
    assert "not published" in str(info.value)


# ---------------------------------------------------------------------------
# Winners map
# ---------------------------------------------------------------------------


def test_winners_map_before_the_count_explains_instead_of_inventing(api):
    # Before polls close the night data is not probed at all (no extra upstream load).
    result = run(tools.elecciones29n_get_winners_map(GetWinnersMapInput(scope_id=SPAIN, level=30)))
    assert result.count_started is False and result.count_published is False
    assert result.territories == [] and result.tally == []
    assert "not started" in result.next_step and "21:00" in result.next_step
    assert "20:00" not in result.next_step
    assert api.scope_calls() == []


def test_winners_map_during_the_count(api):
    api.phase = 2
    path = f"/backend-difu/scope/data/getScopeDataTopPartidosGanadores/{SPAIN}/1/2/1/1/30"
    payload = read_fixture("scope_night_top_ganadores_map30")
    payload["mapa"][0]["escrutinio"]["porcCensoNocheEscrutado"] = {"pro": 61.2, "def": 0.0}
    payload["mapa"][0]["escrutinio"]["partidos"] = [
        {"codigo": "1", "cargos": {"pro": 4, "def": 0}, "votos": {"pro": 1000, "def": 0},
         "porcentaje": {"pro": 41.0, "def": 0.0}},
    ]
    api.overrides[path] = payload
    result = run(tools.elecciones29n_get_winners_map(GetWinnersMapInput(scope_id=SPAIN, level="provincia")))
    assert result.count_started is True
    assert result.total == 4 and result.level_label == "PROVINCIA"
    first = result.territories[0]
    assert (first.name, first.winner.acronym, first.winner_seats, first.census_counted_pct) == (
        "A CORUÑA", "PSOE", 4, 61.2)
    assert first.winner_basis == "inferred_leader"
    assert [(t.acronym, t.territories_won, t.seats) for t in result.tally] == [("PSOE", 1, 4)]


def test_senate_constituencies_map(api):
    api.phase = 2
    result = run(tools.elecciones29n_get_winners_map(
        GetWinnersMapInput(scope_id=SPAIN, chamber="senado", level="circunscripciones")))
    assert api.scope_calls() == [
        f"/backend-difu/scope/data/getScopeDataCircunsTopPartidosGanadores/{SPAIN}/2/3/1/1"
    ]
    assert result.total == 4 and result.territories[1].name == "Alacant/Alicante"
    assert result.count_started is False


def test_winners_map_rejects_invalid_levels(api):
    api.phase = 2
    with pytest.raises(ToolError) as info:
        run(tools.elecciones29n_get_winners_map(GetWinnersMapInput(scope_id=SPAIN, level="circunscripciones")))
    assert "level=30" in str(info.value)
    with pytest.raises(ToolError) as info:
        run(tools.elecciones29n_get_winners_map(GetWinnersMapInput(scope_id=SPAIN, level=90)))
    assert "30 (PROVINCIA)" in str(info.value)
    assert api.scope_calls() == []


# ---------------------------------------------------------------------------
# Parties
# ---------------------------------------------------------------------------


def test_list_parties_with_and_without_query(api):
    everything = run(tools.elecciones29n_list_parties(ListPartiesInput()))
    assert everything.total == 4 and everything.call == "11-26"
    psoe = run(tools.elecciones29n_list_parties(ListPartiesInput(query="socialista")))
    assert [p.acronym for p in psoe.parties] == ["PSOE"]
    senate = run(tools.elecciones29n_list_parties(ListPartiesInput(chamber="senado", query="progreso")))
    assert senate.parties[0].code == "100"
    assert senate.source.chamber == "senado"


# ---------------------------------------------------------------------------
# Through the MCP protocol (SDK in-memory client)
# ---------------------------------------------------------------------------


def test_tools_are_listed_with_output_schemas_and_read_only_annotations(api):
    async def scenario():
        async with Client(tools.mcp) as client:
            listed = await client.list_tools()
            resources = await client.list_resources()
            templates = await client.list_resource_templates()
            manual = await client.read_resource("elecciones29n://instructions")
            return listed, resources, templates, manual

    listed, resources, templates, manual = run(scenario())
    by_name = {tool.name: tool for tool in listed.tools}
    assert len(by_name) == 9
    assert set(by_name) == {
        "elecciones29n_get_status",
        "elecciones29n_search_scopes",
        "elecciones29n_get_scope_results",
        "elecciones29n_get_winners_map",
        "elecciones29n_get_party_breakdown",
        "elecciones29n_list_parties",
        "elecciones29n_get_polling_stations",
        "elecciones29n_get_tally_sheet",
        "elecciones29n_get_elected",
    }
    for tool in by_name.values():
        assert tool.output_schema is not None
        assert {"next_step", "source"} <= set(tool.output_schema["required"])
        assert tool.title
        assert tool.annotations.read_only_hint is True
        assert tool.annotations.destructive_hint is False
        assert tool.annotations.idempotent_hint is True
        assert tool.annotations.open_world_hint is True
    assert [str(r.uri) for r in resources.resources] == ["elecciones29n://instructions"]
    assert [(t.uri_template, t.mime_type) for t in templates.resource_templates] == [
        ("elecciones29n://tally-sheet/{chamber}/{mesa_code}", "application/pdf")
    ]
    assert "elecciones29n_get_status" in manual.contents[0].text


def test_tool_calls_return_structured_content_and_tool_errors(api):
    async def scenario():
        async with Client(tools.mcp) as client:
            ok = await client.call_tool("elecciones29n_get_status", {})
            bad = await client.call_tool(
                "elecciones29n_get_scope_results", {"params": {"scope_id": "f" * 24}}
            )
            return ok, bad

    ok, bad = run(scenario())
    assert ok.is_error is False
    assert ok.structured_content["phase"] == 1
    assert ok.structured_content["source"]["website"] == WEB_URL
    assert bad.is_error is True
    assert "elecciones29n_search_scopes" in bad.content[0].text


# ---------------------------------------------------------------------------
# Audit fixes: routes, day snapshot, sources and cache hints
# ---------------------------------------------------------------------------


def test_count_with_children_uses_the_winners_route_of_the_website(api):
    api.phase = 2
    result = run(tools.elecciones29n_get_scope_results(
        GetScopeResultsInput(scope_id=SPAIN, children_level=30)))
    assert api.scope_calls() == [
        f"{SCOPE_DATA}/getScopeDataTopPartidosGanadores/{SPAIN}/1/2/1/1/30",
        f"{SCOPE_DATA}/getScopeData/{SPAIN}/1/2/0/0",
    ]
    assert result.children_total == 4 and result.children[0].name == "A CORUÑA"
    assert result.children[0].census_counted_pct == 0.0
    assert result.children[0].polling_stations_counted_pct is None
    assert result.turnout.latest_published.time == "14:00"
    assert result.source.api_endpoints[0].endswith("/getScopeDataTopPartidosGanadores/" + SPAIN + "/1/2/1/1/30")


def test_turnout_phase_with_children_keeps_the_day_route(api):
    run(tools.elecciones29n_get_scope_results(GetScopeResultsInput(scope_id=SPAIN, children_level=30)))
    assert api.scope_calls() == [f"{SCOPE_DATA}/getScopeData/{SPAIN}/1/2/0/1/30"]


def test_count_without_day_snapshot_still_returns_the_count(api):
    api.phase = 2
    api.failures[f"{SCOPE_DATA}/getScopeData/{SPAIN}/1/2/0/0"] = html_error(503)
    result = run(tools.elecciones29n_get_scope_results(GetScopeResultsInput(scope_id=SPAIN)))
    assert result.count.seats_at_stake == 350
    assert result.turnout is None
    assert result.constitution.polling_stations_open == 61033  # the Congreso night copy is populated
    assert "turnout" in result.next_step and "later" in result.next_step
    assert "Error 503" in result.next_step  # the failure class is stated, not hidden


def test_auto_data_source_follows_a_definitive_config(api):
    api.config_changes["source"] = "def"
    result = run(tools.elecciones29n_get_scope_results(GetScopeResultsInput(scope_id=SPAIN)))
    assert result.data_source == "def" and result.source.data_source == "def"
    winners = run(tools.elecciones29n_get_winners_map(GetWinnersMapInput(scope_id=SPAIN, level=30)))
    assert winners.data_source == "def"


@pytest.mark.parametrize("interval_ms, expected", [(45000, 45.0), (1000, 5.0), (None, 30)])
def test_scope_data_ttl_follows_the_polling_interval(api, interval_ms, expected):
    api.config_changes["polling"] = {"isActive": True, "interval_MS": interval_ms}
    run(tools.elecciones29n_get_scope_results(GetScopeResultsInput(scope_id=SPAIN)))
    assert api.ttls[f"{SCOPE_DATA}/getScopeData/{SPAIN}/1/2/0/0"] == expected


def test_senate_constituencies_view_is_only_offered_on_spain(api):
    api.phase = 2
    with pytest.raises(ToolError) as info:
        run(tools.elecciones29n_get_winners_map(
            GetWinnersMapInput(scope_id=MADRID_PROVINCE, chamber="senado", level="circunscripciones")))
    assert "España" in str(info.value)
    assert api.scope_calls() == []


def test_unavailable_child_level_is_rejected_with_the_valid_levels(api):
    with pytest.raises(ToolError) as info:
        run(tools.elecciones29n_get_scope_results(
            GetScopeResultsInput(scope_id=MADRID_PROVINCE, children_level=70)))
    assert "90 (MUNICIPIO)" in str(info.value)
    assert api.scope_calls() == []


def test_source_reports_the_retrieval_time_not_the_call_time(api):
    result = run(tools.elecciones29n_get_scope_results(GetScopeResultsInput(scope_id=SPAIN)))
    expected = datetime.fromtimestamp(FETCHED_AT, timezone.utc).isoformat(timespec="seconds")
    assert result.source.fetched_at == expected


def test_list_results_carry_cache_hints(api):
    async def scenario():
        async with Client(tools.mcp) as client:
            return (
                await client.list_tools(),
                await client.list_resources(),
                await client.read_resource("elecciones29n://instructions"),
            )

    async def templates():
        async with Client(tools.mcp) as client:
            return await client.list_resource_templates()

    for result in [*run(scenario()), run(templates())]:
        assert result.ttl_ms and result.ttl_ms > 0
        assert result.cache_scope == "public"


# ---------------------------------------------------------------------------
# Polling stations of a polling place (getScopesLocalMesa)
# ---------------------------------------------------------------------------

CASA_DEL_RELOJ = "0000000000001989a8ff0c76"
LOCAL_MESAS = f"{SCOPE_DATA}/getScopesLocalMesa/{CASA_DEL_RELOJ}/2"


def test_search_scopes_finds_polling_places(api):
    result = run(tools.elecciones29n_search_scopes(SearchScopesInput(queries=["Casa del Reloj"], level="local")))
    assert [(s.scope_id, s.level) for s in result.scopes] == [(CASA_DEL_RELOJ, 110)]
    assert [p.name for p in result.scopes[0].parents][-1] == "MADRID"
    assert "elecciones29n_get_polling_stations" in result.next_step


def test_polling_stations_of_a_polling_place(api):
    api.overrides[LOCAL_MESAS] = read_fixture("synthetic_local_mesas")
    result = run(tools.elecciones29n_get_polling_stations(GetPollingStationsInput(scope_id=CASA_DEL_RELOJ)))
    assert api.scope_calls() == [LOCAL_MESAS]
    assert result.local.name == "C.C. CASA DEL RELOJ-NAVE DE TERNERAS" and result.local.level == 110
    assert (result.total, result.scrutinized_count) == (3, 1)
    first = result.polling_stations[0]
    assert (first.code, first.label, first.scrutinized, first.scope_id) == (
        "2807903650A", "03-650-A", True, "00000000000000000000aa01")
    assert result.polling_stations[2].scrutinized is None
    assert result.scrutiny_unknown_count == 1
    assert result.tally_sheets_available is False
    assert "not published" in result.next_step
    definitive = run(tools.elecciones29n_get_polling_stations(
        GetPollingStationsInput(scope_id=CASA_DEL_RELOJ, data_source="def")))
    # The known-counted number comes with the unknown ones, so 0 is not read as an exact total.
    assert (definitive.scrutinized_count, definitive.scrutiny_unknown_count) == (0, 1)
    assert "unknown" in definitive.next_step


def test_polling_stations_require_a_polling_place(api):
    with pytest.raises(ToolError) as info:
        run(tools.elecciones29n_get_polling_stations(GetPollingStationsInput(scope_id=MADRID_PROVINCE)))
    assert "level=110" in str(info.value) and "elecciones29n_search_scopes" in str(info.value)
    assert api.scope_calls() == []


def test_unpublished_polling_stations_are_reported_as_not_published(api):
    api.failures[LOCAL_MESAS] = html_error(404)
    with pytest.raises(ToolError) as info:
        run(tools.elecciones29n_get_polling_stations(GetPollingStationsInput(scope_id=CASA_DEL_RELOJ)))
    assert "not published yet" in str(info.value)
    api.failures.clear()
    api.overrides[LOCAL_MESAS] = {}
    with pytest.raises(ToolError) as info:
        run(tools.elecciones29n_get_polling_stations(GetPollingStationsInput(scope_id=CASA_DEL_RELOJ)))
    assert "not published yet" in str(info.value)


# ---------------------------------------------------------------------------
# Tally sheets (getImagen) and the PDF resource template
# ---------------------------------------------------------------------------

MESA = "2807903650A"
IMAGE_PATH = f"{SCOPE_DATA}/getImagen/{MESA}/2"
TALLY_URI = f"elecciones29n://tally-sheet/congreso/{MESA}"


def _tally_payload(**changes):
    payload = read_fixture("synthetic_tally_sheet")
    payload.update(changes)
    return payload


def _pdf_bytes():
    return base64.b64decode(read_fixture("synthetic_tally_sheet")["encodingBinary"])


def test_tally_sheet_is_not_requested_while_records_are_unpublished(api):
    with pytest.raises(ToolError) as info:
        run(tools.elecciones29n_get_tally_sheet(GetTallySheetInput(mesa_code=MESA)))
    assert "scrutinyRecordsAvailable" in str(info.value)
    assert api.scope_calls() == []


def test_tally_sheet_metadata_and_resource_link(api):
    api.config_changes["scrutinyRecordsAvailable"] = True
    api.overrides[IMAGE_PATH] = _tally_payload()
    result = run(tools.elecciones29n_get_tally_sheet(GetTallySheetInput(mesa_code=MESA.lower())))
    assert isinstance(result, CallToolResult)
    data = result.structured_content
    pdf = _pdf_bytes()
    assert (data["mesa_code"], data["label"], data["election_code"]) == (MESA, "03-650-A", 2)
    assert (data["size_bytes"], data["sha256"]) == (len(pdf), hashlib.sha256(pdf).hexdigest())
    assert (data["sent_at"], data["processing_state"], data["document_type"]) == (
        "2026-11-29T21:45:12.000+00:00", "3", 1)
    assert data["scope_id"] == "00000000000000000000aa01" and data["resource_uri"] == TALLY_URI
    assert data["mime_type"] == "application/pdf"
    links = [block for block in result.content if block.type == "resource_link"]
    assert [(str(link.uri), link.mime_type, link.size) for link in links] == [(TALLY_URI, "application/pdf", len(pdf))]
    encoded = read_fixture("synthetic_tally_sheet")["encodingBinary"]
    text = " ".join(block.text for block in result.content if block.type == "text")
    assert encoded[:40] not in text and encoded[:40] not in json.dumps(data)


@pytest.mark.parametrize(
    "payload, message",
    [
        ({"encodingBinary": "%%% not base64 %%%"}, "base64"),
        ({"encodingBinary": base64.b64encode(b"GIF89a....").decode()}, "PDF"),
        ({"encodingBinary": None}, "not published yet"),
    ],
)
def test_invalid_tally_sheets_become_tool_errors(api, payload, message):
    api.config_changes["scrutinyRecordsAvailable"] = True
    api.overrides[IMAGE_PATH] = _tally_payload(**payload)
    with pytest.raises(ToolError) as info:
        run(tools.elecciones29n_get_tally_sheet(GetTallySheetInput(mesa_code=MESA)))
    assert message in str(info.value)


def test_oversized_tally_sheets_are_rejected(api, monkeypatch):
    api.config_changes["scrutinyRecordsAvailable"] = True
    api.overrides[IMAGE_PATH] = _tally_payload()
    monkeypatch.setattr(tools, "MAX_TALLY_SHEET_BYTES", 100)
    with pytest.raises(ToolError) as info:
        run(tools.elecciones29n_get_tally_sheet(GetTallySheetInput(mesa_code=MESA)))
    assert "too large" in str(info.value)


@pytest.mark.parametrize("outcome", ["404", "null"])
def test_unpublished_tally_sheet(api, outcome):
    api.config_changes["scrutinyRecordsAvailable"] = True
    if outcome == "404":
        api.failures[IMAGE_PATH] = html_error(404)
    else:
        api.overrides[IMAGE_PATH] = None
    with pytest.raises(ToolError) as info:
        run(tools.elecciones29n_get_tally_sheet(GetTallySheetInput(mesa_code=MESA)))
    assert "not published yet" in str(info.value)
    assert "elecciones29n_get_polling_stations" in str(info.value)


def test_tally_sheet_resource_serves_the_pdf_blob(api):
    api.config_changes["scrutinyRecordsAvailable"] = True
    api.overrides[IMAGE_PATH] = _tally_payload()

    async def scenario():
        async with Client(tools.mcp) as client:
            called = await client.call_tool("elecciones29n_get_tally_sheet", {"params": {"mesa_code": MESA}})
            read = await client.read_resource(TALLY_URI)
            return called, read

    called, read = run(scenario())
    assert called.is_error is False and called.structured_content["resource_uri"] == TALLY_URI
    blob = read.contents[0]
    assert blob.mime_type == "application/pdf"
    assert base64.b64decode(blob.blob) == _pdf_bytes()
    assert api.calls.count(IMAGE_PATH) == 1  # the resource read reuses the cached PDF


def test_tally_sheet_resource_rejects_invalid_identifiers(api):
    async def scenario(uri):
        async with Client(tools.mcp) as client:
            try:
                await client.read_resource(uri)
            except MCPError as error:
                return error
        raise AssertionError("the resource read should fail")

    invalid_code = run(scenario("elecciones29n://tally-sheet/congreso/12345"))
    assert invalid_code.code == INVALID_PARAMS and "elecciones29n_get_polling_stations" in str(invalid_code)
    invalid_chamber = run(scenario("elecciones29n://tally-sheet/cortes/2807903650A"))
    assert invalid_chamber.code == INVALID_PARAMS and "congreso" in str(invalid_chamber)
    unpublished = run(scenario(TALLY_URI))  # scrutinyRecordsAvailable is false in the fixture
    assert "scrutinyRecordsAvailable" in str(unpublished)
    assert api.scope_calls() == []


# ---------------------------------------------------------------------------
# Config phase lagging behind the published count
# ---------------------------------------------------------------------------


def _started_night_scope(fixture="scope_night_nacional_nomap"):
    payload = read_fixture(fixture)
    escrutinio = payload["scope"]["escrutinio"]
    escrutinio["votosTotales"] = {"pro": 200, "def": 0}
    escrutinio["mesasEscrutadas"] = {"pro": 3, "def": 0}
    escrutinio["porcMesasEscrutadas"] = {"pro": 0.01, "def": 0.0}
    escrutinio["partidos"][1]["votos"] = {"pro": 120, "def": 0}
    return payload


def _started_winners_map():
    payload = read_fixture("scope_night_top_ganadores_map30")
    entry = payload["mapa"][0]["escrutinio"]
    entry["porcCensoNocheEscrutado"] = {"pro": 1.5, "def": 0.0}
    entry["votosTotales"] = {"pro": 200, "def": 0}
    entry["partidos"] = [
        {"codigo": "1", "cargos": {"pro": 0, "def": 0}, "votos": {"pro": 120, "def": 0},
         "porcentaje": {"pro": 60.0, "def": 0.0}},
    ]
    return payload


def test_status_and_turnout_guidance_point_to_21h(api):
    status = run(tools.elecciones29n_get_status())
    assert "21:00" in status.next_step and "20:00" not in status.next_step
    result = run(tools.elecciones29n_get_scope_results(GetScopeResultsInput(scope_id=SPAIN)))
    assert "21:00" in result.next_step and "20:00" not in result.next_step


def test_scope_results_report_the_count_when_the_config_phase_lags(api, monkeypatch):
    monkeypatch.setattr(tools, "_utcnow", lambda: EVENING)
    api.overrides[NIGHT_SPAIN] = _started_night_scope()
    result = run(tools.elecciones29n_get_scope_results(GetScopeResultsInput(scope_id=SPAIN)))
    assert result.phase == 1  # the phase stays as the config reports it
    assert result.count_published is True
    assert result.count.started is True and result.count.total_votes == 200
    assert result.count.parties[0].votes == 120
    assert result.turnout.latest_published.turnout_pct is not None  # from the day snapshot
    assert api.scope_calls() == [NIGHT_SPAIN, f"{SCOPE_DATA}/getScopeData/{SPAIN}/1/2/0/0"]
    assert result.phase_note and "phase" in result.phase_note
    assert "do not report party results" not in result.next_step
    assert result.source.api_endpoints[0].endswith(NIGHT_SPAIN)
    assert result.source.phase == 1


def test_scope_results_ignore_zeroed_night_data_while_the_config_is_in_phase_1(api, monkeypatch):
    # The pre-count night payload answers 200 with zeros and 2023 data: that is not a started count.
    monkeypatch.setattr(tools, "_utcnow", lambda: EVENING)
    result = run(tools.elecciones29n_get_scope_results(GetScopeResultsInput(scope_id=SPAIN)))
    assert result.count is None and result.count_published is False
    assert result.phase_note is None
    assert api.scope_calls() == [NIGHT_SPAIN, f"{SCOPE_DATA}/getScopeData/{SPAIN}/1/2/0/0"]
    assert "party results" in result.next_step


def test_scope_results_fall_back_to_day_data_when_the_night_probe_fails(api, monkeypatch):
    monkeypatch.setattr(tools, "_utcnow", lambda: EVENING)
    api.failures[NIGHT_SPAIN] = html_error(503)
    result = run(tools.elecciones29n_get_scope_results(GetScopeResultsInput(scope_id=SPAIN)))
    assert result.count is None and result.count_published is False
    assert result.turnout.latest_published is not None


def test_scope_results_children_follow_the_lagging_count(api, monkeypatch):
    monkeypatch.setattr(tools, "_utcnow", lambda: EVENING)
    payload = _started_winners_map()
    escrutinio = payload["scope"]["escrutinio"]
    escrutinio["votosTotales"] = {"pro": 200, "def": 0}
    api.overrides[WINNERS_SPAIN_30] = payload
    result = run(tools.elecciones29n_get_scope_results(GetScopeResultsInput(scope_id=SPAIN, children_level=30)))
    assert result.count_published is True
    assert api.scope_calls() == [WINNERS_SPAIN_30, f"{SCOPE_DATA}/getScopeData/{SPAIN}/1/2/0/0"]
    assert result.children[0].census_counted_pct == 1.5
    assert result.children[0].leading_party.acronym == "PSOE"


def test_winners_map_reports_the_count_when_the_config_phase_lags(api, monkeypatch):
    monkeypatch.setattr(tools, "_utcnow", lambda: EVENING)
    api.overrides[WINNERS_SPAIN_30] = _started_winners_map()
    result = run(tools.elecciones29n_get_winners_map(GetWinnersMapInput(scope_id=SPAIN, level=30)))
    assert result.phase == 1
    assert result.count_started is True and result.count_published is True
    assert result.territories[0].winner.acronym == "PSOE"
    assert result.phase_note and "phase" in result.phase_note
    assert result.source.api_endpoints == [f"{tools.BASE_URL}{WINNERS_SPAIN_30}"]


def test_winners_map_with_zeroed_night_data_in_phase_1_reports_no_winners(api, monkeypatch):
    monkeypatch.setattr(tools, "_utcnow", lambda: EVENING)
    result = run(tools.elecciones29n_get_winners_map(GetWinnersMapInput(scope_id=SPAIN, level=30)))
    assert api.scope_calls() == [WINNERS_SPAIN_30]
    assert result.count_started is False and result.count_published is False
    assert result.territories == [] and result.tally == []
    assert "not started" in result.next_step


def test_winners_map_night_probe_failure_in_phase_1_is_not_an_error(api, monkeypatch):
    monkeypatch.setattr(tools, "_utcnow", lambda: EVENING)
    api.failures[WINNERS_SPAIN_30] = html_error(404)
    result = run(tools.elecciones29n_get_winners_map(GetWinnersMapInput(scope_id=SPAIN, level=30)))
    assert result.count_started is False and result.territories == []


# ---------------------------------------------------------------------------
# Unexpected payloads and unvalidated endpoints
# ---------------------------------------------------------------------------


def html_200():
    return tools.UnexpectedContentError(200, "text/html", "https://example.org/x")


def test_winners_map_with_an_invalid_payload_is_an_error_not_an_empty_map(api):
    api.phase = 2
    api.overrides[WINNERS_SPAIN_30] = {"error": "Internal error"}
    with pytest.raises(ToolError) as info:
        run(tools.elecciones29n_get_winners_map(GetWinnersMapInput(scope_id=SPAIN, level=30)))
    assert "unexpected" in str(info.value)


def test_scope_children_with_an_invalid_payload_is_an_error(api):
    api.phase = 2
    payload = read_fixture("scope_night_top_ganadores_map30")
    del payload["mapa"]
    api.overrides[WINNERS_SPAIN_30] = payload
    with pytest.raises(ToolError) as info:
        run(tools.elecciones29n_get_scope_results(GetScopeResultsInput(scope_id=SPAIN, children_level=30)))
    assert "unexpected" in str(info.value)


def test_html_200_is_not_reported_as_not_published(api):
    api.failures[LOCAL_MESAS] = html_200()
    with pytest.raises(ToolError) as info:
        run(tools.elecciones29n_get_polling_stations(GetPollingStationsInput(scope_id=CASA_DEL_RELOJ)))
    assert "not published yet" not in str(info.value) and "web page" in str(info.value)
    api.config_changes["scrutinyRecordsAvailable"] = True
    api.failures[IMAGE_PATH] = html_200()
    with pytest.raises(ToolError) as info:
        run(tools.elecciones29n_get_tally_sheet(GetTallySheetInput(mesa_code=MESA)))
    assert "not published yet" not in str(info.value) and "web page" in str(info.value)


def test_polling_stations_accept_a_root_list(api):
    api.overrides[LOCAL_MESAS] = read_fixture("synthetic_local_mesas")["mapa"]
    result = run(tools.elecciones29n_get_polling_stations(GetPollingStationsInput(scope_id=CASA_DEL_RELOJ)))
    assert result.total == 3 and result.scrutinized_count == 1


def test_polling_stations_with_an_unexpected_shape_are_not_reported_as_unpublished(api):
    api.overrides[LOCAL_MESAS] = {"message": "Internal error"}
    with pytest.raises(ToolError) as info:
        run(tools.elecciones29n_get_polling_stations(GetPollingStationsInput(scope_id=CASA_DEL_RELOJ)))
    assert "unexpected" in str(info.value) and "not published yet" not in str(info.value)


def test_unknown_tally_availability_is_not_false(api):
    api.config_changes["scrutinyRecordsAvailable"] = None
    api.overrides[LOCAL_MESAS] = read_fixture("synthetic_local_mesas")
    stations = run(tools.elecciones29n_get_polling_stations(GetPollingStationsInput(scope_id=CASA_DEL_RELOJ)))
    assert stations.tally_sheets_available is None
    assert "does not say" in stations.next_step
    api.overrides[IMAGE_PATH] = _tally_payload()
    result = run(tools.elecciones29n_get_tally_sheet(GetTallySheetInput(mesa_code=MESA)))
    assert IMAGE_PATH in api.calls
    assert result.structured_content["size_bytes"] == len(_pdf_bytes())


@pytest.mark.parametrize(
    "content, mime_type",
    [
        (b"\xff\xd8\xff\xe0" + b"0" * 32, "image/jpeg"),
        (b"\x89PNG\r\n\x1a\n" + b"0" * 32, "image/png"),
        (b"II*\x00" + b"0" * 32, "image/tiff"),
        (b"MM\x00*" + b"0" * 32, "image/tiff"),
    ],
)
def test_tally_sheet_images_are_served_with_their_mime_type(api, content, mime_type):
    api.config_changes["scrutinyRecordsAvailable"] = True
    api.overrides[IMAGE_PATH] = _tally_payload(encodingBinary=base64.b64encode(content).decode())
    result = run(tools.elecciones29n_get_tally_sheet(GetTallySheetInput(mesa_code=MESA)))
    assert result.structured_content["mime_type"] == mime_type
    links = [block for block in result.content if block.type == "resource_link"]
    assert links[0].mime_type == mime_type


def test_tally_sheet_tolerates_url_safe_and_unpadded_base64(api):
    api.config_changes["scrutinyRecordsAvailable"] = True
    pdf = _pdf_bytes() + b"\xfb\xff"  # bytes that encode to '-' / '_' in the URL-safe alphabet
    encoded = base64.urlsafe_b64encode(pdf).decode().rstrip("=")
    api.overrides[IMAGE_PATH] = _tally_payload(encodingBinary=encoded)
    result = run(tools.elecciones29n_get_tally_sheet(GetTallySheetInput(mesa_code=MESA)))
    assert result.structured_content["size_bytes"] == len(pdf)
    assert result.structured_content["mime_type"] == "application/pdf"


def test_count_hidden_by_the_website_is_flagged_not_published(api):
    api.phase = 2
    payload = _started_night_scope()
    payload["scope"]["showEscrutinio"] = False
    api.overrides[NIGHT_SPAIN] = payload
    result = run(tools.elecciones29n_get_scope_results(GetScopeResultsInput(scope_id=SPAIN)))
    assert result.website_shows_count is False
    assert result.count.started is True and result.count_published is False
    assert "showEscrutinio" in result.next_step


def test_count_hidden_by_the_website_does_not_count_as_a_phase_lag(api, monkeypatch):
    monkeypatch.setattr(tools, "_utcnow", lambda: EVENING)
    payload = _started_night_scope()
    payload["scope"]["showEscrutinio"] = False
    api.overrides[NIGHT_SPAIN] = payload
    result = run(tools.elecciones29n_get_scope_results(GetScopeResultsInput(scope_id=SPAIN)))
    assert result.count is None and result.count_published is False


def test_shown_count_is_published(api):
    api.phase = 2
    api.overrides[NIGHT_SPAIN] = _started_night_scope()
    result = run(tools.elecciones29n_get_scope_results(GetScopeResultsInput(scope_id=SPAIN)))
    assert result.website_shows_count is True and result.count_published is True


MADRID_CITY = "0000000000000000002ad8b6"
ARGANZUELA = "0000000000000000a75d2f94"


def test_polling_places_of_a_municipality(api):
    city = run(tools.elecciones29n_search_scopes(SearchScopesInput(queries=["28079"])))
    assert city.scopes[0].scope_id == MADRID_CITY and city.scopes[0].polling_places == 2
    assert "parent_scope_id" in city.next_step
    listed = run(tools.elecciones29n_search_scopes(SearchScopesInput(parent_scope_id=MADRID_CITY, level="local")))
    assert listed.parent_scope_id == MADRID_CITY
    assert sorted(s.name for s in listed.scopes) == ["AGENCIA EMPLEO LOS CARMENES", "C.C. CASA DEL RELOJ-NAVE DE TERNERAS"]
    assert {s.level for s in listed.scopes} == {110} and listed.total_matches == 2
    assert "elecciones29n_get_polling_stations" in listed.next_step
    named = run(tools.elecciones29n_search_scopes(SearchScopesInput(queries=["reloj"], parent_scope_id=MADRID_CITY)))
    assert [s.scope_id for s in named.scopes] == [CASA_DEL_RELOJ]
    # Without a level, every direct child of the municipality is listed (district included).
    every = run(tools.elecciones29n_search_scopes(SearchScopesInput(parent_scope_id=MADRID_CITY)))
    assert every.total_matches == 3


def test_district_has_no_polling_places_in_the_nomenclator(api):
    result = run(tools.elecciones29n_search_scopes(SearchScopesInput(parent_scope_id=ARGANZUELA, level=110)))
    assert result.scopes == []
    assert "municipality" in result.next_step


def test_unknown_parent_scope_is_an_error(api):
    with pytest.raises(ToolError) as info:
        run(tools.elecciones29n_search_scopes(SearchScopesInput(parent_scope_id="0" * 24)))
    assert "parent_scope_id" in str(info.value)


# ---------------------------------------------------------------------------
# Polling places (level 110): no per-place results or page on the website
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("phase", [1, 2])
def test_polling_place_results_403_explains_the_website_does_not_publish_them(api, phase):
    # Live on 2026-11-29: getScopeData of a polling place answers 403 (day and night), also to
    # the website's own browser, so the User-Agent hint would be a false lead.
    api.phase = phase
    for moment in (0, 1):
        api.failures[f"{SCOPE_DATA}/getScopeData/{CASA_DEL_RELOJ}/1/2/{moment}/0"] = html_error(403)
    with pytest.raises(ToolError) as info:
        run(tools.elecciones29n_get_scope_results(GetScopeResultsInput(scope_id=CASA_DEL_RELOJ)))
    message = str(info.value)
    assert "does not publish results per polling place" in message
    assert "elecciones29n_get_polling_stations" in message and "MADRID" in message
    assert "USER_AGENT" not in message


def test_other_levels_keep_the_user_agent_hint_on_403(api):
    api.phase = 2
    api.failures[NIGHT_SPAIN] = html_error(403)
    with pytest.raises(ToolError) as info:
        run(tools.elecciones29n_get_scope_results(GetScopeResultsInput(scope_id=SPAIN)))
    assert "ELECCIONES29N_USER_AGENT" in str(info.value)


def test_polling_places_have_no_official_page(api):
    result = run(tools.elecciones29n_search_scopes(SearchScopesInput(queries=["Casa del Reloj"], level="local")))
    assert result.scopes[0].official_url is None
    api.overrides[LOCAL_MESAS] = read_fixture("synthetic_local_mesas")
    stations = run(tools.elecciones29n_get_polling_stations(GetPollingStationsInput(scope_id=CASA_DEL_RELOJ)))
    # The source page is the municipality's (index 5 in the fixture nomenclator), not the polling place's.
    assert stations.source.official_url == f"{WEB_URL}/avances/5"


def test_count_next_step_leads_with_the_census_share_like_the_website(api):
    # The website headline ("Totalizado") is the share of the census counted; the share of
    # polling stations counted is higher early in the night (35.14 % vs 29.45 % in the audit).
    api.phase = 2
    night = read_fixture("scope_night_nacional_nomap")
    escrutinio = night["scope"]["escrutinio"]
    escrutinio["mesasEscrutadas"] = {"pro": 20000, "def": 0}
    escrutinio["porcMesasEscrutadas"] = {"pro": 35.14, "def": 0.0}
    escrutinio["porcCensoNocheEscrutado"] = {"pro": 29.45, "def": 0.0}
    api.overrides[NIGHT_SPAIN] = night
    result = run(tools.elecciones29n_get_scope_results(GetScopeResultsInput(scope_id=SPAIN, data_source="pro")))
    assert result.count.census_counted_pct == 29.45 and result.count.counted_pct == 35.14
    step = result.next_step
    assert step.index("29.45% of the census counted") < step.index("35.14% of polling stations")
    assert "census_counted_pct" in step


def test_senate_count_reports_seats_per_party_and_votes_per_candidate(api):
    api.phase = 2
    night_path = f"{SCOPE_DATA}/getScopeData/{MADRID_PROVINCE}/2/3/1/0"
    api.overrides[night_path] = read_fixture("scope_count_senado_provincia_nomap")
    result = run(tools.elecciones29n_get_scope_results(
        GetScopeResultsInput(scope_id=MADRID_PROVINCE, chamber="senado", data_source="pro")))
    assert result.count.votes_per_candidate is True
    assert result.count.parties[0].seats == 3 and result.count.parties[0].votes is None
    assert "per candidate" in result.next_step and "count.candidates" in result.next_step
    assert "Report votes, percentages and seats from 'count.parties'" not in result.next_step


def test_senate_count_points_to_the_separate_2023_table_and_never_calls_candidacies_new(api):
    api.phase = 2
    night_path = f"{SCOPE_DATA}/getScopeData/{MADRID_PROVINCE}/2/3/1/0"
    api.overrides[night_path] = read_fixture("scope_count_senado_provincia_nomap")
    result = run(tools.elecciones29n_get_scope_results(
        GetScopeResultsInput(scope_id=MADRID_PROVINCE, chamber="senado", data_source="pro")))
    assert result.count.previous_call.comparable is False
    assert "count.previous_call" in result.next_step and "not comparable" in result.next_step
    assert "never call" in result.next_step


def test_winners_map_entries_carry_the_last_seat_duel(api):
    api.phase = 2
    api.overrides[WINNERS_SPAIN_30] = read_fixture("scope_count_top_ganadores_last_seat_map30")
    result = run(tools.elecciones29n_get_winners_map(GetWinnersMapInput(scope_id=SPAIN, level=30, data_source="pro")))
    coruna = next(t for t in result.territories if t.name == "A CORUÑA")
    assert coruna.last_seat.margin_level == "very_tight" and coruna.last_seat.challenger_votes_short == 839
    assert api.scope_calls() == [WINNERS_SPAIN_30]


# ---------------------------------------------------------------------------
# Children ordering and party focus
# ---------------------------------------------------------------------------

PARTIES_PATH = "/backend-difu/nomenclator/getPartidosColorAgrup"


def _last_seat_winners_map():
    payload = read_fixture("scope_night_top_ganadores_map30")
    payload["mapa"] = read_fixture("scope_count_top_ganadores_last_seat_map30")["mapa"]
    return payload


def test_scope_children_follow_a_party_sorted_by_its_share(api):
    api.phase = 2
    api.overrides[WINNERS_SPAIN_30] = _last_seat_winners_map()
    api.overrides[PARTIES_PATH] = catalog_payload()
    result = run(tools.elecciones29n_get_scope_results(GetScopeResultsInput(
        scope_id=SPAIN, children_level=30, children_party="psoe", children_sort_by="party_votes_pct",
        children_limit=2, data_source="pro",
    )))
    assert result.children_party.acronym == "PSOE" and set(result.children_party.codes) == {"1", "54", "68"}
    assert (result.children_sort_by, result.children_order) == ("party_votes_pct", "desc")
    # The limit keeps the top N after sorting; the total still counts every child.
    assert [c.name for c in result.children] == ["ALBACETE", "ARABA/ÁLAVA"]
    assert (result.children_total, result.children_truncated) == (3, True)
    assert [(c.party_result.code, c.party_result.rank) for c in result.children] == [("1", 2), ("68", 1)]
    assert "party_result" in result.next_step and "top 3" in result.next_step


def test_children_options_need_children_level_and_party_sorts_need_a_party():
    with pytest.raises(ValueError) as no_level:
        GetScopeResultsInput(scope_id=SPAIN, children_party="PP")
    assert "children_level" in str(no_level.value)
    with pytest.raises(ValueError) as no_party:
        GetScopeResultsInput(scope_id=SPAIN, children_level=30, children_sort_by="party_votes_pct")
    assert "children_party" in str(no_party.value)
    with pytest.raises(ValueError):
        GetWinnersMapInput(scope_id=SPAIN, level=30, sort_by="party_votes_pct")


def test_unknown_party_fails_before_reading_the_scope(api):
    api.phase = 2
    with pytest.raises(ToolError) as info:
        run(tools.elecciones29n_get_scope_results(
            GetScopeResultsInput(scope_id=SPAIN, children_level=30, children_party="Partido Inexistente")))
    assert "elecciones29n_list_parties" in str(info.value)
    assert api.scope_calls() == []


def test_sorting_by_a_value_no_child_has_is_a_clear_error(api):
    api.phase = 2
    with pytest.raises(ToolError) as info:
        run(tools.elecciones29n_get_scope_results(GetScopeResultsInput(
            scope_id=SPAIN, children_level=30, children_sort_by="last_seat_votes_short")))
    assert "last_seat_votes_short" in str(info.value) and "provinces" in str(info.value)


def test_winners_map_sorted_by_closest_last_seat_with_a_party(api):
    api.phase = 2
    api.overrides[WINNERS_SPAIN_30] = read_fixture("scope_count_top_ganadores_last_seat_map30")
    api.overrides[PARTIES_PATH] = catalog_payload()
    result = run(tools.elecciones29n_get_winners_map(GetWinnersMapInput(
        scope_id=SPAIN, level=30, sort_by="last_seat_votes_short", party="PP", limit=2, data_source="pro")))
    assert [t.name for t in result.territories] == ["A CORUÑA", "ARABA/ÁLAVA"]
    assert (result.sort_by, result.order, result.party.code) == ("last_seat_votes_short", "asc", "7")
    assert [t.party_result.rank for t in result.territories] == [1, 3]
    # The tally still counts every territory, not only the ones shown.
    assert sum(t.territories_won for t in result.tally) == 3


# ---------------------------------------------------------------------------
# Full children detail
# ---------------------------------------------------------------------------

FULL_MADRID_90 = f"{SCOPE_DATA}/getScopeData/{MADRID_PROVINCE}/1/2/1/1/90"
SUMMARY_MADRID_90 = f"{SCOPE_DATA}/getScopeDataTopPartidosGanadores/{MADRID_PROVINCE}/1/2/1/1/90"
DAY_MADRID = f"{SCOPE_DATA}/getScopeData/{MADRID_PROVINCE}/1/2/0/0"


def test_full_children_detail_reads_the_full_children_route(api):
    api.phase = 2
    api.overrides[FULL_MADRID_90] = read_fixture("scope_count_full_children_map90")
    api.overrides[DAY_MADRID] = read_fixture("scope_day_nacional_nomap")
    result = run(tools.elecciones29n_get_scope_results(GetScopeResultsInput(
        scope_id=MADRID_PROVINCE, children_level=90, children_detail="full", data_source="pro")))
    assert api.scope_calls() == [FULL_MADRID_90, DAY_MADRID]
    assert (result.children_detail, result.children_warning) == ("full", None)
    madrid = next(c for c in result.children if c.name == "MADRID")
    assert madrid.parties[0].previous_votes_pct == 41.77 and madrid.census == 2424110
    assert result.count.started is True
    assert result.source.api_endpoints[0].endswith(FULL_MADRID_90)


def test_full_children_detail_falls_back_to_the_summary_map(api):
    api.phase = 2
    api.failures[FULL_MADRID_90] = html_error(403)
    api.overrides[SUMMARY_MADRID_90] = read_fixture("scope_count_top_ganadores_last_seat_map30") | {
        "scope": read_fixture("scope_night_top_ganadores_map30")["scope"]
    }
    api.overrides[DAY_MADRID] = read_fixture("scope_day_nacional_nomap")
    result = run(tools.elecciones29n_get_scope_results(GetScopeResultsInput(
        scope_id=MADRID_PROVINCE, children_level=90, children_detail="full", data_source="pro")))
    assert api.scope_calls() == [FULL_MADRID_90, SUMMARY_MADRID_90, DAY_MADRID]
    assert result.children_detail == "summary"
    assert "403" in result.children_warning and "summary" in result.children_warning
    assert result.children_warning in result.next_step
    assert result.children[0].parties is None


def test_party_delta_sort_needs_the_full_detail():
    with pytest.raises(ValueError) as info:
        GetScopeResultsInput(scope_id=SPAIN, children_level=30, children_party="PP", children_sort_by="party_delta_pct")
    assert "children_detail='full'" in str(info.value)
    with pytest.raises(ValueError):
        GetScopeResultsInput(scope_id=SPAIN, children_detail="full")


# ---------------------------------------------------------------------------
# Congreso home payload (getHome/2): España and every province in one request
# ---------------------------------------------------------------------------

HOME_CONGRESO = f"{SCOPE_DATA}/getHome/2"
DAY_SPAIN = f"{SCOPE_DATA}/getScopeData/{SPAIN}/1/2/0/0"


def _home_parties():
    return catalog_payload({**EXTRA_CONGRESO_PARTIES, "24": ("PSIB-PSOE", "1")})


def test_spain_full_province_children_come_from_the_home_payload(api):
    api.phase = 2
    api.overrides[HOME_CONGRESO] = read_fixture("home_congreso_count")
    result = run(tools.elecciones29n_get_scope_results(GetScopeResultsInput(
        scope_id=SPAIN, children_level=30, children_detail="full", data_source="pro")))
    # One request: the home payload also carries the constitution and the turnout updates.
    assert api.scope_calls() == [HOME_CONGRESO]
    assert result.turnout.latest_published is not None and result.constitution is not None
    assert result.count.started is True and result.count.parties[0].code == "7"
    assert result.children_detail == "full" and [c.name for c in result.children] == [
        "ILLES BALEARS", "A CORUÑA", "MADRID"
    ]
    madrid = result.children[2]
    assert (madrid.parties[0].code, madrid.parties[0].seats, madrid.parties[0].previous_votes_pct) == ("7", 16, 40.54)
    assert madrid.last_seat is not None
    assert result.source.api_endpoints == [f"{tools.BASE_URL}{HOME_CONGRESO}"]


def test_spain_summary_children_keep_the_winners_map(api):
    # The home payload carries no website winner marker nor tie counters: the summary stays on the map.
    api.phase = 2
    run(tools.elecciones29n_get_scope_results(GetScopeResultsInput(scope_id=SPAIN, children_level=30)))
    assert api.scope_calls() == [WINNERS_SPAIN_30, DAY_SPAIN]


def test_home_payload_failure_falls_back_to_the_winners_map(api):
    api.phase = 2
    api.failures[HOME_CONGRESO] = html_error(503)
    result = run(tools.elecciones29n_get_scope_results(GetScopeResultsInput(
        scope_id=SPAIN, children_level=30, children_detail="full")))
    assert api.scope_calls() == [HOME_CONGRESO, WINNERS_SPAIN_30, DAY_SPAIN]
    assert result.children_detail == "summary" and "503" in result.children_warning


def test_party_breakdown_reads_every_province_from_one_request(api):
    api.phase = 2
    api.overrides[HOME_CONGRESO] = read_fixture("home_congreso_count")
    api.overrides[PARTIES_PATH] = _home_parties()
    result = run(tools.elecciones29n_get_party_breakdown(GetPartyBreakdownInput(party="PSOE", data_source="pro")))
    assert api.scope_calls() == [HOME_CONGRESO]
    assert result.party.acronym == "PSOE" and "24" in result.party.codes
    spain = result.national.result
    assert (spain.code, spain.votes, spain.votes_pct, spain.seats, spain.rank) == ("1", 4709389, 29.57, 118, 2)
    assert (spain.previous_votes_pct, spain.delta_votes_pct) == (31.68, -2.11)
    assert result.national.census_counted_pct == 56.4
    rows = {t.name: t.result for t in result.territories}
    # Each province reports the brand of the group that runs there.
    assert (rows["ILLES BALEARS"].code, rows["ILLES BALEARS"].seats, rows["ILLES BALEARS"].delta_seats) == ("24", 2, -1)
    assert rows["A CORUÑA"].code == "54" and rows["MADRID"].code == "1"
    assert (result.total, result.count_started, result.count_published) == (3, True, True)
    assert "census_counted_pct" in result.next_step


def test_party_breakdown_sorts_provinces(api):
    api.phase = 2
    api.overrides[HOME_CONGRESO] = read_fixture("home_congreso_count")
    api.overrides[PARTIES_PATH] = _home_parties()
    result = run(tools.elecciones29n_get_party_breakdown(
        GetPartyBreakdownInput(party="PSOE", data_source="pro", sort_by="votes_pct")))
    assert [t.name for t in result.territories] == ["A CORUÑA", "ILLES BALEARS", "MADRID"]
    assert (result.sort_by, result.order) == ("votes_pct", "desc")


def test_party_breakdown_before_the_count_reads_no_results(api):
    result = run(tools.elecciones29n_get_party_breakdown(GetPartyBreakdownInput(party="PSOE")))
    assert api.scope_calls() == []
    assert result.count_started is False and result.territories == [] and result.national is None
    assert "not started" in result.next_step


def test_party_breakdown_is_congreso_only(api):
    with pytest.raises(ToolError) as info:
        run(tools.elecciones29n_get_party_breakdown(GetPartyBreakdownInput(party="PP", chamber="senado")))
    assert "children_party" in str(info.value)
    assert api.scope_calls() == []


# ---------------------------------------------------------------------------
# Elected members (Senate full maps)
# ---------------------------------------------------------------------------

BALEARES = "0000000000000000000002da"
SENATE_MAP_SPAIN_30 = f"{SCOPE_DATA}/getScopeData/{SPAIN}/2/3/1/1/30"
SENATE_MAP_BALEARES_70 = f"{SCOPE_DATA}/getScopeData/{BALEARES}/2/3/1/1/70"
NOMENCLATOR_PATH = "/backend-difu/nomenclator/getNomenclator"
# Senate 11-26 candidacies of the live catalog used by the Senate full-map samples.
EXTRA_SENATE_PARTIES = {
    "7": ("PP", "7"),
    "87": ("PSIB-PSOE-MÉS PER MALLORCA-SUMAR-EUIB", "87"),
    "98": ("SDP (PSOE-MS)", "84"),
    "146": ("SDP (PSOE-MM-IU-MS)", "84"),
}


def _serve_senate_maps(api, phase=2):
    api.phase = phase
    api.overrides["/backend-difu/nomenclator/getPartidosColorAgrup"] = catalog_payload(EXTRA_SENATE_PARTIES, elec=3)
    api.overrides[SENATE_MAP_SPAIN_30] = read_fixture("scope_count_senado_full_map30")
    api.overrides[SENATE_MAP_BALEARES_70] = read_fixture("scope_count_senado_full_baleares_map70")


def _zero_counts(payload):
    for entry in payload["mapa"]:
        for key in ("mesasEscrutadas", "porcMesasEscrutadas", "porcCensoNocheEscrutado", "censoNocheEscrutado", "votosTotales"):
            entry["escrutinio"][key] = {"pro": 0, "def": 0}
    return payload


def test_elected_senators_of_every_constituency_with_the_island_ones(api):
    _serve_senate_maps(api)
    result = run(tools.elecciones29n_get_elected(GetElectedInput(chamber="senado")))
    # One national provinces map plus the islands of each province made of island constituencies.
    assert api.scope_calls() == [SENATE_MAP_SPAIN_30, SENATE_MAP_BALEARES_70]
    assert NOMENCLATOR_PATH not in api.calls
    assert [c.name for c in result.constituencies] == [
        "A CORUÑA", "CEUTA", "EIVISSA", "FORMENTERA", "MALLORCA", "MENORCA", "MADRID"]
    assert (result.names_published, result.count_started, result.count_published) == (True, True, True)
    assert result.seats_at_stake == 209
    assert result.elected_total == len(result.elected) == 13
    first = result.elected[0]
    assert (first.name, first.party_code, first.party_acronym, first.votes, first.votes_pct) == (
        "José Manuel Rey Varela", "7", "PP", 26861, 49.01)
    assert (first.constituency.scope_id, first.constituency.name, first.constituency.level) == (
        "0000000000000000000005fa", "A CORUÑA", 30)
    mallorca = [s for s in result.elected if s.constituency.name == "MALLORCA"]
    assert [(s.name, s.party_acronym) for s in mallorca] == [
        ("Sebastià Sagreras Ballester", "PP"),
        ("María Belén Bordils Girona", "PP"),
        ("Catalina Cladera Crespí", "PSIB-PSOE-MÉS PER MALLORCA-SUMAR-EUIB"),
    ]
    assert mallorca[0].constituency.level == 70 and mallorca[0].constituency.level_label == "ISLA"
    assert [(p.acronym, p.elected) for p in result.parties] == [
        ("PP", 10), ("PSIB-PSOE-MÉS PER MALLORCA-SUMAR-EUIB", 1), ("SDP (PSOE-MM-IU-MS)", 1), ("SDP (PSOE-MS)", 1)]
    by_name = {c.name: c for c in result.constituencies}
    assert (by_name["A CORUÑA"].count_started, by_name["A CORUÑA"].elected_count) == (True, 4)
    assert by_name["A CORUÑA"].census_counted_pct == 7.93
    assert by_name["A CORUÑA"].polling_stations_counted_pct == 13.87
    # Not counted yet: no senator is named there, whatever the payload flags say.
    assert (by_name["CEUTA"].count_started, by_name["CEUTA"].elected_count, by_name["CEUTA"].seats_at_stake) == (
        False, None, 2)
    assert all(s.constituency.name not in ("CEUTA", "FORMENTERA") for s in result.elected)
    # The website flags the 2023 baseline of Eivissa and Formentera (one constituency in 2023).
    assert "2023" in by_name["EIVISSA"].note and "Formentera" in by_name["FORMENTERA"].note
    assert by_name["MALLORCA"].note is None
    assert result.unavailable_breakdowns == []
    assert "provisional" in result.next_step and "census_counted_pct" in result.next_step
    assert result.source.official_url == f"{WEB_URL}/escrutinio/senado"
    assert result.source.api_endpoints == [
        f"{tools.BASE_URL}{SENATE_MAP_SPAIN_30}", f"{tools.BASE_URL}{SENATE_MAP_BALEARES_70}"]
    assert result.source.chamber == "senado" and result.data_source == "pro"


def test_elected_senators_are_null_before_counting_starts(api):
    _serve_senate_maps(api)
    api.overrides[SENATE_MAP_SPAIN_30] = _zero_counts(read_fixture("scope_count_senado_full_map30"))
    api.overrides[SENATE_MAP_BALEARES_70] = _zero_counts(read_fixture("scope_count_senado_full_baleares_map70"))
    result = run(tools.elecciones29n_get_elected(GetElectedInput(chamber="senado")))
    assert result.elected is None and result.elected_total is None
    assert result.count_started is False and result.count_published is False
    assert result.parties == []
    assert all(c.elected_count is None and c.count_started is False for c in result.constituencies)
    assert "not started" in result.next_step


def test_elected_before_polls_close_reads_no_scope_data(api):
    result = run(tools.elecciones29n_get_elected(GetElectedInput(chamber="senado")))
    assert api.scope_calls() == []
    assert result.elected is None and result.count_started is False
    assert "21:00" in result.next_step
    assert result.source.api_endpoints == [f"{tools.BASE_URL}{CONFIG_PATH}"]


def test_elected_senators_follow_the_count_when_the_config_phase_lags(api, monkeypatch):
    _serve_senate_maps(api, phase=1)
    monkeypatch.setattr(tools, "_utcnow", lambda: EVENING)
    result = run(tools.elecciones29n_get_elected(GetElectedInput(chamber="senado")))
    assert result.phase == 1 and result.phase_note is not None
    assert result.elected_total == 13 and result.count_published is True


def test_elected_deputies_are_not_published(api):
    api.phase = 2
    result = run(tools.elecciones29n_get_elected(GetElectedInput(chamber="congreso")))
    assert api.scope_calls() == []
    assert result.names_published is False and result.count_started is None
    assert result.elected is None and result.elected_total is None and result.parties == []
    assert "elecciones29n_get_scope_results" in result.next_step and "invent" in result.next_step
    assert result.source.chamber == "congreso"


def test_elected_island_breakdown_failure_is_reported_not_hidden(api):
    _serve_senate_maps(api)
    api.failures[SENATE_MAP_BALEARES_70] = html_error(503)
    result = run(tools.elecciones29n_get_elected(GetElectedInput(chamber="senado")))
    assert [c.name for c in result.constituencies] == ["A CORUÑA", "CEUTA", "MADRID"]
    assert [(u.scope_id, u.name, u.reason) for u in result.unavailable_breakdowns] == [
        (BALEARES, "ILLES BALEARS", "Error 503")]
    assert result.elected_total == 8
    assert "ILLES BALEARS" in result.next_step and "later" in result.next_step
    assert result.source.api_endpoints == [f"{tools.BASE_URL}{SENATE_MAP_SPAIN_30}"]


def test_elected_count_hidden_by_the_website_is_not_published(api):
    _serve_senate_maps(api)
    hidden = read_fixture("scope_count_senado_full_map30")
    hidden["scope"]["showEscrutinio"] = False
    api.overrides[SENATE_MAP_SPAIN_30] = hidden
    result = run(tools.elecciones29n_get_elected(GetElectedInput(chamber="senado")))
    assert result.count_started is True and result.count_published is False
    assert "showEscrutinio" in result.next_step


def test_elected_with_an_invalid_map_is_an_error_not_an_empty_list(api):
    api.phase = 2
    api.overrides[SENATE_MAP_SPAIN_30] = {"scope": {}, "mapa": None}
    with pytest.raises(ToolError) as info:
        run(tools.elecciones29n_get_elected(GetElectedInput(chamber="senado")))
    assert "unexpected structure" in str(info.value)


def test_elected_input_requires_a_chamber_and_forbids_extra_fields():
    with pytest.raises(ValueError):
        GetElectedInput()
    with pytest.raises(ValueError):
        GetElectedInput(chamber="senado", scope_id=SPAIN)
