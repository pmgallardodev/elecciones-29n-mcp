# SPDX-License-Identifier: MIT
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
from dataclasses import dataclass
from typing import Any, Callable, Collection, Iterable, Optional, Sequence, TypeVar
from urllib.parse import quote

from .config import CHAMBERS, CURRENT_CALL, LEVEL_LABELS, PHASE_LABELS, PHASE_WEB_SECTION, PREVIOUS_CALL
from .models import (
    ASCENDING_SORT_KEYS,
    CandidateResult,
    ChildPartyResult,
    ChildPartyRow,
    ChildSummary,
    ConstituencyProgress,
    ConstitutionInfo,
    CountInfo,
    CountTotals,
    DataVersions,
    DownloadFile,
    ElectedPartyTotal,
    ElectedSenator,
    LastSeat,
    LevelInfo,
    PartyBrief,
    PartyComparison,
    PartyFocus,
    PartyInfo,
    PartyResult,
    PartyTerritory,
    PollingStation,
    PreviousCallCandidacy,
    PreviousCallCandidate,
    PreviousCallTable,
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

# Polling station (mesa) code, as parsed by the official website: municipality (5 digits),
# district (2), section (3) and letter.
POLLING_STATION_CODE_RE = re.compile(r"^(\d{5})(\d{2})(\d{3})([A-Z])$")

# isCircuns / ic values: relation of a scope to the constituencies of an election.
_RELATIONS = {2: "above", 1: "constituency", 10: "constituency", 0: "below", -1: "unrelated"}

DATA_SOURCE_LABELS = {"pro": "provisional", "def": "definitive"}

# The previous-election baseline is always read from the definitive count, as the
# official website does; current figures and deltas use the selected source.
BASELINE_SOURCE = "def"

# The 2023 election-night count is exposed apart ('provisional_*'): it left out the vote from
# abroad (CERA), so it is the like-for-like baseline of tonight's provisional count.
PROVISIONAL_SOURCE = "pro"
CERA_NOTE = (
    "Election-night (provisional) figures leave out the vote of electors residing abroad (CERA), "
    "which is only added in the definitive count. Compare tonight's provisional count with the 2023 "
    "provisional figures ('provisional_turnout_pct' and each party's 'provisional_*' fields), and the "
    "definitive count with the 2023 definitive ones ('votes', 'seats', 'turnout_pct', 'delta_*' and "
    "'change_vs_previous', the baseline the official website always shows)."
)

# Party codes the API uses as placeholders, never as a candidacy: "00" marks the rows of
# previous-call candidacies without a counterpart in this one, and "0" is the winner
# marker ('partidoGanador') of a territory without a single winner (a tie).
PLACEHOLDER_PARTY_CODES = frozenset({"0", "00"})
# Code of a current row with no candidacy behind it (no acronym, no figures) seen in the
# Senado national payload; it is ignored unless the candidacies catalog knows it.
UNKNOWN_ROW_CODE = "9999"

SENATE_ELEC = CHAMBERS["senado"].elec

# How the website rates the last-seat margin ('ajuste' of the closest challenger).
MARGIN_LEVELS = {0: "very_tight", 1: "tight", 2: "comfortable"}


class InvalidConfigError(ValueError):
    """The web configuration lacks a valid phase ('numeroDeFase') or data source ('source')."""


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


def _provisional(value: Any, reader) -> Any:
    """The provisional ('pro') figure of a source-qualified value; a plain value is not one."""
    return reader(value, PROVISIONAL_SOURCE) if isinstance(value, dict) else None


def _minus(current: Optional[float], baseline: Optional[float]) -> Optional[float]:
    return current - baseline if current is not None and baseline is not None else None


def _positive(*values: Optional[float]) -> bool:
    return any((v or 0) > 0 for v in values)


def is_current_party_code(code: Any) -> bool:
    """False for missing codes and the placeholder codes of the API ('0' and '00')."""
    if code is None or isinstance(code, bool):
        return False
    text = str(code).strip()
    return bool(text) and text not in PLACEHOLDER_PARTY_CODES


def votes_per_candidate(flag: Any, elec: int) -> bool:
    """True when votes are cast per candidate, so party rows carry seats but no votes.

    The website marks it with 'flagVotaCandidato' (Senate constituencies). The Senate national
    payload carries the flag false although its party rows also read 0 votes (live sample of
    2026-11-29), so every Senate payload is read per candidate.
    """
    return flag is True or elec == SENATE_ELEC


def _previous_entries(entries: Any) -> list[dict]:
    """Every entry of the previous call (07-23) in an '...Ant' list, else the first one."""
    if not isinstance(entries, list):
        return []
    items = [e for e in entries if isinstance(e, dict)]
    matching = [e for e in items if e.get("convocatoria") == PREVIOUS_CALL]
    return matching or items[:1]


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
        """Levels whose children can be requested for this scope.

        As the official website does, the map levels announced by the node ('ma')
        are kept only when the children hierarchy of the node ('h') holds that level.
        """
        present = {to_int(h.get("l")) for h in node.get("h") or [] if isinstance(h, dict)}
        return [lvl for lvl in node.get("ma") or [] if isinstance(lvl, int) and lvl in present]

    def children(self, node: dict, level: Optional[int] = None) -> list[dict]:
        """Direct children of 'node' in its children hierarchy ('h'), optionally of one level."""
        found = []
        for hierarchy in node.get("h") or []:
            if not isinstance(hierarchy, dict):
                continue
            if level is not None and to_int(hierarchy.get("l")) != level:
                continue
            for idx in hierarchy.get("p") or []:
                child = self._by_index.get(idx)
                if child is not None:
                    found.append(child)
        return found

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
        parent: Optional[dict] = None,
    ) -> tuple[list[tuple[dict, list[str]]], int]:
        """Finds scopes matching ANY of the queries.

        Args:
            queries: Names, official territory codes or scopeIds.
            level: Optional level filter.
            limit: Maximum number of results.
            parent: Optional scope node: only its direct children are searched, and every
                one of them matches when no query is given.

        Returns:
            (results, total): up to 'limit' (node, matched_queries) pairs ordered by
            exactness, level and name, and the total number of matches.
        """
        best: dict[str, tuple[int, dict, list[str]]] = {}
        queries = list(queries)
        allowed = None if parent is None else {str(c["c"]) for c in self.children(parent)}
        if allowed is not None and not queries:
            for child in self.children(parent):
                if level is None or child.get("l") == level:
                    best[str(child["c"])] = (0, child, [])
        for query in queries:
            for node, score in self._match(query):
                if level is not None and node.get("l") != level:
                    continue
                if allowed is not None and str(node["c"]) not in allowed:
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

    def resolve_group(self, elec: int, call: str, query: str) -> PartyFocus:
        """Candidacy matching 'query' (code, acronym, or words of the name) with every code of its group.

        Candidacies that run under regional brands share a group (agrupación), as the website
        aggregates them: 'PSOE' also covers 'PSC' or 'PSdeG-PSOE'. The head of the group (the
        candidacy whose code is the group code) represents it when it exists.

        Raises:
            LookupError: With an actionable message when nothing or several groups match.
        """
        parties = self._data.get((elec, call), {})
        text = str(query or "").strip()
        wanted = normalize_text(text)
        matched = [parties[text]] if text in parties else []
        if not matched:
            matched = [p for p in parties.values() if wanted and normalize_text(p.acronym) == wanted]
        if not matched:
            matched = self.search(elec, call, text) if wanted else []
        if not matched:
            raise LookupError(
                f"No candidacy of the {call} call matches '{query}'. Call 'elecciones29n_list_parties' (same "
                "chamber) to see the acronyms and codes, and pass one of them."
            )
        groups: dict[str, list[PartyInfo]] = {}
        for party in matched:
            groups.setdefault(party.group or party.code, []).append(party)
        if len(groups) > 1:
            options = "; ".join(
                f"{'/'.join(sorted({p.acronym or p.code for p in members}))} (code {members[0].code})"
                for members in groups.values()
            )
            raise LookupError(f"'{query}' matches several candidacies: {options}. Pass the acronym or code of one.")
        group, members = next(iter(groups.items()))
        group_members = [p for p in parties.values() if (p.group or p.code) == group]
        head = parties.get(group) if group in parties and parties[group] in group_members else members[0]
        codes = sorted((p.code for p in group_members), key=lambda c: (c != head.code, len(c), c))
        return PartyFocus(**head.model_dump(), codes=codes)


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
    """Fields of StatusOutput derived from the '/backend-difu/web/getConfig' payload.

    Raises:
        InvalidConfigError: If the phase or the data source is missing or unknown
            (they decide which data is read, so they are never guessed).
    """
    if not isinstance(config, dict):
        raise InvalidConfigError("the configuration is not a JSON object")
    phase = to_int(config.get("numeroDeFase"))
    source = config.get("source")
    problems = []
    if phase not in PHASE_LABELS:
        problems.append(f"numeroDeFase={config.get('numeroDeFase')!r} (expected 0, 1 or 2)")
    if source not in DATA_SOURCE_LABELS:
        problems.append(f"source={source!r} (expected 'pro' or 'def')")
    if problems:
        raise InvalidConfigError("; ".join(problems))
    polling = config.get("polling") or {}
    interval_ms = to_float(polling.get("interval_MS"))
    alert_text = None
    alert = config.get("alert") or {}
    if alert.get("isActive"):
        messages = alert.get("message") or {}
        alert_text = messages.get("es") or next((m for m in messages.values() if m), None)
    records = config.get("scrutinyRecordsAvailable")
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
        # Only a real boolean is trusted: anything else is unknown (None), never false.
        "scrutiny_records_available": records if isinstance(records, bool) else None,
        "versions": DataVersions(
            config=to_int(config.get("version")),
            nomenclator=to_int(config.get("versionNomenclator")),
            parties=to_int(config.get("versionPartidosColor")),
        ),
    }


# ---------------------------------------------------------------------------
# Official downloads (getConfig 'downloads')
# ---------------------------------------------------------------------------

DOWNLOADS_NOT_PUBLISHED = (
    "Not published yet: the website lists no official download files (results dossier, results "
    "app or 'Resultados de mesa' polling-station results files)."
)
_DOWNLOAD_SOURCES = ("pro", "def")
_DOWNLOAD_CHAMBERS = ("congreso", "senado")
_FILE_EXTENSION_RE = re.compile(r"\.([a-z0-9]+)(?:[?#]|$)", re.IGNORECASE)
# Format given at the end of a title, as the website reads it: "Resultados (ZIP)".
_TITLE_FORMAT_RE = re.compile(r"\(([A-Za-z0-9]{2,5})\)\s*$")
# Constituency code at the end of a per-constituency file name: "..._28.csv".
_CONSTITUENCY_FILE_RE = re.compile(r"_(\d+)\.[^/_]*$")


def _spanish_text(value: Any) -> Optional[str]:
    """Spanish text of a {language: text} map (another language only as a fallback)."""
    if not isinstance(value, dict):
        return None
    for text in (value.get("es"), *value.values()):
        if isinstance(text, str) and text.strip():
            return text.strip()
    return None


def _website_url(base_url: str, path: Any) -> Optional[str]:
    """URL of a path of the website itself; None for anything else (the website builds every
    download URL from its own base path, so external or relative values are not links)."""
    if not isinstance(path, str) or not path.startswith("/") or path.startswith("//"):
        return None
    if "\\" in path or any(ord(c) < 32 or c == "\x7f" for c in path):
        return None
    return base_url.rstrip("/") + quote(path, safe="/%:@!$&'()*+,;=-._~?#")


def _download_folder(path: str, folders: list[str]) -> str:
    """Folder a link is filed under, as the website does: the longest folder path that ends
    the link directory ('' when none does)."""
    directory = path[: path.rfind("/")]
    return max((f for f in folders if directory.endswith(f"/{f}")), key=len, default="")


def _download_format(path: str, title: Optional[str]) -> Optional[str]:
    match = _FILE_EXTENSION_RE.search(path) or _TITLE_FORMAT_RE.search(title or "")
    return match.group(1).upper() if match else None


def build_downloads(downloads: Any, base_url: str) -> list[DownloadFile]:
    """Official download files of the 'downloads' object of '/backend-difu/web/getConfig'.

    Only links with a path on the website itself are kept; groups whose 'links' are empty
    (the files are not published yet) add nothing. Anything malformed is skipped, never raised:
    the downloads never decide which results are read.
    """
    groups = downloads.get("groups") if isinstance(downloads, dict) else None
    if not isinstance(groups, list):
        return []
    files = []
    for group in groups:
        if not isinstance(group, dict) or not isinstance(group.get("links"), list):
            continue
        group_id = group.get("id")
        if not isinstance(group_id, str) or not group_id:
            continue
        raw_folders = group.get("folders")
        folders = [
            f["path"] for f in (raw_folders if isinstance(raw_folders, list) else [])
            if isinstance(f, dict) and isinstance(f.get("path"), str) and f["path"]
        ]
        for link in group["links"]:
            if not isinstance(link, dict):
                continue
            path = link.get("path")
            url = _website_url(base_url, path)
            if url is None:
                continue
            segments = _download_folder(path, folders).split("/")
            title = _spanish_text(link.get("title"))
            code = _CONSTITUENCY_FILE_RE.search(path) if link.get("codeForName") is True else None
            files.append(
                DownloadFile(
                    group=group_id,
                    group_title=_spanish_text(group.get("title")),
                    title=title,
                    chamber=next((s for s in _DOWNLOAD_CHAMBERS if s in segments), None),
                    data_source=next((s for s in _DOWNLOAD_SOURCES if s in segments), None),
                    constituency_code=code.group(1) if code else None,
                    format=_download_format(path, title),
                    url=url,
                )
            )
    return files


def build_downloads_note(downloads: Any, files: list[DownloadFile]) -> Optional[str]:
    """'Not published yet' without files; otherwise the website's own notice, if any."""
    if not files:
        return DOWNLOADS_NOT_PUBLISHED
    return _spanish_text(downloads.get("notice")) if isinstance(downloads, dict) else None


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


def is_populated_apertura(apertura: Any) -> bool:
    """False for the placeholder 'apertura' of payloads that do not publish the constitution.

    The Senado night data carries an 'apertura' with 'envio' 0 and every figure at 0.
    """
    if not isinstance(apertura, dict):
        return False
    if (to_int(apertura.get("envio")) or 0) > 0:
        return True
    return any(
        _positive(_num(apertura.get(key), "pro"), _num(apertura.get(key), "def"))
        for key in ("mesasAbiertas", "censoAbierto", "mesasSuspendidas")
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
            votes=_num(ant.get("votos"), BASELINE_SOURCE),
            turnout_pct=_pct(ant.get("participacion"), BASELINE_SOURCE),
            baseline_source=BASELINE_SOURCE,
            provisional_turnout_pct=_pct(ant.get("participacion"), "pro"),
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
    entries: Any,
    source: str,
    parties: PartyCatalog,
    elec: int,
    started: bool,
    current: Optional[tuple[Optional[int], Optional[float], Optional[int]]] = None,
    per_candidate: bool = False,
) -> Optional[PartyComparison]:
    """Previous-call counterpart of a candidacy and the change.

    Several 2023 candidacies can map to one 2026 candidacy: their figures are summed
    and the deltas are computed from 'current' (votes, votes %, seats). Without
    'current' (a candidacy that does not run again) no delta is reported. With
    'per_candidate' (Senate) the rows carry seats only: votes and their deltas are None.

    The 'provisional_*' figures are the 2023 election-night count, read only from
    source-qualified values that every counterpart carries (never a partial sum). Their
    deltas are derived here from 'current', and only for the provisional source: the
    definitive count compares with the 2023 definitive one.
    """
    counterparts = _previous_entries(entries)
    if not counterparts:
        return None
    first = counterparts[0]
    call = first.get("convocatoria") or PREVIOUS_CALL
    codes = [str(c["codigo"]) for c in counterparts if c.get("codigo") is not None]
    acronyms = [info.acronym for c in counterparts if (info := parties.get(elec, call, c.get("codigo")))]

    def total(key: str, reader) -> Optional[float]:
        values = [reader(c.get(key), BASELINE_SOURCE) for c in counterparts]
        known = [v for v in values if v is not None]
        return sum(known) if known else None

    votes = total("votos", _num)
    votes_pct = total("porcentaje", _pct)
    seats = total("cargos", _num)
    delta_votes = delta_votes_pct = delta_seats = None
    if started and current is not None:
        if len(counterparts) == 1:
            # Before counting starts the deltas are just minus the previous figures.
            delta = first.get("delta") or {}
            delta_votes = _num(delta.get("votos"), source)
            delta_votes_pct = _pct(delta.get("votosPorc"), source)
            delta_seats = _num(delta.get("cargos"), source)
        else:
            cur_votes, cur_pct, cur_seats = current
            delta_votes = cur_votes - votes if cur_votes is not None and votes is not None else None
            delta_votes_pct = (
                round(cur_pct - votes_pct, 2) if cur_pct is not None and votes_pct is not None else None
            )
            delta_seats = cur_seats - seats if cur_seats is not None and seats is not None else None

    def provisional_total(key: str, reader) -> Optional[float]:
        values = [_provisional(c.get(key), reader) for c in counterparts]
        return sum(values) if all(v is not None for v in values) else None

    pro_votes = provisional_total("votos", _num)
    pro_votes_pct = provisional_total("porcentaje", _pct)
    if pro_votes_pct is not None and len(counterparts) > 1:
        pro_votes_pct = round(pro_votes_pct, 2)
    pro_seats = provisional_total("cargos", _num)
    pro_delta_votes = pro_delta_votes_pct = pro_delta_seats = None
    if started and current is not None and source == PROVISIONAL_SOURCE:
        cur_votes, cur_pct, cur_seats = current
        pro_delta_votes = _minus(cur_votes, pro_votes)
        pro_delta_votes_pct = _minus(cur_pct, pro_votes_pct)
        pro_delta_votes_pct = round(pro_delta_votes_pct, 2) if pro_delta_votes_pct is not None else None
        pro_delta_seats = _minus(cur_seats, pro_seats)
    if per_candidate:
        votes = votes_pct = delta_votes = delta_votes_pct = None
        pro_votes = pro_votes_pct = pro_delta_votes = pro_delta_votes_pct = None
    return PartyComparison(
        call=call,
        code=codes[0] if codes else None,
        codes=codes,
        acronym=" + ".join(acronyms) if acronyms else None,
        votes=votes,
        votes_pct=round(votes_pct, 2) if votes_pct is not None and len(counterparts) > 1 else votes_pct,
        seats=seats,
        baseline_source=BASELINE_SOURCE,
        delta_votes=delta_votes,
        delta_votes_pct=delta_votes_pct,
        delta_seats=delta_seats,
        provisional_votes=pro_votes,
        provisional_votes_pct=pro_votes_pct,
        provisional_seats=pro_seats,
        provisional_delta_votes=pro_delta_votes,
        provisional_delta_votes_pct=pro_delta_votes_pct,
        provisional_delta_seats=pro_delta_seats,
    )


def _sort_key(votes: Optional[int], seats: Optional[int], order: Any) -> tuple:
    return (-(seats or 0), -(votes or 0), to_int(order) if to_int(order) is not None else 9999)


def _candidate_name(item: dict) -> str:
    parts = [item.get("nombre"), item.get("apellido1"), item.get("apellido2")]
    return " ".join(str(p).strip() for p in parts if p and str(p).strip())


def _elected(cargo: Any, source: str, started: bool) -> Optional[bool]:
    """Elected flag of a Senate candidate for 'source', or None while it is not verifiable.

    A source-qualified flag ({'pro': ..., 'def': ...}) is read for the selected source. A
    plain boolean is not qualified by source, so it is only trusted once the selected
    source has started counting.
    """
    if not started:
        return None
    if isinstance(cargo, dict):
        cargo = cargo.get(source)
    return cargo if isinstance(cargo, bool) else None


def _last_seat(
    escrutinio: dict, source: str, parties: PartyCatalog, elec: int, per_candidate: bool = False
) -> Optional[LastSeat]:
    """Last-seat duel ('partidoUltimoEscano' and 'partidoCercano'), or None when not published."""
    holder = escrutinio.get("partidoUltimoEscano")
    challenger = escrutinio.get("partidoCercano")
    holder = holder if isinstance(holder, dict) and is_current_party_code(holder.get("codigo")) else None
    challenger = challenger if isinstance(challenger, dict) and is_current_party_code(challenger.get("codigo")) else None
    if holder is None and challenger is None:
        return None
    return LastSeat(
        holder=_brief(holder, source, parties, elec, per_candidate) if holder else None,
        challenger=_brief(challenger, source, parties, elec, per_candidate) if challenger else None,
        challenger_votes_short=_num(challenger.get("votosFaltantes"), source) if challenger else None,
        challenger_pct_short=_pct(challenger.get("porcentajeFaltante"), source) if challenger else None,
        margin_level=MARGIN_LEVELS.get(to_int(pick(challenger.get("ajuste"), source))) if challenger else None,
    )


def _previous_call_note(call: str) -> str:
    return (
        f"The {call} Senate count as its own table, as the official website shows it: no official pairing of "
        f"{call} and 29N Senate candidacies exists, so no change is computed and these rows are not comparable. "
        f"Codes are {call} codes: never match them with 29N candidacies by code, group or name."
    )


def _previous_call_table(entry: dict, parties: PartyCatalog, elec: int) -> Optional[PreviousCallTable]:
    """Whole previous-call count of a Senate territory: seats per candidacy, votes per candidate.

    Read from the definitive count ('baseline'), never paired with the current candidacies.
    """
    call = str(entry.get("convocatoria") or PREVIOUS_CALL)
    candidacies = []
    for item in entry.get("partidos") or []:
        if not isinstance(item, dict) or not is_current_party_code(item.get("codigo")):
            continue
        code = str(item.get("codigo")).strip()
        if code == UNKNOWN_ROW_CODE and parties.get(elec, call, code) is None:
            continue
        seats = _num(item.get("cargos"), BASELINE_SOURCE)
        row = PreviousCallCandidacy(**_party_fields(parties, elec, call, code), seats=seats)
        candidacies.append((_sort_key(None, seats, item.get("orden")), row))
    candidacies.sort(key=lambda pair: pair[0])
    candidates = []
    for item in entry.get("candidaturas") or []:
        if not isinstance(item, dict):
            continue
        party_code = (item.get("partido") or {}).get("codigo")
        info = parties.get(elec, call, party_code)
        votes = _num(item.get("votos"), BASELINE_SOURCE)
        cargo = item.get("cargo")
        candidate = PreviousCallCandidate(
            code=item.get("codigo"),
            name=_candidate_name(item),
            party_code=str(party_code) if party_code is not None else None,
            party_acronym=info.acronym if info else None,
            votes=votes,
            votes_pct=_pct(item.get("porcentaje"), BASELINE_SOURCE),
            elected=cargo if isinstance(cargo, bool) else None,
            ballot_order=to_int(item.get("orden")),
        )
        candidates.append(((-(votes or 0), candidate.party_code or "", candidate.ballot_order or 0), candidate))
    candidates.sort(key=lambda pair: pair[0])
    if not candidacies and not candidates:
        return None
    return PreviousCallTable(
        call=call,
        note=_previous_call_note(call),
        baseline_source=BASELINE_SOURCE,
        seats_at_stake=_num(entry.get("cargos"), BASELINE_SOURCE),
        candidacies=[row for _, row in candidacies],
        candidates=[row for _, row in candidates],
    )


def build_count(
    escrutinio: Any,
    previous: Any,
    source: str,
    parties: PartyCatalog,
    elec: int,
    candidate_vote_flag: Any = None,
) -> Optional[CountInfo]:
    """Vote count of a scope.

    Args:
        escrutinio: The scope 'escrutinio' object (current count).
        previous: The scope 'escrutinioAnt' list (previous election totals); when
            missing, the totals nested in 'escrutinio.escrutinioAnt' are used.
        source: 'pro' or 'def'.
        parties: Candidacies catalog.
        elec: Election code of the chamber.
        candidate_vote_flag: The scope 'flagVotaCandidato' value. When votes are cast per
            candidate (see 'votes_per_candidate') party votes are None and seats are kept.
    """
    if not isinstance(escrutinio, dict):
        return None
    per_candidate = votes_per_candidate(candidate_vote_flag, elec)
    totals = _totals(escrutinio, source)
    counted = _num(escrutinio.get("mesasEscrutadas"), source)
    counted_pct = _pct(escrutinio.get("porcMesasEscrutadas"), source)
    started = _positive(counted, counted_pct, totals["total_votes"])

    party_rows = []
    orphans = []
    paired = False
    for item in escrutinio.get("partidos") or []:
        if not isinstance(item, dict):
            continue
        if not is_current_party_code(item.get("codigo")):
            # Placeholder rows carry the previous-call candidacies without a current counterpart
            # in the payload, so no delta is comparable.
            comparison = _party_comparison(
                item.get("partidosEnfrentamiento"), source, parties, elec, started, per_candidate=per_candidate
            )
            if comparison is not None and is_current_party_code(comparison.code):
                orphans.append(comparison)
            continue
        code = str(item.get("codigo")).strip()
        if code == UNKNOWN_ROW_CODE and parties.get(elec, CURRENT_CALL, code) is None:
            continue
        if _previous_entries(item.get("partidosEnfrentamiento")):
            paired = True
        seats = _num(item.get("cargos"), source)
        # Per-candidate payloads read 0 votes in every party row: the votes are not published.
        votes = None if per_candidate else _num(item.get("votos"), source)
        votes_pct = None if per_candidate else _pct(item.get("porcentaje"), source)
        row = PartyResult(
            **_party_fields(parties, elec, CURRENT_CALL, item.get("codigo")),
            votes=votes,
            votes_pct=votes_pct,
            seats=seats,
            previous=_party_comparison(
                item.get("partidosEnfrentamiento"), source, parties, elec, started, (votes, votes_pct, seats),
                per_candidate,
            ),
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
            elected=_elected(item.get("cargo"), source, started),
            ballot_order=to_int(item.get("orden")),
        )
        candidate_rows.append(((-(votes or 0), candidate.party_code or "", candidate.ballot_order or 0), candidate))
    candidate_rows.sort(key=lambda pair: pair[0])

    nested = _previous_entry(escrutinio.get("escrutinioAnt"))
    previous_entry = _previous_entry(previous) or nested
    previous_count = None
    if previous_entry is not None:
        previous_count = PreviousCount(
            call=previous_entry.get("convocatoria"),
            **_totals(previous_entry, BASELINE_SOURCE),
            baseline_source=BASELINE_SOURCE,
            provisional_turnout_pct=_pct(previous_entry.get("participacion"), "pro"),
        )
    # The Senate has no official pairing with 2023: the website shows the whole 2023 call apart.
    previous_call = _previous_call_table(previous_entry, parties, elec) if per_candidate and previous_entry else None
    change = None
    if started and nested is not None and isinstance(nested.get("delta"), dict):
        change = CountTotals(**_totals(nested["delta"], source))
    comparisons = [row.previous for _, row in party_rows if row.previous is not None] + orphans
    has_provisional_baseline = any(
        c.provisional_votes is not None or c.provisional_seats is not None for c in comparisons
    ) or (previous_entry is not None and _provisional(previous_entry.get("participacion"), _pct) is not None)

    return CountInfo(
        **totals,
        started=started,
        updated_at=pick(escrutinio.get("fecha"), source),
        seats_at_stake=_num(escrutinio.get("cargos"), source),
        polling_stations_counted=counted,
        counted_pct=counted_pct,
        census_counted=_num(escrutinio.get("censoNocheEscrutado"), source),
        census_counted_pct=_pct(escrutinio.get("porcCensoNocheEscrutado"), source),
        votes_per_candidate=per_candidate,
        parties=[row for _, row in party_rows],
        candidates=[row for _, row in candidate_rows],
        previous=previous_count,
        change_vs_previous=change,
        cera_note=CERA_NOTE if has_provisional_baseline else None,
        # Only a payload that pairs some current candidacy with its 2023 counterpart tells which
        # 2023 candidacies do not run again; the Senado payloads pair none.
        withdrawn_previous=orphans if paired else [],
        previous_unpaired=[] if paired else orphans,
        previous_call=previous_call,
        last_seat=_last_seat(escrutinio, source, parties, elec, per_candidate) if started else None,
    )


# ---------------------------------------------------------------------------
# Children and winners maps
# ---------------------------------------------------------------------------


def _brief(item: dict, source: str, parties: PartyCatalog, elec: int, per_candidate: bool = False) -> PartyBrief:
    """Candidacy of a map entry or a last-seat marker; without votes when they are cast per candidate."""
    return PartyBrief(
        **_party_fields(parties, elec, CURRENT_CALL, item.get("codigo")),
        votes=None if per_candidate else _num(item.get("votos"), source),
        votes_pct=None if per_candidate else _pct(item.get("porcentaje"), source),
        seats=_num(item.get("cargos"), source),
    )


def _ranked_rows(partidos: Any, source: str) -> list[dict]:
    """Current candidacy rows with votes or seats in 'source', best first (seats, then votes)."""
    rows = [p for p in partidos or [] if isinstance(p, dict) and is_current_party_code(p.get("codigo"))]
    rows = [p for p in rows if _positive(_num(p.get("votos"), source), _num(p.get("cargos"), source))]
    return sorted(
        rows,
        key=lambda p: _sort_key(_num(p.get("votos"), source), _num(p.get("cargos"), source), p.get("orden")),
    )


def _count_progress(escrutinio: dict, source: str) -> tuple[Optional[float], Optional[float], bool]:
    """(census counted %, polling stations counted %, started) of a map entry for 'source'.

    A territory counts as started once the selected source shows positive current
    figures: part of its census or polling stations counted, or votes. The census
    share alone is not enough, because some maps omit the polling stations share
    and a small first count can still read 0.0 % of the census.
    """
    census_pct = _pct(escrutinio.get("porcCensoNocheEscrutado"), source)
    stations_pct = _pct(escrutinio.get("porcMesasEscrutadas"), source)
    votes = _num(escrutinio.get("votosTotales"), source)
    return census_pct, stations_pct, _positive(census_pct, stations_pct, votes)


def _child_identity(item: dict, index: NomenclatorIndex) -> dict:
    level = to_int(item.get("nivel")) or 0
    return {
        "scope_id": str((item.get("id") or {}).get("scopeId") or ""),
        "code": item.get("codigo"),
        "name": str(item.get("nombre") or ""),
        "level": level,
        "level_label": index.level_label(level),
    }


def _child_party_fields(
    row: dict, source: str, parties: PartyCatalog, elec: int, started: bool, with_previous: bool
) -> dict:
    """Compact figures of one candidacy row of a map entry, with its 2023 pair when asked."""
    per_candidate = votes_per_candidate(None, elec)
    code = str(row.get("codigo")).strip()
    info = parties.get(elec, CURRENT_CALL, code)
    votes = None if per_candidate else _num(row.get("votos"), source)
    votes_pct = None if per_candidate else _pct(row.get("porcentaje"), source)
    seats = _num(row.get("cargos"), source)
    fields = {
        "code": code,
        "acronym": info.acronym if info else None,
        "votes": votes,
        "votes_pct": votes_pct,
        "seats": seats,
    }
    if with_previous:
        previous = _party_comparison(
            row.get("partidosEnfrentamiento"), source, parties, elec, started, (votes, votes_pct, seats), per_candidate
        )
        if previous is not None:
            fields.update(
                previous_votes_pct=previous.votes_pct,
                delta_votes_pct=previous.delta_votes_pct,
                delta_seats=previous.delta_seats,
            )
    return fields


def _party_result(
    rows: list[dict],
    codes: Optional[Collection[str]],
    source: str,
    parties: PartyCatalog,
    elec: int,
    started: bool = False,
    with_previous: bool = False,
) -> Optional[ChildPartyResult]:
    """Figures of the first ranked row of a candidacy group ('codes') among 'rows', or None."""
    if not codes:
        return None
    wanted = {str(c) for c in codes}
    for rank, row in enumerate(rows, start=1):
        if str(row.get("codigo")).strip() in wanted:
            return ChildPartyResult(
                **_child_party_fields(row, source, parties, elec, started, with_previous), rank=rank
            )
    return None


def _child_party_rows(
    rows: list[dict], source: str, parties: PartyCatalog, elec: int, started: bool
) -> list[ChildPartyRow]:
    """Every ranked candidacy row of a full map entry with its 2023 pair (unknown 9999 rows skipped)."""
    return [
        ChildPartyRow(**_child_party_fields(row, source, parties, elec, started, with_previous=True))
        for row in rows
        if not (str(row.get("codigo")).strip() == UNKNOWN_ROW_CODE and parties.get(elec, CURRENT_CALL, UNKNOWN_ROW_CODE) is None)
    ]


def _map_last_seat(
    escrutinio: dict, source: str, parties: PartyCatalog, elec: int, started: bool
) -> Optional[LastSeat]:
    """Last-seat duel of a map entry once the selected source has counted it."""
    if not started or not escrutinio:
        return None
    return _last_seat(escrutinio, source, parties, elec, votes_per_candidate(None, elec))


def build_children(
    mapa: Any,
    source: str,
    parties: PartyCatalog,
    elec: int,
    index: NomenclatorIndex,
    party_codes: Optional[Collection[str]] = None,
    full: bool = False,
) -> list[ChildSummary]:
    """Compact summaries of the child territories of a scope ('mapa' list).

    With 'party_codes' (a candidacy group, see 'PartyCatalog.resolve_group') every child also
    carries the figures of that candidacy ('party_result'), when its rows include it.
    With 'full' the map is the full children route (every candidacy with its 2023 pair): each
    child also carries its vote totals and every candidacy ('parties', only without
    'party_codes'), and its leader is decided from complete rows (see '_is_tie').
    """
    children = []
    for item in mapa or []:
        if not isinstance(item, dict):
            continue
        apertura = item.get("apertura") if isinstance(item.get("apertura"), dict) else {}
        turnout = build_turnout(item.get("avances"), source)
        latest = turnout.latest_published if turnout else None
        escrutinio = item.get("escrutinio") if isinstance(item.get("escrutinio"), dict) else {}
        census_pct, stations_pct, started = _count_progress(escrutinio, source)
        decision = (
            _winner_decision(escrutinio, source, parties, elec, started, complete_rows=full) if escrutinio else None
        )
        ranked = _ranked_rows(escrutinio.get("partidos"), source)
        previous_pct = provisional_pct = delta_pct = None
        if latest is not None and latest.previous is not None:
            # Day maps: 2023 turnout at the same time of day.
            previous_pct = latest.previous.turnout_pct
            provisional_pct = latest.previous.provisional_turnout_pct
            delta_pct = latest.previous.delta_turnout_pct
        elif turnout is None and (ant := _previous_entry(escrutinio.get("escrutinioAnt"))) is not None:
            # Night maps carry no turnout updates, only the final 2023 turnout and the website delta.
            previous_pct = _pct(ant.get("participacion"), BASELINE_SOURCE)
            provisional_pct = _pct(ant.get("participacion"), "pro")
            # Before the child is counted the delta is just minus the 2023 figure.
            delta_pct = _pct((ant.get("delta") or {}).get("participacion"), source) if started else None
        children.append(
            ChildSummary(
                **_child_identity(item, index),
                is_constituency=is_constituency_value(item.get("isCircuns")) if "isCircuns" in item else None,
                census=to_int(item.get("censoINE")),
                polling_stations=to_int(item.get("numMesas")),
                polling_stations_open_pct=_pct(apertura.get("porcMesasAbiertas"), source),
                latest_turnout_time=latest.time if latest else None,
                latest_turnout_pct=latest.turnout_pct if latest else None,
                previous_turnout_pct=previous_pct,
                previous_provisional_turnout_pct=provisional_pct,
                delta_turnout_pct=delta_pct,
                seats_at_stake=_num(escrutinio.get("cargos"), source),
                census_counted_pct=census_pct,
                polling_stations_counted_pct=stations_pct,
                turnout_pct=_pct(escrutinio.get("participacion"), source),
                total_votes=_num(escrutinio.get("votosTotales"), source),
                leading_party=decision.winner if decision else None,
                leader_basis=decision.basis if decision else None,
                last_seat=_map_last_seat(escrutinio, source, parties, elec, started),
                party_result=_party_result(ranked, party_codes, source, parties, elec, started, with_previous=full),
                polling_stations_counted=_num(escrutinio.get("mesasEscrutadas"), source),
                totals=CountTotals(**_totals(escrutinio, source)) if full and escrutinio else None,
                parties=(
                    _child_party_rows(ranked, source, parties, elec, started) if full and not party_codes else None
                ),
            )
        )
    return children


def _winner_marker_code(value: Any, source: str) -> Optional[str]:
    """Raw party code of a 'partidoGanador' marker for 'source' (placeholders included).

    Accepted shapes: a code ('1' or 1), an object with 'codigo', or either of them
    qualified by data source ({'pro': ..., 'def': ...}). Anything else gives None.
    """
    if isinstance(value, dict) and ("pro" in value or "def" in value):
        value = value.get(source)
    if isinstance(value, dict):
        value = value.get("codigo")
    if isinstance(value, bool):
        return None
    if isinstance(value, int):
        value = str(value)
    if not isinstance(value, str) or not value.strip():
        return None
    return value.strip()


def _official_winner_code(value: Any, source: str) -> Optional[str]:
    """Party code of a 'partidoGanador' marker for 'source', or None if absent, malformed or a placeholder."""
    code = _winner_marker_code(value, source)
    return code if is_current_party_code(code) else None


def _is_tie(
    escrutinio: dict, rows: list[dict], source: str, complete_rows: bool = False
) -> tuple[bool, Optional[int], Optional[int]]:
    """(tie for first place, candidacies tied in votes, candidacies tied in seats) of a map entry.

    The website declares a tie by seats, as the live maps show: 'numParEmpatadosCargos' is
    the number of candidacies sharing the most seats (1 when a single party wins). Senate
    constituencies carry no counters; there the placeholder winner marker ('0') with the two
    best rows level in seats is the tie signal. Two best rows equal in seats and votes are
    also a tie. 'numParEmpatadosVotos' alone never declares one. Complete rows without the
    counter (full children route) apply the website rule directly: the two best rows share the
    most seats (more than 0).
    """
    tied_votes = to_int(pick(escrutinio.get("numParEmpatadosVotos"), source)) or None
    tied_seats = to_int(pick(escrutinio.get("numParEmpatadosCargos"), source)) or None

    def level(*keys: str) -> bool:
        return len(rows) >= 2 and all(_num(rows[0].get(k), source) == _num(rows[1].get(k), source) for k in keys)

    marker = _winner_marker_code(escrutinio.get("partidoGanador"), source)
    placeholder_marker = marker is not None and not is_current_party_code(marker)
    tie = (tied_seats or 0) >= 2 or level("cargos", "votos") or (placeholder_marker and level("cargos"))
    if complete_rows and "numParEmpatadosCargos" not in escrutinio and rows:
        tie = tie or (level("cargos") and (_num(rows[0].get("cargos"), source) or 0) > 0)
    return tie, tied_votes, tied_seats


@dataclass(frozen=True)
class _WinnerDecision:
    basis: str
    winner: Optional[PartyBrief]
    official: Optional[PartyBrief]
    inferred: Optional[PartyBrief]
    tied_votes: Optional[int]
    tied_seats: Optional[int]


def _winner_decision(
    escrutinio: dict, source: str, parties: PartyCatalog, elec: int, started: bool, complete_rows: bool = False
) -> _WinnerDecision:
    """Winner of one map entry, shared by the winners map and the children summaries."""
    rows = _ranked_rows(escrutinio.get("partidos"), source)
    # Map entries carry no 'flagVotaCandidato': the chamber decides (Senate votes are per candidate).
    per_candidate = votes_per_candidate(None, elec)
    official = inferred = None
    tie, tied_votes, tied_seats = _is_tie(escrutinio, rows, source, complete_rows)
    if started:
        code = _official_winner_code(escrutinio.get("partidoGanador"), source)
        if code is not None:
            row = next((p for p in rows if str(p.get("codigo")) == code), {"codigo": code})
            official = _brief(row, source, parties, elec, per_candidate)
        if rows and not tie:
            inferred = _brief(rows[0], source, parties, elec, per_candidate)
    if not started:
        basis = "not_started"
    elif official is not None:
        basis = "official"
    elif tie:
        basis = "tie"
    elif inferred is not None:
        basis = "inferred_leader"
    else:
        # Counted figures exist, but no candidacy row has votes or seats yet.
        basis = "no_party_data"
    winner = official or (inferred if basis == "inferred_leader" else None)
    return _WinnerDecision(basis, winner, official, inferred, tied_votes, tied_seats)


def build_winners(
    mapa: Any,
    source: str,
    parties: PartyCatalog,
    elec: int,
    index: NomenclatorIndex,
    party_codes: Optional[Collection[str]] = None,
) -> list[WinnerEntry]:
    """Winning candidacy of every child territory (TopPartidosGanadores 'mapa' list).

    Nothing is reported for a territory until the selected source has counted
    part of its census. The website winner marker ('partidoGanador') is kept
    apart from the leader computed here, and ties are reported as such.
    """
    entries = []
    for item in mapa or []:
        if not isinstance(item, dict):
            continue
        escrutinio = item.get("escrutinio") if isinstance(item.get("escrutinio"), dict) else {}
        census_pct, _, started = _count_progress(escrutinio, source)
        decision = _winner_decision(escrutinio, source, parties, elec, started)
        winner = decision.winner
        winner_seats = (
            _num(escrutinio.get("partidoGanadorCargos"), source) if decision.official is not None else None
        )
        if winner_seats is None and winner is not None:
            winner_seats = winner.seats
        entries.append(
            WinnerEntry(
                **_child_identity(item, index),
                count_started=started,
                winner_basis=decision.basis,
                winner=winner,
                official_winner=decision.official,
                inferred_leader=decision.inferred,
                winner_seats=winner_seats,
                seats_at_stake=_num(escrutinio.get("cargos"), source),
                census_counted_pct=census_pct,
                turnout_pct=_pct(escrutinio.get("participacion"), source),
                tied_by_votes=decision.tied_votes,
                tied_by_seats=decision.tied_seats,
                last_seat=_map_last_seat(escrutinio, source, parties, elec, started),
                party_result=_party_result(
                    _ranked_rows(escrutinio.get("partidos"), source), party_codes, source, parties, elec
                ),
            )
        )
    return entries


# ---------------------------------------------------------------------------
# Ordering of children and winners
# ---------------------------------------------------------------------------

_Row = TypeVar("_Row", ChildSummary, WinnerEntry, PartyTerritory)


def _last_seat_short(entry: Any) -> Optional[int]:
    return entry.last_seat.challenger_votes_short if entry.last_seat is not None else None


def _party_pct(entry: Any) -> Optional[float]:
    return entry.party_result.votes_pct if entry.party_result is not None else None


CHILD_SORT_VALUES: dict[str, Callable[[ChildSummary], Any]] = {
    "name": lambda c: normalize_text(c.name),
    # Night children carry the turnout of the count; day children their latest turnout update.
    "turnout_pct": lambda c: c.turnout_pct if c.turnout_pct is not None else c.latest_turnout_pct,
    "delta_turnout_pct": lambda c: c.delta_turnout_pct,
    "census_counted_pct": lambda c: c.census_counted_pct,
    "total_votes": lambda c: c.total_votes,
    "leader_votes_pct": lambda c: c.leading_party.votes_pct if c.leading_party is not None else None,
    "party_votes_pct": _party_pct,
    "party_delta_pct": lambda c: c.party_result.delta_votes_pct if c.party_result is not None else None,
    "last_seat_votes_short": _last_seat_short,
}

WINNER_SORT_VALUES: dict[str, Callable[[WinnerEntry], Any]] = {
    "name": lambda w: normalize_text(w.name),
    "census_counted_pct": lambda w: w.census_counted_pct,
    "turnout_pct": lambda w: w.turnout_pct,
    "winner_votes_pct": lambda w: w.winner.votes_pct if w.winner is not None else None,
    "winner_seats": lambda w: w.winner_seats,
    "party_votes_pct": _party_pct,
    "last_seat_votes_short": _last_seat_short,
}

# Why no territory may carry a sort value (used in the error message).
SORT_VALUE_HINTS = {
    "turnout_pct": "turnout is published from the first turnout update (day) or once a territory is counted (night)",
    "delta_turnout_pct": "the change vs 2023 is published once a territory is counted (or its turnout update is out)",
    "census_counted_pct": "the share counted is published once counting starts",
    "total_votes": "votes are published once counting starts",
    "leader_votes_pct": "there is no leader before counting, on a tie, or in the Senado (votes per candidate)",
    "winner_votes_pct": "there is no winner before counting, on a tie, or in the Senado (votes per candidate)",
    "winner_seats": "seats are published once counting starts",
    "party_votes_pct": (
        "the party has no figures in any territory: the night summary map lists only the top 3 candidacies of "
        "each territory, and the Senado publishes no party votes"
    ),
    "party_delta_pct": (
        "the change vs 2023 needs children_detail='full' and a 2023 counterpart of the party in some territory"
    ),
    "last_seat_votes_short": "only counted Congreso provinces (constituencies) publish the last-seat duel",
}


def default_sort_order(sort_by: str) -> str:
    """'asc' for names and last-seat margins (closest races first), 'desc' otherwise."""
    return "asc" if sort_by in ASCENDING_SORT_KEYS else "desc"


def _sort_rows(
    rows: Sequence[_Row], sort_by: str, order: Optional[str], values: dict[str, Callable[[Any], Any]]
) -> list[_Row]:
    """Rows ordered by 'sort_by' (stable; rows without the value go last whatever the order).

    Raises:
        ValueError: When no row carries the value, explaining when it is published.
    """
    getter = values[sort_by]
    present = [r for r in rows if getter(r) is not None]
    if rows and not present:
        hint = SORT_VALUE_HINTS.get(sort_by, "it is not published yet")
        raise ValueError(f"No territory has a value for sort '{sort_by}' yet: {hint}.")
    missing = [r for r in rows if getter(r) is None]
    present.sort(key=getter, reverse=(order or default_sort_order(sort_by)) == "desc")
    return present + missing


def sort_children(children: Sequence[ChildSummary], sort_by: str, order: Optional[str] = None) -> list[ChildSummary]:
    """Children summaries ordered by one of CHILD_SORT_VALUES (see '_sort_rows')."""
    return _sort_rows(children, sort_by, order, CHILD_SORT_VALUES)


def sort_winners(entries: Sequence[WinnerEntry], sort_by: str, order: Optional[str] = None) -> list[WinnerEntry]:
    """Winners map entries ordered by one of WINNER_SORT_VALUES (see '_sort_rows')."""
    return _sort_rows(entries, sort_by, order, WINNER_SORT_VALUES)


BREAKDOWN_SORT_VALUES: dict[str, Callable[[PartyTerritory], Any]] = {
    "name": lambda t: normalize_text(t.name),
    "votes_pct": lambda t: t.result.votes_pct if t.result is not None else None,
    "seats": lambda t: t.result.seats if t.result is not None else None,
    "delta_votes_pct": lambda t: t.result.delta_votes_pct if t.result is not None else None,
    "census_counted_pct": lambda t: t.census_counted_pct,
}


def sort_breakdown(rows: Sequence[PartyTerritory], sort_by: str, order: Optional[str] = None) -> list[PartyTerritory]:
    """Party breakdown territories ordered by one of BREAKDOWN_SORT_VALUES (see '_sort_rows')."""
    return _sort_rows(rows, sort_by, order, BREAKDOWN_SORT_VALUES)


# ---------------------------------------------------------------------------
# Party breakdown (home payload)
# ---------------------------------------------------------------------------


def build_party_territory(
    item: dict, source: str, parties: PartyCatalog, elec: int, index: NomenclatorIndex, codes: Collection[str]
) -> PartyTerritory:
    """One candidacy group in a territory of the home payload (the España scope object or a province).

    Home entries carry every candidacy with its 2023 pair, so the result has the 2023 share
    and the changes as published.
    """
    escrutinio = item.get("escrutinio") if isinstance(item.get("escrutinio"), dict) else {}
    census_pct, _, started = _count_progress(escrutinio, source)
    rows = _ranked_rows(escrutinio.get("partidos"), source)
    return PartyTerritory(
        **_child_identity(item, index),
        count_started=started,
        census_counted_pct=census_pct,
        seats_at_stake=_num(escrutinio.get("cargos"), source),
        result=_party_result(rows, codes, source, parties, elec, started, with_previous=True),
    )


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


# ---------------------------------------------------------------------------
# Elected senators
# ---------------------------------------------------------------------------

# Remark of the official website on the Senate constituencies of Eivissa and Formentera
# (scopeRemarks 'ibizaFormentera2023' of their scopeIds).
IBIZA_FORMENTERA_NOTE = (
    "In 2023 Eivissa and Formentera formed one Senate constituency (Ibiza-Formentera); in 2026 each island "
    "elects its own senator, so the 2023 figures of this island are not a like-for-like baseline."
)
SENATE_SCOPE_NOTES = {
    "000000000000000000001cca": IBIZA_FORMENTERA_NOTE,  # Eivissa
    "000000000000000000001d2e": IBIZA_FORMENTERA_NOTE,  # Formentera
}


def needs_island_breakdown(item: Any) -> bool:
    """True for a Senate map entry above the constituencies: a province whose islands elect the senators."""
    return isinstance(item, dict) and constituency_relation(item.get("isCircuns")) == "above"


def map_entry_ref(item: dict) -> ScopeRef:
    """Reference of a map entry, named with the fallback level labels (no nomenclator needed)."""
    level = to_int(item.get("nivel")) or 0
    return ScopeRef(
        scope_id=str((item.get("id") or {}).get("scopeId") or ""),
        code=item.get("codigo"),
        name=str(item.get("nombre") or ""),
        level=level,
        level_label=LEVEL_LABELS.get(level, f"LEVEL {level}"),
    )


def build_elected_senators(
    entries: Iterable[Any], source: str, parties: PartyCatalog
) -> tuple[list[ElectedSenator], list[ConstituencyProgress]]:
    """Senators marked elected and the counting progress of every Senate constituency map entry.

    Candidates and their 'elected' flags are read as 'build_count' reads them: a constituency
    that has not started counting in the selected source names nobody.
    """
    senators: list[ElectedSenator] = []
    progress: list[ConstituencyProgress] = []
    for item in entries:
        if not isinstance(item, dict):
            continue
        ref = map_entry_ref(item)
        count = build_count(item.get("escrutinio"), None, source, parties, SENATE_ELEC, item.get("flagVotaCandidato"))
        started = count is not None and count.started
        chosen = [c for c in count.candidates if c.elected is True] if count is not None else []
        senators.extend(ElectedSenator(**c.model_dump(exclude={"elected"}), constituency=ref) for c in chosen)
        progress.append(
            ConstituencyProgress(
                **ref.model_dump(),
                count_started=started,
                seats_at_stake=count.seats_at_stake if count is not None else None,
                elected_count=len(chosen) if started else None,
                census_counted_pct=count.census_counted_pct if count is not None else None,
                polling_stations_counted_pct=count.counted_pct if count is not None else None,
                note=SENATE_SCOPE_NOTES.get(ref.scope_id),
            )
        )
    return senators, progress


def tally_elected(senators: Iterable[ElectedSenator], parties: PartyCatalog) -> list[ElectedPartyTotal]:
    """Listed senators per candidacy, most senators first, then by acronym."""
    counts: dict[str, int] = {}
    for senator in senators:
        if senator.party_code is not None:
            counts[senator.party_code] = counts.get(senator.party_code, 0) + 1
    rows = [
        ElectedPartyTotal(**_party_fields(parties, SENATE_ELEC, CURRENT_CALL, code), elected=count)
        for code, count in counts.items()
    ]
    return sorted(rows, key=lambda r: (-r.elected, normalize_text(r.acronym or r.name or r.code), r.code))


# ---------------------------------------------------------------------------
# Polling stations
# ---------------------------------------------------------------------------


def parse_polling_station_code(code: Any) -> Optional[dict]:
    """Parts of a polling station code (municipality, district, section, letter and label), or None."""
    match = POLLING_STATION_CODE_RE.match(str(code or "").strip())
    if match is None:
        return None
    municipality, district, section, letter = match.groups()
    return {
        "municipality_code": municipality,
        "district": district,
        "section": section,
        "letter": letter,
        "label": f"{district}-{section}-{letter}",
    }


def build_polling_stations(mapa: Any, source: str) -> list[PollingStation]:
    """Polling stations of a 'getScopesLocalMesa' payload ('mapa' list), ignoring unknown fields."""
    stations = []
    for item in mapa or []:
        if not isinstance(item, dict) or not item.get("codigo"):
            continue
        code = str(item["codigo"]).strip()
        parts = parse_polling_station_code(code) or {}
        escrutinio = item.get("escrutinio") if isinstance(item.get("escrutinio"), dict) else None
        counted = _num(escrutinio.get("mesasEscrutadas"), source) if escrutinio else None
        identity = item.get("id") if isinstance(item.get("id"), dict) else {}
        stations.append(
            PollingStation(
                code=code,
                name=str(item["nombre"]) if item.get("nombre") else None,
                scope_id=str(identity["scopeId"]) if identity.get("scopeId") else None,
                scrutinized=None if counted is None else counted > 0,
                **parts,
            )
        )
    return stations


def phase_label(phase: int) -> str:
    return PHASE_LABELS.get(phase, f"phase {phase}")
