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

1. **`elecciones29n_get_status`** — call it first. It tells you the current **phase**, the latest
   turnout update, whether the provisional (`pro`) or definitive (`def`) data source is active,
   and any official alert.
2. **`elecciones29n_search_scopes`** — find the territory the user asks about (country, region,
   province, island, municipality, municipal district...) by name or official territory code. Pass several
   spellings in one call (`["Madrid", "Comunidad de Madrid"]`). Use the returned `scope_id`.
3. **`elecciones29n_get_scope_results`** — results for one `scope_id`: constitution of polling
   stations, turnout updates (with the 2023 comparison), and — once counting has started —
   vote totals, parties (votes, %, seats, change vs 2023) and, for the Senado, candidates.
   Use `children_level` (one of the scope's `child_levels`) to also get a compact summary of
   every child territory.
4. **`elecciones29n_get_winners_map`** — the winning party (and its seats) of every child
   territory of a scope: e.g. the winner in each province of Spain. For the Senado, pass
   `level="circunscripciones"` to get every Senate constituency.
5. **`elecciones29n_list_parties`** — candidacies of the 29N call (name, acronym, color), useful to
   resolve acronyms or check how a party is named.

---

## Key Concepts

### Chambers
- `congreso` (default): 350 deputies elected by province (plus Ceuta and Melilla).
- `senado`: senators elected by province or island; results include individual candidates.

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

### Phases (`phase` in the status)
- **0 — constitution of polling stations** (morning): how many polling stations opened.
- **1 — voter turnout updates** (14:00 and 18:00): participation so far, compared with 2023.
- **2 — vote count** (from 20:00): votes, percentages and seats as they are counted.
  Before phase 2 there are no vote counts: do not report party results.

### Provisional vs definitive data
Every number exists in two versions: `pro` (provisional count on election night) and `def`
(definitive count, published days later). By default (`data_source="auto"`) the tools use the
source the website marks as active. State which one you used (it is in `source.data_source`).

### Previous election
Comparisons refer to the previous general election (call `07-23`, 23 July 2023).

---

## Data Source and Attribution (MANDATORY)

Every result contains a `source` object. Always tell the user:
- that the figures come from the Ministerio del Interior results website,
- the `official_url` of the territory view,
- the data source used (`pro` provisional / `def` definitive) and the phase,
- the time the data was fetched (`fetched_at`) when the count is still in progress.

Every result also contains `next_step`: read it, it tells you what to do next.

---

## Procedure if Information is Not Found

1. Do not invent data or search the web.
2. Retry the search with other spellings, the official name or the official territory code.
3. If the data is not published yet (e.g. the count has not started), say so and give the
   current phase from `elecciones29n_get_status`.
4. If it still cannot be found, answer literally: *I cannot find this information in the official
   29N results.*
