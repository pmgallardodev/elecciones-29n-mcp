# SPDX-License-Identifier: MIT
"""Unit tests for the Pydantic input and output models of the tools."""

import pytest
from pydantic import ValidationError

from elecciones29n_mcp.models import (
    CIRCUNSCRIPCIONES,
    GetTallySheetInput,
    GetScopeResultsInput,
    GetWinnersMapInput,
    ListPartiesInput,
    ScopeResultsOutput,
    SearchScopesInput,
    SearchScopesOutput,
    StatusOutput,
    WinnersMapOutput,
    ListPartiesOutput,
)

SPAIN = "00000000000000000000000b"


# ---------------------------------------------------------------------------
# Search
# ---------------------------------------------------------------------------


def test_search_defaults_and_whitespace_stripping():
    params = SearchScopesInput(queries=["  Madrid  ", "Comunidad de Madrid"])
    assert params.queries == ["Madrid", "Comunidad de Madrid"]
    assert params.chamber == "congreso"
    assert params.level is None
    assert params.limit == 20


@pytest.mark.parametrize(
    "value, expected",
    [(30, 30), ("30", 30), ("Provincia", 30), ("province", 30), ("municipio", 90),
     ("Comunidad", 20), ("isla", 70), ("nacional", 1), ("distrito", 100)],
)
def test_level_accepts_numbers_and_names(value, expected):
    assert SearchScopesInput(queries=["x"], level=value).level == expected


def test_unknown_level_name_lists_valid_names():
    with pytest.raises(ValidationError) as info:
        SearchScopesInput(queries=["x"], level="galaxy")
    assert "provincia" in str(info.value)


@pytest.mark.parametrize(
    "kwargs",
    [
        {"queries": []},
        {"queries": ["x"] * 16},
        {"queries": [""]},
        {"queries": ["x"], "chamber": "parlamento"},
        {"queries": ["x"], "limit": 0},
        {"queries": ["x"], "unexpected": True},
    ],
)
def test_search_rejects_invalid_input(kwargs):
    with pytest.raises(ValidationError):
        SearchScopesInput(**kwargs)


def test_search_by_parent_needs_no_queries():
    params = SearchScopesInput(parent_scope_id="0000000000000000002AD8B6", level="local")
    assert (params.queries, params.parent_scope_id, params.level) == ([], "0000000000000000002ad8b6", 110)
    with pytest.raises(ValidationError):
        SearchScopesInput(parent_scope_id="not-a-scope")


# ---------------------------------------------------------------------------
# Scope results / winners / parties
# ---------------------------------------------------------------------------


def test_scope_id_is_validated_and_lowercased():
    params = GetScopeResultsInput(scope_id=" 00000000000000000000000B ")
    assert params.scope_id == SPAIN
    assert params.data_source == "auto"
    assert params.children_level is None
    with pytest.raises(ValidationError):
        GetScopeResultsInput(scope_id="madrid")
    with pytest.raises(ValidationError):
        GetScopeResultsInput(scope_id=SPAIN, data_source="final")


def test_children_level_is_normalized():
    assert GetScopeResultsInput(scope_id=SPAIN, children_level="provincias").children_level == 30


def test_winners_map_accepts_circunscripciones():
    params = GetWinnersMapInput(scope_id=SPAIN, chamber="senado", level=" Circunscripciones ")
    assert params.level == CIRCUNSCRIPCIONES
    assert GetWinnersMapInput(scope_id=SPAIN, level="provincia").level == 30


def test_list_parties_query_is_optional():
    assert ListPartiesInput().query is None
    assert ListPartiesInput(chamber="senado", query=" psoe ").query == "psoe"


# ---------------------------------------------------------------------------
# Outputs
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "model",
    [StatusOutput, SearchScopesOutput, ScopeResultsOutput, WinnersMapOutput, ListPartiesOutput],
)
def test_every_output_requires_next_step_and_source(model):
    schema = model.model_json_schema()
    assert {"next_step", "source"} <= set(schema["required"])
    assert "official_url" in schema["$defs"]["SourceAttribution"]["properties"]


def test_tally_sheet_input_normalizes_and_validates_polling_station_codes():
    assert GetTallySheetInput(mesa_code=" 2807903650a ").mesa_code == "2807903650A"
    for invalid in ("28079036501", "2807903650", "28079O3650A", "../etc/passwd"):
        with pytest.raises(ValidationError):
            GetTallySheetInput(mesa_code=invalid)
