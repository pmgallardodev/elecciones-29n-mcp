# Catálogo y referencia

Esta página recoge las cámaras, convocatorias, fases, orígenes de datos, niveles territoriales e
identificadores de ejemplo que usan las nueve herramientas, cómo ordenar y filtrar los territorios hijos,
junto con un breve glosario de los términos que aparecen en los resultados.

[Inglés](Catalogue.md) · **Español**

## Contenido

- [Cámaras](#cámaras)
- [Convocatorias](#convocatorias)
- [Fases](#fases)
- [Orígenes de datos](#orígenes-de-datos)
- [Niveles](#niveles)
- [Ordenación y seguimiento de una candidatura](#ordenación-y-seguimiento-de-una-candidatura)
- [Electos](#electos)
- [Descargas oficiales](#descargas-oficiales)
- [Identificadores de ámbito de ejemplo](#identificadores-de-ámbito-de-ejemplo)
- [Códigos de mesa](#códigos-de-mesa)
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
- En el Senado se vota a cada candidato (`count.votes_per_candidate: true`): la web da a cada
  candidatura escaños y 0 votos, así que las herramientas devuelven sus `votes` y `votes_pct` (y las
  diferencias de votos) como `null` y conservan los escaños; los votos están en `count.candidates`.
- `elecciones29n_get_party_breakdown` solo admite el Congreso (en el Senado se vota a cada candidato), y
  `elecciones29n_get_elected` solo da nombres en el Senado: la web nunca publica los nombres de los
  diputados electos (véase [Electos](#electos)).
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
asistente que no informe de resultados por candidatura antes de que se publique el escrutinio. La
configuración puede ir por detrás de los datos: desde las 20:00 del día de la elección, mientras siga
anunciando la fase 0 o 1, `elecciones29n_get_scope_results`, `elecciones29n_get_winners_map`,
`elecciones29n_get_party_breakdown` y `elecciones29n_get_elected` también leen los datos de la noche (con la misma caché) y solo devuelven el escrutinio cuando la fuente
seleccionada muestra cifras actuales positivas (votos, o un porcentaje escrutado de mesas o de censo).
Esos resultados llevan `count_published: true` y una `phase_note`; `phase` se mantiene tal como la
anuncia la configuración. Unos datos de la noche a cero (con los datos de 2023 que siempre incluyen) no
se consideran un escrutinio iniciado.

| `phase` | `phase_label` | Cuándo | Qué se publica | Momento en la API |
| ---: | --- | --- | --- | ---: |
| 0 | constitution of polling stations | Mañana de la jornada electoral | Mesas constituidas y suspendidas | 0 (jornada) |
| 1 | voter turnout updates | Avances a las 14:00 y a las 18:00 | Participación, comparada con la de 2023 a la misma hora | 0 (jornada) |
| 2 | vote count (scrutiny) | Tras el cierre de las urnas (los primeros resultados suelen llegar desde las 21:00 hora peninsular, al cerrar en Canarias) | Votos, porcentajes, escaños, candidatos y ganadores | 1 (noche) |

- Las fases 0 y 1 son comunes a ambas cámaras y se publican bajo el Congreso. Durante el escrutinio
  (fase 2), `elecciones29n_get_scope_results` sigue leyendo la constitución y la participación de esos
  datos de la jornada, porque los datos de la noche no tienen participación y los del Senado solo
  contienen ceros.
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

El origen utilizado se devuelve siempre en `data_source` y en `source.data_source`. Las cifras de la
elección anterior (la referencia `07-23` de totales, participación y comparación por candidatura) son
siempre el escrutinio definitivo, como las muestra la web oficial; las cifras actuales y sus diferencias
usan el origen elegido. Cada referencia lleva `baseline_source: "def"`; las de participación incluyen también
`provisional_turnout_pct`, la cifra de la noche electoral de 2023, que es la comparable con la
participación provisional de esta noche (la definitiva incluye el voto exterior). Cuando varias
candidaturas de 2023 corresponden a una del 29N, sus cifras se suman (`codes` las enumera); las
candidaturas que no vuelven a presentarse no tienen diferencias (`withdrawn_previous`). No existe un
emparejamiento oficial entre las candidaturas del Senado de 2023 y las del 29N: el `previous` de una
candidatura del Senado es siempre `null` (no comparable, nunca una candidatura nueva), y sus candidaturas de
2023 aparecen en `previous_unpaired` (escaños de 2023, sin diferencias y sin constancia de que se hayan
retirado): no deben emparejarse por nombre. `count.previous_call` da todo el escrutinio del Senado de 2023
como una tabla aparte (`comparable: false`), como la muestra la web. Se ignora la fila con código `9999` que no corresponde a
ninguna candidatura del catálogo. El campo `elected` de un candidato al
Senado es `null` hasta que el origen elegido haya empezado a escrutar.

### Comparación con 2023

Las cifras de la noche electoral no incluyen el voto de los electores residentes en el extranjero (CERA),
que solo se suma en el escrutinio definitivo. Deben compararse cifras equivalentes; `count.cera_note` lo
indica cuando los datos incluyen las cifras de la noche de 2023.

| Comparar | Con | Campos |
| --- | --- | --- |
| El escrutinio provisional de esta noche (`pro`) | El escrutinio de la noche electoral de 2023 | `provisional_turnout_pct`; por candidatura del Congreso, `previous.provisional_votes`, `provisional_votes_pct`, `provisional_seats` y los derivados `provisional_delta_votes`, `provisional_delta_votes_pct`, `provisional_delta_seats` |
| El escrutinio definitivo (`def`) | El escrutinio definitivo de 2023 | `votes`, `votes_pct`, `seats`, `turnout_pct`, `delta_*` y `change_vs_previous` (la referencia que muestra siempre la web) |

- Los campos `provisional_delta_*` los calcula este servidor (cifra actual menos la provisional de
  2023); no los publica la web, y solo se rellenan con `pro` una vez iniciado el escrutinio.
- Los campos oficiales `delta_*` no cambian: comparan con el escrutinio definitivo de 2023 y coinciden
  con la web.
- Senado: solo se conservan los escaños, porque se vota a cada candidato.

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
| 110 | LOCAL | `local`, `local electoral`, `polling place` | Locales electorales (edificios): entrada de `elecciones29n_get_polling_stations`. Dependen solo de los municipios (no de los distritos): se listan con `elecciones29n_search_scopes`, `parent_scope_id=<scope_id del municipio>` y `level=110`; un municipio indica cuántos tiene en `polling_places`. La web no publica resultados ni página por local electoral (`official_url` es `null`). |
| 150 | MESA | `mesa`, `polling station` | Mesas electorales individuales: se enumeran por código con `elecciones29n_get_polling_stations`; no se buscan como ámbitos. |

- `child_levels` de un ámbito enumera los niveles que pueden pedirse por debajo de él: `children_level`
  en `elecciones29n_get_scope_results` y `level` en `elecciones29n_get_winners_map`. Cualquier otro
  nivel se rechaza con la lista de niveles válidos. Como en la web oficial, un nivel anunciado por el
  ámbito solo se conserva si su jerarquía de hijos lo contiene (la provincia de Madrid anuncia `70` y
  `90`, pero solo tiene municipios, así que ofrece `90`).
- Un ámbito sin `child_levels` no puede desglosarse: los territorios más pequeños se buscan
  directamente.
- Para el Senado, `elecciones29n_get_winners_map` acepta también `circunscripciones` (`constituencies`),
  solo en España, como la ofrece la web oficial.

## Ordenación y seguimiento de una candidatura

`elecciones29n_get_scope_results` (con `children_level`), `elecciones29n_get_winners_map` y
`elecciones29n_get_party_breakdown` admiten una clave de ordenación y un sentido. Sin clave, los
territorios mantienen el orden de la web.

| Clave | `children_sort_by` | `sort_by` del mapa de ganadores | `sort_by` del desglose por candidatura | Significado |
| --- | --- | --- | --- | --- |
| `name` | Sí | Sí | Sí | Orden alfabético. |
| `turnout_pct` | Sí | Sí | | Participación de la noche, o el último avance durante la jornada. |
| `delta_turnout_pct` | Sí | | | Diferencia de participación con 2023. |
| `census_counted_pct` | Sí | Sí | Sí | Porcentaje del censo escrutado. |
| `total_votes` | Sí | | | Votos emitidos. |
| `leader_votes_pct` | Sí | | | Porcentaje de la candidatura que va en cabeza. |
| `winner_votes_pct` | | Sí | | Porcentaje de la ganadora. |
| `winner_seats` | | Sí | | Escaños de la ganadora. |
| `party_votes_pct` | Requiere `children_party` | Requiere `party` | | Porcentaje de la candidatura seguida. |
| `party_delta_pct` | Requiere `children_party` y `children_detail="full"` | | | Diferencia de ese porcentaje con 2023, en puntos. |
| `last_seat_votes_short` | Sí | Sí | | Votos que le faltan a la aspirante para el último escaño (provincias del Congreso escrutadas). |
| `votes_pct` | | | Sí | Porcentaje de la candidatura. |
| `seats` | | | Sí | Escaños de la candidatura. |
| `delta_votes_pct` | | | Sí | Diferencia en puntos con 2023. |

- **Sentido** (`children_order`, `order`): `asc` o `desc`. Por defecto es `asc` para `name` y
  `last_seat_votes_short` (primero los últimos escaños más ajustados) y `desc` para el resto. Los
  territorios sin el valor van siempre al final.
- **Los N primeros**: `children_limit` y el `limit` del mapa de ganadores se aplican después de ordenar.
  El `tally` del mapa de ganadores sigue contando todos los territorios.
- **Seguimiento de una candidatura** (`children_party`, `party` del mapa de ganadores, `party` del
  desglose): se indica su código, sus siglas o palabras de su nombre (`PP`, `PSOE`, `Vox`). Se resuelve
  con el catálogo de candidaturas y se amplía a su agrupación, de modo que cuentan las marcas regionales
  (PSOE incluye PSC, PSdeG-PSOE...). Una candidatura ambigua o desconocida produce un error. El
  resultado la devuelve en `children_party` o `party`, con los `codes` de su agrupación, y cada
  territorio lleva `party_result` (código, siglas, posición, votos, porcentaje y escaños).
- **Las filas resumidas solo traen las 3 primeras**: el mapa resumido de la noche y el mapa de ganadores
  enumeran las tres mejores candidaturas de cada territorio, así que `party_result: null` significa que
  la candidatura no está entre ellas, nunca cero.
- **Detalle de los hijos** (`children_detail`): `summary` (por defecto, el mapa de la web) o `full`. Los
  hijos en modo completo añaden `polling_stations_counted`, `totals` y `parties` (todas las
  candidaturas, con `previous_votes_pct`, `delta_votes_pct` y `delta_seats`); con `children_party`,
  `party_result` lleva esos campos de 2023 en lugar de `parties`. Las filas completas no traen el
  marcador de ganador de la web, así que `leader_basis` es `inferred_leader` o `tie`, nunca `official`.
  Para las provincias de España en el Congreso, el modo completo lee los datos de la portada de la web
  en una sola petición (con la participación); el resumen sigue en el mapa de ganadores, que trae los
  marcadores de empate. Si el modo completo no puede leerse, el resultado vuelve al resumen
  (`children_detail: "summary"`) y `children_warning` explica el motivo. El modo completo es varias
  veces más grande: en territorios amplios conviene indicar una candidatura y un `children_limit`
  pequeño.
- **Una candidatura en cada provincia**: `elecciones29n_get_party_breakdown(party, chamber="congreso",
  data_source, sort_by, order)` devuelve `national` y `territories[]` con una sola petición; cada
  `result` incluye `previous_votes_pct`, `delta_votes_pct` y `delta_seats`. Solo Congreso. Debe
  indicarse siempre el `census_counted_pct` de cada territorio.

## Electos

`elecciones29n_get_elected(chamber)` recibe un `chamber` obligatorio (y un `data_source` opcional); no
necesita `scope_id`.

| `chamber` | Qué devuelve |
| --- | --- |
| `senado` | `elected`: cada senador electo (nombre, código, candidatura, votos, porcentaje, orden en la papeleta y circunscripción); `parties`: senadores por candidatura; `constituencies`: avance de cada circunscripción del Senado (censo y mesas escrutados, `seats_at_stake`, `elected_count`); el `seats_at_stake` nacional; `unavailable_breakdowns`. |
| `congreso` | `names_published: false`. La web nunca publica los nombres de los diputados electos: no deben inventarse; los escaños por candidatura se obtienen con `elecciones29n_get_scope_results`. |

- `elected` es `null` antes de que empiece el escrutinio. Mientras dura, las marcas de electo siguen el
  recuento actual y pueden cambiar: deben presentarse como provisionales, con el `census_counted_pct` de
  cada circunscripción.
- Las provincias de `unavailable_breakdowns` deben indicarse como pendientes: no se pudieron leer sus
  circunscripciones insulares, así que sus senadores no aparecen.
- Eivissa y Formentera llevan una `note`: en 2023 formaban una sola circunscripción (Ibiza-Formentera) y
  en 2026 cada isla elige un senador.
- Los senadores designados por los parlamentos autonómicos no forman parte de estos resultados.

## Descargas oficiales

`elecciones29n_get_status` devuelve `downloads`, los archivos que la web enumera en su página de
descargas, y `downloads_note`. Mientras no haya enlaces, la lista está vacía y la nota indica que aún no
se han publicado; `next_step` remite a ellos cuando existen.

| `group` | Contenido |
| --- | --- |
| `resultados` | «Resultados de mesa»: los archivos oficiales de resultados por mesa. |
| `dossier` | Dosier de resultados. |
| `electron` | Aplicación de resultados. |

Cada archivo lleva `group`, `group_title`, `title`, `chamber`, `data_source` (`pro` o `def`),
`constituency_code` (archivos por circunscripción), `format` (según la extensión o el título) y `url`.
Las URL apuntan a la web oficial; las herramientas no leen el contenido de los archivos, así que debe
facilitarse el enlace al usuario.

## Identificadores de ámbito de ejemplo

`scope_id` es un identificador hexadecimal de 24 caracteres. Debe tomarse siempre de
`elecciones29n_search_scopes` (o de los `parents` y `children` de un resultado anterior): nunca se
construye a mano. Los identificadores siguientes los devolvió la web en directo el 29 de noviembre de
2026.

| Territorio | `scope_id` | `code` | Nivel | `child_levels` |
| --- | --- | --- | --- | --- |
| España | `00000000000000000000000b` | `1` | 1 nacional | `20`, `30` |
| Comunidad de Madrid | `0000000000000000000004c4` | `12` | 20 comunidad | `30` |
| Madrid (provincia) | `000000000000000000000b0e` | `28` | 30 provincia | `90` |
| Madrid (municipio) | `0000000000000000002ad8b6` | `28079` | 90 municipio | ninguno |
| C.C. Casa del Reloj-Nave de Terneras (local electoral, Madrid) | `0000000000001989a8ff0c76` | `28079036501` | 110 local | ninguno |

Una búsqueda de `Madrid` devuelve los tres ámbitos de Madrid anteriores (y otros municipios cuyo nombre
contiene *Madrid*); `level` y `parents` permiten elegir el correcto, o bien puede filtrarse con `level`. Para listar los locales electorales de la ciudad de Madrid, se busca con `parent_scope_id="0000000000000000002ad8b6"` y `level=110`.

## Códigos de mesa

`elecciones29n_get_polling_stations` devuelve el `code` de cada mesa de un local electoral;
`elecciones29n_get_tally_sheet` lo recibe como `mesa_code`. El código no es un `scope_id`.

| Parte | Dígitos | Ejemplo (`2807903650A`) |
| --- | --- | --- |
| Municipio | 5 | `28079` (Madrid) |
| Distrito | 2 | `03` |
| Sección | 3 | `650` |
| Letra | 1 (`A`-`Z`) | `A` |

La web muestra la etiqueta corta distrito-sección-letra (`label`, `03-650-A`). El acta en PDF de una mesa
la sirve la plantilla de recurso `elecciones29n://tally-sheet/{chamber}/{mesa_code}` (por ejemplo,
`elecciones29n://tally-sheet/congreso/2807903650A`), solo mientras la configuración indica
`scrutinyRecordsAvailable` (`scrutiny_records_available` en el estado).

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
| `/backend-difu/web/getConfig` | Todas las herramientas (fase, origen de datos, versiones) y las `downloads` oficiales del estado. |
| `/backend-difu/nomenclator/getNomenclator` | Búsqueda y validación de territorios (en caché). |
| `/backend-difu/nomenclator/getPartidosColorAgrup` | Nombres, siglas y colores de las candidaturas (en caché). |
| `/backend-difu/scope/data/getScopeData/{scope_id}/{order}/{elec}/{momento}/0` | Resultados de un territorio (datos de la jornada en las fases 0 y 1, de la noche en la fase 2). Durante el escrutinio, la copia de la jornada (`/1/2/0/0`) aporta también la constitución y la participación. Los locales electorales (nivel 110) responden HTTP 403, de día y de noche, también a la propia web: la web no publica resultados por local electoral. |
| `/backend-difu/scope/data/getScopeData/{scope_id}/{order}/{elec}/0/1/{nivel}` | Resultados y resúmenes de los territorios hijos en las fases 0 y 1. |
| `/backend-difu/scope/data/getScopeData/{scope_id}/{order}/{elec}/1/1/{nivel}` | Todas las candidaturas de cada hijo por la noche (`children_detail="full"`) y los candidatos al Senado de cada circunscripción para `elecciones29n_get_elected` (España con el nivel `30`, más el nivel `70` para las provincias formadas por islas). |
| `/backend-difu/scope/data/getScopeDataTopPartidosGanadores/{scope_id}/{order}/{elec}/1/1/{nivel}` | Mapa de ganadores, y resultados con resúmenes de los hijos durante el escrutinio (la ruta que usa la web). |
| `/backend-difu/scope/data/getScopeDataCircunsTopPartidosGanadores/{scope_id}/{order}/{elec}/1/1` | Mapa de ganadores de las circunscripciones del Senado (solo España). |
| `/backend-difu/scope/data/getHome/{elec}` | España y sus provincias con todas las candidaturas (la petición de la portada de la web): `elecciones29n_get_party_breakdown` y `children_detail="full"` sobre las provincias de España (Congreso). |
| `/backend-difu/scope/data/getScopesLocalMesa/{scope_id}/{elec}` | Mesas de un local electoral. *Deducido del código de la web, aún no validado en vivo* (HTTP 404 hasta que se publica). |
| `/backend-difu/scope/data/getImagen/{mesa_code}/{elec}` | Acta de una mesa (documento en base64; se espera un PDF y también se aceptan JPEG/PNG/TIFF por su firma). Recibe el **código** de la mesa, no un `scope_id`. *Deducido del código de la web, aún no validado en vivo.* |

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
| **Escrutinio** (*count*) | El recuento de votos tras el cierre de las urnas (fase 2; los primeros resultados suelen llegar desde las 21:00 hora peninsular). En `count`, `census_counted_pct` es el porcentaje del censo escrutado, la cifra principal de la web («Totalizado»), y `counted_pct` el de mesas escrutadas (secundario; va por delante al principio de la noche); las entradas de hijos y del mapa de ganadores indican `census_counted_pct` (y `polling_stations_counted_pct` cuando el mapa lo incluye). Los mapas de la jornada dan además `census` y `polling_stations` de cada hijo; los hijos de la noche solo traen porcentajes (esos campos son `null`): nunca se promedian los porcentajes de los hijos ni se convierten en cifras absolutas para reconstruir el resultado del padre. Cuando un territorio trae `showEscrutinio: false`, `website_shows_count` es `false` y `count_published` sigue en `false`: la web oficial no muestra ese escrutinio, así que no debe presentarse como publicado. |
| **Acta de escrutinio** (*tally sheet*) | El documento escaneado que firma cada mesa tras el recuento; se sirve como recurso (PDF, o el tipo de imagen que indica `mime_type`). |
| **Base del ganador** (`winner_basis`) | `official` (marcado por la web), `inferred_leader` (más escaños y después más votos), `tie` (la web marca un empate por escaños, como cuando muestra «Empate»: `tied_by_seats` de 2 o más, o el marcador de ganador `0` con las dos mejores candidaturas igualadas en escaños; también cuando las dos mejores filas igualan en escaños y votos), `no_party_data` (escrutinio iniciado sin filas de candidaturas) o `not_started` (sin escrutar). Los resúmenes de hijos indican la misma decisión en `leader_basis`. |
| **Candidatura retirada** (`withdrawn_previous`) | Una candidatura de 2023 sin equivalente en el 29N (la API la marca con el código `00`), cuando los datos emparejan las candidaturas actuales con las de 2023 (Congreso). |
| **Candidatura de 2023 sin emparejar** (`previous_unpaired`) | Una candidatura de 2023 en unos datos que no emparejan ninguna con el 29N (Senado): solo escaños de 2023, sin constancia de que se haya retirado. Se mantiene por compatibilidad; `previous_call` es la tabla completa. |
| **Tabla de la convocatoria anterior** (`previous_call`) | Solo Senado: todo el escrutinio de 2023 del territorio como una tabla aparte, como la muestra la web (`comparable: false`, nunca emparejada con el 29N): `candidacies` (códigos y escaños de 2023), `candidates` (votos y `elected` de 2023) y `seats_at_stake`. |
| **Último escaño** (`last_seat`) | Pugna por el último escaño de una provincia del Congreso: la candidatura que lo obtiene (`holder`), la aspirante más cercana (`challenger`), los votos (`challenger_votes_short`) y puntos (`challenger_pct_short`) que le faltan y la valoración de ese margen que da la web (`margin_level`, a partir de `ajuste`: 0 `very_tight`, 1 `tight`, 2 `comfortable`). Está en `count.last_seat` y, una vez escrutado, en cada hijo de la noche y en cada entrada del mapa de ganadores. |
| **Candidatura seguida** (`children_party`, `party`) | Una candidatura que se sigue en cada territorio, resuelta a su agrupación; cada territorio lleva `party_result`. En las filas resumidas (3 primeras por territorio), `null` significa que no está entre ellas, nunca cero. |
| **Detalle de los hijos** (`children_detail`) | `summary` (el mapa de la web) o `full` (todas las candidaturas de cada hijo con su porcentaje de 2023 y la diferencia); `children_warning` se rellena cuando no pudo leerse el modo completo. |
| **Referencia provisional de 2023** (`provisional_*`) | Las cifras de la noche electoral de 2023 (sin el voto exterior), la comparación equivalente para el escrutinio provisional de esta noche; `provisional_delta_*` las calcula este servidor. Véase [Comparación con 2023](#comparación-con-2023). |
| **CERA** | Censo Electoral de Residentes Ausentes: electores residentes en el extranjero, cuyo voto solo incluye el escrutinio definitivo (`count.cera_note`). |
| **Participación de 2023 de los hijos** (`previous_turnout_pct`) | La participación de 2023 con la que se compara un hijo: en los mapas de la jornada, la de la misma hora; en los de la noche, la participación final de 2023 (definitiva, con el voto exterior), junto con `previous_provisional_turnout_pct` (noche electoral de 2023) y la diferencia de la web `delta_turnout_pct`. |
| **Senadores electos** (`elected`) | Senadores marcados como electos por el recuento actual, enumerados por `elecciones29n_get_elected`; provisionales mientras dura el escrutinio. Los nombres de los diputados nunca se publican (`names_published: false`). |
| **Resultados de mesa** | Archivos oficiales de resultados por mesa (grupo `resultados` de `downloads` en el estado); las herramientas dan sus enlaces pero no los leen. |
| **Cargos** (*seats at stake*) | Escaños que se eligen en una circunscripción (`seats_at_stake`). |
| **Candidatura** (*candidacy*) | Un partido, federación o coalición que concurre, con su `code`, `acronym` (siglas), `name` y `color`. |
| **Agrupación** (*group*) | Código que une candidaturas que concurren con nombres distintos en distintos territorios. |
| **Convocatoria** (*call*) | Identificador de la elección con el formato `MM-AA`: `11-26` para el 29N, `07-23` para 2023. |
| **`pro` / `def`** | Cifras provisionales (noche electoral) o definitivas. |

## Fuente

Datos oficiales: [Ministerio del Interior, resultados de las elecciones generales del 29N](https://resultados.29neleccionesgenerales.com).
Este proyecto no está vinculado al Ministerio del Interior.
