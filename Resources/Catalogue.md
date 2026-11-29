# Catalogue and reference

This page lists the chambers, election calls, phases, data sources, territory levels and example
identifiers that the seven tools use, plus a short glossary of the terms you will meet in the results.

**English** · [Spanish](Catalogue.es.md)

## Contents

- [Chambers](#chambers)
- [Election calls](#election-calls)
- [Phases](#phases)
- [Data sources](#data-sources)
- [Levels](#levels)
- [Example scope identifiers](#example-scope-identifiers)
- [Polling station codes](#polling-station-codes)
- [Official website routes](#official-website-routes)
- [API endpoints](#api-endpoints)
- [Glossary](#glossary)
- [Source](#source)

## Chambers

Pass the chamber as `chamber`. The default is `congreso`.

| Chamber | `chamber` | API `elec` | API `order` | Seats elected | Constituencies |
| --- | --- | ---: | ---: | ---: | --- |
| Congreso de los Diputados | `congreso` | 2 | 1 | 350 deputies | The 50 provinces, plus Ceuta and Melilla |
| Senado | `senado` | 3 | 2 | 208 senators | Provinces, islands or groups of islands, plus Ceuta and Melilla |

- Each chamber has its own territory tree: search with the same `chamber` that you then pass to the
  results tools.
- In the Senado, the islands are constituencies. `elecciones29n_get_winners_map` with
  `level="circunscripciones"` on España returns every Senate constituency.
- Senate results also list the individual candidates, with `elected=true` for the elected senators.
- Senate votes are cast per candidate (`count.votes_per_candidate: true`): the website gives each
  candidacy seats and 0 votes, so the tools return its `votes` and `votes_pct` (and vote deltas) as
  `null` and keep the seats; the votes are in `count.candidates`.
- The territory tree also contains an internal `TOTAL` election (`elec` 99); the tools do not expose it.

## Election calls

| Call | Election | Use |
| --- | --- | --- |
| `11-26` | General election of 29 November 2026 (29N) | Every current figure (`source.call`). |
| `07-23` | General election of 23 July 2023 | Comparisons: `previous` turnout, party and total figures. |

## Phases

`elecciones29n_get_status` returns the current `phase`. The server reads the data of that phase (day
data in phases 0 and 1, night data in phase 2), and its `next_step` hints tell the assistant not to
report party results before the count is published. The configuration can lag behind the data: from
20:00 on election day, while it still announces phase 0 or 1, `elecciones29n_get_scope_results` and
`elecciones29n_get_winners_map` also read the night data (through the same cache) and return the count
only when the selected source shows positive current figures (votes, or a counted share of polling
stations or census). Such results carry `count_published: true` and a `phase_note`; `phase` stays as
the configuration reports it. A night payload with zeros (and the 2023 data it always carries) is not
treated as a started count.

| `phase` | Label | When | What is published | API moment |
| ---: | --- | --- | --- | ---: |
| 0 | constitution of polling stations | Morning of election day | Polling stations constituted and suspended | 0 (day) |
| 1 | voter turnout updates | Updates at 14:00 and 18:00 | Turnout, compared with 2023 at the same time | 0 (day) |
| 2 | vote count (scrutiny) | After polls close (first results usually from 21:00 peninsular time, when polls close in the Canary Islands) | Votes, percentages, seats, candidates and winners | 1 (night) |

- Phases 0 and 1 are common to both chambers and are published under the Congreso. During the count
  (phase 2), `elecciones29n_get_scope_results` still reads constitution and turnout from that day
  snapshot, because the night data has no turnout and the Senado night data only carries zeros.
- `turnout_update` in the status is the number of the latest turnout update announced by the website
  configuration (`1` = 14:00, `2` = 18:00). It can lag behind the territory data: report
  `turnout.latest_published`.

## Data sources

Every figure exists in two versions. Choose one with `data_source`.

| `data_source` | Meaning |
| --- | --- |
| `auto` (default) | The source the official website marks as active (`active_data_source` in the status). |
| `pro` | Provisional count of election night. It is informative and can change. |
| `def` | Definitive count, published days later. |

The source used is always returned in `data_source` and in `source.data_source`. Previous-election
figures (the `07-23` baseline of totals, turnout and party comparisons) are always the definitive
count, as the official website shows them; current figures and their deltas use the selected source. Every baseline carries `baseline_source: "def"`; turnout baselines also carry `provisional_turnout_pct`, the 2023 election-night figure, which is the like-for-like comparison for tonight's provisional turnout (the definitive one includes voters abroad). When several 2023 candidacies map to one 29N candidacy their figures are summed (`codes` lists them); candidacies that do not run again have no deltas (`withdrawn_previous`). No official pairing of 2023 and 29N Senate candidacies exists: a Senado candidacy's `previous` is always `null` (not comparable, never a new candidacy), and its 2023 candidacies come in `previous_unpaired` (2023 seats, no deltas, not known to be withdrawn): do not match them by name. `count.previous_call` gives the whole 2023 Senate count as a separate table (`comparable: false`), as the website shows it. A row with code `9999` that no catalogued candidacy carries is ignored. A Senate candidate's `elected` is `null` until the selected source has started counting.

## Levels

Give a level as a number or as a name, in Spanish or English (accents and case are ignored).

| Level | Official name | Accepted names (examples) | Notes |
| ---: | --- | --- | --- |
| 1 | NACIONAL | `nacional`, `national`, `españa`, `country` | España only. |
| 20 | COMUNIDAD | `comunidad`, `comunidad autonoma`, `ccaa`, `region`, `autonomous community` | Autonomous communities. |
| 30 | PROVINCIA | `provincia`, `province` | Constituencies of the Congreso. |
| 70 | ISLA | `isla`, `island` | Islands; in the Senado, most of them are constituencies. |
| 90 | MUNICIPIO | `municipio`, `municipality`, `ayuntamiento`, `city`, `town` | |
| 100 | DISTRITO MUNICIPAL | `distrito`, `distrito municipal`, `district` | Districts of the larger municipalities. |
| 110 | LOCAL | `local`, `local electoral`, `polling place` | Polling places (buildings): input of `elecciones29n_get_polling_stations`. They hang from municipalities only (not from districts): list them with `elecciones29n_search_scopes` `parent_scope_id=<municipality scope_id>` and `level=110`; a municipality reports how many it has in `polling_places`. The website publishes no results and no page per polling place (`official_url` is `null`). |
| 150 | MESA | `mesa`, `polling station` | Individual polling stations: listed by code with `elecciones29n_get_polling_stations`, not searchable as scopes. |

- `child_levels` of a scope lists the levels you can request below it: `children_level` in
  `elecciones29n_get_scope_results` and `level` in `elecciones29n_get_winners_map`. Any other level is
  rejected with the list of valid ones. As on the official website, a level announced by the scope is
  kept only if its children hierarchy holds it (the province of Madrid announces `70` and `90` but only
  has municipalities, so it offers `90`).
- A scope with no `child_levels` cannot be broken down: search the smaller territories directly.
- For the Senado, `elecciones29n_get_winners_map` also accepts `circunscripciones` (`constituencies`),
  only on España, as the official website offers it.

## Example scope identifiers

`scope_id` is a 24-character hexadecimal identifier. Always take it from `elecciones29n_search_scopes`
(or from the `parents` and `children` of a previous result): never build it by hand. The identifiers
below were returned by the live website on 29 November 2026.

| Territory | `scope_id` | `code` | Level | `child_levels` |
| --- | --- | --- | --- | --- |
| España | `00000000000000000000000b` | `1` | 1 nacional | `20`, `30` |
| Comunidad de Madrid | `0000000000000000000004c4` | `12` | 20 comunidad | `30` |
| Madrid (province) | `000000000000000000000b0e` | `28` | 30 provincia | `90` |
| Madrid (municipality) | `0000000000000000002ad8b6` | `28079` | 90 municipio | none |
| C.C. Casa del Reloj-Nave de Terneras (polling place, Madrid) | `0000000000001989a8ff0c76` | `28079036501` | 110 local | none |

Searching `Madrid` returns the three Madrid scopes above (and other municipalities whose name contains *Madrid*); read
`level` and `parents` to choose the right one, or filter with `level`. To list the polling places of the city of Madrid, search with `parent_scope_id="0000000000000000002ad8b6"` and `level=110`.

## Polling station codes

`elecciones29n_get_polling_stations` returns the `code` of every polling station (*mesa*) of a polling
place; `elecciones29n_get_tally_sheet` takes it as `mesa_code`. The code is not a `scope_id`.

| Part | Digits | Example (`2807903650A`) |
| --- | --- | --- |
| Municipality | 5 | `28079` (Madrid) |
| District | 2 | `03` |
| Section | 3 | `650` |
| Letter | 1 (`A`-`Z`) | `A` |

The website shows the short `label` district-section-letter (`03-650-A`). The tally sheet PDF of a
polling station is served by the resource template
`elecciones29n://tally-sheet/{chamber}/{mesa_code}` (for example
`elecciones29n://tally-sheet/congreso/2807903650A`), only while the configuration reports
`scrutinyRecordsAvailable` (`scrutiny_records_available` in the status).

## Official website routes

Each result includes `official_url`, the page of the official website that shows the same data.

| Phase | Route | Example |
| ---: | --- | --- |
| 0 | `/mesas/{index}` | `https://resultados.29neleccionesgenerales.com/mesas` (España) |
| 1 | `/avances/{index}` | `https://resultados.29neleccionesgenerales.com/avances` (España) |
| 2 | `/escrutinio/{congreso\|senado}/{index}` | `https://resultados.29neleccionesgenerales.com/escrutinio/congreso` (España) |

`{index}` is the position of the territory in the website's territory tree; it is omitted for España.
These are routes of the website's single-page app: the server answers them with HTTP 404 and the app
shell, and the browser then renders the page.

## API endpoints

The server reads these public endpoints of the website (all `GET`, same origin). They are listed in
`source.api_endpoints` for transparency; they are not a documented public API.

| Endpoint | Used by |
| --- | --- |
| `/backend-difu/web/getConfig` | Every tool (phase, data source, versions). |
| `/backend-difu/nomenclator/getNomenclator` | Territory search and validation (cached). |
| `/backend-difu/nomenclator/getPartidosColorAgrup` | Candidacy names, acronyms and colors (cached). |
| `/backend-difu/scope/data/getScopeData/{scope_id}/{order}/{elec}/{moment}/0` | Results of one territory (day data in phases 0 and 1, night data in phase 2). During the count, the day copy (`/1/2/0/0`) also supplies constitution and turnout. Polling places (level 110) answer HTTP 403, day and night, also to the website itself: the website does not publish results per polling place. |
| `/backend-difu/scope/data/getScopeData/{scope_id}/{order}/{elec}/0/1/{level}` | Results plus child summaries in phases 0 and 1. |
| `/backend-difu/scope/data/getScopeDataTopPartidosGanadores/{scope_id}/{order}/{elec}/1/1/{level}` | Winners map, and results plus child summaries during the count (the route the website uses). |
| `/backend-difu/scope/data/getScopeDataCircunsTopPartidosGanadores/{scope_id}/{order}/{elec}/1/1` | Winners map of the Senate constituencies (España only). |
| `/backend-difu/scope/data/getScopesLocalMesa/{scope_id}/{elec}` | Polling stations of a polling place. *Inferred from the website code, not yet validated live* (HTTP 404 until published). |
| `/backend-difu/scope/data/getImagen/{mesa_code}/{elec}` | Tally sheet of a polling station (base64 document; PDF expected, JPEG/PNG/TIFF also accepted by signature). Takes the polling station **code**, not a `scope_id`. *Inferred from the website code, not yet validated live.* |

## Glossary

| Term | Meaning |
| --- | --- |
| **Scope** (*ámbito*) | A territory of the results: España, a community, a province, an island, a municipality, a district or a polling place. |
| **`scope_id`** | API identifier of a scope (24 hexadecimal characters). |
| **`code`** | Short official territory code (`28` province of Madrid, `28079` city of Madrid). |
| **Constituency** (*circunscripción*) | The territory that elects its own seats: provinces (and Ceuta and Melilla) for the Congreso; provinces, islands, Ceuta and Melilla for the Senado. See `is_constituency` and `constituency_relation`. |
| **Polling station** (*mesa*) | The table where votes are cast and counted. |
| **Polling place** (*local electoral*) | The building that hosts one or more polling stations (level 110). |
| **Constitution** (*constitución de mesas*) | The opening of the polling stations in the morning (phase 0). |
| **Turnout update** (*avance de participación*) | Turnout published during the day, at 14:00 and 18:00 (phase 1). |
| **Count** (*escrutinio*) | The counting of votes after polls close (phase 2; first results usually from 21:00 peninsular time). In `count`, `census_counted_pct` is the share of the census counted, the headline figure of the website ("Totalizado"), and `counted_pct` the share of polling stations counted (secondary; it runs ahead early in the night); children and winners map entries report `census_counted_pct` (and `polling_stations_counted_pct` when the map includes it). Day maps also give each child its `census` and `polling_stations`; night children are percentage-only (those fields are `null`): never average child percentages or turn them into absolute figures to rebuild a parent result. When a territory payload carries `showEscrutinio: false`, `website_shows_count` is `false` and `count_published` stays `false`: the official website does not display that count, so do not present it as published. |
| **Tally sheet** (*acta de escrutinio*) | The scanned record that each polling station signs after counting; served as a resource (PDF, or the image type reported in `mime_type`). |
| **Winner basis** (`winner_basis`) | `official` (marked by the website), `inferred_leader` (most seats, then votes), `tie` (the website marks a tie by seats, as it shows "Empate": `tied_by_seats` of 2 or more, or the winner marker `0` with the two best candidacies level in seats; also when the two best rows are equal in seats and votes), `no_party_data` (counting started, no candidacy rows yet) or `not_started`. Children summaries report the same decision as `leader_basis`. |
| **Withdrawn candidacy** (`withdrawn_previous`) | A 2023 candidacy with no counterpart running in 29N (the API marks it with code `00`), when the payload pairs current candidacies with 2023 (Congreso). |
| **Unpaired 2023 candidacy** (`previous_unpaired`) | A 2023 candidacy of a payload that pairs none with 29N (Senado): 2023 seats only, not known to be withdrawn. Kept for compatibility; `previous_call` is the full table. |
| **Previous call table** (`previous_call`) | Senado only: the whole 2023 count of the territory as its own table, as the website shows it (`comparable: false`, never paired with 29N): `candidacies` (2023 codes and seats), `candidates` (votes and `elected` of 2023) and `seats_at_stake`. |
| **Last seat** (`last_seat`) | Duel for the last seat of a Congreso province: the `holder`, the closest `challenger`, the votes (`challenger_votes_short`) and points (`challenger_pct_short`) it lacks and the website rating of that margin (`margin_level`, from `ajuste`: 0 `very_tight`, 1 `tight`, 2 `comfortable`). It is in `count.last_seat` and, once counted, in each night child and winners map entry. |
| **Children 2023 turnout** (`previous_turnout_pct`) | The 2023 turnout a child is compared with: on day maps the one at the same time of day; on night maps the final 2023 turnout (definitive, with voters abroad), with `previous_provisional_turnout_pct` (2023 election night) and the website change `delta_turnout_pct`. |
| **Seats at stake** (*cargos*) | Seats elected in a constituency (`seats_at_stake`). |
| **Candidacy** (*candidatura*) | A party, federation or coalition on the ballot, with its `code`, `acronym` (*siglas*), `name` and `color`. |
| **Group** (*agrupación*) | Code that joins candidacies running under different names in different territories. |
| **Call** (*convocatoria*) | Election identifier in `MM-YY` form: `11-26` for 29N, `07-23` for 2023. |
| **`pro` / `def`** | Provisional (election night) or definitive figures. |

## Source

Official data: [Ministerio del Interior, 29N general election results](https://resultados.29neleccionesgenerales.com).
This project is not affiliated with the Ministerio del Interior.
