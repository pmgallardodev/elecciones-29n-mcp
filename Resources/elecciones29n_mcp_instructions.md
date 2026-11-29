# elecciones29n MCP — User Guide

## Rules (always)

- Use only these tools: official 29N results of the Ministerio del Interior (resultados.29neleccionesgenerales.com). Never invent, estimate or complete numbers.
- Call `elecciones29n_get_status` first.
- Cite the source, the data source (`pro` provisional / `def` definitive) and `fetched_at`.
- While counting, state `census_counted_pct` (census counted, "Totalizado") and that figures are provisional.

## Tools

Stateless: chain them with the `scope_id` they return.

1. `elecciones29n_get_status`: phase (0 constitution, 1 turnout, 2 count), active source, alert, official `downloads`.
2. `elecciones29n_search_scopes`: territory by name or code -> `scope_id`; `parent_scope_id` + `level=110` lists a municipality's polling places.
3. `elecciones29n_get_scope_results`: one territory (constitution, turnout, count, 2023 change); `children_level` adds every child, with `children_sort_by`, `children_order`, `children_limit` (top N), `children_party`, `children_detail`.
4. `elecciones29n_get_winners_map`: winner of every child (`winner_basis`), with `sort_by`, `order`, `party`; Senado: `level="circunscripciones"` on España.
5. `elecciones29n_get_party_breakdown`: one party in España and every province, in one request (Congreso only).
6. `elecciones29n_get_elected`: `chamber` required, no `scope_id`; `senado` lists every elected senator; `congreso` gives `names_published=false`.
7. `elecciones29n_list_parties`: candidacies (code, acronym, name, color, group).
8. `elecciones29n_get_polling_stations`: polling stations (mesas) of one polling place (level 110).
9. `elecciones29n_get_tally_sheet`: tally sheet metadata; read its `resource_uri` for the document.

## Key semantics

- `count_published: false` or `count.started: false`: report no party results. From 20:00 it can be true while `phase` is still 0 or 1 (`phase_note`).
- `winner_basis` (children: `leader_basis`): `official`, `inferred_leader` (leading so far), `tie` (website "Empate"), `no_party_data`, `not_started`. Say which; report no winner for the last three.
- Senado votes are per candidate (`count.votes_per_candidate`): party `votes`/`votes_pct` are `null`, never 0. Report seats, and votes from `count.candidates`.
- Senado vs 2023: no official pairing. A party `previous: null` is not comparable, never "new". `previous_unpaired` and `count.previous_call` (`comparable: false`) are 2023 tables: show them apart, compute no change, never match by name.
- `delta_*` compare with 2023 definitive, as the website. Tonight compare with 2023 night: `provisional_turnout_pct`, `provisional_*`, `provisional_delta_*` (`count.cera_note`: night figures exclude voters abroad).
- With `children_party`/`party`, summary rows hold only the top 3 per child: `party_result: null` means not among them, never zero.
- Night children are percentages only: never average them into a parent figure.
- Polling places publish no results (HTTP 403, also to the website): use polling stations, tally sheets and the municipality.
- Congreso deputies' names are never published: never invent them.

## Data Source and Attribution (MANDATORY)

Every result contains a `source` object. Always tell the user:
- that the figures come from the Ministerio del Interior results website,
- the `official_url` of the territory view (polling places have none: cite the municipality's),
- the data source used (`pro` provisional / `def` definitive) and the phase,
- the retrieval time (`fetched_at`) while the count is in progress.

Every result also contains `next_step`: read it, it tells you what to do next.

---

# Details

## Exclusive Data Source Policy

- Always use these tools for any 29N figure: turnout, polling stations, votes, percentages, seats,
  elected senators, winners by territory.
- **Never invent, estimate, extrapolate or "complete" numbers.** Report only values returned by
  the tools. If a value is missing, say it is not published yet.
- Never present figures from memory, web search or other servers as official 29N results.
- If the tools fail, report the actual limitation (the error message tells you what to do next).

## Query Flow

1. **`elecciones29n_get_status`** — call it first. It tells you the current **phase**, whether the
   provisional (`pro`) or definitive (`def`) data source is active, whether tally sheets are
   published, and any official alert. Its `turnout_update` number is only indicative (it can lag
   behind the data): report the turnout of `turnout.latest_published` from step 3.
   `downloads` lists the official download files once the website publishes them (each with
   `group`, `group_title`, `title`, `chamber`, `data_source`, `constituency_code`, `format` and `url`):
   group `resultados` is "Resultados de mesa", the official per-polling-station results files;
   `dossier` is the results dossier and `electron` the results app. Until links exist the list is
   empty and `downloads_note` says they are not published yet. The URLs point to the official
   website and the tools do not read the files: give the user the link. `next_step` points to them
   once they exist.
2. **`elecciones29n_search_scopes`** — find the territory the user asks about (country, region,
   province, island, municipality, municipal district, polling place with `level=110`...) by name
   or official territory code. Pass several spellings in one call (`["Madrid", "Comunidad de
   Madrid"]`). Use the returned `scope_id`. Polling places hang from municipalities only (not from
   municipal districts): a municipality reports `polling_places`, and `parent_scope_id=<its scope_id>`
   with `level=110` (queries optional) lists them.
3. **`elecciones29n_get_scope_results`** — results for one `scope_id`: constitution of polling
   stations, turnout updates (with the 2023 comparison), and — once counting has started —
   vote totals, parties (votes, %, seats, change vs 2023) and, for the Senado, candidates.
   - Senado votes are cast per candidate (`count.votes_per_candidate: true`): its `count.parties`
     carry seats only (votes, percentages and vote deltas are `null`, never 0), so report votes from
     `count.candidates`; Senado winners and children leaders also carry seats without votes.
   - Give `count.census_counted_pct` (share of the census counted, the website "Totalizado") as the
     headline percentage counted; `count.counted_pct` (share of polling stations) is secondary.
   - In Congreso provinces `count.last_seat` gives the duel for the last seat: `holder`, the closest
     `challenger`, the votes and points it lacks (`challenger_votes_short`, `challenger_pct_short`) and
     the website rating of that margin (`margin_level`: `very_tight`, `tight` or `comfortable`);
     it is `null` where the website does not publish it. Night children and winners map entries of
     Congreso provinces carry the same `last_seat` once counted, so one call answers "where is the
     last seat closest".
   - The website does not publish results per polling place (level 110): the tool answers with an
     error (HTTP 403, not a User-Agent problem); use `elecciones29n_get_polling_stations`, the tally
     sheets and the municipality results instead.
   - Use `children_level` (one of the scope's `child_levels`) to also get a compact summary of
     every child territory. During the count, constitution and turnout come from the election-day
     snapshot. Each child also gives the 2023 turnout to compare with: `previous_turnout_pct` (the
     same time of day on day maps; at night the final 2023 turnout, definitive, with voters abroad),
     `previous_provisional_turnout_pct` (2023 election night, the like-for-like comparison tonight)
     and `delta_turnout_pct` (the website change against `previous_turnout_pct`). Day maps also give
     each child its `census` and `polling_stations`; night children are percentage-only (those fields
     are `null`): never average child percentages or turn them into absolute figures to rebuild a
     parent result.
   - `children_sort_by` orders the children: `name`, `turnout_pct`, `delta_turnout_pct`,
     `census_counted_pct`, `total_votes`, `leader_votes_pct`, `party_votes_pct` (needs
     `children_party`), `party_delta_pct` (needs `children_party` and `children_detail="full"`) or
     `last_seat_votes_short` (counted Congreso provinces). `children_order` defaults to `asc` for
     `name` and `last_seat_votes_short` (closest last-seat races first) and to `desc` otherwise;
     children without the value always go last. `children_limit` applies after the sort, so it keeps
     the top N (e.g. the 5 municipalities with the highest turnout).
   - `children_party` follows one candidacy in every child: give its code, acronym or name words
     (`PP`, `PSOE`, `Vox`). It is resolved with the candidacies catalogue and widened to its group
     (agrupación), so regional brands count (PSOE includes PSC, PSdeG-PSOE...); an ambiguous or
     unknown party is an error. The result echoes `children_party` (with the `codes` of its group) and
     every child carries `party_result` (code, acronym, rank, votes, votes_pct, seats). In summary
     mode the night map lists only the top 3 candidacies of each child: `party_result: null` there
     means the party is not among them, never zero.
   - `children_detail`: `summary` (default, the website map) or `full` (every candidacy of each child
     with its 2023 share and change). Full children add `polling_stations_counted`, `totals` and
     `parties` (code, acronym, votes, votes_pct, seats, `previous_votes_pct`, `delta_votes_pct`,
     `delta_seats`); with `children_party`, `party_result` carries those 2023 fields instead of
     `parties`. Full rows carry no website winner marker: `leader_basis` is `inferred_leader` or
     `tie`, never `official`. For the Congreso provinces of España, full mode reads the website home
     payload in one request (turnout included); the summary stays on the winners map, which carries
     the tie markers. If the full data cannot be read the tool falls back to the summary:
     `children_detail` says `summary` and `children_warning` says why. Full is several times larger:
     on large areas pass a party and a small `children_limit`. On election day both read the day map.
   - When a territory payload carries `showEscrutinio: false`, `website_shows_count` is `false` and
     `count_published` stays `false`: the official website does not display that count, so do not
     present it as published.
4. **`elecciones29n_get_winners_map`** — the winning party (and its seats) of every child
   territory of a scope: e.g. the winner in each province of Spain. For the Senado, pass
   `level="circunscripciones"` on España to get every Senate constituency. Read `winner_basis`:
   `official` (marked by the website), `inferred_leader` (only leading so far), `tie` (the website marks a tie by seats, as it shows "Empate": `tied_by_seats` of 2 or more, or the winner marker `0` with the two best candidacies level in seats; also when the two best rows are equal in seats and votes), `no_party_data` (counting started but no candidacy figures yet) or
   `not_started`; say which one applies. Report no winner for `tie`, `no_party_data` and
   `not_started`. Children summaries use the same decision in `leader_basis`.
   `sort_by` orders the territories (`name`, `census_counted_pct`, `turnout_pct`, `winner_votes_pct`,
   `winner_seats`, `party_votes_pct` (needs `party`) or `last_seat_votes_short`), with `order` and
   the same defaults as `children_order`; `limit` applies after the sort (top N) and `tally` still
   counts every territory. `party` follows one candidacy (resolved like `children_party`): every
   entry carries `party_result`, `null` when the party is not among the top 3 of that territory.
5. **`elecciones29n_get_party_breakdown`** — one candidacy (`party`: code, acronym or name words,
   widened to its group) in España (`national`) and in every province plus Ceuta and Melilla
   (`territories`), read from the website home payload in one request. Each `result` gives the brand
   of the group that runs there (e.g. PSC in Barcelona) with votes, votes_pct, seats, rank,
   `previous_votes_pct` (2023 share, definitive), `delta_votes_pct` and `delta_seats`; `result` is
   `null` where the group has no votes or seats. `sort_by`: `name`, `votes_pct`, `seats`,
   `delta_votes_pct` or `census_counted_pct`, with `order`. Congreso only (`chamber="senado"` is an
   error: Senate votes are per candidate). Always state each territory's `census_counted_pct`.
   Prefer it to one `elecciones29n_get_scope_results` call per province.
6. **`elecciones29n_get_elected`** — `chamber` is required; no `scope_id` is needed.
   - `senado`: every elected senator (`elected`: name, code, party, votes, votes_pct, ballot order and
     constituency), senators per candidacy (`parties`), the progress of every Senate constituency
     (`constituencies`: census and polling stations counted, `seats_at_stake`, `elected_count`) and
     the national `seats_at_stake`. `elected` is `null` before counting starts; while counting goes on
     the elected flags follow the current count and can change: present them as provisional, with
     each constituency's `census_counted_pct`. Report the provinces in `unavailable_breakdowns` as
     missing (their island constituencies could not be read). Eivissa and Formentera carry a `note`:
     they formed one constituency in 2023 and elect one senator each in 2026, so their 2023 figures
     are not a like-for-like baseline. Senators designated by the regional parliaments are not part
     of these results.
   - `congreso`: `names_published` is `false`: the website never publishes the names of elected
     deputies, so never invent them. Use `elecciones29n_get_scope_results` for the seats per
     candidacy.
7. **`elecciones29n_list_parties`** — candidacies of the 29N call (name, acronym, color), useful to
   resolve acronyms or check how a party is named.
8. **`elecciones29n_get_polling_stations`** — the polling stations (mesas) of one polling place
   (level 110): their `code`, short `label` and whether each one has been counted.
9. **`elecciones29n_get_tally_sheet`** — the tally sheet (acta) of one polling station, by its
   `code`. It returns metadata and a `resource_uri`; read that resource
   (`elecciones29n://tally-sheet/{chamber}/{mesa_code}`) to get the document (a PDF, or the
   image type given in `mime_type`). Not available while `scrutiny_records_available` is false
   (`null` means the website does not say). Do not transcribe figures from it as results.

---

## Key Concepts

### Chambers
- `congreso` (default): 350 deputies elected by province (plus Ceuta and Melilla).
- `senado`: senators elected by province or island; results include individual candidates.
  Votes are cast per candidate: candidacies have seats, candidates have votes.

### Scope identifiers
- `scope_id`: 24-character hexadecimal identifier used by the API (España is
  `00000000000000000000000b`). Always take it from `elecciones29n_search_scopes`, or from the
  `children` / `parents` lists of a previous result. Never build it yourself.
- `code`: short official territory code shown to people (`28` = province of Madrid, `28079` = city of Madrid).
- `level`: 1 national, 20 autonomous community, 30 province, 70 island, 90 municipality,
  100 municipal district, 110 polling place.
- `child_levels`: the levels that can be requested as children of that scope (`children_level`
  in `elecciones29n_get_scope_results`, `level` in `elecciones29n_get_winners_map`).
- `is_constituency`: whether the scope is an electoral constituency (circunscripción) of that chamber.
- Polling station `code` (e.g. `2807903650A`): municipality, district, section and letter. It is
  not a `scope_id`; take it from `elecciones29n_get_polling_stations`.

### Phases (`phase` in the status)
- **0 — constitution of polling stations** (morning): how many polling stations opened.
- **1 — voter turnout updates** (14:00 and 18:00): participation so far, compared with 2023.
- **2 — vote count** (after polls close): votes, percentages and seats as they are counted. The
  first results are usually published from 21:00 peninsular time, when polls close in the Canary
  Islands. Before the count there are no vote counts: do not report party results.
- The website configuration can lag behind the data. From 20:00 on election day, while the
  configuration still announces phase 0 or 1, `elecciones29n_get_scope_results`,
  `elecciones29n_get_winners_map`, `elecciones29n_get_party_breakdown` and `elecciones29n_get_elected`
  also read the count data and return it only when the selected source shows positive current
  figures. Then `count_published` is `true` and `phase_note` explains the lag: report those figures
  as provisional count results, even though `phase` is still 1. With `count_published: false`, do
  not report party results.

### Provisional vs definitive data
Every number exists in two versions: `pro` (provisional count on election night) and `def`
(definitive count, published days later). By default (`data_source="auto"`) the tools use the
source the website marks as active. State which one you used (it is in `source.data_source`).

### Previous election
Comparisons refer to the previous general election (call `07-23`, 23 July 2023).
- The official baseline is the 2023 definitive count, as the website shows it: every baseline carries
  `baseline_source: "def"`, and the `delta_*` fields (and `change_vs_previous`) compare the selected
  source with it.
- Election-night figures leave out the vote of electors residing abroad (CERA), which only the
  definitive count adds. Compare tonight's provisional count with the 2023 provisional figures and
  the final count with the 2023 definitive ones; `count.cera_note` says so when the payload carries
  2023 night figures. Turnout baselines carry `provisional_turnout_pct` (2023 election night).
  Each Congreso party's `previous` carries `provisional_votes`, `provisional_votes_pct` and
  `provisional_seats` (2023 night count) and the derived `provisional_delta_votes`,
  `provisional_delta_votes_pct` and `provisional_delta_seats` (tonight minus 2023 provisional,
  computed by this server, not published by the website, only for `pro` once counting has started).
  For the Senado only seats are kept.
- When several 2023 candidacies map to one 29N candidacy their figures are summed (`codes` lists
  them); candidacies that do not run again have no deltas (`withdrawn_previous`).
- No official pairing of 2023 and 29N Senate candidacies exists: a Senado candidacy's `previous` is
  always `null`, which means not comparable, never a new candidacy. Its 2023 candidacies come in
  `previous_unpaired` (2023 seats, no deltas): do not call them withdrawn nor match them by name. The
  whole 2023 Senate count is `count.previous_call`, a separate table with `comparable: false` (seats
  per 2023 candidacy, votes and elected flag per 2023 candidate, with 2023 codes), as the website
  shows it: present it apart and compute no change per candidacy.
- A Senate candidate's `elected` is `null` until the selected source has started counting.

---

## Procedure if Information is Not Found

1. Do not invent data or search the web.
2. Retry the search with other spellings, the official name or the official territory code.
3. If the data is not published yet (e.g. the count has not started), say so and give the
   current phase from `elecciones29n_get_status`.
4. If it still cannot be found, answer literally: *I cannot find this information in the official
   29N results.*
