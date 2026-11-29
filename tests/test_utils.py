# SPDX-License-Identifier: MIT
"""Unit tests for elecciones29n_mcp.utils (search, value selection and normalizers).

Inputs are the trimmed live samples in tests/fixtures/ (fetched during phase 1, so
count figures are zero); phase-2 behaviour is tested on copies with injected values.
"""

import pytest
from conftest import EXTRA_CONGRESO_PARTIES, catalog_payload

from elecciones29n_mcp.utils import (
    InvalidConfigError,
    NomenclatorIndex,
    PartyCatalog,
    build_children,
    build_constitution,
    build_count,
    build_downloads,
    build_status_fields,
    build_turnout,
    build_winners,
    is_populated_apertura,
    normalize_text,
    official_scope_url,
    parse_polling_station_code,
    pick,
    sort_children,
    sort_winners,
    tally_winners,
)

SPAIN = "00000000000000000000000b"
MADRID_PROVINCE = "000000000000000000000b0e"
MADRID_CITY = "0000000000000000002ad8b6"
EIVISSA = "000000000000000000001cca"


@pytest.fixture
def congreso(load_fixture):
    return NomenclatorIndex(load_fixture("nomenclator"), elec=2)


@pytest.fixture
def senado(load_fixture):
    return NomenclatorIndex(load_fixture("nomenclator"), elec=3)


@pytest.fixture
def parties(load_fixture):
    return PartyCatalog(load_fixture("partidos_color_agrup"))


def names(results):
    return [node["n"] for node, _ in results]


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def test_normalize_text_removes_accents_case_and_punctuation():
    assert normalize_text("Andalucía") == "andalucia"
    assert normalize_text("  ACEBEDA (LA) ") == "acebeda la"
    assert normalize_text("Alacant/Alicante") == "alacant alicante"


def test_pick_selects_the_data_source():
    assert pick({"pro": 1, "def": 2}, "pro") == 1
    assert pick({"pro": 1, "def": 2}, "def") == 2
    assert pick(7, "def") == 7
    assert pick(None, "pro") is None
    assert pick({"def": 2}, "pro") is None


def test_official_scope_url_follows_the_website_routes():
    base = "https://site.example"
    assert official_scope_url(base, 2, "congreso", 0) == f"{base}/escrutinio/congreso"
    assert official_scope_url(base, 2, "senado", 3) == f"{base}/escrutinio/senado/3"
    assert official_scope_url(base, 1, "congreso", 3) == f"{base}/avances/3"
    assert official_scope_url(base, 0, "congreso", None) == f"{base}/mesas"


# ---------------------------------------------------------------------------
# Nomenclator
# ---------------------------------------------------------------------------


def test_index_reads_version_levels_and_nodes(congreso):
    assert congreso.version == 14
    assert congreso.level_label(30) == "PROVINCIA"
    assert congreso.level_label(999) == "LEVEL 999"
    assert congreso.get(SPAIN)["n"] == "España"
    assert congreso.get("ffffffffffffffffffffffff") is None


def test_search_is_accent_and_case_insensitive_and_ranks_exact_names_first(congreso):
    results, total = congreso.search(["madrid"])
    assert names(results) == ["Madrid", "MADRID", "Comunidad de Madrid"]
    assert total == 3
    assert names(congreso.search(["ANDALUCIA"])[0]) == ["Andalucía"]


def test_search_ignores_stop_words_and_reports_matched_queries(congreso):
    results, _ = congreso.search(["Comunidad de Madrid", "Narnia"])
    assert names(results) == ["Comunidad de Madrid"]
    assert results[0][1] == ["Comunidad de Madrid"]


def test_search_by_ine_code_or_scope_id(congreso):
    assert names(congreso.search(["28079"])[0]) == ["MADRID"]
    assert names(congreso.search(["28"])[0]) == ["Madrid"]
    assert names(congreso.search([MADRID_PROVINCE.upper()])[0]) == ["Madrid"]


def test_search_level_filter_and_limit(congreso):
    assert names(congreso.search(["madrid"], level=20)[0]) == ["Comunidad de Madrid"]
    results, total = congreso.search(["madrid"], limit=1)
    assert len(results) == 1 and total == 3


def test_parents_are_resolved_recursively_from_the_top(congreso):
    parents = congreso.parents(congreso.get(MADRID_CITY))
    assert [p["n"] for p in parents] == ["España", "Comunidad de Madrid", "Madrid"]
    assert congreso.parents(congreso.get(EIVISSA)) == []


def test_child_levels_and_constituency_relation_depend_on_the_chamber(congreso, senado):
    assert congreso.child_levels(congreso.get(SPAIN)) == [20, 30]
    assert congreso.child_levels(congreso.get(MADRID_CITY)) == []
    # 'ma' announces [70, 90] but the hierarchy 'h' only holds municipalities (as the website filters it).
    assert congreso.child_levels(congreso.get(MADRID_PROVINCE)) == [90]
    assert congreso.is_constituency(congreso.get(MADRID_PROVINCE)) is True
    assert congreso.is_constituency(congreso.get(SPAIN)) is False
    assert congreso.is_constituency(congreso.get(EIVISSA)) is False
    assert senado.is_constituency(senado.get(EIVISSA)) is True
    assert congreso.index_of(MADRID_PROVINCE) == 3


# ---------------------------------------------------------------------------
# Parties
# ---------------------------------------------------------------------------


def test_party_catalog_lookup_by_election_and_call(parties):
    assert parties.version == 12
    psoe = parties.get(2, "11-26", "1")
    assert (psoe.acronym, psoe.name, psoe.color) == ("PSOE", "PARTIDO SOCIALISTA OBRERO ESPAÑOL", "#e11318")
    assert parties.get(2, "07-23", "10").acronym == "SUMAR"
    assert parties.get(3, "11-26", "100").acronym == "SDP (PSOE-COMPROMIS-EUPV)"
    assert parties.get(2, "11-26", "nope") is None
    assert {p.code for p in parties.for_call(2, "11-26")} == {"1", "10", "102", "104"}


# ---------------------------------------------------------------------------
# Status, constitution and turnout (day data)
# ---------------------------------------------------------------------------


def test_build_status_fields(load_fixture):
    fields = build_status_fields(load_fixture("config_web"))
    assert fields["phase"] == 1
    assert fields["phase_label"] == "voter turnout updates"
    assert fields["turnout_update"] == 1
    assert fields["active_data_source"] == "pro"
    assert fields["polling_interval_seconds"] == 30
    assert fields["alert"] is None
    assert fields["versions"].model_dump() == {"config": 177, "nomenclator": 14, "parties": 12}


def test_build_status_fields_returns_active_alert_in_spanish(load_fixture):
    config = load_fixture("config_web")
    config["alert"] = {"isActive": True, "message": {"es": "Aviso oficial", "en": "Notice"}}
    assert build_status_fields(config)["alert"] == "Aviso oficial"


BASE = "https://resultados.example.org"


def test_build_downloads_is_empty_while_the_website_lists_no_links(load_fixture):
    # Live sample: every group (dossier, app, polling-station results) has 'links': [].
    assert build_downloads(load_fixture("config_web")["downloads"], BASE) == []
    assert build_downloads(None, BASE) == []
    assert build_downloads({"groups": "unexpected"}, BASE) == []


def test_build_downloads_lists_published_files_with_chamber_source_and_format(load_fixture):
    files = build_downloads(load_fixture("synthetic_config_downloads"), BASE)
    assert [f.model_dump() for f in files] == [
        {
            "group": "dossier",
            "group_title": "Descarga dossier",
            "title": "Dossier de resultados provisionales (PDF)",
            "chamber": None,
            "data_source": "pro",
            "constituency_code": None,
            "format": "PDF",
            "url": f"{BASE}/descargas/dossier/pro/dossier_29N.pdf",
        },
        {
            "group": "resultados",
            "group_title": "Resultados de mesa",
            "title": "Resultados de mesa Congreso",
            "chamber": "congreso",
            "data_source": "pro",
            "constituency_code": None,
            "format": "ZIP",
            "url": f"{BASE}/descargas/resultados/pro/congreso/mesas_congreso.zip",
        },
        {
            "group": "resultados",
            "group_title": "Resultados de mesa",
            "title": "Resultados de mesa Senado",
            "chamber": "senado",
            "data_source": "pro",
            "constituency_code": "28",
            "format": "CSV",
            "url": f"{BASE}/descargas/resultados/pro/senado/mesas_senado_28.csv",
        },
    ]


def test_build_downloads_keeps_only_links_on_the_official_website():
    downloads = {
        "groups": [
            {
                "id": "resultados",
                "title": {"es": "Resultados de mesa"},
                "links": [
                    "not-a-link",
                    {"id": "a", "title": {"es": "Sin ruta"}},
                    {"id": "b", "title": {"es": "Externo"}, "path": "https://example.com/x.zip"},
                    {"id": "c", "title": {"es": "Sin esquema"}, "path": "//example.com/x.zip"},
                    {"id": "d", "title": {"es": "Relativo"}, "path": "descargas/x.zip"},
                    {"id": "e", "title": {"es": "Formato en el título (XLSX)"}, "path": "/descargas/Mesas 29N"},
                ],
            }
        ]
    }
    (only,) = build_downloads(downloads, BASE)
    assert only.url == f"{BASE}/descargas/Mesas%2029N"
    assert (only.format, only.chamber, only.data_source) == ("XLSX", None, None)


def test_build_constitution_and_turnout(load_fixture):
    scope = load_fixture("scope_day_nacional_nomap")["scope"]
    constitution = build_constitution(scope["apertura"], "pro")
    assert constitution.polling_stations_open == 61033
    assert constitution.polling_stations_open_pct == 100.0
    turnout = build_turnout(scope["avances"], "pro")
    first, second = turnout.updates
    assert (first.time, first.votes, first.turnout_pct, first.published) == ("14:00", 16448547, 45.74, True)
    assert first.previous.call == "07-23"
    assert (first.previous.turnout_pct, first.previous.delta_turnout_pct) == (40.48, 5.26)
    assert first.previous.delta_votes == 2221655
    assert second.time == "18:00" and second.published is False
    assert turnout.latest_published.time == "14:00"
    assert build_turnout(None, "pro") is None


# ---------------------------------------------------------------------------
# Count (night data)
# ---------------------------------------------------------------------------


def test_build_count_before_counting_starts(load_fixture, parties):
    scope = load_fixture("scope_night_nacional_nomap")["scope"]
    count = build_count(scope["escrutinio"], scope["escrutinioAnt"], "pro", parties, elec=2)
    assert count.started is False
    assert count.seats_at_stake == 350
    assert count.previous.call == "07-23"
    # The 2023 baseline is always the definitive count, whatever the current source.
    assert count.previous.turnout_pct == 66.59
    assert count.previous.total_votes == 24952447
    psoe = next(p for p in count.parties if p.code == "1")
    assert psoe.acronym == "PSOE"
    assert psoe.previous.code == "2"
    assert psoe.previous.seats == 121
    assert psoe.previous.votes == 7821718
    assert build_count(None, None, "pro", parties, elec=2) is None


def test_build_count_with_results_sorts_parties_by_seats_then_votes(load_fixture, parties):
    escrutinio = load_fixture("scope_night_nacional_nomap")["scope"]["escrutinio"]
    escrutinio["mesasEscrutadas"] = {"pro": 100, "def": 0}
    escrutinio["porcMesasEscrutadas"] = {"pro": 12.5, "def": 0.0}
    escrutinio["votosTotales"] = {"pro": 5000, "def": 0}
    escrutinio["partidos"] = [
        {"codigo": "10", "cargos": {"pro": 0, "def": 0}, "votos": {"pro": 900, "def": 0},
         "porcentaje": {"pro": 18.0, "def": 0.0}},
        {"codigo": "1", "cargos": {"pro": 2, "def": 0}, "votos": {"pro": 1500, "def": 0},
         "porcentaje": {"pro": 30.0, "def": 0.0}},
        {"codigo": "unknown", "cargos": {"pro": 0, "def": 0}, "votos": {"pro": 950, "def": 0},
         "porcentaje": {"pro": 19.0, "def": 0.0}},
    ]
    count = build_count(escrutinio, None, "pro", parties, elec=2)
    assert count.started is True
    assert count.counted_pct == 12.5
    assert [p.code for p in count.parties] == ["1", "unknown", "10"]
    assert count.parties[0].seats == 2 and count.parties[0].votes_pct == 30.0
    assert count.parties[1].acronym is None
    assert build_count(escrutinio, None, "def", parties, elec=2).started is False


def test_build_count_includes_senate_candidates(load_fixture, parties):
    scope = load_fixture("scope_night_senado_provincia_nomap")["scope"]
    count = build_count(scope["escrutinio"], scope["escrutinioAnt"], "pro", parties, elec=3)
    assert count.seats_at_stake == 4
    assert len(count.candidates) == 4
    names_ = {c.name for c in count.candidates}
    assert "Pedro Rollán Ojeda" in names_
    # Before the selected source starts counting nobody is elected or not elected yet.
    assert all(c.elected is None for c in count.candidates)


def _senate_scope(load_fixture, cargo):
    scope = load_fixture("scope_night_senado_provincia_nomap")["scope"]
    escrutinio = scope["escrutinio"]
    escrutinio["mesasEscrutadas"] = {"pro": 50, "def": 0}
    escrutinio["votosTotales"] = {"pro": 9000, "def": 0}
    escrutinio["candidaturas"][0]["votos"] = {"pro": 4000, "def": 0}
    escrutinio["candidaturas"][0]["cargo"] = cargo
    return scope


def test_senate_elected_flag_needs_the_selected_source_to_have_started(load_fixture, parties):
    scope = _senate_scope(load_fixture, True)
    definitive = build_count(scope["escrutinio"], scope["escrutinioAnt"], "def", parties, elec=3)
    assert definitive.started is False
    assert all(c.elected is None for c in definitive.candidates)
    provisional = build_count(scope["escrutinio"], scope["escrutinioAnt"], "pro", parties, elec=3)
    assert provisional.candidates[0].elected is True


def test_senate_elected_flag_qualified_by_source(load_fixture, parties):
    scope = _senate_scope(load_fixture, {"pro": True, "def": False})
    scope["escrutinio"]["mesasEscrutadas"] = {"pro": 50, "def": 10}
    assert build_count(scope["escrutinio"], None, "pro", parties, elec=3).candidates[0].elected is True
    assert build_count(scope["escrutinio"], None, "def", parties, elec=3).candidates[0].elected is False


def _started_national(load_fixture):
    scope = load_fixture("scope_night_nacional_nomap")["scope"]
    scope["escrutinio"]["mesasEscrutadas"] = {"pro": 100, "def": 0}
    scope["escrutinio"]["votosTotales"] = {"pro": 5000, "def": 0}
    return scope


def test_withdrawn_candidacies_have_no_deltas(load_fixture, parties):
    scope = _started_national(load_fixture)
    count = build_count(scope["escrutinio"], scope["escrutinioAnt"], "pro", parties, elec=2)
    assert count.started is True
    withdrawn = count.withdrawn_previous[0]
    assert (withdrawn.code, withdrawn.seats) == ("10", 31)
    assert (withdrawn.delta_votes, withdrawn.delta_votes_pct, withdrawn.delta_seats) == (None, None, None)


def test_previous_counterpart_sums_every_2023_candidacy(load_fixture, parties):
    scope = _started_national(load_fixture)
    psoe = next(p for p in scope["escrutinio"]["partidos"] if p["codigo"] == "1")
    psoe["votos"] = {"pro": 1000, "def": 0}
    psoe["porcentaje"] = {"pro": 20.0, "def": 0.0}
    psoe["cargos"] = {"pro": 3, "def": 0}
    first = psoe["partidosEnfrentamiento"][0]
    second = {**first, "codigo": "10", "votos": {"pro": 100, "def": 200},
              "porcentaje": {"pro": 1.0, "def": 1.5}, "cargos": {"pro": 1, "def": 2}}
    psoe["partidosEnfrentamiento"].append(second)
    count = build_count(scope["escrutinio"], scope["escrutinioAnt"], "pro", parties, elec=2)
    comparison = next(p for p in count.parties if p.code == "1").previous
    assert comparison.codes == ["2", "10"]
    assert comparison.votes == 7821718 + 200 and comparison.seats == 121 + 2
    assert comparison.delta_votes == 1000 - (7821718 + 200)
    assert comparison.delta_seats == 3 - (121 + 2)
    assert comparison.delta_votes_pct == round(20.0 - (first["porcentaje"]["def"] + 1.5), 2)
    # The 2023 provisional (election night) figures are summed the same way.
    assert comparison.provisional_votes == first["votos"]["pro"] + 100
    assert comparison.provisional_votes_pct == round(first["porcentaje"]["pro"] + 1.0, 2)
    assert comparison.provisional_seats == first["cargos"]["pro"] + 1
    assert comparison.provisional_delta_votes == 1000 - (first["votos"]["pro"] + 100)
    assert comparison.provisional_delta_votes_pct == round(20.0 - (first["porcentaje"]["pro"] + 1.0), 2)
    assert comparison.provisional_delta_seats == 3 - (first["cargos"]["pro"] + 1)


def test_2023_baseline_source_is_exposed_with_the_provisional_turnout(load_fixture, parties):
    scope = load_fixture("scope_night_nacional_nomap")["scope"]
    count = build_count(scope["escrutinio"], scope["escrutinioAnt"], "pro", parties, elec=2)
    assert count.previous.baseline_source == "def"
    assert (count.previous.turnout_pct, count.previous.provisional_turnout_pct) == (66.59, 70.4)
    assert next(p for p in count.parties if p.code == "1").previous.baseline_source == "def"
    avances = load_fixture("scope_day_nacional_nomap")["scope"]["avances"]
    ant = avances["avances"][0]["avancesAnt"][0]
    ant["participacion"] = {"pro": 40.0, "def": 40.48}
    previous = build_turnout(avances, "pro").updates[0].previous
    assert previous.baseline_source == "def"
    assert (previous.turnout_pct, previous.provisional_turnout_pct) == (40.48, 40.0)


# ---------------------------------------------------------------------------
# 2023 provisional baseline (election night, without the vote from abroad)
# ---------------------------------------------------------------------------


def test_party_comparison_carries_the_2023_provisional_baseline(load_fixture, parties):
    # A Coruña (Congreso) live sample: the 2023 PP had 287997 votes (43.14 %) on election night
    # and 292272 (43.12 %) in the definitive count, which adds the vote from abroad (CERA).
    scope = load_fixture("scope_count_congreso_provincia_nomap")["scope"]
    count = build_count(scope["escrutinio"], scope["escrutinioAnt"], "pro", parties, elec=2)
    previous = next(p for p in count.parties if p.code == "7").previous
    # The definitive baseline and the official deltas stay as they were.
    assert (previous.votes, previous.votes_pct, previous.seats) == (292272, 43.12, 4)
    assert (previous.delta_votes, previous.delta_votes_pct, previous.delta_seats) == (-167962, -0.15, 0)
    assert (previous.provisional_votes, previous.provisional_votes_pct, previous.provisional_seats) == (
        287997, 43.14, 4
    )
    # Derived: tonight's provisional figures minus the 2023 provisional ones.
    assert (
        previous.provisional_delta_votes, previous.provisional_delta_votes_pct, previous.provisional_delta_seats
    ) == (124310 - 287997, -0.17, 0)
    assert "CERA" in count.cera_note


def test_provisional_seats_show_the_2023_cera_effect(load_fixture, parties):
    # España 2023: PP 136 seats on election night and 137 once the vote from abroad was counted.
    scope = _started_national(load_fixture)
    pp = next(p for p in scope["escrutinio"]["partidos"] if p["codigo"] == "7")
    pp["cargos"] = {"pro": 140, "def": 0}
    count = build_count(scope["escrutinio"], scope["escrutinioAnt"], "pro", parties, elec=2)
    previous = next(p for p in count.parties if p.code == "7").previous
    assert (previous.seats, previous.provisional_seats, previous.provisional_delta_seats) == (137, 136, 4)
    # A 2023 candidacy that does not run again keeps its provisional baseline, without deltas.
    withdrawn = count.withdrawn_previous[0]
    assert (withdrawn.code, withdrawn.provisional_votes, withdrawn.provisional_seats) == ("10", 3014006, 31)
    assert (withdrawn.provisional_delta_votes, withdrawn.provisional_delta_seats) == (None, None)


def test_provisional_deltas_need_the_provisional_source_once_counting_started(load_fixture, parties):
    scope = load_fixture("scope_count_congreso_provincia_nomap")["scope"]
    definitive = build_count(scope["escrutinio"], scope["escrutinioAnt"], "def", parties, elec=2)
    previous = next(p for p in definitive.parties if p.code == "7").previous
    assert definitive.started is True and previous.provisional_votes == 287997
    # The definitive count is compared with the 2023 definitive count only.
    assert (
        previous.provisional_delta_votes, previous.provisional_delta_votes_pct, previous.provisional_delta_seats
    ) == (None, None, None)
    national = load_fixture("scope_night_nacional_nomap")["scope"]
    before = build_count(national["escrutinio"], national["escrutinioAnt"], "pro", parties, elec=2)
    previous = next(p for p in before.parties if p.code == "7").previous
    assert before.started is False and previous.provisional_seats == 136
    assert (previous.provisional_delta_votes, previous.provisional_delta_seats) == (None, None)


def test_provisional_baseline_is_only_read_from_source_qualified_figures(load_fixture, parties):
    scope = load_fixture("scope_count_congreso_provincia_nomap")["scope"]
    pp = next(p for p in scope["escrutinio"]["partidos"] if p["codigo"] == "7")
    first = pp["partidosEnfrentamiento"][0]
    first["votos"] = 292272
    # A counterpart without a provisional figure gives no sum, never a partial one.
    pp["partidosEnfrentamiento"].append({**first, "codigo": "10", "cargos": {"def": 1}})
    previous = next(
        p for p in build_count(scope["escrutinio"], None, "pro", parties, elec=2).parties if p.code == "7"
    ).previous
    assert (previous.provisional_votes, previous.provisional_seats, previous.provisional_delta_seats) == (
        None, None, None
    )
    assert previous.provisional_votes_pct == round(43.14 * 2, 2)


def test_cera_note_needs_2023_provisional_data(parties):
    escrutinio = {"mesasEscrutadas": {"pro": 10, "def": 0}, "partidos": [
        {"codigo": "7", "votos": {"pro": 100, "def": 0}, "cargos": {"pro": 1, "def": 0},
         "partidosEnfrentamiento": [{"codigo": "5", "convocatoria": "07-23", "votos": {"def": 90},
                                     "cargos": {"def": 1}}]},
    ]}
    count = build_count(escrutinio, None, "pro", parties, elec=2)
    assert count.cera_note is None
    assert count.parties[0].previous.provisional_votes is None
    escrutinio["escrutinioAnt"] = [{"convocatoria": "07-23", "participacion": {"pro": 70.4, "def": 66.59}}]
    assert "CERA" in build_count(escrutinio, None, "pro", parties, elec=2).cera_note


# ---------------------------------------------------------------------------
# Children and winners maps
# ---------------------------------------------------------------------------


def test_build_children_from_day_map(load_fixture, congreso, parties):
    mapa = load_fixture("scope_day_provincia_map90")["mapa"]
    children = build_children(mapa, "pro", parties, 2, congreso)
    assert len(children) == 4
    first = children[0]
    assert (first.code, first.name, first.level, first.level_label) == ("28001", "ACEBEDA (LA)", 90, "MUNICIPIO")
    assert first.latest_turnout_pct == 53.7 and first.latest_turnout_time == "14:00"
    assert first.leading_party is None


def test_build_winners_before_and_after_counting(load_fixture, congreso, parties):
    mapa = load_fixture("scope_night_top_ganadores_map30")["mapa"]
    before = build_winners(mapa, "pro", parties, 2, congreso)
    assert [w.winner for w in before] == [None] * 4
    assert before[0].name == "A CORUÑA" and before[0].seats_at_stake == 8

    mapa[0]["escrutinio"]["porcCensoNocheEscrutado"] = {"pro": 55.5, "def": 0.0}
    mapa[0]["escrutinio"]["partidos"] = [
        {"codigo": "1", "cargos": {"pro": 3, "def": 0}, "votos": {"pro": 1000, "def": 0},
         "porcentaje": {"pro": 40.0, "def": 0.0}},
        {"codigo": "10", "cargos": {"pro": 5, "def": 0}, "votos": {"pro": 1200, "def": 0},
         "porcentaje": {"pro": 48.0, "def": 0.0}},
    ]
    mapa[1]["escrutinio"]["porcCensoNocheEscrutado"] = {"pro": 10.0, "def": 0.0}
    mapa[1]["escrutinio"]["partidoGanador"] = "1"
    mapa[1]["escrutinio"]["partidoGanadorCargos"] = {"pro": 2, "def": 0}
    after = build_winners(mapa, "pro", parties, 2, congreso)
    assert after[0].winner.acronym == "ESCAÑOS EN BLANCO"
    assert after[0].winner_basis == "inferred_leader" and after[0].official_winner is None
    assert (after[0].winner_seats, after[0].census_counted_pct) == (5, 55.5)
    assert after[1].winner.acronym == "PSOE" and after[1].winner_seats == 2
    assert after[1].winner_basis == "official" and after[1].official_winner.acronym == "PSOE"
    tally = tally_winners(after)
    assert [(t.code, t.territories_won, t.seats) for t in tally] == [("10", 1, 5), ("1", 1, 2)]


# ---------------------------------------------------------------------------
# Audit fixes: configuration, baselines, placeholders and winners
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "config",
    [{}, {"numeroDeFase": 7, "source": "pro"}, {"numeroDeFase": 2}, {"numeroDeFase": 2, "source": "x"}],
)
def test_invalid_config_is_rejected_instead_of_defaulting(config):
    with pytest.raises(InvalidConfigError) as info:
        build_status_fields(config)
    assert "numeroDeFase" in str(info.value) or "source" in str(info.value)


def test_previous_turnout_is_always_the_definitive_figure(load_fixture):
    avances = load_fixture("scope_day_nacional_nomap")["scope"]["avances"]
    ant = avances["avances"][0]["avancesAnt"][0]
    ant["votos"] = {"pro": 14000000, "def": 14226892}
    ant["participacion"] = {"pro": 40.0, "def": 40.48}
    first = build_turnout(avances, "pro").updates[0]
    assert (first.previous.votes, first.previous.turnout_pct) == (14226892, 40.48)
    assert first.previous.delta_votes == 2221655


def test_count_deltas_use_the_current_source_and_baseline_stays_definitive(load_fixture, parties):
    scope = load_fixture("scope_night_nacional_nomap")["scope"]
    escrutinio = scope["escrutinio"]
    escrutinio["mesasEscrutadas"] = {"pro": 100, "def": 0}
    escrutinio["porcCensoNocheEscrutado"] = {"pro": 10.0, "def": 0.0}
    psoe = next(p for p in escrutinio["partidos"] if p["codigo"] == "1")
    psoe["votos"] = {"pro": 1000, "def": 0}
    psoe["partidosEnfrentamiento"][0]["delta"] = {
        "votos": {"pro": -7820718, "def": -7821718},
        "votosPorc": {"pro": -1.5, "def": -31.68},
        "cargos": {"pro": -120, "def": -121},
    }
    count = build_count(escrutinio, scope["escrutinioAnt"], "pro", parties, elec=2)
    comparison = next(p for p in count.parties if p.code == "1").previous
    assert (comparison.votes, comparison.seats) == (7821718, 121)
    assert (comparison.delta_votes, comparison.delta_votes_pct, comparison.delta_seats) == (-7820718, -1.5, -120)
    assert count.previous.total_votes == 24952447


def test_placeholder_rows_are_not_current_candidacies(load_fixture, parties):
    scope = load_fixture("scope_night_nacional_nomap")["scope"]
    escrutinio = scope["escrutinio"]
    escrutinio["partidos"].append({"cargos": {"pro": 0, "def": 0}, "votos": {"pro": 5, "def": 5}})
    count = build_count(escrutinio, scope["escrutinioAnt"], "pro", parties, elec=2)
    assert [p.code for p in count.parties if p.code in ("00", "")] == []
    assert len(count.parties) == 3
    assert [(w.code, w.acronym, w.seats) for w in count.withdrawn_previous] == [("10", "SUMAR", 31)]


def test_child_leader_ignores_placeholders_and_uncounted_sources(load_fixture, congreso, parties):
    mapa = load_fixture("scope_night_top_ganadores_map30")["mapa"]
    escrutinio = mapa[0]["escrutinio"]
    escrutinio["porcCensoNocheEscrutado"] = {"pro": 20.0, "def": 0.0}
    escrutinio["partidos"] = [
        {"codigo": "00", "cargos": {"pro": 9, "def": 9}, "votos": {"pro": 9999, "def": 9999}},
        {"codigo": "1", "cargos": {"pro": 2, "def": 0}, "votos": {"pro": 900, "def": 0}},
    ]
    pro = build_children(mapa, "pro", parties, 2, congreso)[0]
    assert pro.leading_party.code == "1"
    assert (pro.census_counted_pct, pro.polling_stations_counted_pct) == (20.0, None)
    definitive = build_children(mapa, "def", parties, 2, congreso)[0]
    assert definitive.leading_party is None


def _winner_entry(load_fixture, **escrutinio):
    mapa = load_fixture("scope_night_top_ganadores_map30")["mapa"][:1]
    mapa[0]["escrutinio"].update(escrutinio)
    return mapa


ROWS = [
    {"codigo": "1", "cargos": {"pro": 4, "def": 3}, "votos": {"pro": 1000, "def": 900}},
    {"codigo": "10", "cargos": {"pro": 3, "def": 3}, "votos": {"pro": 800, "def": 950}},
]


def test_no_winner_while_the_selected_source_has_not_counted(load_fixture, congreso, parties):
    mapa = _winner_entry(load_fixture, porcCensoNocheEscrutado={"pro": 30.0, "def": 0.0},
                         partidoGanador="1", partidos=ROWS)
    entry = build_winners(mapa, "def", parties, 2, congreso)[0]
    assert entry.count_started is False and entry.winner_basis == "not_started"
    assert entry.winner is None and entry.official_winner is None and entry.inferred_leader is None
    pro = build_winners(mapa, "pro", parties, 2, congreso)[0]
    assert pro.count_started is True and pro.winner_basis == "official" and pro.winner.code == "1"


def test_source_qualified_winner_marker_is_read_per_source(load_fixture, congreso, parties):
    mapa = _winner_entry(load_fixture, porcCensoNocheEscrutado={"pro": 30.0, "def": 5.0},
                         partidoGanador={"pro": "1", "def": None}, partidos=ROWS)
    pro = build_winners(mapa, "pro", parties, 2, congreso)[0]
    assert pro.official_winner.code == "1"
    definitive = build_winners(mapa, "def", parties, 2, congreso)[0]
    assert definitive.official_winner is None
    assert definitive.winner_basis == "inferred_leader" and definitive.winner.code == "10"


@pytest.mark.parametrize("marker", [["1"], True, 3.5, "00", {"codigo": ""}])
def test_malformed_winner_markers_fall_back_to_the_inferred_leader(load_fixture, congreso, parties, marker):
    mapa = _winner_entry(load_fixture, porcCensoNocheEscrutado={"pro": 30.0, "def": 0.0},
                         partidoGanador=marker, partidos=ROWS)
    entry = build_winners(mapa, "pro", parties, 2, congreso)[0]
    assert entry.official_winner is None
    assert entry.winner_basis == "inferred_leader" and entry.inferred_leader.code == "1"


def test_ties_are_reported_instead_of_a_winner(load_fixture, congreso, parties):
    tied = [
        {"codigo": "1", "cargos": {"pro": 3, "def": 0}, "votos": {"pro": 900, "def": 0}},
        {"codigo": "10", "cargos": {"pro": 3, "def": 0}, "votos": {"pro": 900, "def": 0}},
    ]
    computed = _winner_entry(load_fixture, porcCensoNocheEscrutado={"pro": 30.0, "def": 0.0}, partidos=tied)
    entry = build_winners(computed, "pro", parties, 2, congreso)[0]
    assert entry.winner_basis == "tie" and entry.winner is None
    assert tally_winners([entry]) == []
    # 'numParEmpatadosCargos' counts the candidacies sharing the most seats (1 with a single
    # winner on the live maps): 2 or more is the tie the website shows, as it declares ties by seats.
    reported = _winner_entry(load_fixture, porcCensoNocheEscrutado={"pro": 30.0, "def": 0.0},
                             partidos=ROWS, numParEmpatadosVotos=0, numParEmpatadosCargos=2)
    entry = build_winners(reported, "pro", parties, 2, congreso)[0]
    assert entry.winner_basis == "tie" and entry.winner is None
    assert (entry.tied_by_votes, entry.tied_by_seats) == (None, 2)
    # A votes counter alone does not declare a tie, and a single top party is not one.
    single = _winner_entry(load_fixture, porcCensoNocheEscrutado={"pro": 30.0, "def": 0.0},
                           partidos=ROWS, numParEmpatadosVotos=2, numParEmpatadosCargos=1)
    entry = build_winners(single, "pro", parties, 2, congreso)[0]
    assert entry.winner_basis == "inferred_leader" and entry.winner.code == "1"
    assert (entry.tied_by_votes, entry.tied_by_seats) == (2, 1)


def test_positive_current_votes_start_the_count_of_a_map_entry(load_fixture, congreso, parties):
    # The province map has no polling station percentage; the census share can still read 0.
    mapa = _winner_entry(load_fixture, porcCensoNocheEscrutado={"pro": 0.0, "def": 0.0},
                         votosTotales={"pro": 200, "def": 0}, partidos=ROWS)
    entry = build_winners(mapa, "pro", parties, 2, congreso)[0]
    assert entry.count_started is True and entry.winner_basis == "inferred_leader"
    child = build_children(mapa, "pro", parties, 2, congreso)[0]
    assert child.leading_party.code == "1"
    assert build_winners(mapa, "def", parties, 2, congreso)[0].count_started is False


def test_started_entry_without_party_rows_is_not_labelled_not_started(load_fixture, congreso, parties):
    mapa = _winner_entry(load_fixture, porcCensoNocheEscrutado={"pro": 12.0, "def": 0.0}, partidos=None)
    entry = build_winners(mapa, "pro", parties, 2, congreso)[0]
    assert entry.count_started is True
    assert entry.winner_basis == "no_party_data" and entry.winner is None
    child = build_children(mapa, "pro", parties, 2, congreso)[0]
    assert child.leading_party is None and child.leader_basis == "no_party_data"


def test_children_share_the_tie_and_official_winner_logic(load_fixture, congreso, parties):
    tied = [
        {"codigo": "1", "cargos": {"pro": 1, "def": 0}, "votos": {"pro": 100, "def": 0}},
        {"codigo": "10", "cargos": {"pro": 1, "def": 0}, "votos": {"pro": 100, "def": 0}},
    ]
    mapa = _winner_entry(load_fixture, porcCensoNocheEscrutado={"pro": 30.0, "def": 0.0}, partidos=tied)
    child = build_children(mapa, "pro", parties, 2, congreso)[0]
    assert child.leading_party is None and child.leader_basis == "tie"
    official = _winner_entry(load_fixture, porcCensoNocheEscrutado={"pro": 30.0, "def": 0.0},
                             partidoGanador="10", partidos=ROWS)
    child = build_children(official, "pro", parties, 2, congreso)[0]
    entry = build_winners(official, "pro", parties, 2, congreso)[0]
    assert child.leading_party.code == entry.winner.code == "10"
    assert child.leader_basis == entry.winner_basis == "official"


def test_night_constitution_placeholders_are_detected(load_fixture):
    senate = load_fixture("scope_night_senado_provincia_nomap")["scope"]["apertura"]
    congress = load_fixture("scope_night_nacional_nomap")["scope"]["apertura"]
    assert is_populated_apertura(senate) is False
    assert is_populated_apertura(congress) is True
    assert is_populated_apertura(None) is False


def test_polling_station_codes_are_parsed_like_the_website():
    assert parse_polling_station_code("2807903650A") == {
        "municipality_code": "28079", "district": "03", "section": "650", "letter": "A", "label": "03-650-A",
    }
    for invalid in ("28079036501", "2807903650a", "", None, "2807903650AB"):
        assert parse_polling_station_code(invalid) is None


def test_children_expose_census_and_polling_stations_when_the_map_supplies_them(load_fixture, congreso, parties):
    day = build_children(load_fixture("scope_day_provincia_map90")["mapa"], "pro", parties, 2, congreso)
    assert (day[0].name, day[0].census, day[0].polling_stations) == ("ACEBEDA (LA)", 54, 1)
    # The night winners map is percentage-only: no denominators are invented.
    night = build_children(load_fixture("scope_night_top_ganadores_map30")["mapa"], "pro", parties, 2, congreso)
    assert (night[0].census, night[0].polling_stations) == (None, None)


# ---------------------------------------------------------------------------
# Election night: ties marked by the website (live samples of 2026-11-29)
# ---------------------------------------------------------------------------


def test_website_tie_marker_is_a_tie_not_an_official_winner(load_fixture, congreso, parties):
    # Badajoz (Congreso) was PSOE/PP 2-2: the website marks partidoGanador "0" and
    # numParEmpatadosCargos 2, and shows "Empate" although the votes differ.
    mapa = load_fixture("scope_count_top_ganadores_ties_map30")["mapa"]
    coruna, badajoz = build_winners(mapa, "pro", parties, 2, congreso)
    assert coruna.winner_basis == "official" and coruna.winner.code == "7"
    assert badajoz.winner_basis == "tie"
    assert badajoz.winner is None and badajoz.official_winner is None and badajoz.inferred_leader is None
    assert badajoz.tied_by_seats == 2
    assert [t.code for t in tally_winners([coruna, badajoz])] == ["7"]
    children = build_children(mapa, "pro", parties, 2, congreso)
    assert [(c.leader_basis, c.leading_party.code if c.leading_party else None) for c in children] == [
        ("official", "7"),
        ("tie", None),
    ]


def test_placeholder_winner_with_top_seats_level_is_a_tie(load_fixture, senado, parties):
    # Senate constituencies carry no tie counters: the placeholder winner plus the two best
    # candidacies level in seats is how the website signals the tie.
    mapa = load_fixture("scope_count_senado_circuns_ties")["mapa"]
    badajoz, coruna = build_winners(mapa, "pro", parties, 3, senado)
    assert badajoz.winner_basis == "tie" and badajoz.winner is None
    assert coruna.winner_basis == "official" and coruna.winner.code == "7"
    assert [t.code for t in tally_winners([badajoz, coruna])] == ["7"]


def test_placeholder_winner_without_a_tie_falls_back_to_the_leader(load_fixture, congreso, parties):
    mapa = _winner_entry(load_fixture, porcCensoNocheEscrutado={"pro": 30.0, "def": 0.0},
                         partidoGanador={"codigo": "0"}, partidos=ROWS)
    entry = build_winners(mapa, "pro", parties, 2, congreso)[0]
    assert entry.official_winner is None
    assert entry.winner_basis == "inferred_leader" and entry.winner.code == "1"


def test_tally_never_counts_placeholder_codes(load_fixture, congreso, parties):
    mapa = _winner_entry(load_fixture, porcCensoNocheEscrutado={"pro": 30.0, "def": 0.0},
                         partidoGanador="0", partidos=[])
    entries = build_winners(mapa, "pro", parties, 2, congreso)
    assert entries[0].winner is None
    assert tally_winners(entries) == []


def test_last_seat_duel_of_a_constituency(load_fixture, parties):
    # A Coruña (Congreso) live sample: BNG holds the last seat and VOX lacks 1328 votes (0.45 %).
    scope = load_fixture("scope_count_congreso_provincia_nomap")["scope"]
    count = build_count(scope["escrutinio"], scope.get("escrutinioAnt"), "pro", parties, elec=2)
    last = count.last_seat
    assert (last.holder.code, last.holder.seats, last.holder.votes, last.holder.votes_pct) == ("54", 3, 78437, 27.11)
    assert (last.challenger.code, last.challenger.seats, last.challenger.votes) == ("6", 0, 24818)
    assert (last.challenger_votes_short, last.challenger_pct_short) == (1328, 0.45)


def test_last_seat_is_null_without_the_duel_markers(load_fixture, parties):
    scope = load_fixture("scope_night_nacional_nomap")["scope"]
    count = build_count(scope["escrutinio"], scope["escrutinioAnt"], "pro", parties, elec=2)
    assert count.last_seat is None
    scope = load_fixture("scope_count_congreso_provincia_nomap")["scope"]
    scope["escrutinio"]["partidoUltimoEscano"] = None
    scope["escrutinio"]["partidoCercano"] = None
    assert build_count(scope["escrutinio"], None, "pro", parties, elec=2).last_seat is None


def test_senate_payload_without_pairing_does_not_call_2023_parties_withdrawn(load_fixture, parties):
    # Live Senado sample: no current row carries 'partidosEnfrentamiento', and every 2023 candidacy
    # (PP 120, PSOE 72...) comes as a '00' placeholder row. Nothing says which ones withdrew.
    scope = load_fixture("scope_count_senado_nacional_nomap")["scope"]
    count = build_count(scope["escrutinio"], scope["escrutinioAnt"], "pro", parties, elec=3)
    assert count.withdrawn_previous == []
    assert [(p.code, p.seats) for p in count.previous_unpaired] == [("5", 120), ("2", 72), ("95", 7)]
    assert all(p.delta_seats is None for p in count.previous_unpaired)


def test_unknown_9999_row_is_not_a_candidacy(load_fixture, parties):
    scope = load_fixture("scope_count_senado_nacional_nomap")["scope"]
    count = build_count(scope["escrutinio"], scope["escrutinioAnt"], "pro", parties, elec=3)
    assert [p.code for p in count.parties] == ["7", "84", "62"]


def test_congreso_pairing_still_lists_withdrawn_candidacies(load_fixture, parties):
    scope = load_fixture("scope_count_congreso_provincia_nomap")["scope"]
    count = build_count(scope["escrutinio"], scope["escrutinioAnt"], "pro", parties, elec=2)
    assert count.previous_unpaired == []
    assert len(count.withdrawn_previous) == 3


# ---------------------------------------------------------------------------
# Senate: votes are cast per candidate (live samples of 2026-11-29)
# ---------------------------------------------------------------------------


def test_senate_party_rows_report_seats_without_votes(load_fixture, parties):
    # Madrid Senado: the payload marks flagVotaCandidato and every party row reads 0 votes while
    # the PP holds 3 seats. Votes belong to the candidates, so party votes are unknown, not 0.
    scope = load_fixture("scope_count_senado_provincia_nomap")["scope"]
    assert scope["flagVotaCandidato"] is True
    count = build_count(scope["escrutinio"], scope["escrutinioAnt"], "pro", parties, elec=3,
                        candidate_vote_flag=scope["flagVotaCandidato"])
    assert count.started is True and count.votes_per_candidate is True
    assert [(p.code, p.seats, p.votes, p.votes_pct) for p in count.parties[:2]] == [
        ("7", 3, None, None),
        ("146", 1, None, None),
    ]
    assert count.candidates[0].votes == 4170
    # The 2023 rows of the payload also carry seats only.
    assert [(p.code, p.seats, p.votes, p.votes_pct) for p in count.previous_unpaired] == [
        ("5", 3, None, None),
        ("2", 1, None, None),
        ("15", 0, None, None),
    ]
    assert [(p.provisional_seats, p.provisional_votes, p.provisional_votes_pct) for p in count.previous_unpaired] == [
        (3, None, None), (1, None, None), (0, None, None)
    ]
    assert "CERA" in count.cera_note


def test_senate_baseline_rows_keep_seat_deltas_but_no_vote_deltas(load_fixture, parties):
    scope = load_fixture("scope_count_senado_provincia_nomap")["scope"]
    pp = scope["escrutinio"]["partidos"][0]
    pp["partidosEnfrentamiento"] = [
        {"codigo": "5", "convocatoria": "07-23", "cargos": {"pro": 3, "def": 3}, "votos": {"pro": 0, "def": 0},
         "porcentaje": {"pro": 0.0, "def": 0.0},
         "delta": {"votos": {"pro": 0, "def": 0}, "votosPorc": {"pro": 0.0, "def": 0.0},
                   "cargos": {"pro": 0, "def": 0}}}
    ]
    count = build_count(scope["escrutinio"], scope["escrutinioAnt"], "pro", parties, elec=3,
                        candidate_vote_flag=True)
    previous = count.parties[0].previous
    assert (previous.seats, previous.delta_seats) == (3, 0)
    assert (previous.votes, previous.votes_pct, previous.delta_votes, previous.delta_votes_pct) == (None,) * 4
    # The 2023 provisional baseline follows the same rule: seats only.
    assert (previous.provisional_seats, previous.provisional_delta_seats) == (3, 0)
    assert (
        previous.provisional_votes, previous.provisional_votes_pct,
        previous.provisional_delta_votes, previous.provisional_delta_votes_pct,
    ) == (None,) * 4


def test_senate_national_rows_have_no_party_votes_although_the_flag_is_false(load_fixture, parties):
    # The live España Senado payload carries flagVotaCandidato false, yet every party row reads
    # 0 votes (PP 101 seats here): the Senate never publishes party votes.
    scope = load_fixture("scope_count_senado_nacional_nomap")["scope"]
    count = build_count(scope["escrutinio"], scope["escrutinioAnt"], "pro", parties, elec=3,
                        candidate_vote_flag=False)
    assert count.votes_per_candidate is True
    assert [(p.code, p.seats, p.votes) for p in count.parties] == [
        ("7", 101, None), ("84", 66, None), ("62", 16, None)
    ]
    congreso = load_fixture("scope_count_congreso_provincia_nomap")["scope"]
    congreso_count = build_count(congreso["escrutinio"], congreso.get("escrutinioAnt"), "pro", parties, elec=2)
    assert congreso_count.votes_per_candidate is False
    assert congreso_count.parties[0].votes > 0


def test_senate_winners_carry_seats_without_votes(load_fixture, senado, parties):
    mapa = load_fixture("scope_count_senado_circuns_ties")["mapa"]
    _, coruna = build_winners(mapa, "pro", parties, 3, senado)
    winner = coruna.winner
    assert (winner.code, winner.seats, winner.votes, winner.votes_pct) == ("7", 3, None, None)
    children = build_children(mapa, "pro", parties, 3, senado)
    assert children[1].leading_party.votes is None and children[1].leading_party.seats == 3


# ---------------------------------------------------------------------------
# Children: last seat and 2023 turnout from the winners map (live sample of 2026-11-29)
# ---------------------------------------------------------------------------


def test_children_and_winners_carry_the_last_seat_duel(load_fixture, congreso, parties):
    # The winners map already read for the children gives each province its last-seat duel, and
    # the website rates its margin with 'ajuste' (0 very tight, 1 tight, 2 comfortable).
    mapa = load_fixture("scope_count_top_ganadores_last_seat_map30")["mapa"]
    winners = {w.name: w for w in build_winners(mapa, "pro", parties, 2, congreso)}
    coruna = winners["A CORUÑA"].last_seat
    assert (coruna.holder.code, coruna.holder.seats, coruna.challenger.code) == ("54", 3, "56")
    assert (coruna.challenger_votes_short, coruna.challenger_pct_short, coruna.margin_level) == (
        839, 0.16, "very_tight"
    )
    assert winners["ARABA/ÁLAVA"].last_seat.margin_level == "tight"
    assert winners["ALBACETE"].last_seat.margin_level == "comfortable"
    children = {c.name: c for c in build_children(mapa, "pro", parties, 2, congreso)}
    alava = children["ARABA/ÁLAVA"].last_seat
    assert (alava.challenger.code, alava.challenger_votes_short, alava.challenger_pct_short) == ("70", 3088, 1.59)
    assert alava.margin_level == "tight"


def test_last_seat_margin_level_of_a_scope_and_unknown_ratings(load_fixture, parties):
    scope = load_fixture("scope_count_congreso_provincia_nomap")["scope"]
    count = build_count(scope["escrutinio"], scope.get("escrutinioAnt"), "pro", parties, elec=2)
    assert count.last_seat.margin_level == "very_tight"
    scope["escrutinio"]["partidoCercano"]["ajuste"] = 7
    assert build_count(scope["escrutinio"], None, "pro", parties, elec=2).last_seat.margin_level is None


def test_last_seat_of_children_waits_for_the_count(load_fixture, congreso, parties):
    mapa = load_fixture("scope_count_top_ganadores_last_seat_map30")["mapa"]
    escrutinio = mapa[0]["escrutinio"]
    for key in ("porcCensoNocheEscrutado", "votosTotales"):
        escrutinio[key] = {"pro": 0, "def": 0}
    first = build_winners(mapa, "pro", parties, 2, congreso)[0]
    assert first.count_started is False and first.last_seat is None
    assert build_children(mapa, "pro", parties, 2, congreso)[0].last_seat is None


def test_night_children_compare_their_turnout_with_2023(load_fixture, congreso, parties):
    mapa = load_fixture("scope_count_top_ganadores_last_seat_map30")["mapa"]
    coruna = build_children(mapa, "pro", parties, 2, congreso)[0]
    # Final 2023 turnout (definitive, with voters abroad), the website delta against it, and the
    # 2023 election-night figure for a like-for-like comparison.
    assert (coruna.turnout_pct, coruna.previous_turnout_pct, coruna.delta_turnout_pct) == (79.38, 62.92, 16.46)
    assert coruna.previous_provisional_turnout_pct == 72.94
    # Before a child is counted its 2023 turnout is known, but the change is not.
    before = build_children(load_fixture("scope_night_top_ganadores_map30")["mapa"], "pro", parties, 2, congreso)
    assert (before[0].previous_turnout_pct, before[0].delta_turnout_pct) == (62.92, None)


def test_day_children_report_the_turnout_change_at_the_same_time(load_fixture, congreso, parties):
    first = build_children(load_fixture("scope_day_provincia_map90")["mapa"], "pro", parties, 2, congreso)[0]
    assert (first.latest_turnout_pct, first.previous_turnout_pct, first.delta_turnout_pct) == (53.7, 53.96, -0.26)


# ---------------------------------------------------------------------------
# Senate: the 2023 call as its own, non-comparable table (live samples of 2026-11-29)
# ---------------------------------------------------------------------------


def test_senate_previous_call_is_its_own_non_comparable_table(load_fixture, parties):
    # The website switches the Senate view to the whole 2023 call ('browse'): no official pairing
    # between 2023 and 29N Senate candidacies exists, so nothing is compared row by row.
    scope = load_fixture("scope_count_senado_provincia_nomap")["scope"]
    count = build_count(scope["escrutinio"], scope["escrutinioAnt"], "pro", parties, elec=3,
                        candidate_vote_flag=True)
    table = count.previous_call
    assert (table.call, table.comparable, table.seats_at_stake, table.baseline_source) == ("07-23", False, 4, "def")
    assert "pairing" in table.note
    assert [(c.code, c.seats) for c in table.candidacies] == [("5", 3), ("2", 1), ("15", 0), ("6", 0)]
    first = table.candidates[0]
    assert (first.name, first.party_code, first.votes, first.votes_pct, first.elected, first.ballot_order) == (
        "Pedro Rollán Ojeda", "5", 1505318, 42.11, True, 1
    )
    assert [c.elected for c in table.candidates] == [True, True, True, True, False]
    assert [c.votes for c in table.candidates] == sorted((c.votes for c in table.candidates), reverse=True)
    # The 2023 baseline is the definitive count whatever the current source.
    definitive = build_count(scope["escrutinio"], scope["escrutinioAnt"], "def", parties, elec=3,
                             candidate_vote_flag=True)
    assert definitive.previous_call == table
    # No 29N Senate candidacy is paired with 2023.
    assert all(p.previous is None for p in count.parties)


def test_senate_national_previous_call_lists_seats_per_candidacy(load_fixture, parties):
    scope = load_fixture("scope_count_senado_nacional_nomap")["scope"]
    table = build_count(scope["escrutinio"], scope["escrutinioAnt"], "pro", parties, elec=3).previous_call
    assert table.seats_at_stake == 208 and table.candidates == []
    assert [(c.code, c.seats) for c in table.candidacies[:4]] == [("5", 120), ("2", 72), ("95", 7), ("75", 4)]
    assert len(table.candidacies) == 56


def test_congreso_has_no_separate_previous_call_table(load_fixture, parties):
    scope = load_fixture("scope_count_congreso_provincia_nomap")["scope"]
    assert build_count(scope["escrutinio"], scope.get("escrutinioAnt"), "pro", parties, elec=2).previous_call is None


# ---------------------------------------------------------------------------
# Children ordering and party focus
# ---------------------------------------------------------------------------

@pytest.fixture
def full_parties(load_fixture):
    return PartyCatalog(catalog_payload())


def test_party_acronym_resolves_to_its_whole_group(full_parties):
    focus = full_parties.resolve_group(2, "11-26", "psoe")
    assert (focus.code, focus.acronym, focus.group) == ("1", "PSOE", "1")
    assert set(focus.codes) == {"1", "54", "68"}
    pp = full_parties.resolve_group(2, "11-26", " PP ")
    assert (pp.code, sorted(pp.codes)) == ("7", ["46", "7"])
    # A code is matched exactly, then widened to its group as well.
    assert full_parties.resolve_group(2, "11-26", "54").code == "1"
    # Words of the name work when no acronym matches.
    assert full_parties.resolve_group(2, "11-26", "name of vox").codes == ["6"]


def test_unknown_or_ambiguous_party_is_explained(load_fixture):
    catalog = PartyCatalog(catalog_payload({**EXTRA_CONGRESO_PARTIES, "900": ("PSL", "900")}))
    with pytest.raises(LookupError) as unknown:
        catalog.resolve_group(2, "11-26", "Partido Inexistente")
    assert "elecciones29n_list_parties" in str(unknown.value)
    with pytest.raises(LookupError) as ambiguous:
        catalog.resolve_group(2, "11-26", "name of ps")
    assert "PSOE" in str(ambiguous.value) and "PSL" in str(ambiguous.value)


def test_children_and_winners_carry_the_requested_party(load_fixture, congreso, full_parties):
    mapa = load_fixture("scope_count_top_ganadores_last_seat_map30")["mapa"]
    codes = full_parties.resolve_group(2, "11-26", "PSOE").codes
    children = {c.name: c for c in build_children(mapa, "pro", full_parties, 2, congreso, party_codes=codes)}
    coruna = children["A CORUÑA"].party_result
    assert (coruna.code, coruna.acronym, coruna.rank, coruna.votes, coruna.votes_pct, coruna.seats) == (
        "54", "PSdeG-PSOE", 2, 139582, 27.3, 3
    )
    assert (children["ARABA/ÁLAVA"].party_result.code, children["ARABA/ÁLAVA"].party_result.rank) == ("68", 1)
    winners = {w.name: w for w in build_winners(mapa, "pro", full_parties, 2, congreso, party_codes=codes)}
    assert winners["ALBACETE"].party_result.code == "1" and winners["ALBACETE"].party_result.rank == 2
    # The summary map lists only the top 3 candidacies: a party outside them has no row.
    vox = full_parties.resolve_group(2, "11-26", "VOX").codes
    assert build_children(mapa, "pro", full_parties, 2, congreso, party_codes=vox)[0].party_result is None
    # Without a party nothing is added.
    assert build_children(mapa, "pro", full_parties, 2, congreso)[0].party_result is None


def test_children_sort_puts_missing_values_last_and_rejects_absent_keys(load_fixture, congreso, full_parties):
    mapa = load_fixture("scope_count_top_ganadores_last_seat_map30")["mapa"]
    children = build_children(mapa, "pro", full_parties, 2, congreso)
    by_turnout = sort_children(children, "turnout_pct")
    assert [c.name for c in by_turnout] == ["ALBACETE", "ARABA/ÁLAVA", "A CORUÑA"]
    assert [c.name for c in sort_children(children, "turnout_pct", "asc")] == ["A CORUÑA", "ARABA/ÁLAVA", "ALBACETE"]
    # Closest last-seat races first by default.
    assert [c.name for c in sort_children(children, "last_seat_votes_short")] == ["A CORUÑA", "ARABA/ÁLAVA", "ALBACETE"]
    assert [c.name for c in sort_children(children, "name")] == ["A CORUÑA", "ALBACETE", "ARABA/ÁLAVA"]
    children[0].turnout_pct = None
    assert sort_children(children, "turnout_pct")[-1].name == "A CORUÑA"
    before = build_children(load_fixture("scope_night_top_ganadores_map30")["mapa"], "pro", full_parties, 2, congreso)
    with pytest.raises(ValueError) as info:
        sort_children(before, "last_seat_votes_short")
    assert "last_seat_votes_short" in str(info.value)


def test_winners_sort_by_winner_share_and_seats(load_fixture, congreso, full_parties):
    mapa = load_fixture("scope_count_top_ganadores_last_seat_map30")["mapa"]
    winners = build_winners(mapa, "pro", full_parties, 2, congreso)
    assert [w.name for w in sort_winners(winners, "winner_votes_pct")] == ["A CORUÑA", "ALBACETE", "ARABA/ÁLAVA"]
    assert [w.name for w in sort_winners(winners, "winner_seats", "asc")][0] in {"ALBACETE", "ARABA/ÁLAVA"}


# ---------------------------------------------------------------------------
# Full children (getScopeData .../1/1/{level}): every party with its 2023 pair
# ---------------------------------------------------------------------------


def full_children(load_fixture, congreso, catalog, **kwargs):
    mapa = load_fixture("scope_count_full_children_map90")["mapa"]
    return {c.name: c for c in build_children(mapa, "pro", catalog, 2, congreso, full=True, **kwargs)}


def test_full_children_carry_census_totals_and_every_party_with_2023(load_fixture, congreso, full_parties):
    madrid = full_children(load_fixture, congreso, full_parties)["MADRID"]
    assert (madrid.census, madrid.polling_stations, madrid.polling_stations_counted) == (2424110, 3635, 1452)
    assert (madrid.totals.valid_votes, madrid.totals.total_votes) == (723652, madrid.total_votes)
    pp = madrid.parties[0]
    # 2023 share from the definitive count; the change as published by the website.
    assert (pp.code, pp.acronym, pp.votes, pp.votes_pct, pp.seats) == ("7", "PP", 300772, 41.56, 0)
    assert (pp.previous_votes_pct, pp.delta_votes_pct, pp.delta_seats) == (41.77, -0.21, 0)
    psoe = madrid.parties[1]
    assert (psoe.code, psoe.previous_votes_pct, psoe.delta_votes_pct) == ("1", 27.33, -1.75)
    # A candidacy without a 2023 counterpart has no 2023 figures, never zero.
    new = next(p for p in madrid.parties if p.code == "13")
    assert (new.previous_votes_pct, new.delta_votes_pct) == (None, None)
    assert [p.votes for p in madrid.parties] == sorted((p.votes for p in madrid.parties), reverse=True)
    assert (madrid.leader_basis, madrid.leading_party.code) == ("inferred_leader", "7")
    # The summary map keeps its compact shape.
    summary = build_children(load_fixture("scope_count_top_ganadores_last_seat_map30")["mapa"], "pro",
                             full_parties, 2, congreso)
    assert (summary[0].parties, summary[0].totals) == (None, None)


def test_full_children_with_a_party_keep_only_that_party_with_its_2023_figures(load_fixture, congreso, full_parties):
    codes = full_parties.resolve_group(2, "11-26", "PSOE").codes
    madrid = full_children(load_fixture, congreso, full_parties, party_codes=codes)["MADRID"]
    assert madrid.parties is None
    result = madrid.party_result
    assert (result.code, result.rank, result.votes, result.votes_pct) == ("1", 2, 185139, 25.58)
    assert (result.previous_votes_pct, result.delta_votes_pct, result.delta_seats) == (27.33, -1.75, 0)
    ordered = sort_children(list(full_children(load_fixture, congreso, full_parties, party_codes=codes).values()),
                            "party_delta_pct")
    assert [c.party_result.delta_votes_pct for c in ordered] == sorted(
        (c.party_result.delta_votes_pct for c in ordered), reverse=True
    )


def test_full_rows_declare_a_tie_by_seats_like_the_website(load_fixture, congreso, full_parties):
    # Full rows carry no tie counters: the website rule (most seats shared by 2+ candidacies) applies.
    payload = load_fixture("scope_count_full_children_map90")
    rows = payload["mapa"][3]["escrutinio"]["partidos"]
    rows[0]["cargos"] = {"pro": 3, "def": 3}
    rows[1]["cargos"] = {"pro": 3, "def": 3}
    madrid = build_children(payload["mapa"], "pro", full_parties, 2, congreso, full=True)[3]
    assert (madrid.leader_basis, madrid.leading_party) == ("tie", None)
    # Without seats (municipalities) the leader is the candidacy with most votes.
    assert full_children(load_fixture, congreso, full_parties)["AJALVIR"].leader_basis == "inferred_leader"
