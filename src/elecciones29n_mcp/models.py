# SPDX-License-Identifier: MIT
"""Pydantic v2 models of the elecciones29n MCP tools.

Input models use strict constraints (lengths, patterns, enums, forbidden extra
fields) so malformed arguments are rejected before any request is made.
Output models are returned by the tools as-is: the MCP SDK publishes their JSON
Schema as the tool 'outputSchema' and sends the instance as 'structuredContent'.
Field values copied from the API (names, acronyms, alerts) stay in Spanish.
"""

from typing import Annotated, Literal, Optional, Union

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, field_validator, model_validator

# ---------------------------------------------------------------------------
# Shared types
# ---------------------------------------------------------------------------

ChamberName = Literal["congreso", "senado"]
DataSourceChoice = Literal["auto", "pro", "def"]
DataSource = Literal["pro", "def"]

# Special 'level' of elecciones29n_get_winners_map: every Senate constituency.
CIRCUNSCRIPCIONES = "circunscripciones"

# Accepted level names (Spanish and English, singular and plural) -> level number.
LEVEL_ALIASES: dict[str, int] = {
    "nacional": 1, "national": 1, "espana": 1, "pais": 1, "country": 1,
    "comunidad": 20, "comunidades": 20, "comunidad autonoma": 20, "comunidades autonomas": 20,
    "ccaa": 20, "region": 20, "regions": 20, "autonomous community": 20,
    "autonomous communities": 20, "community": 20, "communities": 20,
    "provincia": 30, "provincias": 30, "province": 30, "provinces": 30,
    "isla": 70, "islas": 70, "island": 70, "islands": 70,
    "municipio": 90, "municipios": 90, "municipality": 90, "municipalities": 90,
    "ayuntamiento": 90, "town": 90, "city": 90,
    "distrito": 100, "distritos": 100, "distrito municipal": 100, "district": 100,
    "districts": 100,
    "local": 110, "locales": 110, "local electoral": 110, "polling place": 110,
    "polling places": 110,
    "mesa": 150, "mesas": 150, "polling station": 150, "polling stations": 150,
}
_CIRCUNS_ALIASES = {"circunscripciones", "circunscripcion", "constituencies", "constituency"}
_ACCENTS = str.maketrans("áéíóúüñ", "aeiouun")

ScopeId = Annotated[
    str,
    StringConstraints(strip_whitespace=True, to_lower=True, pattern=r"^[0-9a-fA-F]{24}$"),
]
QueryTerm = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)]
# Polling station (mesa) code: municipality (5 digits), district (2), section (3) and a letter.
PollingStationCode = Annotated[
    str,
    # The pattern is checked before upper-casing, so it accepts a lowercase letter too.
    StringConstraints(strip_whitespace=True, to_upper=True, pattern=r"^[0-9]{10}[A-Za-z]$"),
]
LevelValue = Union[int, str]
# A candidacy given by its code, acronym or words of its name ('PP', 'psoe', '7').
PartyQuery = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=80)]

# Sort keys of the children summaries and of the winners map entries.
ChildSortKey = Literal[
    "name",
    "turnout_pct",
    "delta_turnout_pct",
    "census_counted_pct",
    "total_votes",
    "leader_votes_pct",
    "party_votes_pct",
    "party_delta_pct",
    "last_seat_votes_short",
]
WinnerSortKey = Literal[
    "name",
    "census_counted_pct",
    "turnout_pct",
    "winner_votes_pct",
    "winner_seats",
    "party_votes_pct",
    "last_seat_votes_short",
]
BreakdownSortKey = Literal["name", "votes_pct", "seats", "delta_votes_pct", "census_counted_pct"]
SortOrder = Literal["asc", "desc"]
# Sort keys whose natural order is ascending (alphabetical, closest last-seat races first).
ASCENDING_SORT_KEYS = frozenset({"name", "last_seat_votes_short"})
PARTY_SORT_KEYS = frozenset({"party_votes_pct", "party_delta_pct"})
# Sort keys that need the 2023 party figures of the full children route.
FULL_DETAIL_SORT_KEYS = frozenset({"party_delta_pct"})
ChildrenDetail = Literal["summary", "full"]

_SORT_ORDER_DESCRIPTION = (
    "'asc' or 'desc'. Default: 'asc' for 'name' and 'last_seat_votes_short' (closest last-seat races "
    "first), 'desc' for the rest. Territories without the value always go last."
)
_PARTY_DESCRIPTION = (
    "Optional candidacy to follow in every child territory: its code, acronym or words of its name "
    "(e.g. 'PP', 'PSOE', 'Vox', '7'). It is resolved with the candidacies catalog and its group "
    "(agrupación), so regional brands count (PSOE includes PSC, PSdeG-PSOE...). Each territory then "
    "carries 'party_result' (votes, %, seats and rank there)."
)

_SCOPE_ID_DESCRIPTION = (
    "24-character hexadecimal scope identifier returned by 'elecciones29n_search_scopes' "
    "(field 'scope_id') or by the 'parents'/'children' lists of a previous result. "
    "España is '00000000000000000000000b'. Never build it yourself."
)
_CHAMBER_DESCRIPTION = (
    "Chamber: 'congreso' (Congreso de los Diputados, default) or 'senado' (Senado)."
)


def parse_level(value: LevelValue, allow_circunscripciones: bool = False) -> Union[int, str]:
    """Normalizes a level given as a number, a numeric string or a name.

    Raises:
        ValueError: With the list of valid names when the value is not recognized.
    """
    if isinstance(value, bool):
        raise ValueError("level must be a number or a level name")
    if isinstance(value, int):
        if not 1 <= value <= 200:
            raise ValueError("level number must be between 1 and 200 (e.g. 30 = province)")
        return value
    text = " ".join(str(value).strip().lower().split())
    if text.isdigit():
        return parse_level(int(text))
    plain = text.translate(_ACCENTS)
    if allow_circunscripciones and plain in _CIRCUNS_ALIASES:
        return CIRCUNSCRIPCIONES
    if plain in LEVEL_ALIASES:
        return LEVEL_ALIASES[plain]
    valid = "nacional (1), comunidad (20), provincia (30), isla (70), municipio (90), distrito (100), local (110)"
    if allow_circunscripciones:
        valid += ", circunscripciones (Senado constituencies)"
    raise ValueError(f"unknown level '{value}'. Use a level number or one of: {valid}")


class _InputModel(BaseModel):
    """Base of the tool input models."""

    model_config = ConfigDict(str_strip_whitespace=True, validate_assignment=True, extra="forbid")


# ---------------------------------------------------------------------------
# Input models
# ---------------------------------------------------------------------------


class SearchScopesInput(_InputModel):
    """Parameters for finding territories (scopes) in the electoral nomenclator."""

    queries: list[QueryTerm] = Field(
        default_factory=list,
        description=(
            "Names or official territory codes of the territories to find (1 to 15 terms, searched in ONE call; "
            "optional only with 'parent_scope_id'). "
            "Matching ignores accents, case and word order; every word of a term must appear in "
            "the name. Include alternative spellings and official names, e.g. "
            "['Madrid', 'Comunidad de Madrid'], ['A Coruña', 'La Coruña', 'Coruña'], "
            "['Alicante', 'Alacant']. A numeric term matches the official territory code exactly "
            "('28' = province of Madrid, '28079' = city of Madrid)."
        ),
        max_length=15,
    )
    chamber: ChamberName = Field(default="congreso", description=_CHAMBER_DESCRIPTION)
    level: Optional[LevelValue] = Field(
        default=None,
        description=(
            "Optional level filter, as a number or a name: 1 'nacional', 20 'comunidad', "
            "30 'provincia', 70 'isla', 90 'municipio', 100 'distrito', 110 'local'. "
            "Use it to disambiguate homonyms (e.g. 'Madrid' as province vs municipality)."
        ),
    )
    parent_scope_id: Optional[ScopeId] = Field(
        default=None,
        description=(
            "Optional: only the territories directly below this scope in the nomenclator. With level 110 "
            "and a municipality's scope_id it lists the polling places of that municipality (queries "
            "can then be omitted). Polling places hang from municipalities, not from municipal districts."
        ),
    )
    limit: int = Field(default=20, ge=1, le=100, description="Maximum number of scopes returned (1-100).")

    @field_validator("level")
    @classmethod
    def _normalize_level(cls, value: Optional[LevelValue]) -> Optional[int]:
        return None if value is None else parse_level(value)

    @model_validator(mode="after")
    def _require_queries_or_parent(self) -> "SearchScopesInput":
        if not self.queries and self.parent_scope_id is None:
            raise ValueError("Give at least one term in 'queries', or a 'parent_scope_id' to list its territories.")
        return self


class GetScopeResultsInput(_InputModel):
    """Parameters for reading the results of one territory."""

    scope_id: ScopeId = Field(..., description=_SCOPE_ID_DESCRIPTION)
    chamber: ChamberName = Field(default="congreso", description=_CHAMBER_DESCRIPTION)
    data_source: DataSourceChoice = Field(
        default="auto",
        description=(
            "Which version of every figure to return: 'auto' (default, the source the official "
            "website marks as active), 'pro' (provisional count of election night) or 'def' "
            "(definitive count, published days later)."
        ),
    )
    children_level: Optional[LevelValue] = Field(
        default=None,
        description=(
            "Optional level of the child territories to summarize as well (number or name). It must "
            "be one of the scope 'child_levels' returned by 'elecciones29n_search_scopes' "
            "(e.g. 30 provinces of España, 90 municipalities of a province)."
        ),
    )
    children_limit: int = Field(
        default=60,
        ge=1,
        le=500,
        description=(
            "Maximum number of child summaries returned (1-500). It is applied after 'children_sort_by', "
            "so with a sort it keeps the top N (e.g. the 5 municipalities with the highest turnout)."
        ),
    )
    children_sort_by: Optional[ChildSortKey] = Field(
        default=None,
        description=(
            "Optional order of the children (default: the website order). 'name'; 'turnout_pct' (night "
            "turnout, or the latest turnout update on election day); 'delta_turnout_pct' (change vs 2023); "
            "'census_counted_pct'; 'total_votes'; 'leader_votes_pct' (share of the leading candidacy); "
            "'party_votes_pct' (share of 'children_party', which is then required); 'party_delta_pct' "
            "(its change in points vs 2023: needs children_detail='full'); "
            "'last_seat_votes_short' (votes the challenger lacks for the last seat: counted Congreso provinces)."
        ),
    )
    children_order: Optional[SortOrder] = Field(default=None, description=_SORT_ORDER_DESCRIPTION)
    children_party: Optional[PartyQuery] = Field(default=None, description=_PARTY_DESCRIPTION)
    children_detail: ChildrenDetail = Field(
        default="summary",
        description=(
            "Night children data: 'summary' (default, the website map: top 3 candidacies per child, no 2023 "
            "party figures) or 'full' (every candidacy of each child with its 2023 share and change, plus the "
            "child census, polling stations counted and vote totals). 'full' is much larger: combine it with "
            "children_party, children_sort_by and a small children_limit. On election day both read the day map."
        ),
    )

    @field_validator("children_level")
    @classmethod
    def _normalize_children_level(cls, value: Optional[LevelValue]) -> Optional[int]:
        return None if value is None else parse_level(value)

    @model_validator(mode="after")
    def _children_options_need_children(self) -> "GetScopeResultsInput":
        used = [
            name for name in ("children_sort_by", "children_order", "children_party")
            if getattr(self, name) is not None
        ]
        if self.children_detail == "full":
            used.append("children_detail='full'")
        if used and self.children_level is None:
            raise ValueError(f"{', '.join(used)} need 'children_level' (the level of the children to summarize).")
        if self.children_sort_by in PARTY_SORT_KEYS and self.children_party is None:
            raise ValueError(f"children_sort_by='{self.children_sort_by}' needs 'children_party' (e.g. 'PP').")
        if self.children_sort_by in FULL_DETAIL_SORT_KEYS and self.children_detail != "full":
            raise ValueError(
                f"children_sort_by='{self.children_sort_by}' needs children_detail='full' (the summary map carries "
                "no 2023 party figures)."
            )
        return self


class GetWinnersMapInput(_InputModel):
    """Parameters for reading the winning party of every child territory."""

    scope_id: ScopeId = Field(..., description=_SCOPE_ID_DESCRIPTION)
    chamber: ChamberName = Field(default="congreso", description=_CHAMBER_DESCRIPTION)
    level: LevelValue = Field(
        ...,
        description=(
            "Level of the child territories (number or name), one of the scope 'child_levels' "
            "(e.g. 30 'provincia' for España, 90 'municipio' for a province). For the Senado, "
            "'circunscripciones' returns every Senate constituency (provinces and islands)."
        ),
    )
    data_source: DataSourceChoice = Field(
        default="auto",
        description="'auto' (default, active source), 'pro' (provisional) or 'def' (definitive).",
    )
    limit: int = Field(
        default=200,
        ge=1,
        le=1000,
        description=(
            "Maximum number of territories returned (1-1000). It is applied after 'sort_by' (top N); "
            "'tally' always counts every territory."
        ),
    )
    sort_by: Optional[WinnerSortKey] = Field(
        default=None,
        description=(
            "Optional order of the territories (default: the website order). 'name'; 'census_counted_pct'; "
            "'turnout_pct'; 'winner_votes_pct'; 'winner_seats'; 'party_votes_pct' (share of 'party', which "
            "is then required); 'last_seat_votes_short' (votes the challenger lacks for the last seat: "
            "counted Congreso provinces)."
        ),
    )
    order: Optional[SortOrder] = Field(default=None, description=_SORT_ORDER_DESCRIPTION)
    party: Optional[PartyQuery] = Field(default=None, description=_PARTY_DESCRIPTION)

    @field_validator("level")
    @classmethod
    def _normalize_level(cls, value: LevelValue) -> Union[int, str]:
        return parse_level(value, allow_circunscripciones=True)

    @model_validator(mode="after")
    def _party_sort_needs_party(self) -> "GetWinnersMapInput":
        if self.sort_by in PARTY_SORT_KEYS and self.party is None:
            raise ValueError(f"sort_by='{self.sort_by}' needs 'party' (e.g. 'PP').")
        return self


class GetPartyBreakdownInput(_InputModel):
    """Parameters for reading one candidacy's results in every province."""

    party: PartyQuery = Field(
        ...,
        description=(
            "Candidacy to break down: its code, acronym or words of its name (e.g. 'PP', 'PSOE', 'Vox'). "
            "It is resolved to its group (agrupación), so regional brands count (PSOE includes PSC)."
        ),
    )
    chamber: ChamberName = Field(
        default="congreso",
        description="Only 'congreso': the Senado publishes votes per candidate, not per party.",
    )
    data_source: DataSourceChoice = Field(
        default="auto",
        description="'auto' (default, active source), 'pro' (provisional) or 'def' (definitive).",
    )
    sort_by: Optional[BreakdownSortKey] = Field(
        default=None,
        description=(
            "Optional order of the provinces (default: the website order): 'name', 'votes_pct', 'seats', "
            "'delta_votes_pct' (change in points vs 2023) or 'census_counted_pct'."
        ),
    )
    order: Optional[SortOrder] = Field(default=None, description=_SORT_ORDER_DESCRIPTION)


class GetPollingStationsInput(_InputModel):
    """Parameters for listing the polling stations (mesas) of one polling place (local)."""

    scope_id: ScopeId = Field(
        ...,
        description=(
            "scope_id of a polling place (level 110 'local') returned by 'elecciones29n_search_scopes' "
            "with level=110. Never build it yourself."
        ),
    )
    chamber: ChamberName = Field(default="congreso", description=_CHAMBER_DESCRIPTION)
    data_source: DataSourceChoice = Field(
        default="auto",
        description="Source of the 'scrutinized' flags: 'auto' (default, active source), 'pro' or 'def'.",
    )


class GetTallySheetInput(_InputModel):
    """Parameters for reading the tally sheet (acta de escrutinio) of one polling station."""

    mesa_code: PollingStationCode = Field(
        ...,
        description=(
            "Polling station code returned by 'elecciones29n_get_polling_stations' (field 'code'): "
            "municipality (5 digits), district (2), section (3) and a letter, e.g. '2807903650A'. "
            "Never build it yourself."
        ),
    )
    chamber: ChamberName = Field(default="congreso", description=_CHAMBER_DESCRIPTION)


class ListPartiesInput(_InputModel):
    """Parameters for listing the candidacies of the 29N call."""

    chamber: ChamberName = Field(default="congreso", description=_CHAMBER_DESCRIPTION)
    query: Optional[str] = Field(
        default=None,
        description=(
            "Optional filter matched (ignoring accents and case) against the candidacy name and "
            "acronym, e.g. 'psoe', 'sumar', 'compromis'. If omitted, every candidacy is returned."
        ),
        max_length=100,
    )


class GetElectedInput(_InputModel):
    """Parameters for listing the elected members of one chamber."""

    chamber: ChamberName = Field(
        ...,
        description=(
            "Chamber: 'senado' (every elected senator with name, candidacy and constituency) or 'congreso' "
            "(the results website publishes no names of elected deputies: the tool says so and points to "
            "the seats per candidacy)."
        ),
    )
    data_source: DataSourceChoice = Field(
        default="auto",
        description="'auto' (default, active source), 'pro' (provisional) or 'def' (definitive).",
    )


# ---------------------------------------------------------------------------
# Output models: shared pieces
# ---------------------------------------------------------------------------


class SourceAttribution(BaseModel):
    """Where the figures come from. Always cite it when presenting results."""

    publisher: str = Field(default="Ministerio del Interior (Gobierno de España)")
    election: str = Field(default="Elecciones Generales 29 de noviembre de 2026")
    website: str = Field(description="Official results website.")
    official_url: str = Field(
        description=(
            "Page of the official website that shows this information. For a polling place it is the page "
            "of its municipality: the website has no page per polling place."
        )
    )
    api_endpoints: list[str] = Field(default_factory=list, description="API URLs read to build this result.")
    chamber: Optional[ChamberName] = Field(default=None)
    call: str = Field(default="11-26", description="Election call code (MM-YY).")
    data_source: Optional[DataSource] = Field(
        default=None, description="'pro' provisional or 'def' definitive figures."
    )
    phase: Optional[int] = Field(default=None, description="Electoral phase when the data was read (0, 1 or 2).")
    phase_label: Optional[str] = Field(default=None)
    fetched_at: str = Field(
        description=(
            "UTC time (ISO 8601) when the data was retrieved from the official website: the oldest "
            "retrieval among 'api_endpoints' (cached copies keep their original retrieval time)."
        )
    )


class LevelInfo(BaseModel):
    """A scope level number and its official name."""

    level: int
    label: str


class ScopeRef(BaseModel):
    """Compact reference to a territory (scope)."""

    scope_id: str
    code: Optional[str] = Field(default=None, description="Short official territory code (e.g. '28').")
    name: str
    level: int
    level_label: str


class PartyInfo(BaseModel):
    """A candidacy of the 29N call."""

    code: str = Field(description="Candidacy code used by the API.")
    acronym: Optional[str] = Field(default=None, description="Acronym (siglas).")
    name: Optional[str] = Field(default=None, description="Full name.")
    color: Optional[str] = Field(default=None, description="Hexadecimal color used by the official website.")
    group: Optional[str] = Field(default=None, description="Code of the group (agrupación) it aggregates into.")


# ---------------------------------------------------------------------------
# Status
# ---------------------------------------------------------------------------


class DataVersions(BaseModel):
    """Versions announced by the website configuration."""

    config: Optional[int] = None
    nomenclator: Optional[int] = None
    parties: Optional[int] = None


class DownloadFile(BaseModel):
    """An official download file listed by the results website (its 'Descargas' page)."""

    group: str = Field(
        description=(
            "Download group id: 'resultados' ('Resultados de mesa', the official per-polling-station "
            "results files), 'dossier' (results dossier) or 'electron' (results app)."
        )
    )
    group_title: Optional[str] = Field(default=None, description="Group title shown by the website (Spanish).")
    title: Optional[str] = Field(default=None, description="File title listed by the website (Spanish).")
    chamber: Optional[ChamberName] = Field(
        default=None, description="Chamber of the file, when the website files it under one."
    )
    data_source: Optional[DataSource] = Field(
        default=None,
        description="'pro' provisional or 'def' definitive, when the website files it under one.",
    )
    constituency_code: Optional[str] = Field(
        default=None,
        description="Code of the constituency the file covers (from its file name), for per-constituency files.",
    )
    format: Optional[str] = Field(
        default=None,
        description="File format from its extension or title (e.g. 'ZIP', 'CSV', 'PDF'); no MIME type is given.",
    )
    url: str = Field(description="Download URL on the official results website.")


class StatusOutput(BaseModel):
    """Current state of the official results publication."""

    phase: int = Field(description="0 constitution of polling stations, 1 turnout updates, 2 vote count.")
    phase_label: str
    turnout_update: Optional[int] = Field(
        default=None,
        description=(
            "Turnout update announced by the configuration (numeroDeAvance). Indicative only: it can lag "
            "behind the published data; report 'turnout.latest_published' of elecciones29n_get_scope_results."
        ),
    )
    is_open: Optional[bool] = Field(default=None, description="Whether the website is open to the public.")
    active_data_source: DataSource = Field(description="'pro' provisional or 'def' definitive.")
    active_data_source_label: str
    polling_active: Optional[bool] = Field(default=None, description="Whether the website is refreshing data live.")
    polling_interval_seconds: Optional[float] = None
    alert: Optional[str] = Field(default=None, description="Active official alert message (Spanish), if any.")
    scrutiny_records_available: Optional[bool] = Field(
        default=None, description="Whether polling-station tally records are published."
    )
    downloads: list[DownloadFile] = Field(
        default_factory=list,
        description="Official download files published by the website. Empty until they are published.",
    )
    downloads_note: Optional[str] = Field(
        default=None,
        description="'Not published yet' when there are no downloads; otherwise the website's notice, if any.",
    )
    versions: DataVersions
    next_step: str
    source: SourceAttribution


# ---------------------------------------------------------------------------
# Scope search
# ---------------------------------------------------------------------------


class ScopeMatch(BaseModel):
    """A territory found in the nomenclator."""

    scope_id: str = Field(description="Identifier to pass to the other tools.")
    code: Optional[str] = None
    name: str
    level: int
    level_label: str
    parents: list[ScopeRef] = Field(default_factory=list, description="Enclosing territories, from the country down.")
    child_levels: list[LevelInfo] = Field(
        default_factory=list,
        description="Levels accepted as 'children_level' / winners map 'level' for this scope.",
    )
    polling_places: Optional[int] = Field(
        default=None,
        description=(
            "Polling places (level 110) directly below this scope in the nomenclator (municipalities); "
            "list them with 'parent_scope_id'. None when it has none."
        ),
    )
    is_constituency: bool = Field(description="Whether it is an electoral constituency of this chamber.")
    constituency_relation: str = Field(
        description="'constituency', 'above' (contains constituencies), 'below' (inside one) or 'unrelated'."
    )
    matched_queries: list[str] = Field(default_factory=list)
    official_url: Optional[str] = Field(
        default=None,
        description="Page of the official website for this scope; None for polling places (the website has none).",
    )


class SearchScopesOutput(BaseModel):
    """Territories matching the search terms."""

    chamber: ChamberName
    queries: list[str]
    level: Optional[int] = None
    parent_scope_id: Optional[str] = None
    total_matches: int
    truncated: bool
    scopes: list[ScopeMatch]
    next_step: str
    source: SourceAttribution


# ---------------------------------------------------------------------------
# Scope results
# ---------------------------------------------------------------------------


class ScopeHeader(BaseModel):
    """Identity and size of the territory."""

    scope_id: str
    code: Optional[str] = None
    name: str
    level: int
    level_label: str
    is_constituency: bool
    polling_stations: Optional[int] = Field(default=None, description="Number of polling stations (mesas).")
    census: Optional[int] = Field(default=None, description="Electoral census.")
    parents: list[ScopeRef] = Field(default_factory=list)
    child_levels: list[LevelInfo] = Field(default_factory=list)


class ConstitutionInfo(BaseModel):
    """Constitution (opening) of polling stations."""

    updated_at: Optional[str] = None
    polling_stations_open: Optional[int] = None
    polling_stations_open_pct: Optional[float] = None
    polling_stations_suspended: Optional[int] = None
    polling_stations_suspended_pct: Optional[float] = None
    census_open: Optional[int] = None
    census_open_pct: Optional[float] = None
    census_suspended: Optional[int] = None
    census_suspended_pct: Optional[float] = None


class PreviousTurnout(BaseModel):
    """Turnout at the same time in the previous election and the change."""

    call: Optional[str] = None
    time: Optional[str] = None
    votes: Optional[int] = None
    turnout_pct: Optional[float] = None
    baseline_source: Optional[str] = Field(
        default=None, description="Data source of the 2023 baseline figures ('def', the definitive count)."
    )
    provisional_turnout_pct: Optional[float] = Field(
        default=None,
        description="2023 provisional (election night) turnout at the same time, when published.",
    )
    delta_votes: Optional[int] = None
    delta_turnout_pct: Optional[float] = None


class TurnoutUpdate(BaseModel):
    """One turnout update (avance)."""

    order: Optional[int] = None
    time: Optional[str] = Field(default=None, description="Local time of the update, e.g. '14:00'.")
    published: bool = Field(description="False while this update has not been published yet (figures are 0).")
    votes: Optional[int] = None
    turnout_pct: Optional[float] = None
    polling_stations_reporting: Optional[int] = None
    polling_stations_reporting_pct: Optional[float] = None
    electors_covered: Optional[int] = None
    electors_covered_pct: Optional[float] = None
    previous: Optional[PreviousTurnout] = None


class TurnoutInfo(BaseModel):
    """Turnout updates of the election day."""

    updated_at: Optional[str] = None
    updates: list[TurnoutUpdate] = Field(default_factory=list)
    latest_published: Optional[TurnoutUpdate] = None


class PartyComparison(BaseModel):
    """The counterpart candidacy in the previous election and the change.

    'votes', 'seats' and the 'delta_*' fields use the 2023 definitive count (as the official
    website does). The 'provisional_*' fields use the 2023 election-night (provisional) count,
    which left out the vote from abroad (CERA): compare tonight's provisional figures with them.
    """

    call: Optional[str] = None
    code: Optional[str] = Field(default=None, description="Code of the first 2023 counterpart.")
    codes: list[str] = Field(
        default_factory=list,
        description="Codes of every 2023 counterpart; their figures are summed when there are several.",
    )
    acronym: Optional[str] = None
    votes: Optional[int] = None
    votes_pct: Optional[float] = None
    seats: Optional[int] = None
    baseline_source: Optional[str] = Field(
        default=None, description="Data source of the 2023 baseline figures ('def', the definitive count)."
    )
    delta_votes: Optional[int] = Field(
        default=None,
        description=(
            "None before counting starts, for candidacies that do not run again and for the Senado "
            "(votes per candidate: 'votes' and 'votes_pct' are None too, seats are kept)."
        ),
    )
    delta_votes_pct: Optional[float] = None
    delta_seats: Optional[int] = None
    provisional_votes: Optional[int] = Field(
        default=None,
        description=(
            "2023 provisional (election night) votes, without the vote from abroad (CERA). None when the "
            "payload does not carry them and for the Senado (votes per candidate)."
        ),
    )
    provisional_votes_pct: Optional[float] = Field(
        default=None, description="2023 provisional (election night) share of the votes, when published."
    )
    provisional_seats: Optional[int] = Field(
        default=None, description="2023 provisional (election night) seats, when published."
    )
    provisional_delta_votes: Optional[int] = Field(
        default=None,
        description=(
            "Derived here, not published by the website: current votes minus 'provisional_votes'. Only for "
            "the provisional source once counting has started; None otherwise and for candidacies that do "
            "not run again."
        ),
    )
    provisional_delta_votes_pct: Optional[float] = Field(
        default=None, description="Derived like 'provisional_delta_votes': current % minus 'provisional_votes_pct'."
    )
    provisional_delta_seats: Optional[int] = Field(
        default=None, description="Derived like 'provisional_delta_votes': current seats minus 'provisional_seats'."
    )


_SENATE_VOTES_NOTE = "None for the Senado, whose votes are cast per candidate (see 'candidates')."


class PartyResult(PartyInfo):
    """Votes and seats of one candidacy."""

    votes: Optional[int] = Field(default=None, description=_SENATE_VOTES_NOTE)
    votes_pct: Optional[float] = Field(default=None, description=_SENATE_VOTES_NOTE)
    seats: Optional[int] = None
    previous: Optional[PartyComparison] = Field(
        default=None,
        description=(
            "2023 counterpart given by the payload and the change. Always None for the Senado: no official "
            "pairing of 2023 and 29N Senate candidacies exists, so None there means not comparable (see "
            "'previous_call'), never a new candidacy."
        ),
    )


class CandidateResult(BaseModel):
    """A Senate candidate."""

    code: Optional[str] = None
    name: str
    party_code: Optional[str] = None
    party_acronym: Optional[str] = None
    votes: Optional[int] = None
    votes_pct: Optional[float] = None
    elected: Optional[bool] = Field(
        default=None,
        description="Elected senator for the selected source; None until that source has started counting.",
    )
    ballot_order: Optional[int] = None


class PreviousCallCandidacy(PartyInfo):
    """Seats won by one candidacy of the previous call (its own code and catalog entry of that call)."""

    seats: Optional[int] = None


class PreviousCallCandidate(BaseModel):
    """A Senate candidate of the previous call."""

    code: Optional[str] = None
    name: str
    party_code: Optional[str] = Field(default=None, description="Code of the candidacy in the previous call.")
    party_acronym: Optional[str] = None
    votes: Optional[int] = None
    votes_pct: Optional[float] = None
    elected: Optional[bool] = Field(default=None, description="Elected senator in the previous call.")
    ballot_order: Optional[int] = None


class PreviousCallTable(BaseModel):
    """The whole previous-call count of a territory as its own table (Senado), as the website shows it."""

    call: str = Field(description="Previous election call code (MM-YY).")
    comparable: Literal[False] = Field(
        default=False,
        description="Always false: these rows are not paired with the 29N candidacies; compute no changes.",
    )
    note: str
    baseline_source: str = Field(default="def", description="Data source of these figures ('def', definitive).")
    seats_at_stake: Optional[int] = None
    candidacies: list[PreviousCallCandidacy] = Field(
        default_factory=list, description="Candidacies of that call by seats won (codes of that call)."
    )
    candidates: list[PreviousCallCandidate] = Field(
        default_factory=list,
        description="Candidates of that call by votes, with the elected flag (constituencies only).",
    )


class CountTotals(BaseModel):
    """Vote totals of a count."""

    total_votes: Optional[int] = None
    valid_votes: Optional[int] = None
    valid_votes_pct: Optional[float] = None
    party_votes: Optional[int] = None
    party_votes_pct: Optional[float] = None
    blank_votes: Optional[int] = None
    blank_votes_pct: Optional[float] = None
    null_votes: Optional[int] = None
    null_votes_pct: Optional[float] = None
    abstention: Optional[int] = None
    abstention_pct: Optional[float] = None
    turnout_pct: Optional[float] = None


class PreviousCount(CountTotals):
    """Final totals of the previous election in the same territory."""

    call: Optional[str] = None
    baseline_source: Optional[str] = Field(
        default=None, description="Data source of the 2023 baseline figures ('def', the definitive count)."
    )
    provisional_turnout_pct: Optional[float] = Field(
        default=None,
        description=(
            "2023 provisional (election night) turnout. 'turnout_pct' is the definitive one, which "
            "includes voters abroad: compare tonight's provisional turnout with this figure."
        ),
    )


class PartyBrief(PartyInfo):
    """Leading or winning candidacy of a territory."""

    votes: Optional[int] = Field(default=None, description=_SENATE_VOTES_NOTE)
    votes_pct: Optional[float] = Field(default=None, description=_SENATE_VOTES_NOTE)
    seats: Optional[int] = None


MarginLevel = Literal["very_tight", "tight", "comfortable"]


class LastSeat(BaseModel):
    """Duel for the last seat of a constituency, as published by the website."""

    holder: Optional[PartyBrief] = Field(
        default=None, description="Candidacy that wins the last seat at stake (partidoUltimoEscano)."
    )
    challenger: Optional[PartyBrief] = Field(
        default=None, description="Closest candidacy to taking that seat (partidoCercano)."
    )
    challenger_votes_short: Optional[int] = Field(
        default=None, description="Votes the challenger lacks to take the last seat (votosFaltantes)."
    )
    challenger_pct_short: Optional[float] = Field(
        default=None, description="Percentage points the challenger lacks (porcentajeFaltante)."
    )
    margin_level: Optional[MarginLevel] = Field(
        default=None,
        description=(
            "How the website rates that margin ('ajuste' of the challenger): 'very_tight' (0), 'tight' (1) "
            "or 'comfortable' (2); None when not given or unknown."
        ),
    )


class CountInfo(CountTotals):
    """Vote count (scrutiny) of the territory.

    Current figures and the 'delta_*' / 'change_vs_previous' differences use the
    selected data source; the previous-election baseline ('previous' of the count
    and of every party) is always the definitive count, as the official website shows it.
    The 'provisional_*' fields carry the 2023 election-night figures (see 'cera_note').
    """

    started: bool = Field(description="False until the first counted polling stations are published.")
    updated_at: Optional[str] = None
    seats_at_stake: Optional[int] = Field(default=None, description="Seats elected in this territory (cargos).")
    polling_stations_counted: Optional[int] = None
    counted_pct: Optional[float] = Field(
        default=None, description="Percentage of polling stations counted (secondary progress figure)."
    )
    census_counted: Optional[int] = None
    census_counted_pct: Optional[float] = Field(
        default=None,
        description="Percentage of the census counted: the headline progress figure of the website ('Totalizado').",
    )
    votes_per_candidate: bool = Field(
        default=False,
        description=(
            "True for the Senado (the website flag 'flagVotaCandidato'): votes are cast per candidate, so "
            "'parties' carry seats only (votes and votes_pct None) and the votes are in 'candidates'."
        ),
    )
    parties: list[PartyResult] = Field(
        default_factory=list,
        description="Current candidacies sorted by seats, then votes (placeholder rows without a code are excluded).",
    )
    candidates: list[CandidateResult] = Field(default_factory=list, description="Senate candidates (Senado only).")
    previous: Optional[PreviousCount] = Field(
        default=None, description="Definitive totals of the previous election in the same territory."
    )
    change_vs_previous: Optional[CountTotals] = Field(
        default=None, description="Difference with the previous election (current minus previous)."
    )
    cera_note: Optional[str] = Field(
        default=None,
        description=(
            "Which 2023 baseline to compare with (election night excludes the vote from abroad, CERA); "
            "set when the payload carries 2023 provisional figures."
        ),
    )
    withdrawn_previous: list[PartyComparison] = Field(
        default_factory=list,
        description=(
            "Candidacies of the previous election with no counterpart running in this one. Only filled when "
            "the payload pairs current candidacies with their 2023 counterparts (Congreso)."
        ),
    )
    previous_unpaired: list[PartyComparison] = Field(
        default_factory=list,
        description=(
            "Previous-election candidacies of a payload that pairs no current candidacy with 2023 (Senado): "
            "their 2023 seats, without deltas. They are not known to be withdrawn; do not match them by name. "
            "Kept for compatibility: 'previous_call' is the full 2023 table."
        ),
    )
    previous_call: Optional[PreviousCallTable] = Field(
        default=None,
        description=(
            "Senado only: the whole 2023 count of the territory as a separate table ('comparable' false), "
            "with seats per 2023 candidacy and votes per 2023 candidate. Present it apart; never pair it "
            "with the 29N candidacies."
        ),
    )
    last_seat: Optional[LastSeat] = Field(
        default=None,
        description=(
            "Who holds the last seat and how many votes the closest challenger lacks to take it. "
            "Only constituencies that publish it (Congreso provinces); None otherwise or before counting."
        ),
    )


WinnerBasis = Literal["official", "inferred_leader", "tie", "no_party_data", "not_started"]


class PartyFocus(PartyInfo):
    """Candidacy requested with 'party' / 'children_party', resolved with the candidacies catalog."""

    codes: list[str] = Field(
        description="Codes of every candidacy of its group in this call (regional brands), matched in each territory."
    )


class ChildPartyRow(BaseModel):
    """Compact result of one candidacy in a child territory."""

    code: str = Field(description="Code of the candidacy that runs in this territory.")
    acronym: Optional[str] = None
    votes: Optional[int] = Field(default=None, description=_SENATE_VOTES_NOTE)
    votes_pct: Optional[float] = Field(default=None, description=_SENATE_VOTES_NOTE)
    seats: Optional[int] = None
    previous_votes_pct: Optional[float] = Field(
        default=None,
        description=(
            "2023 share of its 2023 counterpart (definitive count). Only with children_detail='full'; None for "
            "a candidacy without a 2023 counterpart there and for the Senado."
        ),
    )
    delta_votes_pct: Optional[float] = Field(
        default=None, description="Change in points vs 'previous_votes_pct', as published (full detail only)."
    )
    delta_seats: Optional[int] = Field(default=None, description="Change in seats vs 2023 (full detail only).")


class ChildPartyResult(ChildPartyRow):
    """Figures of the requested candidacy in one territory."""

    rank: Optional[int] = Field(
        default=None, description="Position among the candidacies of the territory (seats, then votes); 1 = first."
    )


class ChildSummary(BaseModel):
    """Compact summary of a child territory."""

    scope_id: str
    code: Optional[str] = None
    name: str
    level: int
    level_label: str
    is_constituency: Optional[bool] = None
    census: Optional[int] = Field(
        default=None, description="Census of the child (censoINE), when the map supplies it (day maps only)."
    )
    polling_stations: Optional[int] = Field(
        default=None, description="Polling stations of the child (numMesas), when the map supplies it (day maps only)."
    )
    polling_stations_open_pct: Optional[float] = None
    latest_turnout_time: Optional[str] = None
    latest_turnout_pct: Optional[float] = None
    previous_turnout_pct: Optional[float] = Field(
        default=None,
        description=(
            "2023 turnout to compare with: on day maps the one at the time of 'latest_turnout_time'; on "
            "night maps the final 2023 turnout (definitive count, which includes voters abroad)."
        ),
    )
    previous_provisional_turnout_pct: Optional[float] = Field(
        default=None,
        description=(
            "2023 provisional (election night) turnout at the same point: the like-for-like comparison "
            "for a provisional 'turnout_pct' tonight."
        ),
    )
    delta_turnout_pct: Optional[float] = Field(
        default=None,
        description=(
            "Turnout change against 'previous_turnout_pct', as published by the website (night maps: "
            "'turnout_pct' minus the definitive 2023 turnout). None until the child is published or counted."
        ),
    )
    seats_at_stake: Optional[int] = None
    census_counted_pct: Optional[float] = Field(
        default=None, description="Percentage of the census already counted (porcCensoNocheEscrutado)."
    )
    polling_stations_counted_pct: Optional[float] = Field(
        default=None,
        description="Percentage of polling stations already counted (porcMesasEscrutadas); not every map reports it.",
    )
    turnout_pct: Optional[float] = None
    total_votes: Optional[int] = None
    leading_party: Optional[PartyBrief] = Field(
        default=None,
        description=(
            "Official winner, else the candidacy ahead (most seats, then votes); same decision as the "
            "winners map. None until the selected source counts, on a tie or without party rows."
        ),
    )
    leader_basis: Optional[WinnerBasis] = Field(
        default=None, description="Basis of 'leading_party', as 'winner_basis' in the winners map."
    )
    last_seat: Optional[LastSeat] = Field(
        default=None,
        description=(
            "Duel for the last seat of the child, as in 'count.last_seat': only constituencies whose "
            "night map publishes it (Congreso provinces), once the selected source has counted the child."
        ),
    )
    party_result: Optional[ChildPartyResult] = Field(
        default=None,
        description=(
            "Figures of 'children_party' in this child. The night summary map lists only the top 3 "
            "candidacies of each child: None there means the party is not among them (or has no figures yet)."
        ),
    )
    polling_stations_counted: Optional[int] = Field(
        default=None, description="Polling stations already counted (mesasEscrutadas), when the map supplies it."
    )
    totals: Optional[CountTotals] = Field(
        default=None, description="Vote totals of the child (children_detail='full' only)."
    )
    parties: Optional[list[ChildPartyRow]] = Field(
        default=None,
        description=(
            "Every candidacy with votes or seats in the child, best first (children_detail='full' only; "
            "omitted when 'children_party' is given, see 'party_result')."
        ),
    )


class ScopeResultsOutput(BaseModel):
    """Results of one territory for the current phase."""

    chamber: ChamberName
    phase: int
    phase_label: str
    data_source: DataSource
    scope: ScopeHeader
    constitution: Optional[ConstitutionInfo] = None
    turnout: Optional[TurnoutInfo] = None
    count: Optional[CountInfo] = None
    children_level: Optional[LevelInfo] = None
    children_total: Optional[int] = None
    children_truncated: bool = False
    children_sort_by: Optional[ChildSortKey] = Field(default=None, description="Order applied to 'children'.")
    children_order: Optional[SortOrder] = None
    children_party: Optional[PartyFocus] = Field(
        default=None, description="Candidacy followed in every child ('party_result'), as resolved from the request."
    )
    children_detail: Optional[ChildrenDetail] = Field(
        default=None,
        description="Children data actually returned: 'full' or 'summary' (also when 'full' could not be read).",
    )
    children_warning: Optional[str] = Field(
        default=None, description="Set when the requested children detail could not be read and another was used."
    )
    children: list[ChildSummary] = Field(default_factory=list)
    count_published: bool = Field(
        default=False,
        description=(
            "True when the selected data source already publishes current count figures (votes or "
            "counted share) for this territory and the website shows them. It can be true while "
            "'phase' still announces an earlier phase: the website configuration can lag behind the data."
        ),
    )
    website_shows_count: Optional[bool] = Field(
        default=None,
        description=(
            "The website flag 'showEscrutinio' of this territory. When false the official website does not "
            "display its count: the figures are returned but must not be presented as published results."
        ),
    )
    phase_note: Optional[str] = Field(
        default=None,
        description="Set when the count is published although the configuration announces an earlier phase.",
    )
    next_step: str
    source: SourceAttribution


# ---------------------------------------------------------------------------
# Winners map
# ---------------------------------------------------------------------------




class WinnerEntry(BaseModel):
    """Winning (or leading) candidacy of one child territory."""

    scope_id: str
    code: Optional[str] = None
    name: str
    level: int
    level_label: str
    count_started: bool = Field(
        description=(
            "True once the selected data source shows positive current figures for this territory "
            "(census or polling stations counted, or votes)."
        )
    )
    winner_basis: WinnerBasis = Field(
        description=(
            "'official' (winner marked by the website for the selected source), 'inferred_leader' (computed "
            "here: most seats, then votes), 'tie' (the website marks a tie by seats, or the two best rows are "
            "equal in seats and votes; no winner is reported), "
            "'no_party_data' (counting started but no candidacy row has votes or seats yet) or "
            "'not_started' (nothing counted yet in the selected source)."
        )
    )
    winner: Optional[PartyBrief] = Field(
        default=None,
        description="The official winner, else the inferred leader; None while not started or tied.",
    )
    official_winner: Optional[PartyBrief] = Field(
        default=None, description="Winner marked by the website (partidoGanador) for the selected source."
    )
    inferred_leader: Optional[PartyBrief] = Field(
        default=None, description="Candidacy with most seats, then votes, among the published rows."
    )
    winner_seats: Optional[int] = None
    seats_at_stake: Optional[int] = None
    census_counted_pct: Optional[float] = Field(
        default=None, description="Percentage of the census already counted (selected source)."
    )
    turnout_pct: Optional[float] = None
    tied_by_votes: Optional[int] = Field(
        default=None,
        description="Candidacies tied in votes as reported by the website (informative only).",
    )
    tied_by_seats: Optional[int] = Field(
        default=None,
        description="Candidacies sharing the most seats as reported by the website (1 = single winner, 2+ = tie).",
    )
    last_seat: Optional[LastSeat] = Field(
        default=None,
        description=(
            "Duel for the last seat of the territory, as in 'count.last_seat' (Congreso provinces); None "
            "where the map does not publish it or before the selected source counts it."
        ),
    )
    party_result: Optional[ChildPartyResult] = Field(
        default=None,
        description=(
            "Figures of 'party' in this territory. The map lists only the top 3 candidacies of each "
            "territory: None means the party is not among them (or has no figures yet)."
        ),
    )


class WinnerTally(PartyInfo):
    """Territories won (and their seats) by one candidacy."""

    territories_won: int
    seats: int


class WinnersMapOutput(BaseModel):
    """Winning party of every child territory."""

    chamber: ChamberName
    phase: int
    phase_label: str
    data_source: DataSource
    scope: ScopeRef
    level: Union[int, str]
    level_label: str
    count_started: bool
    total: int
    truncated: bool
    sort_by: Optional[WinnerSortKey] = Field(default=None, description="Order applied to 'territories'.")
    order: Optional[SortOrder] = None
    party: Optional[PartyFocus] = Field(
        default=None, description="Candidacy followed in every territory ('party_result'), as resolved from the request."
    )
    territories: list[WinnerEntry] = Field(default_factory=list)
    tally: list[WinnerTally] = Field(default_factory=list, description="Territories won per candidacy.")
    count_published: bool = Field(
        default=False,
        description=(
            "True when the selected data source already publishes count figures for at least one "
            "territory. It can be true while 'phase' still announces an earlier phase."
        ),
    )
    phase_note: Optional[str] = Field(
        default=None,
        description="Set when the count is published although the configuration announces an earlier phase.",
    )
    next_step: str
    source: SourceAttribution


# ---------------------------------------------------------------------------
# Party breakdown
# ---------------------------------------------------------------------------


class PartyTerritory(BaseModel):
    """One candidacy group in one territory (España or a province)."""

    scope_id: str
    code: Optional[str] = None
    name: str
    level: int
    level_label: str
    count_started: bool = Field(description="True once the selected source shows counted figures here.")
    census_counted_pct: Optional[float] = Field(
        default=None, description="Percentage of the census counted here: state it with the figures."
    )
    seats_at_stake: Optional[int] = None
    result: Optional[ChildPartyResult] = Field(
        default=None,
        description=(
            "The candidacy of the group that runs here ('code', e.g. PSC in Barcelona) with votes, %, seats, "
            "rank, its 2023 share ('previous_votes_pct', definitive) and the changes. None when no candidacy "
            "of the group has votes or seats here yet (or none runs here)."
        ),
    )


class PartyBreakdownOutput(BaseModel):
    """Results of one candidacy group in España and in every province (Congreso)."""

    chamber: ChamberName
    phase: int
    phase_label: str
    data_source: DataSource
    party: PartyFocus
    count_started: bool
    count_published: bool = Field(
        default=False,
        description=(
            "True when the selected source already publishes count figures and the website shows them. It can "
            "be true while 'phase' still announces an earlier phase."
        ),
    )
    national: Optional[PartyTerritory] = Field(default=None, description="The group in España as a whole.")
    total: int = Field(description="Number of provinces (constituencies) returned.")
    sort_by: Optional[BreakdownSortKey] = None
    order: Optional[SortOrder] = None
    territories: list[PartyTerritory] = Field(default_factory=list, description="Every province (and Ceuta, Melilla).")
    phase_note: Optional[str] = None
    next_step: str
    source: SourceAttribution


# ---------------------------------------------------------------------------
# Polling stations
# ---------------------------------------------------------------------------


class PollingStation(BaseModel):
    """One polling station (mesa) of a polling place."""

    code: str = Field(description="Polling station code: municipality (5 digits), district (2), section (3), letter.")
    label: Optional[str] = Field(
        default=None, description="Short label shown by the official website: district-section-letter."
    )
    name: Optional[str] = Field(default=None, description="Name given by the API.")
    scope_id: Optional[str] = None
    municipality_code: Optional[str] = None
    district: Optional[str] = None
    section: Optional[str] = None
    letter: Optional[str] = None
    scrutinized: Optional[bool] = Field(
        default=None, description="Whether the selected data source has counted it (None if not reported)."
    )


class PollingStationsOutput(BaseModel):
    """Polling stations of one polling place."""

    chamber: ChamberName
    data_source: DataSource
    local: ScopeRef
    parents: list[ScopeRef] = Field(default_factory=list)
    total: int
    scrutinized_count: int = Field(
        description="Polling stations known to be counted by the selected source (unknown ones are excluded)."
    )
    scrutiny_unknown_count: int = Field(
        default=0, description="Polling stations whose scrutiny state is not reported (scrutinized=null)."
    )
    polling_stations: list[PollingStation] = Field(default_factory=list)
    tally_sheets_available: Optional[bool] = Field(
        default=None,
        description="Whether the website publishes tally sheets (scrutinyRecordsAvailable); null when not reported.",
    )
    next_step: str
    source: SourceAttribution


class TallySheetOutput(BaseModel):
    """Metadata of the tally sheet (acta) of one polling station; the PDF is a resource."""

    chamber: ChamberName
    mesa_code: str
    label: Optional[str] = Field(default=None, description="Short label shown by the website: district-section-letter.")
    municipality_code: Optional[str] = None
    district: Optional[str] = None
    section: Optional[str] = None
    letter: Optional[str] = None
    election_code: int = Field(description="Election code of the chamber in the API (2 Congreso, 3 Senado).")
    record_id: Optional[str] = Field(default=None, description="Identifier of the tally sheet record.")
    scope_id: Optional[str] = Field(default=None, description="scope_id of the polling station.")
    sent_at: Optional[str] = Field(default=None, description="When the tally sheet was sent (sendDate).")
    processing_state: Optional[str] = Field(default=None, description="Processing state reported by the API.")
    processing_date: Optional[str] = None
    document_type: Optional[int] = Field(default=None, description="Document type (1 = scrutiny tally sheet).")
    mime_type: str = Field(
        default="application/pdf",
        description="Detected from the file signature: application/pdf, image/jpeg, image/png or image/tiff.",
    )
    size_bytes: int = Field(description="Size of the decoded document in bytes.")
    sha256: str = Field(description="SHA-256 checksum (hex) of the decoded document.")
    resource_uri: str = Field(description="MCP resource that serves the PDF (read it with resources/read).")
    next_step: str
    source: SourceAttribution


# ---------------------------------------------------------------------------
# Parties
# ---------------------------------------------------------------------------


class ListPartiesOutput(BaseModel):
    """Candidacies of the 29N call."""

    chamber: ChamberName
    call: str
    query: Optional[str] = None
    total: int
    parties: list[PartyInfo]
    next_step: str
    source: SourceAttribution


# ---------------------------------------------------------------------------
# Elected members
# ---------------------------------------------------------------------------


class ElectedSenator(BaseModel):
    """A senator marked elected in one Senate constituency (provisional while counting goes on)."""

    name: str
    code: Optional[str] = Field(default=None, description="Candidate code used by the API.")
    party_code: Optional[str] = None
    party_acronym: Optional[str] = None
    votes: Optional[int] = None
    votes_pct: Optional[float] = None
    ballot_order: Optional[int] = Field(default=None, description="Position of the candidate in its candidacy list.")
    constituency: ScopeRef = Field(description="Senate constituency (province, Ceuta, Melilla or island).")


class ElectedPartyTotal(PartyInfo):
    """Senators of one candidacy among the listed ones."""

    elected: int = Field(description="Senators of this candidacy listed in 'elected'.")


class ConstituencyProgress(ScopeRef):
    """Counting progress of one Senate constituency."""

    count_started: bool = Field(description="True once the selected data source shows counted figures here.")
    seats_at_stake: Optional[int] = Field(default=None, description="Senators elected in this constituency.")
    elected_count: Optional[int] = Field(
        default=None, description="Candidates marked elected; null until this constituency has started counting."
    )
    census_counted_pct: Optional[float] = Field(
        default=None, description="Percentage of the census already counted (porcCensoNocheEscrutado)."
    )
    polling_stations_counted_pct: Optional[float] = Field(
        default=None, description="Percentage of polling stations already counted (porcMesasEscrutadas)."
    )
    note: Optional[str] = Field(default=None, description="Remark of the official website about this constituency.")


class UnavailableBreakdown(ScopeRef):
    """A province made of island constituencies whose islands could not be read."""

    reason: str = Field(description="Short failure class (e.g. 'Error 503').")


class ElectedOutput(BaseModel):
    """Elected members of one chamber, with the counting progress of every constituency."""

    chamber: ChamberName
    phase: int
    phase_label: str
    data_source: DataSource
    names_published: bool = Field(
        description="False for the Congreso: the results website publishes no names of elected deputies."
    )
    count_started: Optional[bool] = Field(
        default=None,
        description="True once at least one constituency has started counting; null for the Congreso (not read).",
    )
    count_published: bool = Field(
        default=False,
        description=(
            "True when the selected data source publishes counted figures and the website shows them. It can "
            "be true while 'phase' still announces an earlier phase."
        ),
    )
    seats_at_stake: Optional[int] = Field(
        default=None, description="Senators elected by the voters in all constituencies (national 'cargos')."
    )
    elected_total: Optional[int] = Field(default=None, description="Number of senators listed in 'elected'.")
    elected: Optional[list[ElectedSenator]] = Field(
        default=None,
        description=(
            "Candidates marked elected in the constituencies that have started counting, constituency by "
            "constituency, most voted first. Null until counting starts, and for the Congreso."
        ),
    )
    parties: list[ElectedPartyTotal] = Field(
        default_factory=list, description="Listed senators per candidacy, most senators first."
    )
    constituencies: list[ConstituencyProgress] = Field(default_factory=list)
    unavailable_breakdowns: list[UnavailableBreakdown] = Field(
        default_factory=list,
        description="Provinces whose island constituencies could not be read now: their senators are missing.",
    )
    phase_note: Optional[str] = Field(
        default=None,
        description="Set when the count is published although the configuration announces an earlier phase.",
    )
    next_step: str
    source: SourceAttribution
