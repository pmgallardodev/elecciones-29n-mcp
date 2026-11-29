<div align="center">

# 29N Elections MCP

**Resultados oficiales de las elecciones generales del 29 de noviembre de 2026, para cualquier asistente de IA.**

Un servidor del [Model Context Protocol](https://modelcontextprotocol.io) para la web pública de resultados de las
**elecciones generales del 29N** (Congreso de los Diputados y Senado), publicada por el Ministerio del Interior.

[![Python](https://img.shields.io/badge/python-3.11%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![MCP](https://img.shields.io/badge/MCP-2026--07--28-6E56CF)](https://modelcontextprotocol.io)
![Transport](https://img.shields.io/badge/transport-stdio%20%7C%20Streamable%20HTTP-0A7EA4)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)
![Read-only](https://img.shields.io/badge/tools-read--only-lightgrey.svg)

[Inicio rápido](#inicio-rápido) ·
[Conectar un cliente](#conectar-un-cliente) ·
[Herramientas disponibles](#herramientas-disponibles) ·
[Datos disponibles](#datos-disponibles)

[Inglés](README.md) · **Español**

</div>

---

Acceso directo a los resultados oficiales del 29N desde cualquier asistente de IA.

Este servidor permite que cualquier cliente MCP (Claude, Codex, Cursor, VS Code, Windsurf, Gemini CLI, Zed y otros) lea los resultados que el Ministerio del Interior publica en [resultados.29neleccionesgenerales.com](https://resultados.29neleccionesgenerales.com). Basta con preguntar en lenguaje natural, por ejemplo *"¿Cuál era la participación en Madrid a las 18:00 y cómo se compara con 2023?"*: el asistente comprueba la fase de publicación, localiza el territorio y responde con las cifras oficiales y un enlace a la página oficial.

> **Proyecto no oficial.** Este servidor **no está vinculado al Ministerio del Interior ni a ningún otro organismo público, ni cuenta con su respaldo o patrocinio**. Lee los mismos datos públicos que muestra la web oficial. Véase [Fuente de los datos y atribución](#fuente-de-los-datos-y-atribución).

| | |
| --- | --- |
| **Endpoint alojado** | Disponible próximamente (mientras tanto, puede [ejecutarse en local](#ejecutar-en-local)) |
| **Transporte** | `stdio` (por defecto) o Streamable HTTP |
| **Protocolo** | Revisión MCP `2026-07-28` (sin estado); revisiones anteriores mediante el *handshake* `initialize` |
| **Autenticación** | Ninguna, los datos son públicos |
| **Cobertura** | Congreso y Senado: España, comunidades autónomas, provincias, islas, municipios, distritos municipales, locales electorales y sus mesas (actas en PDF) |
| **Fases** | Constitución de mesas, avances de participación (14:00 y 18:00) y escrutinio (tras el cierre de las urnas; los primeros resultados suelen llegar desde las 21:00, hora peninsular) |
| **Idioma** | Descripciones de las herramientas en inglés; nombres de territorios y candidaturas en español, tal como los publica la web |
| **Referencia** | Cámaras, niveles, fases e identificadores en el [catálogo](Resources/Catalogue.es.md) |

**Por qué usarlo**

- **Datos reales, no memoria.** Cada cifra se lee de la web oficial de resultados en el momento de la consulta.
- **Consciente de la fase.** El servidor sabe si se publica participación o votos e indica al asistente que no informe de resultados por candidatura antes de que empiece el escrutinio.
- **Siempre con fuente.** Cada resultado incluye un objeto `source` con el organismo que publica, la página oficial, las URL de la API consultadas, la fase, el origen de los datos (provisional o definitivo) y la hora en que se obtuvieron los datos.
- **Tipado.** Cada herramienta declara un `outputSchema` y devuelve `structuredContent`, junto con una indicación `next_step` para el asistente.

## Contenido

- [Inicio rápido](#inicio-rápido)
- [Instalación](#instalación)
  - [Servidor alojado](#servidor-alojado)
  - [Ejecutar en local](#ejecutar-en-local)
  - [Conectar un cliente](#conectar-un-cliente)
  - [Configuración](#configuración)
- [Preguntas de ejemplo](#preguntas-de-ejemplo)
- [Herramientas disponibles](#herramientas-disponibles)
  - [Orden recomendado](#orden-recomendado)
- [Datos disponibles](#datos-disponibles)
- [Conformidad con el protocolo MCP](#conformidad-con-el-protocolo-mcp)
- [Desarrollo](#desarrollo)
- [Solución de problemas](#solución-de-problemas)
- [Limitaciones](#limitaciones)
- [Privacidad](#privacidad)
- [Fuente de los datos y atribución](#fuente-de-los-datos-y-atribución)
- [Enlaces](#enlaces)
- [Trabajo en curso y aviso legal](#trabajo-en-curso-y-aviso-legal)
  - [Trabajo en curso](#trabajo-en-curso)
  - [Aviso legal](#aviso-legal)
- [Mantenimiento del paquete y contribuciones](#mantenimiento-del-paquete-y-contribuciones)
- [Licencia](#licencia)

## Inicio rápido

1. Instalar [`uv`](https://docs.astral.sh/uv/) y clonar el repositorio ([detalles](#ejecutar-en-local)).
2. Registrar el servidor en el cliente, por ejemplo con Claude Code:

   ```bash
   claude mcp add elecciones29n -- uv run --directory /ruta/a/elecciones29n-mcp elecciones29n-mcp
   ```

3. Hacer una pregunta: *"¿Cuál es la última participación en España en las elecciones del 29N?"*

## Instalación

Hay dos formas de usar el servidor: el endpoint alojado (**disponible próximamente**) o una
copia local que se ejecuta en la propia máquina. La instalación local está disponible hoy.

### Servidor alojado

> **Disponible próximamente.** Todavía no se ha publicado un endpoint público. Cuando se publique,
> esta sección incluirá la URL y los fragmentos de configuración para cada cliente.

| | |
| --- | --- |
| **Endpoint** | *Disponible próximamente* |
| **Transporte** | Streamable HTTP |
| **Autenticación** | Ninguna |

### Ejecutar en local

**Requisitos:** Python 3.11 o posterior y [`uv`](https://docs.astral.sh/uv/).

```bash
git clone <url-del-repositorio> elecciones29n-mcp
```

```bash
cd elecciones29n-mcp
```

```bash
uv sync
```

```bash
uv run elecciones29n-mcp
```

El servidor arranca con el transporte `stdio` y espera a un cliente MCP. No muestra nada hasta que se conecta un cliente; es el comportamiento esperado.

Para servir Streamable HTTP (por ejemplo, en un despliegue compartido), se define `MCP_TRANSPORT=http`. El servidor escucha en `MCP_HOST:MCP_PORT` (por defecto `127.0.0.1:8000`, accesible solo desde la misma máquina) y la ruta del endpoint es `/mcp`, de modo que un cliente local se conecta a `http://localhost:8000/mcp`:

```bash
MCP_TRANSPORT=http MCP_PORT=8000 uv run elecciones29n-mcp
```

Para actualizar una copia existente, basta con ejecutar `git pull` y después `uv sync` de nuevo.

### Conectar un cliente

En los ejemplos siguientes, `/ruta/a/elecciones29n-mcp` debe sustituirse por la ruta absoluta de la copia local.

#### Clientes de línea de comandos (una línea)

| Cliente | Comando |
| --- | --- |
| Claude Code | `claude mcp add elecciones29n -- uv run --directory /ruta/a/elecciones29n-mcp elecciones29n-mcp` |
| Codex (OpenAI) | `codex mcp add elecciones29n -- uv run --directory /ruta/a/elecciones29n-mcp elecciones29n-mcp` |
| VS Code | `code --add-mcp '{"name":"elecciones29n","command":"uv","args":["run","--directory","/ruta/a/elecciones29n-mcp","elecciones29n-mcp"]}'` |
| Gemini CLI | `gemini mcp add -s user elecciones29n uv run --directory /ruta/a/elecciones29n-mcp elecciones29n-mcp` |
| Qwen Code | `qwen mcp add elecciones29n uv run --directory /ruta/a/elecciones29n-mcp elecciones29n-mcp` |
| GitHub Copilot CLI | `copilot mcp add elecciones29n -- uv run --directory /ruta/a/elecciones29n-mcp elecciones29n-mcp` |
| Grok Build (xAI) | `grok mcp add elecciones29n -- uv run --directory /ruta/a/elecciones29n-mcp elecciones29n-mcp` |
| OpenCode | `opencode mcp add --global elecciones29n -- uv run --directory /ruta/a/elecciones29n-mcp elecciones29n-mcp` |
| Amp | `amp mcp add elecciones29n -- uv run --directory /ruta/a/elecciones29n-mcp elecciones29n-mcp` |

Grok Build también carga los servidores de `~/.claude.json`, `.cursor/mcp.json` y `.mcp.json`, así que si ya está configurado para Claude Code o Cursor no hace falta repetirlo.

#### Clientes con un archivo JSON

La mayoría de los clientes leen el mismo bloque. Se pega en el archivo correspondiente al cliente y se reinicia este:

```json
{
	"mcpServers": {
		"elecciones29n": {
			"command": "uv",
			"args": ["run", "--directory", "/ruta/a/elecciones29n-mcp", "elecciones29n-mcp"]
		}
	}
}
```

| Cliente | Archivo de configuración |
| --- | --- |
| Claude Desktop (macOS) | `~/Library/Application Support/Claude/claude_desktop_config.json` |
| Claude Desktop (Windows) | `%APPDATA%\Claude\claude_desktop_config.json` |
| Claude Desktop (Microsoft Store) | `%LOCALAPPDATA%\Packages\Claude_pzs8sxrjxfjjc\LocalCache\Roaming\Claude\claude_desktop_config.json` |
| Cursor (editor y CLI) | `~/.cursor/mcp.json` (global) o `.cursor/mcp.json` (proyecto) |
| Windsurf | `~/.codeium/windsurf/mcp_config.json` |
| Gemini CLI | `~/.gemini/settings.json` |
| Kiro | `~/.kiro/settings/mcp.json` (usuario) o `.kiro/settings/mcp.json` (espacio de trabajo) |
| Antigravity | `~/.gemini/config/mcp_config.json` (global) o `.agents/mcp_config.json` (espacio de trabajo) |
| Cline, LM Studio y otros | El archivo de ajustes MCP del cliente (mismo bloque `mcpServers`) |

Algunos clientes usan otro formato:

<details>
<summary>VS Code (<code>.vscode/mcp.json</code>): clave <code>servers</code> y un <code>type</code></summary>

```json
{
	"servers": {
		"elecciones29n": {
			"type": "stdio",
			"command": "uv",
			"args": ["run", "--directory", "/ruta/a/elecciones29n-mcp", "elecciones29n-mcp"]
		}
	}
}
```

</details>

<details>
<summary>Codex (<code>~/.codex/config.toml</code>): TOML en lugar de JSON</summary>

```toml
[mcp_servers.elecciones29n]
command = "uv"
args = ["run", "--directory", "/ruta/a/elecciones29n-mcp", "elecciones29n-mcp"]
```

</details>

<details>
<summary>OpenCode (<code>opencode.json</code>): clave <code>mcp.servers</code>, <code>type: "local"</code> y <code>command</code> como lista</summary>

```json
{
	"$schema": "https://opencode.ai/config.json",
	"mcp": {
		"servers": {
			"elecciones29n": {
				"type": "local",
				"command": ["uv", "run", "--directory", "/ruta/a/elecciones29n-mcp", "elecciones29n-mcp"]
			}
		}
	}
}
```

</details>

<details>
<summary>Muse Code (<code>~/.config/muse/settings.json</code>): clave <code>mcp_servers</code> con <code>transport</code> y <code>schema_version</code></summary>

El archivo debe incluir `"schema_version": 1`; si ya existe, se añade solo la entrada `mcp_servers`.

```json
{
	"schema_version": 1,
	"mcp_servers": {
		"elecciones29n": {
			"transport": "stdio",
			"command": "uv",
			"args": ["run", "--directory", "/ruta/a/elecciones29n-mcp", "elecciones29n-mcp"]
		}
	}
}
```

</details>

<details>
<summary>Zed (archivo de ajustes, <code>zed: open settings file</code>): clave <code>context_servers</code></summary>

```json
{
	"context_servers": {
		"elecciones29n": {
			"command": "uv",
			"args": ["run", "--directory", "/ruta/a/elecciones29n-mcp", "elecciones29n-mcp"]
		}
	}
}
```

</details>

<details>
<summary>Goose (<code>~/.config/goose/config.yaml</code>): YAML bajo <code>extensions</code></summary>

```yaml
extensions:
  elecciones29n:
    name: elecciones29n
    cmd: uv
    args: ["run", "--directory", "/ruta/a/elecciones29n-mcp", "elecciones29n-mcp"]
    enabled: true
    type: stdio
    timeout: 300
```

</details>

<details>
<summary>Crush (<code>~/.config/crush/crushrc</code>): orden <code>mcp add</code></summary>

`--args` se repite una vez por argumento.

```bash
mcp add elecciones29n --command uv --args run --args --directory --args /ruta/a/elecciones29n-mcp --args elecciones29n-mcp
```

</details>

### Configuración

El servidor se configura con variables de entorno. Todas son opcionales.

| Variable | Valor por defecto | Descripción |
| --- | --- | --- |
| `MCP_TRANSPORT` | `stdio` | `stdio`, o `http` (también `streamable-http`) para Streamable HTTP. |
| `MCP_HOST` | `127.0.0.1` | Dirección de escucha en modo HTTP. Se debe usar `0.0.0.0` solo para exponer el servidor de forma deliberada (por ejemplo, en un contenedor detrás de un proxy inverso): no tiene autenticación. |
| `MCP_PORT` | `8000` | Puerto en modo HTTP. La ruta del endpoint es `/mcp`. |
| `ELECCIONES29N_BASE_URL` | `https://resultados.29neleccionesgenerales.com` | Origen de la web de resultados y de su API. También se usa para construir los enlaces a las páginas oficiales. |
| `ELECCIONES29N_USER_AGENT` | Un User-Agent actual de Chrome de escritorio | User-Agent que se envía a la web. El cortafuegos de la web rechaza los agentes que no son navegadores (véase [Solución de problemas](#solución-de-problemas)). |

Comportamiento integrado (no configurable):

- **Caché.** Las respuestas se guardan en memoria (como máximo 256 entradas; primero se descartan las caducadas y después las menos usadas recientemente): la configuración de la web durante 10 segundos; los resultados de cada territorio durante el intervalo de refresco de la web (hoy, 30 segundos); el árbol de territorios y el catálogo de candidaturas durante 6 horas, o hasta que la configuración anuncie una versión nueva. Si un catálogo recién descargado sigue con la versión anterior (la copia de la web va por detrás de su configuración), se conserva 60 segundos antes de volver a comprobarlo. Las peticiones simultáneas de los mismos datos comparten una sola petición a la web. Las actas en PDF se conservan 5 minutos (como máximo 4).
- **Hora de obtención.** `source.fetched_at` es la hora en que los datos se obtuvieron realmente de la web, de modo que una respuesta en caché conserva su hora original.
- **Reintentos.** Hasta 3 intentos ante HTTP 429, 502, 503 y 504 y ante errores de transporte (tiempos de espera agotados, conexiones rechazadas, reiniciadas o truncadas), con espera exponencial o la indicada por `Retry-After` en las respuestas 429/503 (como máximo 10 segundos). Como máximo se ejecutan 8 peticiones a la vez.

## Preguntas de ejemplo

- "¿Cuál fue la participación en España a las 18:00 y cómo se compara con 2023?"
- "¿Cuántas mesas se constituyeron en la provincia de Sevilla?"
- "¿Cuál es la participación en cada provincia de Andalucía?"
- "¿Cuántos escaños tiene ahora cada partido en el Congreso y qué porcentaje está escrutado?"
- "¿Qué partido gana en cada provincia?"
- "¿Quién ha sido elegido senador por Madrid?"
- "¿Qué mesas tiene mi local electoral y puedo ver el acta de una de ellas?"
- "¿Cómo aparece Compromís en los resultados y cuáles son sus siglas y su color?"

## Herramientas disponibles

El servidor ofrece siete herramientas de solo lectura. No guarda estado: las herramientas se encadenan pasando los valores `scope_id` que devuelve la búsqueda (y los códigos de mesa que devuelve `elecciones29n_get_polling_stations`). Todas las herramientas salvo `elecciones29n_get_status` reciben un único objeto `params`.

| Paso | Herramienta | Descripción |
| --- | --- | --- |
| 1 | `elecciones29n_get_status` | Estado de la publicación: fase actual (0 constitución, 1 participación, 2 escrutinio), avance de participación anunciado por la configuración (orientativo), origen de datos activo (`pro` provisional o `def` definitivo), si se publican las actas, aviso oficial y versiones de los datos. No recibe argumentos. |
| 2 | `elecciones29n_search_scopes` | Busca territorios (ámbitos) por nombre o código oficial del territorio, sin distinguir tildes, mayúsculas ni orden de las palabras. Devuelve `scope_id`, `code`, nivel, `parents` (para distinguir homónimos), `child_levels` y la página oficial. Con `level=110` localiza locales electorales; con `parent_scope_id` (un municipio) y `level=110` lista los locales electorales de ese municipio (`polling_places` indica cuántos tiene). |
| 3 | `elecciones29n_get_scope_results` | Resultados de un territorio: mesas constituidas, avances de participación comparados con 2023 y, desde la fase 2, totales de votos, candidaturas (votos, %, escaños, variación respecto a 2023; en el Senado, solo escaños), candidatos al Senado y el escrutinio del Senado de 2023 como tabla aparte, el porcentaje del censo escrutado (el titular de la web) y, en las provincias del Congreso, la pugna por el último escaño. Opcionalmente resume cada territorio hijo de un nivel. Durante el escrutinio, la constitución y la participación proceden de los datos de la jornada. |
| 4 | `elecciones29n_get_winners_map` | La candidatura ganadora o en cabeza de cada territorio hijo de un ámbito (por ejemplo, cada provincia de España), con sus escaños y el porcentaje del censo escrutado, más un recuento por candidatura. Cada entrada indica si es el ganador oficial, un líder calculado o un empate. Solo en la fase 2. |
| 5 | `elecciones29n_list_parties` | Candidaturas de la convocatoria del 29N (código, siglas, nombre, color y agrupación), con filtro opcional por una palabra del nombre o de las siglas. |
| 6 | `elecciones29n_get_polling_stations` | Mesas de un local electoral (nivel 110): código, etiqueta corta (distrito-sección-letra) y si cada una está escrutada. |
| 7 | `elecciones29n_get_tally_sheet` | Metadatos del acta de una mesa (fechas de envío y de procesamiento, tamaño, SHA-256) y la URI del recurso que sirve el PDF. Solo cuando la web publica las actas. |

Parámetros (todos dentro de `params`):

| Herramienta | Parámetros |
| --- | --- |
| `elecciones29n_search_scopes` | `queries` (1–15 términos; obligatorio salvo que se indique `parent_scope_id`), `chamber` (`congreso` por defecto \| `senado`), `level` (número o nombre, opcional), `parent_scope_id` (opcional: solo los territorios situados directamente debajo de ese ámbito), `limit` (1–100, por defecto 20) |
| `elecciones29n_get_scope_results` | `scope_id` (24 caracteres hexadecimales, obligatorio), `chamber`, `data_source` (`auto` por defecto \| `pro` \| `def`), `children_level` (número o nombre, opcional), `children_limit` (1–500, por defecto 60) |
| `elecciones29n_get_winners_map` | `scope_id` (obligatorio), `level` (número o nombre, obligatorio; `circunscripciones` para todas las circunscripciones del Senado), `chamber`, `data_source`, `limit` (1–1000, por defecto 200) |
| `elecciones29n_list_parties` | `chamber`, `query` (opcional, hasta 100 caracteres) |
| `elecciones29n_get_polling_stations` | `scope_id` (un local electoral de nivel 110, obligatorio), `chamber`, `data_source` |
| `elecciones29n_get_tally_sheet` | `mesa_code` (código de mesa como `2807903650A`, obligatorio), `chamber` |

Los niveles se indican con un número o con un nombre en español o en inglés: `1` nacional, `20` comunidad, `30` provincia, `70` isla, `90` municipio, `100` distrito, `110` local. Véase el [catálogo](Resources/Catalogue.es.md#niveles).

El servidor también publica dos recursos:

| Recurso | Contenido |
| --- | --- |
| `elecciones29n://instructions` | La guía de uso (el mismo texto que envía como instrucciones del servidor), en Markdown. |
| `elecciones29n://tally-sheet/{chamber}/{mesa_code}` | Plantilla de recurso: el acta de una mesa (declarada como `application/pdf`; `elecciones29n_get_tally_sheet` indica el `mime_type` detectado cuando la web sirve una imagen JPEG, PNG o TIFF). Su URI la devuelve `elecciones29n_get_tally_sheet`, que nunca incluye el archivo en su resultado. |

Cómo usa las herramientas (caso sencillo):

```mermaid
sequenceDiagram
    participant A as Asistente de IA
    participant S as Servidor MCP 29N
    participant W as API de la web de resultados

    Note over A,S: Paso 1 · ¿qué se ha publicado?
    A->>S: elecciones29n_get_status()
    S->>W: getConfig
    S-->>A: fase, avance, origen de datos, aviso

    Note over A,S: Paso 2 · localizar el territorio
    A->>S: elecciones29n_search_scopes(queries=["Madrid"])
    S->>W: getNomenclator (en caché)
    S-->>A: ámbitos (scope_id, parents, child_levels)

    Note over A,S: Paso 3 · obtener las cifras
    A->>S: elecciones29n_get_scope_results(scope_id, children_level?)
    S->>W: getScopeData (fase 2 con hijos: getScopeDataTopPartidosGanadores)
    S->>W: fase 2: getScopeData de la jornada (participación)
    S-->>A: constitución, participación o escrutinio + fuente

    Note over A,S: Paso 4 (fase 2) · ganadores por territorio
    A->>S: elecciones29n_get_winners_map(scope_id, level=30)
    S->>W: getScopeDataTopPartidosGanadores
    S-->>A: ganador, líder o empate de cada territorio hijo + recuento

    Note over A,S: Paso 5 (opcional) · mesas y actas
    A->>S: elecciones29n_get_polling_stations(scope_id de un local electoral)
    S->>W: getScopesLocalMesa
    A->>S: elecciones29n_get_tally_sheet(mesa_code)
    S->>W: getImagen
    S-->>A: metadatos + URI del recurso
    A->>S: resources/read elecciones29n://tally-sheet/...
    S-->>A: PDF (blob)
```

Cada resultado incluye `next_step`, una instrucción breve que indica al asistente qué debe comunicar y qué llamar a continuación (por ejemplo, que no informe de resultados por candidatura mientras no haya empezado el escrutinio).

Las siete herramientas están anotadas con `readOnlyHint`, `idempotentHint` y `openWorldHint`, y sin `destructiveHint`.

### Orden recomendado

El servidor no guarda estado, así que este orden es recomendado, no obligatorio: cada herramienta
valida sus propias entradas y, si falta alguna o es incorrecta, responde con un error que indica qué
herramienta llamar antes.

| Paso | Herramienta | Entrada que espera |
| --- | --- | --- |
| 1 | `elecciones29n_get_status` | Nada. Se llama al principio y de nuevo para saber si hay datos nuevos. |
| 2 | `elecciones29n_search_scopes` | Nombres o códigos oficiales de los territorios que menciona el usuario. |
| 3 | `elecciones29n_get_scope_results` | Un `scope_id` del paso 2 y, opcionalmente, un `children_level` de sus `child_levels`. |
| 4 | `elecciones29n_get_winners_map` | Un `scope_id` del paso 2 y un `level` de sus `child_levels`. Solo en la fase 2. |
| 5 | `elecciones29n_list_parties` | Nada, o una palabra del nombre o de las siglas de un partido. En cualquier momento. |
| 6 | `elecciones29n_get_polling_stations` | El `scope_id` de un local electoral (nivel 110) del paso 2. |
| 7 | `elecciones29n_get_tally_sheet` | Un `code` de mesa del paso 6, cuando `scrutiny_records_available` sea `true`. |

## Datos disponibles

El servidor cubre las **2** cámaras de las elecciones generales del 29N (Congreso, 350 diputados;
Senado, 208 senadores), **3** fases de publicación y **8** niveles territoriales, desde España hasta
las mesas, con cada cifra en sus versiones provisional y definitiva y las elecciones de 2023 como
referencia de comparación.

El [`Resources/Catalogue.es.md`](Resources/Catalogue.es.md) recoge las cámaras, convocatorias, fases,
orígenes de datos, niveles, identificadores de ejemplo, códigos de mesa, rutas de la web oficial y
endpoints de la API, junto con un glosario.

## Conformidad con el protocolo MCP

El servidor sigue la revisión **`2026-07-28`** de la especificación MCP y se basa en el SDK oficial de Python (`mcp[cli]>=2.3.0,<3`).

- **Sin estado.** No se conserva estado de sesión entre peticiones; las herramientas se encadenan con valores `scope_id` explícitos, no con un flujo guardado en el servidor. Los clientes negocian con `server/discover`. Los clientes de revisiones anteriores (de `2024-11-05` a `2025-11-25`) pueden seguir conectándose mediante el *handshake* `initialize` que mantiene el SDK.
- **Resultados tipados.** Cada herramienta devuelve un modelo Pydantic: el SDK publica su JSON Schema como `outputSchema` de la herramienta y envía el resultado como `structuredContent` (con una copia en texto JSON en `content` para los clientes que ignoran la salida estructurada).
- **Indicaciones de caché.** `tools/list`, `resources/list` y `resources/templates/list` incluyen `ttlMs` = 3.600.000 (una hora) y `cacheScope` = `public`, porque no cambian mientras el servidor está en marcha; `resources/read` incluye `ttlMs` = 300.000 (cinco minutos), porque las actas pueden reenviarse.
- **Recursos binarios.** La plantilla de actas devuelve el documento como `blob`; la plantilla declara `application/pdf`, y `elecciones29n_get_tally_sheet` añade un bloque de contenido `resource_link` con el tipo detectado por la firma del archivo (PDF, JPEG, PNG o TIFF) junto a sus metadatos estructurados.
- **Errores.** Los fallos de la web se convierten en errores de herramienta (`isError`) con un mensaje que indica qué hacer, nunca en errores de protocolo.
- **Sin suscripciones.** El servidor no envía notificaciones de cambios; los clientes vuelven a llamar a `elecciones29n_get_status` para conocer si hay datos nuevos.

## Desarrollo

El servidor es un paquete pequeño en `src/elecciones29n_mcp/`:

| Archivo | Función |
| --- | --- |
| `server.py` | Punto de entrada (`elecciones29n-mcp`) y selección del transporte. |
| `tools.py` | La instancia del servidor MCP, el recurso de instrucciones, la plantilla de recurso de actas y las siete herramientas. |
| `client.py`, `cache.py` | Cliente HTTP de la API de resultados (reintentos, límite de concurrencia, caché sensible a versiones) y caché TTL en memoria. |
| `models.py` | Modelos Pydantic de entrada y salida (el origen de cada `outputSchema`). |
| `utils.py` | Búsqueda de territorios, selección de valores provisionales o definitivos y normalización de respuestas. |
| `config.py` | Variables de entorno, constantes de la elección y texto de instrucciones. |

`Resources/elecciones29n_mcp_instructions.md` es la guía de uso que el servidor envía al cliente; se incluye en el paquete.

Instalar las dependencias (incluido el grupo de desarrollo) y ejecutar las pruebas:

```bash
uv sync
```

```bash
uv run pytest
```

Las pruebas usan copias recortadas de respuestas reales en `tests/fixtures/`, respuestas sintéticas (`synthetic_*.json`, con un PDF mínimo) para los endpoints aún no publicados y una API simulada, por lo que nunca llaman a la web.

## Solución de problemas

| Síntoma | Solución |
| --- | --- |
| El servidor no aparece en el cliente | Comprobar que `/ruta/a/elecciones29n-mcp` es absoluta y que `uv` está en el `PATH` del cliente, y reiniciar el cliente por completo. |
| `Error 403` (CloudFront WAF) | El cortafuegos de la web rechazó la petición: bloquea los clientes que no parecen un navegador y puede limitar la frecuencia. Definir `ELECCIONES29N_USER_AGENT` con un User-Agent actual de navegador de escritorio y reiniciar el servidor, o esperar unos minutos. En un local electoral (nivel 110) el 403 significa otra cosa: la web no publica resultados por local electoral (responde 403 también a sus propias páginas), así que la herramienta lo indica y remite a `elecciones29n_get_polling_stations`, a las actas y a los resultados del municipio. |
| `Error 404` | Los datos aún no se han publicado en la fase actual o el identificador no existe. Comprobar la fase con `elecciones29n_get_status` y tomar el `scope_id` de `elecciones29n_search_scopes`. |
| Una respuesta que no es JSON | La web devolvió una página en lugar de datos (error, mantenimiento o desafío del cortafuegos). No demuestra que los datos estén sin publicar: reintentar más tarde. Una respuesta con una estructura inesperada también se notifica como error, nunca como un resultado vacío. |
| Tiempos de espera o `Error 5xx` en la noche electoral | La web soporta mucha carga. El servidor ya reintenta; volver a probar en unos momentos. |
| Sin resultados por candidatura o mapa de ganadores vacío | Es lo esperado antes de que se publique el escrutinio (los primeros resultados suelen llegar desde las 21:00 hora peninsular, al cerrar las urnas en Canarias) o mientras `count.started` sea `false`. Desde las 20:00 las herramientas también leen los datos del escrutinio aunque la configuración siga anunciando la fase 1, y marcan `count_published: true` cuando ya hay cifras. |
| `Unknown scope_id` | El identificador no pertenece a la cámara elegida o se escribió a mano. Repetir la búsqueda con el mismo `chamber`. |
| `incomplete configuration` | La web devolvió una configuración sin fase o sin origen de datos válidos. Suele ser un fallo pasajero: reintentar en unos 10 segundos. |
| Mesas o actas `not published yet` | La web las publica tarde (normalmente después del escrutinio). Las actas no se piden mientras `scrutiny_records_available` sea `false`; si falta el indicador (`null`), se desconoce y se intenta la petición. Las mesas con estado de escrutinio desconocido se cuentan en `scrutiny_unknown_count`, no en `scrutinized_count`. |

## Limitaciones

- **Fases.** La fase 0 publica la constitución de mesas, la fase 1 los avances de participación (14:00 y 18:00) y la fase 2 el escrutinio. Los resultados por candidatura y los ganadores solo existen cuando se publica el escrutinio; la configuración puede ir por detrás de los datos, así que `count_published` (con `phase_note`) puede ser `true` mientras `phase` sigue en 1.
- **Senado antes del escrutinio.** Las mesas y la participación son comunes a ambas cámaras y solo se publican bajo el Congreso; los resultados del Senado empiezan en la fase 2.
- **Votos del Senado.** En el Senado se vota a cada candidato (la marca `flagVotaCandidato` de la web; los datos nacionales la traen a falso, pero sus filas de candidaturas también tienen 0 votos). Las candidaturas solo tienen escaños: sus `votes`, `votes_pct` y diferencias de votos son `null`, nunca 0, también en los ganadores y los líderes de los hijos del Senado, y `count.votes_per_candidate` es `true`; los votos están en `count.candidates`.
- **Provisional frente a definitivo.** Cada cifra existe como `pro` (escrutinio provisional de la noche electoral) y `def` (escrutinio definitivo, publicado días después). `data_source="auto"` usa el origen que la web marca como activo. Las cifras provisionales pueden cambiar.
- **Porcentaje escrutado.** El titular de la web («Totalizado») es el porcentaje del censo escrutado, `count.census_counted_pct`; `count.counted_pct` es el porcentaje de mesas escrutadas, que va por delante al principio de la noche (por ejemplo, 35,14 % de las mesas para un 29,45 % del censo). `next_step` pide al asistente que dé primero el porcentaje del censo.
- **Número de avance.** `turnout_update` procede de la configuración de la web y puede ir por detrás de los datos del territorio; el avance que debe comunicarse es `turnout.latest_published`.
- **Referencias anteriores.** Las cifras de la elección anterior (totales, participación y comparación por candidatura) son siempre el escrutinio definitivo de 2023, como en la web; las cifras actuales y sus diferencias usan el origen de datos elegido. Cada referencia lleva `baseline_source: "def"`; las de participación incluyen además `provisional_turnout_pct`, la cifra de la noche electoral de 2023, que es la comparación homogénea con la participación provisional de hoy (la definitiva incluye el voto exterior). Cuando varias candidaturas de 2023 corresponden a una del 29N sus cifras se suman (`codes` las enumera); las candidaturas que no vuelven a presentarse no tienen diferencias. No existe un emparejamiento oficial entre las candidaturas del Senado de 2023 y las del 29N (la web muestra en su lugar toda la tabla de 2023): el `previous` de una candidatura del Senado es siempre `null`, lo que significa no comparable, nunca una candidatura nueva. Sus candidaturas de 2023 aparecen en `previous_unpaired` (escaños de 2023, sin diferencias y sin constancia de que se hayan retirado) en lugar de en `withdrawn_previous`; no deben emparejarse por nombre. `count.previous_call` es todo el escrutinio del Senado de 2023 como una tabla aparte (`comparable: false`): escaños por candidatura de 2023 y votos y elección por candidato de 2023, con los códigos de 2023; `previous_unpaired` se mantiene por compatibilidad. Se ignora la fila con código `9999` que no corresponde a ninguna candidatura del catálogo. El campo `elected` de un candidato al Senado es `null` hasta que el origen elegido empieza a escrutar.
- **Ganadores.** Un territorio no tiene ganador hasta que el origen de datos elegido muestra cifras actuales positivas (censo o mesas escrutadas, o votos). `winner_basis` indica si el ganador es el que marca la web (`official`), un líder calculado a partir de escaños y votos (`inferred_leader`), un empate (`tie`: la web marca un empate por escaños, como cuando muestra "Empate": marcador de ganador `0`, `tied_by_seats` de 2 o más, o las dos mejores filas igualadas en escaños; también cuando las dos mejores filas igualan en escaños y votos; no se informa ganador y el recuento por candidatura lo omite) o `no_party_data` (el escrutinio empezó pero ninguna candidatura tiene aún votos ni escaños). Los resúmenes de hijos de `elecciones29n_get_scope_results` usan la misma decisión (`leader_basis`).
- **Último escaño.** Cuando la web publica la pugna por el último escaño (provincias del Congreso), `count.last_seat` indica la candidatura que lo obtiene (`holder`), la aspirante más cercana (`challenger`), los votos y puntos porcentuales que le faltan (`challenger_votes_short`, `challenger_pct_short`) y la valoración de ese margen que da la web (`margin_level`: `very_tight`, `tight` o `comfortable`, a partir de `ajuste` 0, 1 y 2). Los hijos de la noche y las entradas del mapa de ganadores traen el mismo `last_seat` por provincia, leído del mapa ya descargado (sin peticiones adicionales). Es `null` donde la web no la publica (por ejemplo, en las circunscripciones del Senado) y antes del escrutinio.
- **Hijos y escrutinios ocultos.** Cada hijo indica la participación de 2023 con la que compararse: `previous_turnout_pct` (en los mapas de la jornada, la de la misma hora; en los de la noche, la participación final de 2023, definitiva, con el voto exterior), `previous_provisional_turnout_pct` (noche electoral de 2023) y `delta_turnout_pct` (la diferencia de la web respecto a `previous_turnout_pct`). Los mapas del día dan además a cada hijo su `census` y sus `polling_stations`; los hijos de la noche solo traen porcentajes (esos campos son `null`): nunca promediar porcentajes de hijos ni convertirlos en cifras absolutas para reconstruir el resultado del padre. Cuando un territorio trae `showEscrutinio: false`, `website_shows_count` es `false` y `count_published` sigue en `false`: la web oficial no muestra ese escrutinio, así que no debe presentarse como publicado.
- **Mesas y actas.** `elecciones29n_get_polling_stations` y `elecciones29n_get_tally_sheet` usan endpoints deducidos del código de la web (`getScopesLocalMesa`, `getImagen`) que aún no estaban publicados cuando se escribieron: **no están validados en vivo**. Las actas tienen un límite de 10 MB, se aceptan en PDF, JPEG, PNG o TIFF (detectados por su firma; se tolera base64 URL-safe o sin relleno) y se sirven como recursos; sus cifras no se leen de forma automática. Se acepta una lista simple de mesas además de `{"mapa": [...]}`. Si durante el escrutinio no se puede leer la foto de participación del día, `next_step` indica el tipo de fallo (por ejemplo `Error 403`).
- **No disponible.** Resultados por local electoral o por mesa (la web no los publica: su API responde 403) y, por tanto, `official_url` de los locales electorales (`null` en `elecciones29n_search_scopes`; `source.official_url` es la página del municipio), logotipos y retratos de candidatos, geometría de los mapas, archivos de descarga y otros recursos de presentación de la web: archivos de traducción (`/assets/locales/{lng}/{ns}.json`), recursos compartidos versionados (`/shared-assets/...`: logotipos, retratos `-leader`, mapas `topojson` con sus variantes `real_{level}`), la emisión de vídeo en directo y el marcado de los avisos oficiales (el texto del aviso lo devuelve `elecciones29n_get_status`).
- **Enlaces oficiales.** `official_url` apunta a rutas de la aplicación de página única de la web. La web responde a esas URL con HTTP 404 y la estructura de la aplicación, que después muestra la página en un navegador; las herramientas que solo comprueban el código HTTP pueden considerarlas enlaces rotos.
- **Cliente no oficial.** La API es el backend propio de la web. No está documentada como API pública y puede cambiar o bloquear a los clientes automáticos sin previo aviso.
- **Comparaciones.** Las cifras de la elección anterior corresponden a las elecciones generales del 23 de julio de 2023 (convocatoria `07-23`).
- **Endpoint alojado.** Todavía no está disponible; debe usarse la instalación local.

## Privacidad

No se necesita autenticación ni datos personales. El servidor solo reenvía a la web pública de resultados las peticiones necesarias para responder a la pregunta, con un User-Agent de navegador y una cabecera `Referer` que apunta a la propia web. No guarda nada en disco ni envía telemetría; su única salida de registro es la lista de peticiones a la API, escrita en la salida de error estándar del servidor. Los nombres de los candidatos en los resultados del Senado son información electoral pública, tal como la publica la web.

## Fuente de los datos y atribución

Los resultados los publica el **Ministerio del Interior (Gobierno de España)** en la web oficial de resultados de las elecciones generales del 29N, [resultados.29neleccionesgenerales.com](https://resultados.29neleccionesgenerales.com). Al reutilizar las cifras, debe citarse al Ministerio del Interior como fuente y enlazarse la `official_url` que acompaña a cada resultado; las condiciones de reutilización figuran en el aviso legal de la web.

**Este proyecto es independiente. No está vinculado al Ministerio del Interior, al Gobierno de España ni a ninguna administración electoral, ni cuenta con su respaldo o patrocinio.** Los resultados provisionales publicados la noche electoral son informativos; los resultados definitivos proceden del escrutinio general que realizan las juntas electorales.

## Enlaces

- [Web oficial de resultados](https://resultados.29neleccionesgenerales.com)
- [Model Context Protocol](https://modelcontextprotocol.io)
- [Catálogo de cámaras, niveles, fases e identificadores](Resources/Catalogue.es.md)
- [Guía de uso enviada al cliente](Resources/elecciones29n_mcp_instructions.md) (en inglés)

## Trabajo en curso y aviso legal

### Trabajo en curso

Este proyecto está en desarrollo activo. Las herramientas de mesas y actas dependen de endpoints que
la web aún no había publicado cuando se escribieron.

### Aviso legal

Este repositorio y su contenido se ofrecen únicamente con fines informativos y técnicos. El uso de este código es responsabilidad de quien lo utiliza.

El software se proporciona **"tal cual"**, sin garantía de ningún tipo, ni expresa ni implícita. Las cifras que devuelve se copian de la web oficial en el momento de la consulta y pueden estar incompletas, ser provisionales o estar desactualizadas.

Al usar este repositorio, se acepta que:
- Corresponde a quien lo usa revisar y probar el código antes de emplearlo en cualquier entorno de producción o crítico.
- Cualquier cifra relevante debe contrastarse con la web oficial antes de darla por buena.
- Los autores **no son responsables** de ningún daño directo, indirecto o consecuente derivado del uso de este software.

## Mantenimiento del paquete y contribuciones

Cualquier contribución es bienvenida y debe hacerse mediante *pull requests* o incidencias (*issues*).
Las *pull requests* deben incluir pruebas y documentación actualizadas. Si cambia la funcionalidad, hay
que añadir o actualizar los docstrings de las herramientas (las descripciones que lee el asistente).

## Licencia

El código de este proyecto se distribuye bajo la [licencia MIT](LICENSE).
