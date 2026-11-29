# elecciones29n MCP — User Guide

Tools to query the official results of Spain's general election of **29 November 2026 (29N)**
for the **Congreso de los Diputados** and the **Senado**, as published by the Ministerio del
Interior on its results website `https://resultados.29neleccionesgenerales.com`.

## Exclusive Data Source Policy

- Always use these tools for any 29N figure: turnout, polling stations, votes, percentages, seats,
  elected senators, winners by territory.
- **Never invent, estimate, extrapolate or "complete" numbers.** Report only values returned by
  the tools. If a value is missing, say it is not published yet.
- Never present figures from memory, web search or other servers as official 29N results.
- If the tools fail, report the actual limitation (the error message tells you what to do next).

---

## Query Flow

The server is **stateless**: chain the tools by passing the `scope_id` values they return.

1. **`elecciones29n_get_status`** — call it first. It tells you the current **phase**, whether the
   provisional (`pro`) or definitive (`def`) data source is active, whether tally sheets are
   published, and any official alert. Its `turnout_update` number is only indicative (it can lag
   behind the data): report the turnout of `turnout.latest_published` from step 3.
2. **`elecciones29n_search_scopes`** — find the territory the user asks about (country, region,
   province, island, municipality, municipal district, polling place with `level=110`...) by name
   or official territory code. Pass several spellings in one call (`["Madrid", "Comunidad de
   Madrid"]`). Use the returned `scope_id`. Polling places hang from municipalities only (not from
   municipal districts): a municipality reports `polling_places`, and `parent_scope_id=<its scope_id>`
   with `level=110` (queries optional) lists them.
3. **`elecciones29n_get_scope_results`** — results for one `scope_id`: constitution of polling
   stations, turnout updates (with the 2023 comparison), and — once counting has started —
   vote totals, parties (votes, %, seats, change vs 2023) and, for the Senado, candidates.
   Senado votes are cast per candidate (`count.votes_per_candidate: true`): its `count.parties`
   carry seats only (votes, percentages and vote deltas are `null`, never 0), so report votes from
   `count.candidates`; Senado winners and children leaders also carry seats without votes.
   Give `count.census_counted_pct` (share of the census counted, the website "Totalizado") as the
   headline percentage counted; `count.counted_pct` (share of polling stations) is secondary.
   In Congreso provinces `count.last_seat` gives the duel for the last seat: `holder`, the closest
   `challenger`, the votes and points it lacks (`challenger_votes_short`, `challenger_pct_short`) and
   the website rating of that margin (`margin_level`: `very_tight`, `tight` or `comfortable`);
   it is `null` where the website does not publish it. Night children and winners map entries of
   Congreso provinces carry the same `last_seat` once counted, so one call answers "where is the
   last seat closest". The website does not publish results per
   polling place (level 110): the tool answers with an error (HTTP 403, not a User-Agent problem);
   use `elecciones29n_get_polling_stations`, the tally sheets and the municipality results instead.
   Use `children_level` (one of the scope's `child_levels`) to also get a compact summary of
   every child territory. During the count, constitution and turnout come from the election-day
   snapshot. Each child also gives the 2023 turnout to compare with: `previous_turnout_pct` (the
   same time of day on day maps; at night the final 2023 turnout, definitive, with voters abroad),
   `previous_provisional_turnout_pct` (2023 election night, the like-for-like comparison tonight)
   and `delta_turnout_pct` (the website change against `previous_turnout_pct`). Day maps also give each child its `census` and `polling_stations`; night children are percentage-only (those fields are `null`): never average child percentages or turn them into absolute figures to rebuild a parent result. When a territory payload carries `showEscrutinio: false`, `website_shows_count` is `false` and `count_published` stays `false`: the official website does not display that count, so do not present it as published.
4. **`elecciones29n_get_winners_map`** — the winning party (and its seats) of every child
   territory of a scope: e.g. the winner in each province of Spain. For the Senado, pass
   `level="circunscripciones"` on España to get every Senate constituency. Read `winner_basis`:
   `official` (marked by the website), `inferred_leader` (only leading so far), `tie` (the website marks a tie by seats, as it shows "Empate": `tied_by_seats` of 2 or more, or the winner marker `0` with the two best candidacies level in seats; also when the two best rows are equal in seats and votes), `no_party_data` (counting started but no candidacy figures yet) or
   `not_started`; say which one applies. Report no winner for `tie`, `no_party_data` and
   `not_started`. Children summaries use the same decision in `leader_basis`.
5. **`elecciones29n_list_parties`** — candidacies of the 29N call (name, acronym, color), useful to
   resolve acronyms or check how a party is named.
6. **`elecciones29n_get_polling_stations`** — the polling stations (mesas) of one polling place
   (level 110): their `code`, short `label` and whether each one has been counted.
7. **`elecciones29n_get_tally_sheet`** — the tally sheet (acta) of one polling station, by its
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
  configuration still announces phase 0 or 1, `elecciones29n_get_scope_results` and
  `elecciones29n_get_winners_map` also read the count data and return it only when the selected
  source shows positive current figures. Then `count_published` is `true` and `phase_note`
  explains the lag: report those figures as provisional count results, even though `phase` is
  still 1. With `count_published: false`, do not report party results.

### Provisional vs definitive data
Every number exists in two versions: `pro` (provisional count on election night) and `def`
(definitive count, published days later). By default (`data_source="auto"`) the tools use the
source the website marks as active. State which one you used (it is in `source.data_source`).

### Previous election
Comparisons refer to the previous general election (call `07-23`, 23 July 2023). The 2023
baseline is always the definitive count; the current figures and the deltas use the selected
source. Every baseline carries `baseline_source: "def"`; turnout baselines also carry `provisional_turnout_pct`, the 2023 election-night figure, which is the like-for-like comparison for tonight's provisional turnout (the definitive one includes voters abroad). When several 2023 candidacies map to one 29N candidacy their figures are summed (`codes` lists them); candidacies that do not run again have no deltas (`withdrawn_previous`). No official pairing of 2023 and 29N Senate candidacies exists: a Senado candidacy's `previous` is always `null`, which means not comparable, never a new candidacy. Its 2023 candidacies come in `previous_unpaired` (2023 seats, no deltas): do not call them withdrawn nor match them by name. The whole 2023 Senate count is `count.previous_call`, a separate table with `comparable: false` (seats per 2023 candidacy, votes and elected flag per 2023 candidate, with 2023 codes), as the website shows it: present it apart and compute no change per candidacy. A Senate candidate's `elected` is `null` until the selected source has started counting.

---

## Data Source and Attribution (MANDATORY)

Every result contains a `source` object. Always tell the user:
- that the figures come from the Ministerio del Interior results website,
- the `official_url` of the territory view (polling places have none: their source page is the
  municipality's),
- the data source used (`pro` provisional / `def` definitive) and the phase,
- the time the data was retrieved from the website (`fetched_at`) when the count is still in progress.

Every result also contains `next_step`: read it, it tells you what to do next.

---

## Procedure if Information is Not Found

1. Do not invent data or search the web.
2. Retry the search with other spellings, the official name or the official territory code.
3. If the data is not published yet (e.g. the count has not started), say so and give the
   current phase from `elecciones29n_get_status`.
4. If it still cannot be found, answer literally: *I cannot find this information in the official
   29N results.*
