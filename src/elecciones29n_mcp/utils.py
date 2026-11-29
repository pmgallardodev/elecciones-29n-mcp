# SPDX-License-Identifier: EUPL-1.2
"""Domain helpers over the raw results API payloads.

- Tolerant search of territories in the nomenclator (accent, case and word-order
  insensitive, or by official territory code / scopeId) and parent-chain resolution.
- ``pick`` to read one version of the ``{pro, def}`` values used by every figure.
- Normalizers that turn raw payloads into the typed output models, joined with
  the names, acronyms and colors of the candidacies catalog.

No ranking model is used: matches are ordered by exactness and level, and the
LLM decides which territory the user means by reading names and parents.
"""

import re
import unicodedata
from typing import Any, Iterable, Optional

from .config import CURRENT_CALL, PHASE_LABELS, PHASE_WEB_SECTION, PREVIOUS_CALL
from .models import (
    CandidateResult,
    ChildSummary,
    ConstitutionInfo,
    CountInfo,
    CountTotals,
    DataVersions,
    LevelInfo,
    PartyBrief,
    PartyComparison,
    PartyInfo,
    PartyResult,
    PreviousCount,
    PreviousTurnout,
    ScopeRef,
    TurnoutInfo,
    TurnoutUpdate,
    WinnerEntry,
    WinnerTally,
)

# Articles and connectors ignored when matching names ("Comunidad de Madrid", "A Coruña").
_STOP = {"de", "del", "la", "las", "el", "los", "y", "i", "e", "l", "d", "les", "els", "o", "a", "en"}
_SCOPE_ID_RE = re.compile(r"^[0-9a-f]{24}$")

# isCircuns / ic values: relation of a scope to the constituencies of an election.
_RELATIONS = {2: "above", 1: "constituency", 10: "constituency", 0: "below", -1: "unrelated"}

DATA_SOURCE_LABELS = {"pro": "provisional", "def": "definitive"}


# ---------------------------------------------------------------------------
# Generic helpers
# ---------------------------------------------------------------------------


def normalize_text(text: Any) -> str:
    """Lowercase, strip accents/diacritics and replace punctuation with single spaces."""
    if not text:
        return ""
    decomposed = unicodedata.normalize("NFD", str(text).lower())
    ascii_text = decomposed.encode("ascii", "ignore").decode()
    return " ".join(re.findall(r"[a-z0-9]+", ascii_text))


def _content_words(text: str) -> list[str]:
    """Normalized words without articles (all words if only articles remain)."""
    words = normalize_text(text).split()
    content = [w for w in words if w not in _STOP]
    return content or words


def pick(value: Any, source: str) -> Any:
    """Returns the 'pro' or 'def' version of a value.

    Every figure of the API is an object ``{"pro": ..., "def": ...}``; plain values
    (e.g. ``cargos``) are returned unchanged and missing ones as None.
    """
    if isinstance(value, dict):
        return value.get(source)
    return value


def to_int(value: Any) -> Optional[int]:
    """Integer value or None (booleans and non-numeric values are rejected)."""
    if value is None or isinstance(value, bool):
        return None
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


def to_float(value: Any) -> Optional[float]:
    """Float value or None."""
    if value is None or isinstance(value, bool):
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _num(value: Any, source: str) -> Optional[int]:
    return to_int(pick(value, source))


def _pct(value: Any, source: str) -> Optional[float]:
    return to_float(pick(value, source))


def _positive(*values: Optional[float]) -> bool:
    return any((v or 0) > 0 for v in values)


def _previous_entry(entries: Any) -> Optional[dict]:
    """Entry of the previous call (07-23) in an '...Ant' list, else the first one."""
    if not isinstance(entries, list):
        return None
    items = [e for e in entries if isinstance(e, dict)]
    for entry in items:
        if entry.get("convocatoria") == PREVIOUS_CALL:
            return entry
    return items[0] if items else None


def constituency_relation(ic: Any) -> str:
    """Human-readable relation of a scope to the constituencies of the chamber."""
    return _RELATIONS.get(to_int(ic) if ic is not None else 0, "below")


def is_constituency_value(ic: Any) -> bool:
    """True when the ic/isCircuns value marks an electoral constituency."""
    return to_int(ic) in (1, 10)


def official_scope_url(base_url: str, phase: int, slug: str, index: Optional[int]) -> str:
    """URL of the official website page that shows a scope in the given phase.

    Routes are '/mesas', '/avances' (phases 0 and 1, published only for the
    Congreso, so without election slug) and '/escrutinio/{slug}' (phase 2),
    followed by the nomenclator index of the scope (omitted for España, index 0).
    """
    parts = [base_url.rstrip("/"), PHASE_WEB_SECTION.get(phase, "escrutinio")]
    if phase not in (0, 1):
        parts.append(slug)
    if index:
        parts.append(str(index))
    return "/".join(parts)


# ---------------------------------------------------------------------------
# Nomenclator
# ---------------------------------------------------------------------------


class NomenclatorIndex:
    """Search index over the scope tree of one election (chamber) of the nomenclator."""

    def __init__(self, nomenclator: dict, elec: int) -> None:
        """Builds the index.

        Args:
            nomenclator: Decoded '/backend-difu/nomenclator/getNomenclator' payload.
            elec: Election code of the chamber (2 Congreso, 3 Senado).
        """
        self.version = nomenclator.get("ver")
        self.elec = elec
        self.levels: dict[int, str] = {}
        for item in nomenclator.get("levels") or []:
            if isinstance(item, dict) and to_int(item.get("l")) is not None:
                self.levels[to_int(item["l"])] = str(item.get("n") or "")
        main_levels: list[int] = []
        for info in nomenclator.get("elec") or []:
            if isinstance(info, dict) and info.get("elec") == elec:
                main_levels = [lvl for lvl in (info.get("ordAmb") or []) if isinstance(lvl, int)]
        self.main_levels = set(main_levels)

        tree = next(
            (t for t in nomenclator.get("amb") or [] if isinstance(t, dict) and t.get("elec") == elec),
            {},
        )
        self.nodes: list[dict] = [n for n in tree.get("ambitos") or [] if isinstance(n, dict) and n.get("c")]
        self._by_index: dict[int, dict] = {}
        self._by_id: dict[str, dict] = {}
        self._by_code: dict[str, list[dict]] = {}
        self._words: list[tuple[dict, str, list[str]]] = []
        for position, node in enumerate(self.nodes):
            self._by_index[to_int(node.get("i")) if node.get("i") is not None else position] = node
            self._by_id[str(node["c"]).lower()] = node
            if node.get("co"):
                self._by_code.setdefault(str(node["co"]), []).append(node)
            name = str(node.get("n") or "")
            self._words.append((node, " ".join(_content_words(name)), normalize_text(name).split()))

    def __len__(self) -> int:
        return len(self.nodes)

    def level_label(self, level: Any) -> str:
        """Official name of a level number ('LEVEL n' if unknown)."""
        level_number = to_int(level)
        if level_number in self.levels:
            return self.levels[level_number]
        if level_number == 0:
            # The Senate constituencies map reports its entries with level 0.
            return "CIRCUNSCRIPCION"
        return f"LEVEL {level}"

    def level_info(self, level: int) -> LevelInfo:
        return LevelInfo(level=level, label=self.level_label(level))

    def get(self, scope_id: str) -> Optional[dict]:
        """Scope node with this scopeId, or None."""
        return self._by_id.get(str(scope_id).strip().lower())

    def index_of(self, scope_id: str) -> Optional[int]:
        """Nomenclator position index of the scope (used by the website routes)."""
        node = self.get(scope_id)
        return None if node is None else to_int(node.get("i"))

    def parents(self, node: dict) -> list[dict]:
        """Enclosing scopes of 'node' (resolved recursively), from the country down.

        Only levels of the main hierarchy of the election (nacional, comunidad,
        provincia, isla, municipio, distrito, local) are kept.
        """
        seen = {str(node.get("c"))}
        found: list[dict] = []
        pending = [node]
        while pending:
            current = pending.pop()
            for hierarchy in current.get("p") or []:
                for idx in (hierarchy or {}).get("p") or []:
                    parent = self._by_index.get(idx)
                    if parent is None or str(parent.get("c")) in seen:
                        continue
                    seen.add(str(parent.get("c")))
                    pending.append(parent)
                    if not self.main_levels or parent.get("l") in self.main_levels:
                        found.append(parent)
        found.sort(key=lambda n: (to_int(n.get("l")) or 0, str(n.get("n") or "")))
        return found

    def child_levels(self, node: dict) -> list[int]:
        """Levels whose children can be requested for this scope (its 'ma' list)."""
        return [lvl for lvl in node.get("ma") or [] if isinstance(lvl, int)]

    def is_constituency(self, node: dict) -> bool:
        return is_constituency_value(node.get("ic"))

    def to_ref(self, node: dict) -> ScopeRef:
        """Compact reference of a scope node."""
        return ScopeRef(
            scope_id=str(node["c"]),
            code=node.get("co"),
            name=str(node.get("n") or ""),
            level=to_int(node.get("l")) or 0,
            level_label=self.level_label(node.get("l")),
        )

    def _match(self, query: str) -> list[tuple[dict, int]]:
        """(node, score) pairs matching one query; score 0 = exact, 1 = partial."""
        raw = query.strip()
        if _SCOPE_ID_RE.match(raw.lower()):
            node = self.get(raw)
            return [(node, 0)] if node else []
        if raw.isdigit():
            return [(node, 0) for node in self._by_code.get(raw, [])]
        words = _content_words(raw)
        if not words:
            return []
        joined = " ".join(words)
        matches = []
        for node, content_name, name_words in self._words:
            if all(
                any(w == nw or (len(w) >= 4 and nw.startswith(w)) for nw in name_words) for w in words
            ):
                matches.append((node, 0 if content_name == joined else 1))
        return matches

    def search(
        self,
        queries: Iterable[str],
        level: Optional[int] = None,
        limit: int = 20,
    ) -> tuple[list[tuple[dict, list[str]]], int]:
        """Finds scopes matching ANY of the queries.

        Args:
            queries: Names, official territory codes or scopeIds.
            level: Optional level filter.
            limit: Maximum number of results.

        Returns:
            (results, total): up to 'limit' (node, matched_queries) pairs ordered by
            exactness, level and name, and the total number of matches.
        """
        best: dict[str, tuple[int, dict, list[str]]] = {}
        for query in queries:
            for node, score in self._match(query):
                if level is not None and node.get("l") != level:
                    continue
                key = str(node["c"])
                if key in best:
                    previous_score, _, matched = best[key]
                    if query not in matched:
                        matched.append(query)
                    best[key] = (min(previous_score, score), node, matched)
                else:
                    best[key] = (score, node, [query])
        ordered = sorted(
            best.values(),
            key=lambda item: (item[0], to_int(item[1].get("l")) or 0, normalize_text(item[1].get("n"))),
        )
        return [(node, matched) for _, node, matched in ordered[:limit]], len(ordered)


# ---------------------------------------------------------------------------
# Candidacies catalog
# ---------------------------------------------------------------------------


class PartyCatalog:
    """Candidacies (name, acronym, color, group) by election code and call."""

    def __init__(self, payload: dict) -> None:
        """Builds the catalog from the '/backend-difu/nomenclator/getPartidosColorAgrup' payload."""
        self.version = payload.get("version")
        self._data: dict[tuple[int, str], dict[str, PartyInfo]] = {}
        for election in payload.get("elecciones") or []:
            if not isinstance(election, dict):
                continue
            elec = to_int(election.get("eleccion"))
            for call, block in (election.get("convocatoria") or {}).items():
                parties: dict[str, PartyInfo] = {}
                for code, info in ((block or {}).get("partidos") or {}).items():
                    if not isinstance(info, dict):
                        continue
                    parties[str(code)] = PartyInfo(
                        code=str(code),
                        acronym=info.get("siglas"),
                        name=info.get("nombre"),
                        color=info.get("color"),
                        group=info.get("agrupacion"),
                    )
                self._data[(elec, str(call))] = parties

    def get(self, elec: int, call: str, code: Any) -> Optional[PartyInfo]:
        """Candidacy 'code' of an election call, or None if unknown."""
        if code is None:
            return None
        return self._data.get((elec, call), {}).get(str(code))

    def for_call(self, elec: int, call: str) -> list[PartyInfo]:
        """Every candidacy of an election call, sorted by acronym."""
        parties = self._data.get((elec, call), {}).values()
        return sorted(parties, key=lambda p: (normalize_text(p.acronym or p.name), p.code))

    def search(self, elec: int, call: str, query: Optional[str]) -> list[PartyInfo]:
        """Candidacies whose name or acronym contains every word of 'query'."""
        parties = self.for_call(elec, call)
        words = normalize_text(query).split()
        if not words:
            return parties
        return [
            p for p in parties
            if all(w in normalize_text(f"{p.acronym or ''} {p.name or ''}") for w in words)
        ]


def _party_fields(parties: PartyCatalog, elec: int, call: str, code: Any) -> dict:
    """Identity fields of a candidacy (code only when it is not in the catalog)."""
    info = parties.get(elec, call, code)
    if info is not None:
        return info.model_dump()
    return {"code": str(code) if code is not None else ""}


# ---------------------------------------------------------------------------
# Status
# ---------------------------------------------------------------------------


def build_status_fields(config: dict) -> dict:
    """Fields of StatusOutput derived from the '/backend-difu/web/getConfig' payload."""
    phase = to_int(config.get("numeroDeFase"))
    phase = phase if phase in PHASE_LABELS else 0
    source = config.get("source") if config.get("source") in DATA_SOURCE_LABELS else "pro"
    polling = config.get("polling") or {}
    interval_ms = to_float(polling.get("interval_MS"))
    alert_text = None
    alert = config.get("alert") or {}
    if alert.get("isActive"):
        messages = alert.get("message") or {}
        alert_text = messages.get("es") or next((m for m in messages.values() if m), None)
    return {
        "phase": phase,
        "phase_label": PHASE_LABELS[phase],
        "turnout_update": to_int(config.get("numeroDeAvance")),
        "is_open": config.get("isOpen"),
        "active_data_source": source,
        "active_data_source_label": DATA_SOURCE_LABELS[source],
        "polling_active": polling.get("isActive"),
        "polling_interval_seconds": interval_ms / 1000 if interval_ms is not None else None,
        "alert": alert_text,
        "scrutiny_records_available": config.get("scrutinyRecordsAvailable"),
        "versions": DataVersions(
            config=to_int(config.get("version")),
            nomenclator=to_int(config.get("versionNomenclator")),
            parties=to_int(config.get("versionPartidosColor")),
        ),
    }


# ---------------------------------------------------------------------------
# Constitution and turnout (day data)
# ---------------------------------------------------------------------------


def build_constitution(apertura: Any, source: str) -> Optional[ConstitutionInfo]:
    """Constitution of polling stations from a scope 'apertura' object."""
    if not isinstance(apertura, dict):
        return None
    return ConstitutionInfo(
        updated_at=pick(apertura.get("fecha"), source),
        polling_stations_open=_num(apertura.get("mesasAbiertas"), source),
        polling_stations_open_pct=_pct(apertura.get("porcMesasAbiertas"), source),
        polling_stations_suspended=_num(apertura.get("mesasSuspendidas"), source),
        polling_stations_suspended_pct=_pct(apertura.get("porcMesasSuspendidas"), source),
        census_open=_num(apertura.get("censoAbierto"), source),
        census_open_pct=_pct(apertura.get("porcCensoAbierto"), source),
        census_suspended=_num(apertura.get("censoSuspendido"), source),
        census_suspended_pct=_pct(apertura.get("porcCensoSuspendido"), source),
    )


def _turnout_update(item: dict, source: str) -> TurnoutUpdate:
    votes = _num(item.get("votos"), source)
    stations_pct = _pct(item.get("porcentajeMesas"), source)
    published = _positive(votes, stations_pct)
    previous = None
    ant = _previous_entry(item.get("avancesAnt"))
    if ant is not None:
        deltas = ant.get("deltas") or {}
        previous = PreviousTurnout(
            call=ant.get("convocatoria"),
            time=ant.get("hora"),
            votes=_num(ant.get("votos"), source),
            turnout_pct=_pct(ant.get("participacion"), source),
            # Before an update is published its deltas are just minus the previous figures.
            delta_votes=_num(deltas.get("votos"), source) if published else None,
            delta_turnout_pct=_pct(deltas.get("participacion"), source) if published else None,
        )
    return TurnoutUpdate(
        order=to_int(item.get("orden")),
        time=item.get("hora"),
        published=published,
        votes=votes,
        turnout_pct=_pct(item.get("participacion"), source),
        polling_stations_reporting=_num(item.get("mesas"), source),
        polling_stations_reporting_pct=stations_pct,
        electors_covered=_num(item.get("electores"), source),
        electors_covered_pct=_pct(item.get("porcentajeElectores"), source),
        previous=previous,
    )


def build_turnout(avances: Any, source: str) -> Optional[TurnoutInfo]:
    """Turnout updates from a scope 'avances' object."""
    if not isinstance(avances, dict):
        return None
    updates = [_turnout_update(i, source) for i in avances.get("avances") or [] if isinstance(i, dict)]
    updates.sort(key=lambda u: u.order if u.order is not None else 99)
    published = [u for u in updates if u.published]
    return TurnoutInfo(
        updated_at=pick(avances.get("fecha"), source),
        updates=updates,
        latest_published=published[-1] if published else None,
    )


# ---------------------------------------------------------------------------
# Count (night data)
# ---------------------------------------------------------------------------


def _totals(data: dict, source: str) -> dict:
    return {
        "total_votes": _num(data.get("votosTotales"), source),
        "valid_votes": _num(data.get("votosValidos"), source),
        "valid_votes_pct": _pct(data.get("porcVotosValidos"), source),
        "party_votes": _num(data.get("votosPartidos"), source),
        "party_votes_pct": _pct(data.get("porcVotosPartidos"), source),
        "blank_votes": _num(data.get("votosBlancos"), source),
        "blank_votes_pct": _pct(data.get("porcVotosBlancos"), source),
        "null_votes": _num(data.get("votosNulos"), source),
        "null_votes_pct": _pct(data.get("porcVotosNulos"), source),
        "abstention": _num(data.get("abstencion"), source),
        "abstention_pct": _pct(data.get("porcAbstencion"), source),
        "turnout_pct": _pct(data.get("participacion"), source),
    }


def _party_comparison(
    entries: Any, source: str, parties: PartyCatalog, elec: int, started: bool
) -> Optional[PartyComparison]:
    counterpart = _previous_entry(entries)
    if counterpart is None:
        return None
    call = counterpart.get("convocatoria") or PREVIOUS_CALL
    info = parties.get(elec, call, counterpart.get("codigo"))
    delta = counterpart.get("delta") or {}
    return PartyComparison(
        call=call,
        code=str(counterpart["codigo"]) if counterpart.get("codigo") is not None else None,
        acronym=info.acronym if info else None,
        votes=_num(counterpart.get("votos"), source),
        votes_pct=_pct(counterpart.get("porcentaje"), source),
        seats=_num(counterpart.get("cargos"), source),
        # Before counting starts the deltas are just minus the previous figures.
        delta_votes=_num(delta.get("votos"), source) if started else None,
        delta_votes_pct=_pct(delta.get("votosPorc"), source) if started else None,
        delta_seats=_num(delta.get("cargos"), source) if started else None,
    )


def _sort_key(votes: Optional[int], seats: Optional[int], order: Any) -> tuple:
    return (-(seats or 0), -(votes or 0), to_int(order) if to_int(order) is not None else 9999)


def _candidate_name(item: dict) -> str:
    parts = [item.get("nombre"), item.get("apellido1"), item.get("apellido2")]
    return " ".join(str(p).strip() for p in parts if p and str(p).strip())


def build_count(
    escrutinio: Any,
    previous: Any,
    source: str,
    parties: PartyCatalog,
    elec: int,
) -> Optional[CountInfo]:
    """Vote count of a scope.

    Args:
        escrutinio: The scope 'escrutinio' object (current count).
        previous: The scope 'escrutinioAnt' list (previous election totals); when
            missing, the totals nested in 'escrutinio.escrutinioAnt' are used.
        source: 'pro' or 'def'.
        parties: Candidacies catalog.
        elec: Election code of the chamber.
    """
    if not isinstance(escrutinio, dict):
        return None
    totals = _totals(escrutinio, source)
    counted = _num(escrutinio.get("mesasEscrutadas"), source)
    counted_pct = _pct(escrutinio.get("porcMesasEscrutadas"), source)
    started = _positive(counted, counted_pct, totals["total_votes"])

    party_rows = []
    for item in escrutinio.get("partidos") or []:
        if not isinstance(item, dict):
            continue
        votes = _num(item.get("votos"), source)
        seats = _num(item.get("cargos"), source)
        row = PartyResult(
            **_party_fields(parties, elec, CURRENT_CALL, item.get("codigo")),
            votes=votes,
            votes_pct=_pct(item.get("porcentaje"), source),
            seats=seats,
            previous=_party_comparison(item.get("partidosEnfrentamiento"), source, parties, elec, started),
        )
        party_rows.append((_sort_key(votes, seats, item.get("orden")), row))
    party_rows.sort(key=lambda pair: pair[0])

    candidate_rows = []
    for item in escrutinio.get("candidaturas") or []:
        if not isinstance(item, dict):
            continue
        party_code = (item.get("partido") or {}).get("codigo")
        info = parties.get(elec, CURRENT_CALL, party_code)
        votes = _num(item.get("votos"), source)
        candidate = CandidateResult(
            code=item.get("codigo"),
            name=_candidate_name(item),
            party_code=str(party_code) if party_code is not None else None,
            party_acronym=info.acronym if info else None,
            votes=votes,
            votes_pct=_pct(item.get("porcentaje"), source),
            elected=item.get("cargo") if isinstance(item.get("cargo"), bool) else None,
            ballot_order=to_int(item.get("orden")),
        )
        candidate_rows.append(((-(votes or 0), candidate.party_code or "", candidate.ballot_order or 0), candidate))
    candidate_rows.sort(key=lambda pair: pair[0])

    nested = _previous_entry(escrutinio.get("escrutinioAnt"))
    previous_entry = _previous_entry(previous) or nested
    previous_count = None
    if previous_entry is not None:
        previous_count = PreviousCount(call=previous_entry.get("convocatoria"), **_totals(previous_entry, source))
    change = None
    if started and nested is not None and isinstance(nested.get("delta"), dict):
        change = CountTotals(**_totals(nested["delta"], source))

    return CountInfo(
        **totals,
        started=started,
        updated_at=pick(escrutinio.get("fecha"), source),
        seats_at_stake=_num(escrutinio.get("cargos"), source),
        polling_stations_counted=counted,
        counted_pct=counted_pct,
        census_counted=_num(escrutinio.get("censoNocheEscrutado"), source),
        census_counted_pct=_pct(escrutinio.get("porcCensoNocheEscrutado"), source),
        parties=[row for _, row in party_rows],
        candidates=[row for _, row in candidate_rows],
        previous=previous_count,
        change_vs_previous=change,
    )


# ---------------------------------------------------------------------------
# Children and winners maps
# ---------------------------------------------------------------------------


def _brief(item: dict, source: str, parties: PartyCatalog, elec: int) -> PartyBrief:
    return PartyBrief(
        **_party_fields(parties, elec, CURRENT_CALL, item.get("codigo")),
        votes=_num(item.get("votos"), source),
        votes_pct=_pct(item.get("porcentaje"), source),
        seats=_num(item.get("cargos"), source),
    )


def _leader(partidos: Any, source: str, parties: PartyCatalog, elec: int) -> Optional[PartyBrief]:
    """Candidacy with most seats (then votes), or None while nothing is counted."""
    rows = [p for p in partidos or [] if isinstance(p, dict)]
    rows = [p for p in rows if _positive(_num(p.get("votos"), source), _num(p.get("cargos"), source))]
    if not rows:
        return None
    best = min(rows, key=lambda p: _sort_key(_num(p.get("votos"), source), _num(p.get("cargos"), source), p.get("orden")))
    return _brief(best, source, parties, elec)


def _child_identity(item: dict, index: NomenclatorIndex) -> dict:
    level = to_int(item.get("nivel")) or 0
    return {
        "scope_id": str((item.get("id") or {}).get("scopeId") or ""),
        "code": item.get("codigo"),
        "name": str(item.get("nombre") or ""),
        "level": level,
        "level_label": index.level_label(level),
    }


def build_children(
    mapa: Any, source: str, parties: PartyCatalog, elec: int, index: NomenclatorIndex
) -> list[ChildSummary]:
    """Compact summaries of the child territories of a scope ('mapa' list)."""
    children = []
    for item in mapa or []:
        if not isinstance(item, dict):
            continue
        apertura = item.get("apertura") if isinstance(item.get("apertura"), dict) else {}
        turnout = build_turnout(item.get("avances"), source)
        latest = turnout.latest_published if turnout else None
        escrutinio = item.get("escrutinio") if isinstance(item.get("escrutinio"), dict) else {}
        counted_pct = _pct(escrutinio.get("porcMesasEscrutadas"), source)
        if counted_pct is None:
            counted_pct = _pct(escrutinio.get("porcCensoNocheEscrutado"), source)
        children.append(
            ChildSummary(
                **_child_identity(item, index),
                is_constituency=is_constituency_value(item.get("isCircuns")) if "isCircuns" in item else None,
                polling_stations_open_pct=_pct(apertura.get("porcMesasAbiertas"), source),
                latest_turnout_time=latest.time if latest else None,
                latest_turnout_pct=latest.turnout_pct if latest else None,
                previous_turnout_pct=latest.previous.turnout_pct if latest and latest.previous else None,
                seats_at_stake=_num(escrutinio.get("cargos"), source),
                counted_pct=counted_pct,
                turnout_pct=_pct(escrutinio.get("participacion"), source),
                total_votes=_num(escrutinio.get("votosTotales"), source),
                leading_party=_leader(escrutinio.get("partidos"), source, parties, elec),
            )
        )
    return children


def _explicit_winner_code(value: Any) -> Optional[str]:
    if isinstance(value, dict):
        value = value.get("codigo")
    if value is None or isinstance(value, bool) or value == "":
        return None
    return str(value)


def build_winners(
    mapa: Any, source: str, parties: PartyCatalog, elec: int, index: NomenclatorIndex
) -> list[WinnerEntry]:
    """Winning candidacy of every child territory (TopPartidosGanadores 'mapa' list)."""
    entries = []
    for item in mapa or []:
        if not isinstance(item, dict):
            continue
        escrutinio = item.get("escrutinio") if isinstance(item.get("escrutinio"), dict) else {}
        partidos = [p for p in escrutinio.get("partidos") or [] if isinstance(p, dict)]
        winner = None
        code = _explicit_winner_code(escrutinio.get("partidoGanador"))
        if code is not None:
            row = next((p for p in partidos if str(p.get("codigo")) == code), {"codigo": code})
            winner = _brief(row, source, parties, elec)
        else:
            winner = _leader(partidos, source, parties, elec)
        winner_seats = _num(escrutinio.get("partidoGanadorCargos"), source)
        if winner_seats is None and winner is not None:
            winner_seats = winner.seats
        entries.append(
            WinnerEntry(
                **_child_identity(item, index),
                winner=winner,
                winner_seats=winner_seats,
                seats_at_stake=_num(escrutinio.get("cargos"), source),
                counted_pct=_pct(escrutinio.get("porcCensoNocheEscrutado"), source),
                turnout_pct=_pct(escrutinio.get("participacion"), source),
                tied_by_votes=to_int(escrutinio.get("numParEmpatadosVotos")) or None,
            )
        )
    return entries


def tally_winners(entries: Iterable[WinnerEntry]) -> list[WinnerTally]:
    """Territories won and seats per candidacy, most territories first."""
    tally: dict[str, dict] = {}
    for entry in entries:
        if entry.winner is None:
            continue
        identity = entry.winner.model_dump(include=set(PartyInfo.model_fields))
        row = tally.setdefault(identity["code"], {**identity, "territories_won": 0, "seats": 0})
        row["territories_won"] += 1
        row["seats"] += entry.winner_seats or 0
    rows = sorted(tally.values(), key=lambda r: (-r["territories_won"], -r["seats"], r["code"]))
    return [WinnerTally(**row) for row in rows]


def phase_label(phase: int) -> str:
    return PHASE_LABELS.get(phase, f"phase {phase}")
