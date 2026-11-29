# Catalogue and reference

This page lists the chambers, election calls, phases, data sources, territory levels and example
identifiers that the five tools use, plus a short glossary of the terms you will meet in the results.

**English** · [Spanish](Catalogue.es.md)

## Contents

- [Chambers](#chambers)
- [Election calls](#election-calls)
- [Phases](#phases)
- [Data sources](#data-sources)
- [Levels](#levels)
- [Example scope identifiers](#example-scope-identifiers)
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
- The territory tree also contains an internal `TOTAL` election (`elec` 99); the tools do not expose it.

## Election calls

| Call | Election | Use |
| --- | --- | --- |
| `11-26` | General election of 29 November 2026 (29N) | Every current figure (`source.call`). |
| `07-23` | General election of 23 July 2023 | Comparisons: `previous` turnout, party and total figures. |

## Phases

`elecciones29n_get_status` returns the current `phase`. The server reads the data of that phase (day
data in phases 0 and 1, night data in phase 2), and its `next_step` hints tell the assistant not to
report party results before phase 2.

| `phase` | Label | When | What is published | API moment |
| ---: | --- | --- | --- | ---: |
| 0 | constitution of polling stations | Morning of election day | Polling stations constituted and suspended | 0 (day) |
| 1 | voter turnout updates | Updates at 14:00 and 18:00 | Turnout, compared with 2023 at the same time | 0 (day) |
| 2 | vote count (scrutiny) | From 20:00, when polls close | Votes, percentages, seats, candidates and winners | 1 (night) |

- Phases 0 and 1 are common to both chambers and are published under the Congreso.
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

The source used is always returned in `data_source` and in `source.data_source`.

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
| 110 | LOCAL | `local`, `local electoral`, `polling place` | Polling places (buildings). |
| 150 | MESA | `mesa`, `polling station` | Individual polling stations: not exposed. |

- `child_levels` of a scope lists the levels you can request below it: `children_level` in
  `elecciones29n_get_scope_results` and `level` in `elecciones29n_get_winners_map`. Any other level is
  rejected with the list of valid ones.
- A scope with no `child_levels` cannot be broken down: search the smaller territories directly.
- For the Senado, `elecciones29n_get_winners_map` also accepts `circunscripciones` (`constituencies`).

## Example scope identifiers

`scope_id` is a 24-character hexadecimal identifier. Always take it from `elecciones29n_search_scopes`
(or from the `parents` and `children` of a previous result): never build it by hand. The identifiers
below were returned by the live website on 29 November 2026.

| Territory | `scope_id` | `code` | Level | `child_levels` |
| --- | --- | --- | --- | --- |
| España | `00000000000000000000000b` | `1` | 1 nacional | `20`, `30` |
| Comunidad de Madrid | `0000000000000000000004c4` | `12` | 20 comunidad | `30` |
| Madrid (province) | `000000000000000000000b0e` | `28` | 30 provincia | `70`, `90` (use `90` for municipalities) |
| Madrid (municipality) | `0000000000000000002ad8b6` | `28079` | 90 municipio | none |

Searching `Madrid` returns the three Madrid scopes above (and other municipalities whose name contains *Madrid*); read
`level` and `parents` to choose the right one, or filter with `level`.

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
| `/backend-difu/scope/data/getScopeData/{scope_id}/{order}/{elec}/{moment}/0` | Results of one territory. |
| `/backend-difu/scope/data/getScopeData/{scope_id}/{order}/{elec}/{moment}/1/{level}` | Results plus child summaries. |
| `/backend-difu/scope/data/getScopeDataTopPartidosGanadores/{scope_id}/{order}/{elec}/1/1/{level}` | Winners map. |
| `/backend-difu/scope/data/getScopeDataCircunsTopPartidosGanadores/{scope_id}/{order}/{elec}/1/1` | Winners map of the Senate constituencies. |

## Glossary

| Term | Meaning |
| --- | --- |
| **Scope** (*ámbito*) | A territory of the results: España, a community, a province, an island, a municipality, a district or a polling place. |
| **`scope_id`** | API identifier of a scope (24 hexadecimal characters). |
| **`code`** | Short official territory code of the territory (`28` province of Madrid, `28079` city of Madrid). |
| **Constituency** (*circunscripción*) | The territory that elects its own seats: provinces (and Ceuta and Melilla) for the Congreso; provinces, islands, Ceuta and Melilla for the Senado. See `is_constituency` and `constituency_relation`. |
| **Polling station** (*mesa*) | The table where votes are cast and counted. |
| **Polling place** (*local electoral*) | The building that hosts one or more polling stations (level 110). |
| **Constitution** (*constitución de mesas*) | The opening of the polling stations in the morning (phase 0). |
| **Turnout update** (*avance de participación*) | Turnout published during the day, at 14:00 and 18:00 (phase 1). |
| **Count** (*escrutinio*) | The counting of votes from 20:00 (phase 2). `counted_pct` is the share of polling stations counted. |
| **Seats at stake** (*cargos*) | Seats elected in a constituency (`seats_at_stake`). |
| **Candidacy** (*candidatura*) | A party, federation or coalition on the ballot, with its `code`, `acronym` (*siglas*), `name` and `color`. |
| **Group** (*agrupación*) | Code that joins candidacies running under different names in different territories. |
| **Call** (*convocatoria*) | Election identifier in `MM-YY` form: `11-26` for 29N, `07-23` for 2023. |
| **`pro` / `def`** | Provisional (election night) or definitive figures. |

## Source

Official data: [Ministerio del Interior, 29N general election results](https://resultados.29neleccionesgenerales.com).
This project is not affiliated with the Ministerio del Interior.
