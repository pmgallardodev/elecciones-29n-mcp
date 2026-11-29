# Catálogo y referencia

Esta página recoge las cámaras, convocatorias, fases, orígenes de datos, niveles territoriales e
identificadores de ejemplo que usan las cinco herramientas, junto con un breve glosario de los términos
que aparecen en los resultados.

[Inglés](Catalogue.md) · **Español**

## Contenido

- [Cámaras](#cámaras)
- [Convocatorias](#convocatorias)
- [Fases](#fases)
- [Orígenes de datos](#orígenes-de-datos)
- [Niveles](#niveles)
- [Identificadores de ámbito de ejemplo](#identificadores-de-ámbito-de-ejemplo)
- [Rutas de la web oficial](#rutas-de-la-web-oficial)
- [Endpoints de la API](#endpoints-de-la-api)
- [Glosario](#glosario)
- [Fuente](#fuente)

## Cámaras

La cámara se indica con `chamber`. El valor por defecto es `congreso`.

| Cámara | `chamber` | `elec` en la API | `order` en la API | Escaños elegidos | Circunscripciones |
| --- | --- | ---: | ---: | ---: | --- |
| Congreso de los Diputados | `congreso` | 2 | 1 | 350 diputados | Las 50 provincias, más Ceuta y Melilla |
| Senado | `senado` | 3 | 2 | 208 senadores | Provincias, islas o agrupaciones de islas, más Ceuta y Melilla |

- Cada cámara tiene su propio árbol de territorios: la búsqueda debe hacerse con el mismo `chamber`
  que después se pasa a las herramientas de resultados.
- En el Senado, las islas son circunscripciones. `elecciones29n_get_winners_map` con
  `level="circunscripciones"` sobre España devuelve todas las circunscripciones del Senado.
- Los resultados del Senado incluyen además a cada candidato, con `elected=true` para los senadores
  elegidos.
- El árbol de territorios contiene también una elección interna `TOTAL` (`elec` 99); las herramientas
  no la exponen.

## Convocatorias

| Convocatoria | Elección | Uso |
| --- | --- | --- |
| `11-26` | Elecciones generales del 29 de noviembre de 2026 (29N) | Todas las cifras actuales (`source.call`). |
| `07-23` | Elecciones generales del 23 de julio de 2023 | Comparaciones: cifras `previous` de participación, candidaturas y totales. |

## Fases

`elecciones29n_get_status` devuelve la `phase` actual. El servidor lee los datos de esa fase (datos de
la jornada en las fases 0 y 1, datos de la noche en la fase 2), y sus indicaciones `next_step` piden al
asistente que no informe de resultados por candidatura antes de la fase 2.

| `phase` | `phase_label` | Cuándo | Qué se publica | Momento en la API |
| ---: | --- | --- | --- | ---: |
| 0 | constitution of polling stations | Mañana de la jornada electoral | Mesas constituidas y suspendidas | 0 (jornada) |
| 1 | voter turnout updates | Avances a las 14:00 y a las 18:00 | Participación, comparada con la de 2023 a la misma hora | 0 (jornada) |
| 2 | vote count (scrutiny) | Desde las 20:00, al cierre de las urnas | Votos, porcentajes, escaños, candidatos y ganadores | 1 (noche) |

- Las fases 0 y 1 son comunes a ambas cámaras y se publican bajo el Congreso.
- `turnout_update` en el estado es el número del último avance que anuncia la configuración de la web
  (`1` = 14:00, `2` = 18:00). Puede ir por detrás de los datos del territorio: el avance que debe
  comunicarse es `turnout.latest_published`.

## Orígenes de datos

Cada cifra existe en dos versiones. Se elige con `data_source`.

| `data_source` | Significado |
| --- | --- |
| `auto` (por defecto) | El origen que la web oficial marca como activo (`active_data_source` en el estado). |
| `pro` | Escrutinio provisional de la noche electoral. Es informativo y puede cambiar. |
| `def` | Escrutinio definitivo, publicado días después. |

El origen utilizado se devuelve siempre en `data_source` y en `source.data_source`.

## Niveles

Un nivel se indica con un número o con un nombre, en español o en inglés (sin distinguir tildes ni
mayúsculas).

| Nivel | Nombre oficial | Nombres aceptados (ejemplos) | Notas |
| ---: | --- | --- | --- |
| 1 | NACIONAL | `nacional`, `national`, `españa`, `country` | Solo España. |
| 20 | COMUNIDAD | `comunidad`, `comunidad autonoma`, `ccaa`, `region`, `autonomous community` | Comunidades autónomas. |
| 30 | PROVINCIA | `provincia`, `province` | Circunscripciones del Congreso. |
| 70 | ISLA | `isla`, `island` | Islas; en el Senado, la mayoría son circunscripciones. |
| 90 | MUNICIPIO | `municipio`, `municipality`, `ayuntamiento`, `city`, `town` | |
| 100 | DISTRITO MUNICIPAL | `distrito`, `distrito municipal`, `district` | Distritos de los municipios más grandes. |
| 110 | LOCAL | `local`, `local electoral`, `polling place` | Locales electorales (edificios). |
| 150 | MESA | `mesa`, `polling station` | Mesas electorales individuales: no disponibles. |

- `child_levels` de un ámbito enumera los niveles que pueden pedirse por debajo de él: `children_level`
  en `elecciones29n_get_scope_results` y `level` en `elecciones29n_get_winners_map`. Cualquier otro
  nivel se rechaza con la lista de niveles válidos.
- Un ámbito sin `child_levels` no puede desglosarse: los territorios más pequeños se buscan
  directamente.
- Para el Senado, `elecciones29n_get_winners_map` acepta también `circunscripciones` (`constituencies`).

## Identificadores de ámbito de ejemplo

`scope_id` es un identificador hexadecimal de 24 caracteres. Debe tomarse siempre de
`elecciones29n_search_scopes` (o de los `parents` y `children` de un resultado anterior): nunca se
construye a mano. Los identificadores siguientes los devolvió la web en directo el 29 de noviembre de
2026.

| Territorio | `scope_id` | `code` | Nivel | `child_levels` |
| --- | --- | --- | --- | --- |
| España | `00000000000000000000000b` | `1` | 1 nacional | `20`, `30` |
| Comunidad de Madrid | `0000000000000000000004c4` | `12` | 20 comunidad | `30` |
| Madrid (provincia) | `000000000000000000000b0e` | `28` | 30 provincia | `70`, `90` (`90` para los municipios) |
| Madrid (municipio) | `0000000000000000002ad8b6` | `28079` | 90 municipio | ninguno |

Una búsqueda de `Madrid` devuelve los tres ámbitos de Madrid anteriores (y otros municipios cuyo nombre
contiene *Madrid*); `level` y `parents` permiten elegir el correcto, o bien puede filtrarse con `level`.

## Rutas de la web oficial

Cada resultado incluye `official_url`, la página de la web oficial que muestra los mismos datos.

| Fase | Ruta | Ejemplo |
| ---: | --- | --- |
| 0 | `/mesas/{índice}` | `https://resultados.29neleccionesgenerales.com/mesas` (España) |
| 1 | `/avances/{índice}` | `https://resultados.29neleccionesgenerales.com/avances` (España) |
| 2 | `/escrutinio/{congreso\|senado}/{índice}` | `https://resultados.29neleccionesgenerales.com/escrutinio/congreso` (España) |

`{índice}` es la posición del territorio en el árbol de territorios de la web; se omite para España.
Son rutas de la aplicación de página única de la web: el servidor responde con HTTP 404 y la estructura
de la aplicación, y el navegador muestra después la página.

## Endpoints de la API

El servidor lee estos endpoints públicos de la web (todos `GET`, mismo origen). Se enumeran en
`source.api_endpoints` por transparencia; no constituyen una API pública documentada.

| Endpoint | Usado por |
| --- | --- |
| `/backend-difu/web/getConfig` | Todas las herramientas (fase, origen de datos, versiones). |
| `/backend-difu/nomenclator/getNomenclator` | Búsqueda y validación de territorios (en caché). |
| `/backend-difu/nomenclator/getPartidosColorAgrup` | Nombres, siglas y colores de las candidaturas (en caché). |
| `/backend-difu/scope/data/getScopeData/{scope_id}/{order}/{elec}/{momento}/0` | Resultados de un territorio. |
| `/backend-difu/scope/data/getScopeData/{scope_id}/{order}/{elec}/{momento}/1/{nivel}` | Resultados y resúmenes de los territorios hijos. |
| `/backend-difu/scope/data/getScopeDataTopPartidosGanadores/{scope_id}/{order}/{elec}/1/1/{nivel}` | Mapa de ganadores. |
| `/backend-difu/scope/data/getScopeDataCircunsTopPartidosGanadores/{scope_id}/{order}/{elec}/1/1` | Mapa de ganadores de las circunscripciones del Senado. |

## Glosario

| Término | Significado |
| --- | --- |
| **Ámbito** (*scope*) | Un territorio de los resultados: España, una comunidad, una provincia, una isla, un municipio, un distrito o un local electoral. |
| **`scope_id`** | Identificador del ámbito en la API (24 caracteres hexadecimales). |
| **`code`** | Código oficial corto del territorio (`28` provincia de Madrid, `28079` ciudad de Madrid). |
| **Circunscripción** (*constituency*) | El territorio que elige sus propios escaños: las provincias (y Ceuta y Melilla) en el Congreso; provincias, islas, Ceuta y Melilla en el Senado. Véanse `is_constituency` y `constituency_relation`. |
| **Mesa electoral** (*polling station*) | La mesa en la que se vota y se cuentan los votos. |
| **Local electoral** (*polling place*) | El edificio que alberga una o varias mesas (nivel 110). |
| **Constitución de mesas** (*constitution*) | La apertura de las mesas por la mañana (fase 0). |
| **Avance de participación** (*turnout update*) | La participación publicada durante la jornada, a las 14:00 y a las 18:00 (fase 1). |
| **Escrutinio** (*count*) | El recuento de votos desde las 20:00 (fase 2). `counted_pct` es el porcentaje de mesas escrutadas. |
| **Cargos** (*seats at stake*) | Escaños que se eligen en una circunscripción (`seats_at_stake`). |
| **Candidatura** (*candidacy*) | Un partido, federación o coalición que concurre, con su `code`, `acronym` (siglas), `name` y `color`. |
| **Agrupación** (*group*) | Código que une candidaturas que concurren con nombres distintos en distintos territorios. |
| **Convocatoria** (*call*) | Identificador de la elección con el formato `MM-AA`: `11-26` para el 29N, `07-23` para 2023. |
| **`pro` / `def`** | Cifras provisionales (noche electoral) o definitivas. |

## Fuente

Datos oficiales: [Ministerio del Interior, resultados de las elecciones generales del 29N](https://resultados.29neleccionesgenerales.com).
Este proyecto no está vinculado al Ministerio del Interior.
