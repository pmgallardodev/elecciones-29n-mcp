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
[Aplicaciones compatibles](#aplicaciones-compatibles) ·
[Herramientas disponibles](#herramientas-disponibles) ·
[Datos disponibles](#datos-disponibles)

[Inglés](README.md) · **Español**

</div>

---

Acceso directo a los resultados oficiales del 29N desde cualquier asistente de IA.

Este servidor permite que cualquier cliente MCP (Claude, Codex, Cursor, VS Code, Gemini CLI, Zed y [muchos otros](#aplicaciones-compatibles)) lea los resultados que el Ministerio del Interior publica en [resultados.29neleccionesgenerales.com](https://resultados.29neleccionesgenerales.com). Basta con preguntar en lenguaje natural, por ejemplo *"¿Cuál era la participación en Madrid a las 18:00 y cómo se compara con 2023?"*: el asistente comprueba la fase de publicación, localiza el territorio y responde con las cifras oficiales y un enlace a la página oficial.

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
- **Pensado para la noche electoral.** Ordena los territorios y se queda con los N primeros, sigue a una candidatura en cada territorio, desglosa una candidatura por provincias, enumera todos los senadores electos y compara el escrutinio de esta noche con el de la noche electoral de 2023.
- **Siempre con fuente.** Cada resultado incluye un objeto `source` con el organismo que publica, la página oficial, las URL de la API consultadas, la fase, el origen de los datos (provisional o definitivo) y la hora en que se obtuvieron los datos.
- **Tipado.** Cada herramienta declara un `outputSchema` y devuelve `structuredContent`, junto con una indicación `next_step` para el asistente.

## Contenido

- [Inicio rápido](#inicio-rápido)
- [Instalación](#instalación)
  - [Servidor alojado](#servidor-alojado)
  - [Ejecutar en local](#ejecutar-en-local)
  - [Conectar un cliente](#conectar-un-cliente)
  - [Configuración](#configuración)
- [Aplicaciones compatibles](#aplicaciones-compatibles)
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
   claude mcp add -s user elecciones29n -- uv run --directory /ruta/a/elecciones29n-mcp elecciones29n-mcp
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

En los ejemplos siguientes, `/ruta/a/elecciones29n-mcp` debe sustituirse por la ruta absoluta de la copia local. Lo que admite cada aplicación se resume en [Aplicaciones compatibles](#aplicaciones-compatibles).

#### Clientes de línea de comandos (una línea)

| Cliente | Comando |
| --- | --- |
| Claude Code | `claude mcp add -s user elecciones29n -- uv run --directory /ruta/a/elecciones29n-mcp elecciones29n-mcp` |
| Codex (OpenAI) | `codex mcp add elecciones29n -- uv run --directory /ruta/a/elecciones29n-mcp elecciones29n-mcp` |
| Gemini CLI | `gemini mcp add -s user elecciones29n uv run --directory /ruta/a/elecciones29n-mcp elecciones29n-mcp` |
| Qwen Code | `qwen mcp add elecciones29n uv run --directory /ruta/a/elecciones29n-mcp elecciones29n-mcp` |
| GitHub Copilot CLI | `copilot mcp add elecciones29n -- uv run --directory /ruta/a/elecciones29n-mcp elecciones29n-mcp` |
| Grok Build (xAI) | `grok mcp add elecciones29n -- uv run --directory /ruta/a/elecciones29n-mcp elecciones29n-mcp` |
| OpenCode | `opencode mcp add --global elecciones29n -- uv run --directory /ruta/a/elecciones29n-mcp elecciones29n-mcp` |
| Amp | `amp mcp add elecciones29n -- uv run --directory /ruta/a/elecciones29n-mcp elecciones29n-mcp` |
| Devin Desktop (antes Windsurf) | `devin mcp add elecciones29n -s user -- uv run --directory /ruta/a/elecciones29n-mcp elecciones29n-mcp` |
| Factory Droid | `droid mcp add elecciones29n "uv run --directory /ruta/a/elecciones29n-mcp elecciones29n-mcp"` |
| Kiro CLI | `kiro-cli mcp add --name elecciones29n --command uv --args '["run","--directory","/ruta/a/elecciones29n-mcp","elecciones29n-mcp"]' --scope global` |
| Auggie (CLI de Augment) | `auggie mcp add elecciones29n --command uv --args "run --directory /ruta/a/elecciones29n-mcp elecciones29n-mcp"` |
| VS Code (Local harness, obsoleto) | `code --add-mcp '{"name":"elecciones29n","type":"stdio","command":"uv","args":["run","--directory","/ruta/a/elecciones29n-mcp","elecciones29n-mcp"]}'` |

- Sin `-s user`, Claude Code y Gemini CLI registran el servidor solo para el proyecto actual. Qwen Code ya usa por defecto el ámbito de usuario.
- Grok Build también carga los servidores de `~/.claude.json`, `.cursor/mcp.json` y `.mcp.json`, así que si ya está configurado para Claude Code o Cursor no hace falta repetirlo.
- La CLI de Cursor (la orden `agent`) no tiene `mcp add`: lee el archivo de Cursor indicado más abajo, y `agent mcp list` muestra si el servidor se ha cargado.
- `code --add-mcp` escribe la configuración del Local harness de VS Code, que VS Code ha declarado obsoleto y retirará en febrero de 2027. Es preferible el [archivo `.mcp.json`](#clientes-con-formato-propio) del Copilot harness, el que se usa por defecto.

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
| Claude Desktop (Linux) | `~/.config/Claude/claude_desktop_config.json` |
| Cursor (editor y CLI) | `~/.cursor/mcp.json` (global) o `.cursor/mcp.json` (proyecto) |
| Devin Desktop (antes Windsurf) | `~/.config/devin/mcp_config.json` (Windows: `%APPDATA%\devin\mcp_config.json`) o `.devin/mcp_config.json` (proyecto) |
| Gemini CLI y Gemini Code Assist (VS Code) | `~/.gemini/settings.json` |
| Kiro (IDE y CLI) | `~/.kiro/settings/mcp.json` (usuario) o `.kiro/settings/mcp.json` (espacio de trabajo) |
| Antigravity | `~/.gemini/config/mcp_config.json` (global) o `.agents/mcp_config.json` (espacio de trabajo) |
| Junie (JetBrains) | `~/.junie/mcp/mcp.json` (usuario) o `.junie/mcp/mcp.json` (proyecto) |
| Trae | `.trae/mcp.json` (proyecto; hay que activar **Enable Project MCP**) |
| Cline | `cline_mcp_settings.json`, que se abre desde **MCP Servers › Configure › Configure MCP Servers** (Cline CLI: `~/.cline/data/settings/cline_mcp_settings.json`) |
| Continue | Cualquier archivo `.json` con este bloque en `.continue/mcpServers/` (MCP solo funciona en modo agente) |
| LM Studio | `~/.lmstudio/mcp.json` (Windows: `%USERPROFILE%\.lmstudio\mcp.json`), que también se abre desde **Program › Install › Edit mcp.json** |
| BoltAI (macOS) | `~/.boltai/mcp.json` |
| AnythingLLM | `anythingllm_mcp_servers.json` en la carpeta `storage/plugins` |
| Warp | `~/.warp/.mcp.json` |
| Kimi Code CLI | `~/.kimi-code/mcp.json` (usuario) o `.kimi-code/mcp.json` (proyecto) |

- Si Claude Desktop no consigue arrancar el servidor, se debe indicar en `"command"` la ruta absoluta de `uv` (la que devuelve `which uv` en macOS y Linux, o `where uv` en Windows).
- Para usar el [modo HTTP local](#ejecutar-en-local) en Cline, se añade `"type": "streamableHttp"` junto a `"url"`; sin él, Cline se conecta por SSE.

#### Clientes con formato propio

<details>
<summary>VS Code con GitHub Copilot (<code>.mcp.json</code> o <code>~/.copilot/mcp-config.json</code>): clave <code>mcpServers</code> con <code>type</code> y <code>tools</code></summary>

Es el formato del Copilot harness, el que VS Code usa por defecto. Se guarda en `.mcp.json` en la raíz del espacio de trabajo, o en `~/.copilot/mcp-config.json` (el archivo que también usa GitHub Copilot CLI) para cargarlo en todos los espacios de trabajo. `"tools": ["*"]` activa todas las herramientas del servidor.

```json
{
	"mcpServers": {
		"elecciones29n": {
			"type": "stdio",
			"command": "uv",
			"args": ["run", "--directory", "/ruta/a/elecciones29n-mcp", "elecciones29n-mcp"],
			"tools": ["*"]
		}
	}
}
```

</details>

<details>
<summary>Local harness de VS Code (obsoleto), Visual Studio y GitHub Copilot para JetBrains, Eclipse y Xcode: clave <code>servers</code> y un <code>type</code></summary>

| Cliente | Dónde |
| --- | --- |
| VS Code, Local harness | `.vscode/mcp.json` (espacio de trabajo) o el `mcp.json` del perfil de usuario. Obsoleto: VS Code retirará el Local harness en febrero de 2027. |
| Visual Studio 2022 17.14 o posterior, Visual Studio 2026 | `%USERPROFILE%\.mcp.json`, o `.mcp.json` junto a la solución |
| GitHub Copilot para JetBrains | Chat de Copilot › **Agent** › icono de herramientas › **Add MCP Tools** |
| GitHub Copilot para Eclipse | **Preferences › GitHub Copilot › MCP** |
| GitHub Copilot para Xcode | Ajustes de GitHub Copilot › **MCP** › **Edit Config** |

En los planes Copilot Business y Enterprise, un administrador debe activar la directiva **MCP servers in Copilot**, desactivada por defecto.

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

Codex espera 10 segundos a que arranque un servidor. Si el primer arranque agota ese tiempo mientras `uv` instala las dependencias, se puede añadir `startup_timeout_sec = 30` a la entrada. Esta sugerencia no se ha probado con este servidor.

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
<summary>Kilo Code (<code>kilo.jsonc</code>): clave <code>mcp</code>, <code>type: "local"</code> y <code>command</code> como lista</summary>

Se guarda en `kilo.json` o `kilo.jsonc` en la raíz del proyecto (o en `.kilo/`), o en `~/.config/kilo/kilo.jsonc` para cargarlo en todos los proyectos. El servidor también puede añadirse desde **Settings › MCP**.

```json
{
	"mcp": {
		"elecciones29n": {
			"type": "local",
			"command": ["uv", "run", "--directory", "/ruta/a/elecciones29n-mcp", "elecciones29n-mcp"],
			"enabled": true
		}
	}
}
```

</details>

<details>
<summary>Muse Code (<code>~/.config/muse/settings.json</code>): clave <code>mcpServers</code> con <code>type</code> y <code>schema_version</code></summary>

El archivo debe incluir `"schema_version": 1`; si ya existe, se añade solo la entrada `mcpServers`. Los archivos antiguos usan la clave heredada `mcp_servers` (con `transport`); no deben convivir ambas claves en el mismo archivo, porque entonces Muse Code desactiva MCP durante la sesión. El `mode` de un servidor es `required` por defecto, y toda la ejecución se interrumpe si un servidor obligatorio no arranca; se puede indicar `"mode": "optional"` en la entrada para que la ejecución continúe sin él.

```json
{
	"schema_version": 1,
	"mcpServers": {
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

En Windows el archivo es `%APPDATA%\Block\goose\config\config.yaml`. También se puede ejecutar `goose configure` y elegir **Add Extension › Command-line Extension**.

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
<summary>Crush (<code>~/.config/crush/crushrc</code>): una línea <code>mcp add</code> en el archivo</summary>

Esta línea se añade a `~/.config/crush/crushrc` (Windows: `%USERPROFILE%\.config\crush\crushrc`). Es una orden interna de crushrc, no una orden de la shell. `--args` se repite una vez por argumento.

```bash
mcp add elecciones29n --command uv --args run --args --directory --args /ruta/a/elecciones29n-mcp --args elecciones29n-mcp
```

</details>

#### Clientes que se configuran en la aplicación

Estos clientes añaden el servidor desde su propia pantalla de ajustes. Se indica `uv` como orden y `run --directory /ruta/a/elecciones29n-mcp elecciones29n-mcp` como argumentos, o se pega el [bloque JSON](#clientes-con-un-archivo-json) donde la aplicación permita importarlo.

| Cliente | Dónde |
| --- | --- |
| Jan | **Settings › MCP Servers › +** |
| Msty Studio | **Toolbox › Tools › Add New Tool**, y después se añade la herramienta a un *toolset* |
| Cherry Studio | **Settings › MCP Servers › Add**, o importando el bloque JSON |
| 5ire | La pantalla **Tools** |
| Raycast | La orden **Install MCP Server** (Raycast Pro) |
| Chatbox | **Settings › MCP › Add Server** (Chatbox 1.14 o posterior) |
| JetBrains AI Assistant | **Settings › Tools › AI Assistant › Model Context Protocol (MCP) › Add**, y se pega el bloque JSON |
| Augment Code | **Settings › MCP › Import from JSON**, y se pega el bloque JSON |
| Amazon Q Developer (complementos para IDE) | Chat › icono de herramientas › **+** |
| LibreChat | **MCP Settings › Add MCP** para servidores HTTP, o `mcpServers` en `librechat.yaml` para stdio |
| Open WebUI | **Admin Settings › Integrations › External Tool Servers**, con la URL del [HTTP local](#ejecutar-en-local) `http://localhost:8000/mcp` (Open WebUI no arranca servidores stdio) |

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

## Aplicaciones compatibles

> **Verificado el 2026-11-29** con la documentación, las notas de versión o el código fuente de cada fabricante (véase [Fuentes](#fuentes)). La compatibilidad con MCP cambia con rapidez: conviene revisar la fuente antes de dar por buena una celda.

Todas las aplicaciones de esta lista pueden llamar a las nueve herramientas. Las tablas indican qué más funciona:

| Columna | Significado |
| --- | --- |
| **stdio local** | Arranca el servidor en la propia máquina con `uv run` ([Ejecutar en local](#ejecutar-en-local)). |
| **HTTP local** | Se conecta a `http://localhost:8000/mcp` (`MCP_TRANSPORT=http`). |
| **Alojado** | Se conecta a un endpoint Streamable HTTP público. Se podrá usar cuando se publique el [servidor alojado](#servidor-alojado). |
| **Actas** | El modelo puede abrir un acta por sí mismo ([detalles](#las-actas-requieren-soporte-de-recursos)). |
| **Instrucciones** | La guía de uso del servidor (`instructions`) llega al modelo. |
| **Configuración** | Dónde se describe la configuración en [Conectar un cliente](#conectar-un-cliente). |

| Símbolo | Significado |
| --- | --- |
| ✅ | Compatible. |
| ◐ | Parcial: el modelo puede leer recursos, pero el PDF no le llega como documento (se descarta, se sustituye por un marcador o llega como texto base64). |
| U | Solo si el usuario adjunta el recurso o lo menciona con @. |
| ❌ | No compatible. |
| ? | Desconocido: no está documentado ni confirmado. |
| ✂ 4.096 | Solo llegan al modelo los primeros 4.096 caracteres de las instrucciones. |
| (512) | Se pasan al modelo; la documentación del cliente indica que los primeros 512 caracteres deben entenderse por sí solos. |
| Bajo demanda | Las instrucciones se cargan desde el principio solo para los servidores de una lista de permitidos. |
| \* | Probable: se deduce del código fuente, de notas de versión o de incidencias, no de la documentación. |

### Aplicaciones de chat de escritorio

| Aplicación | stdio local | HTTP local | Alojado | Actas | Instrucciones | Configuración |
| --- | --- | --- | --- | --- | --- | --- |
| Claude Desktop (macOS, Windows, Linux) | ✅ | ❌ | ✅ | ❌\* | ? local, ❌\* remoto | [Archivo JSON](#clientes-con-un-archivo-json) |
| LM Studio | ✅ | ✅\* | ✅ | ? | ? | [Archivo JSON](#clientes-con-un-archivo-json) |
| Jan | ✅ | ✅ | ✅ | ? | ? | [En la aplicación](#clientes-que-se-configuran-en-la-aplicación) |
| Msty Studio | ✅ | ✅ | ✅ | ? | ? | [En la aplicación](#clientes-que-se-configuran-en-la-aplicación) |
| Cherry Studio | ✅\* | ✅\* | ✅\* | ? | ? | [En la aplicación](#clientes-que-se-configuran-en-la-aplicación) |
| 5ire | ✅ | ✅\* | ✅\* | ✅\* | ? | [En la aplicación](#clientes-que-se-configuran-en-la-aplicación) |
| BoltAI (macOS) | ✅ | ? | ? | ? | ? | [Archivo JSON](#clientes-con-un-archivo-json) |
| Raycast (macOS, Windows) | ✅ | ✅ | ✅ | ? | ? | [En la aplicación](#clientes-que-se-configuran-en-la-aplicación) |
| Chatbox | ✅ | ✅\* | ✅\* | ? | ? | [En la aplicación](#clientes-que-se-configuran-en-la-aplicación) |
| AnythingLLM | ✅ | ✅ | ✅ | ? | ? | [Archivo JSON](#clientes-con-un-archivo-json) |
| LibreChat (autoalojado) | ✅ | ✅ | ✅ | ? | ✅ | [En la aplicación](#clientes-que-se-configuran-en-la-aplicación) |
| Open WebUI (autoalojado) | ❌ | ✅ | ✅ | ❌ | ✅ | [En la aplicación](#clientes-que-se-configuran-en-la-aplicación) |

Claude Desktop accede a servidores remotos mediante conectores personalizados, que se conectan desde la nube de Anthropic: necesitan el endpoint alojado, no una URL de localhost. Sus marcas de actas e instrucciones proceden de incidencias abiertas ([#1247](https://github.com/anthropics/claude-ai-mcp/issues/1247), [#93](https://github.com/anthropics/claude-ai-mcp/issues/93)).

### Aplicaciones de chat web (solo remotas)

| Aplicación | stdio local | HTTP local | Alojado | Actas | Instrucciones | Configuración |
| --- | --- | --- | --- | --- | --- | --- |
| Claude.ai | ❌ | ❌ | ✅ | U\* | ❌\* | [Alojado](#a-la-espera-del-endpoint-alojado) |
| ChatGPT | ❌ | ❌ | ✅ | ? | ✅ (512) | [Alojado](#a-la-espera-del-endpoint-alojado) |
| Perplexity (web, Mac) | ❌ | ❌ | ✅ | ? | ? | [Alojado](#a-la-espera-del-endpoint-alojado) |
| Le Chat (Mistral) | ❌ | ❌ | ✅ | ❌ | ? | [Alojado](#a-la-espera-del-endpoint-alojado) |
| Aplicación Gemini | ❌ | ❌ | ✅\* | ? | ✅\* | [Alojado](#a-la-espera-del-endpoint-alojado) |

### IDE y editores

| Aplicación | stdio local | HTTP local | Alojado | Actas | Instrucciones | Configuración |
| --- | --- | --- | --- | --- | --- | --- |
| VS Code con GitHub Copilot | ✅ | ✅ | ✅ | ? | Bajo demanda\* | [Formato propio](#clientes-con-formato-propio) |
| VS Code, Local harness (obsoleto) | ✅ | ✅ | ✅ | U | ✅ | [Formato propio](#clientes-con-formato-propio) |
| Visual Studio 2022 17.14+ y 2026 (Windows) | ✅ | ✅ | ✅ | U | ✅\* | [Formato propio](#clientes-con-formato-propio) |
| JetBrains AI Assistant | ✅ | ✅ | ✅ | ? | ? | [En la aplicación](#clientes-que-se-configuran-en-la-aplicación) |
| Junie (JetBrains) | ✅ | ✅ | ✅ | ? | ? | [Archivo JSON](#clientes-con-un-archivo-json) |
| Cursor | ✅ | ✅ | ✅ | ✅\* | ? | [Archivo JSON](#clientes-con-un-archivo-json) |
| Devin Desktop (antes Windsurf) | ✅ | ✅ | ✅ | ? | ? | [Línea de comandos](#clientes-de-línea-de-comandos-una-línea) |
| Zed | ✅ | ✅ | ✅ | ❌ | ❌ | [Formato propio](#clientes-con-formato-propio) |
| Kiro | ✅ | ✅ | ✅ | U | ? | [Archivo JSON](#clientes-con-un-archivo-json) |
| Antigravity | ✅ | ✅ | ✅ | ✅ CLI (`agy`), ? aplicación | ✅\* | [Archivo JSON](#clientes-con-un-archivo-json) |
| Trae (Windows, macOS) | ✅ | ✅ | ✅ | ❌ | ❌ | [Archivo JSON](#clientes-con-un-archivo-json) |
| Eclipse (GitHub Copilot) | ✅ | ✅ | ✅ | ? | ? | [Formato propio](#clientes-con-formato-propio) |

Es probable que Xcode 26.3 y posteriores puedan usar servidores MCP mediante sus integraciones de Claude Agent y Codex; no se ha confirmado en la documentación de Apple. GitHub Copilot para Xcode figura entre las extensiones de IDE.

### Extensiones de IDE

| Aplicación | stdio local | HTTP local | Alojado | Actas | Instrucciones | Configuración |
| --- | --- | --- | --- | --- | --- | --- |
| Cline (VS Code, CLI) | ✅ | ✅ | ✅ | ? | ❌\* | [Archivo JSON](#clientes-con-un-archivo-json) |
| Kilo Code | ✅ | ✅ | ✅ | ✅ | ✅ | [Formato propio](#clientes-con-formato-propio) |
| Continue (VS Code, JetBrains) | ✅ | ✅ | ✅ | ❌ (solo recursos de texto, mediante mención con @) | ❌\* | [Archivo JSON](#clientes-con-un-archivo-json) |
| Augment Code (VS Code, JetBrains) | ✅ | ✅ | ✅ | ? | ? | [En la aplicación](#clientes-que-se-configuran-en-la-aplicación) |
| GitHub Copilot para JetBrains | ✅ | ✅ | ✅ | ? | ? | [Formato propio](#clientes-con-formato-propio) |
| GitHub Copilot para Xcode (macOS) | ✅ | ✅ | ✅ | ? | ? | [Formato propio](#clientes-con-formato-propio) |
| Gemini Code Assist (VS Code, IntelliJ; vista previa) | ✅ | ✅ | ✅ | ? | ? | [Archivo JSON](#clientes-con-un-archivo-json) |
| Amazon Q Developer (complementos para IDE) | ✅ | ✅ | ✅ | ? | ? | [En la aplicación](#clientes-que-se-configuran-en-la-aplicación) |

Cline está desplegando una nueva extensión basada en su SDK que solo expone herramientas al modelo; la extensión anterior conserva la herramienta `access_mcp_resource`. Según algunas fuentes, los complementos de Amazon Q Developer para IDE dejarán de tener soporte el 30 de abril de 2027 y sus usuarios pasarán a Kiro; no se ha confirmado en la documentación de AWS.

### Agentes de línea de comandos

| Aplicación | stdio local | HTTP local | Alojado | Actas | Instrucciones | Configuración |
| --- | --- | --- | --- | --- | --- | --- |
| Claude Code | ✅ | ✅ | ✅ | ✅\* | ✂ 4.096 | [Línea de comandos](#clientes-de-línea-de-comandos-una-línea) |
| Codex CLI | ✅ | ✅ | ✅ | ◐ | ✅ (512) | [Línea de comandos](#clientes-de-línea-de-comandos-una-línea) |
| Gemini CLI | ✅ | ✅ | ✅ | ❌ (solo recursos listados) | ✅ | [Línea de comandos](#clientes-de-línea-de-comandos-una-línea) |
| Qwen Code | ✅ | ✅ | ✅ | ✅\* | ✅ | [Línea de comandos](#clientes-de-línea-de-comandos-una-línea) |
| GitHub Copilot CLI | ✅ | ✅ | ✅ | ? | Bajo demanda | [Línea de comandos](#clientes-de-línea-de-comandos-una-línea) |
| Grok Build (xAI) | ✅ | ✅ | ✅ | ✅\* | ✅\* | [Línea de comandos](#clientes-de-línea-de-comandos-una-línea) |
| OpenCode | ✅ | ✅ | ✅ | ✅ | ✅ | [Línea de comandos](#clientes-de-línea-de-comandos-una-línea) |
| Amp | ✅ | ✅ | ✅ | ? | ? | [Línea de comandos](#clientes-de-línea-de-comandos-una-línea) |
| Cursor CLI | ✅ | ✅ | ✅ | ? | ? | [Archivo JSON](#clientes-con-un-archivo-json) |
| Goose | ✅ | ✅ | ✅ | ◐ | ✅ | [Formato propio](#clientes-con-formato-propio) |
| Crush | ✅ | ✅ | ✅ | ◐ | ❌\* | [Formato propio](#clientes-con-formato-propio) |
| Muse Code (Meta) | ✅ | ✅ | ✅ | ? | ? | [Formato propio](#clientes-con-formato-propio) |
| Warp | ✅ | ✅ | ✅ | ? | ? | [Archivo JSON](#clientes-con-un-archivo-json) |
| Kimi Code CLI | ✅ | ✅ | ✅ | ❌ | ? | [Archivo JSON](#clientes-con-un-archivo-json) |
| Factory Droid | ✅ | ✅ | ✅ | ? | ? | [Línea de comandos](#clientes-de-línea-de-comandos-una-línea) |
| Kiro CLI | ✅ | ✅ | ✅ | U | ? | [Línea de comandos](#clientes-de-línea-de-comandos-una-línea) |
| Auggie (CLI de Augment) | ✅ | ✅ | ✅ | ? | ? | [Línea de comandos](#clientes-de-línea-de-comandos-una-línea) |

### Frameworks y SDK

Para uso programático. En la columna **Actas**, *herramienta del modelo* significa que el framework da al modelo una herramienta para leer recursos, y *el propio código* significa que solo los lee cuando el código lo pide.

| Framework | stdio local | HTTP local | Alojado | Actas | Instrucciones | Cómo conectar |
| --- | --- | --- | --- | --- | --- | --- |
| Claude Agent SDK | ✅ | ✅ | ✅ | Herramienta del modelo (`ReadMcpResourceTool`, guarda los archivos binarios en disco) | ✂ 4.096 | Opción `mcpServers` de `query()` |
| OpenAI Agents SDK | ✅ | ✅ | ✅ | El propio código (`read_resource`) | ? | `MCPServerStdio`, `MCPServerStreamableHttp` |
| Google ADK | ✅ | ✅ | ✅ | Herramienta del modelo con `use_mcp_resources=True` | ? | `McpToolset` |
| Pydantic AI | ✅ | ✅ | ✅ | El propio código (`read_resource`) | ✅ (`include_instructions=True`) | `MCPToolset` |
| LlamaIndex | ✅ | ✅ | ✅ | El propio código (`read_resource`) | ? | `McpToolSpec` con `BasicMCPClient` |
| Vercel AI SDK | ✅ | ✅ | ✅ | El propio código (`readResource`) | ✅ (`client.instructions`) | `createMCPClient` |
| Microsoft Agent Framework | ✅ | ✅ | ✅ | ? | ? | `MCPStdioTool`, `MCPStreamableHTTPTool` |
| LangChain | ✅ | ✅ | ✅ | ❌ (aún sin soporte de recursos) | ? | `MCPAdapter` en `langchain[mcp]` (beta) |
| mcp-use | ✅ | ✅ | ✅ | El propio código (`read_resource`) | ? | `MCPClient` |
| API de Anthropic (conector MCP) | ❌ | ❌ | ✅ | ❌ (solo herramientas) | ? | `mcp_servers` con una herramienta `mcp_toolset` |
| API Responses de OpenAI (MCP remoto) | ❌ | ❌ | ✅ | ? | ? | Una herramienta de tipo `mcp` con `server_url` |

### Las actas requieren soporte de recursos

`elecciones29n_get_tally_sheet` devuelve los metadatos de un acta y un `resource_link`. El documento en sí (un PDF o una imagen) es un [recurso](#herramientas-disponibles) que el cliente debe leer con `resources/read`, y solo algunos clientes permiten que el modelo lo haga por su cuenta. Todo lo demás funciona en todas las aplicaciones anteriores; solo abrir el acta depende de esto.

- **El modelo abre el acta por sí mismo:** OpenCode, Kilo Code y la CLI de Antigravity; probablemente también Claude Code, Qwen Code, Grok Build, Cursor y 5ire. Claude Agent SDK y Google ADK dan al modelo una herramienta de recursos.
- **El modelo lee recursos, pero el PDF no le llega como documento:** Codex CLI, Goose y Crush.
- **Solo si el usuario lo adjunta:** VS Code (Local harness), Visual Studio, Kiro y Kiro CLI; probablemente también Claude.ai.
- **En ningún caso:** Zed, Trae, Continue (solo recursos de texto), Gemini CLI (solo recursos listados), Le Chat, Open WebUI y Kimi Code CLI; probablemente también Claude Desktop.

### A la espera del endpoint alojado

Estos servicios se conectan a los servidores MCP desde su propia nube, así que no pueden llegar a `http://localhost:8000/mcp` ni a un servidor stdio. Podrán usar este servidor cuando se publique el [endpoint alojado](#servidor-alojado):

| Servicio | Dónde se añade | Requisitos |
| --- | --- | --- |
| Claude.ai, y los conectores personalizados de Claude Desktop | **Customize › Connectors › Add custom connector** | El plan Free admite un conector personalizado; en los planes Team y Enterprise lo añade un Owner |
| ChatGPT | **Plugins › + › Add custom MCP server** (modo desarrollador) | Plan Business, Enterprise o Edu (Pro: solo lectura y consulta) y el permiso de administración para crear complementos con servidores MCP |
| Perplexity | **Plugins › Add custom › Add MCP connector** | En organizaciones, un administrador debe activar "Allow members to add custom connectors" (desactivado por defecto) |
| Le Chat (Mistral) | **Connectors › + Add Connector › Custom MCP Connector** | Solo administradores |
| Aplicación Gemini | Modo desarrollador (`gemini.google.com/devmode`) | Despliegue limitado |
| API de Anthropic | Parámetro `mcp_servers` del conector MCP (beta) | La URL debe empezar por `https://` |
| API Responses de OpenAI | Una herramienta de tipo `mcp` | Una URL pública, o un Secure MCP Tunnel |

**No incluidos:** Roo Code (repositorio archivado en mayo de 2026), Void (archivado en junio de 2026), Aider (sin cliente MCP integrado) y el `kimi-cli` de Python (sustituido por Kimi Code CLI). Windsurf es ahora Devin Desktop.

### Fuentes

Una fuente principal por aplicación, consultada el 2026-11-29.

- **Aplicaciones de chat de escritorio:** [Claude Desktop](https://modelcontextprotocol.io/docs/develop/connect-local-servers) · [LM Studio](https://lmstudio.ai/docs/app/mcp) · [Jan](https://docs.jan.ai/desktop/mcp) · [Msty Studio](https://docs.msty.ai/studio/v3/toolbox/tools) · [Cherry Studio](https://github.com/CherryHQ/cherry-studio) · [5ire](https://github.com/nanbingxyz/5ire) · [BoltAI](https://help.boltai.com/en/articles/0378405-use-web-search-and-local-file-tools-in-boltai-v2) · [Raycast](https://manual.raycast.com/ai/model-context-protocol) · [Chatbox](https://docs.chatboxai.app/en/guides/mcp) · [AnythingLLM](https://docs.anythingllm.com/mcp-compatibility/overview) · [LibreChat](https://www.librechat.ai/docs/features/mcp) · [Open WebUI](https://docs.openwebui.com/features/extensibility/mcp.md)
- **Aplicaciones de chat web:** [Claude.ai](https://claude.com/docs/connectors/custom/remote-mcp) · [ChatGPT](https://help.openai.com/en/articles/12584461-developer-mode-and-mcp-connectors) · [Perplexity](https://www.perplexity.ai/help-center/en/articles/11502712-local-and-remote-mcps-for-perplexity) · [Le Chat](https://docs.mistral.ai/le-chat/knowledge-integrations/connectors/mcp-connectors) · [Aplicación Gemini](https://developers.google.com/connected-apps/mcp)
- **IDE y editores:** [VS Code](https://code.visualstudio.com/docs/agents/reference/mcp-configuration) · [Visual Studio](https://learn.microsoft.com/en-us/visualstudio/ide/mcp-servers) · [JetBrains AI Assistant](https://www.jetbrains.com/help/ai-assistant/mcp.html) · [Junie](https://junie.jetbrains.com/docs/junie-cli-mcp-configuration.html) · [Cursor](https://cursor.com/docs/context/mcp) · [Devin Desktop](https://docs.devin.ai/cli/extensibility/mcp/configuration) · [Zed](https://zed.dev/docs/ai/mcp) · [Kiro](https://kiro.dev/docs/mcp/configuration/) · [Antigravity](https://antigravity.google/docs/mcp) · [Trae](https://docs.trae.ai/ide/add-mcp-servers) · [Eclipse](https://docs.github.com/en/copilot/how-tos/provide-context/use-mcp/extend-copilot-chat-with-mcp?tool=eclipse)
- **Extensiones de IDE:** [Cline](https://docs.cline.bot/mcp/configuring-mcp-servers) · [Kilo Code](https://kilo.ai/docs/features/mcp/using-mcp-in-kilo-code) · [Continue](https://docs.continue.dev/customize/deep-dives/mcp) · [Augment Code](https://docs.augmentcode.com/setup-augment/mcp) · [GitHub Copilot para JetBrains y Xcode](https://docs.github.com/en/copilot/how-tos/copilot-in-your-ide/customize-copilot/extend-copilot-with-tools-and-context/extend-copilot-chat-with-mcp) · [Gemini Code Assist](https://docs.cloud.google.com/gemini/docs/codeassist/use-agentic-chat-pair-programmer) · [Amazon Q Developer](https://docs.aws.amazon.com/amazonq/latest/qdeveloper-ug/mcp-ide.html)
- **Agentes de línea de comandos:** [Claude Code](https://code.claude.com/docs/en/mcp) · [Codex CLI](https://learn.chatgpt.com/docs/extend/mcp?surface=cli) · [Gemini CLI](https://geminicli.com/docs/tools/mcp-server/) · [Qwen Code](https://qwenlm.github.io/qwen-code-docs/en/users/features/mcp/) · [GitHub Copilot CLI](https://docs.github.com/en/copilot/how-tos/copilot-cli/customize-copilot/add-mcp-servers) · [Grok Build](https://docs.x.ai/build/features/mcp-servers) · [OpenCode](https://opencode.ai/docs/mcp-servers/) · [Amp](https://ampcode.com/docs/customize/mcp) · [Cursor CLI](https://cursor.com/docs/cli/mcp) · [Goose](https://goose-docs.ai/docs/getting-started/using-extensions) · [Crush](https://github.com/charmbracelet/crush/blob/main/docs/config/README.md) · [Muse Code](https://dev.meta.ai/docs/muse-code/extending) · [Warp](https://docs.warp.dev/agents/capabilities/mcp/) · [Kimi Code CLI](https://moonshotai.github.io/kimi-code/en/customization/mcp) · [Factory Droid](https://docs.factory.com/cli/configuration/mcp) · [Kiro CLI](https://kiro.dev/docs/reference/cli-commands/) · [Auggie](https://docs.augmentcode.com/cli/integrations)
- **Frameworks y SDK:** [Claude Agent SDK](https://code.claude.com/docs/en/agent-sdk/mcp) · [OpenAI Agents SDK](https://openai.github.io/openai-agents-python/mcp/) · [Google ADK](https://adk.dev/tools-custom/mcp-tools/) · [Pydantic AI](https://pydantic.dev/docs/ai/mcp/client/) · [LlamaIndex](https://developers.llamaindex.ai/python/framework-api-reference/tools/mcp/) · [Vercel AI SDK](https://ai-sdk.dev/docs/ai-sdk-core/mcp-tools) · [Microsoft Agent Framework](https://learn.microsoft.com/en-us/agent-framework/agents/tools/local-mcp-tools) · [LangChain](https://docs.langchain.com/oss/python/langchain/mcp/index) · [mcp-use](https://docs.mcp-use.com/python/client/client-configuration) · [API de Anthropic](https://platform.claude.com/docs/en/agents-and-tools/mcp-connector) · [API Responses de OpenAI](https://developers.openai.com/api/docs/guides/tools-connectors-mcp)

## Preguntas de ejemplo

- "¿Cuál fue la participación en España a las 18:00 y cómo se compara con 2023?"
- "¿Cuántas mesas se constituyeron en la provincia de Sevilla?"
- "¿Cuál es la participación en cada provincia de Andalucía?"
- "¿Cuántos escaños tiene ahora cada partido en el Congreso y qué porcentaje está escrutado?"
- "¿Qué partido gana en cada provincia?"
- "¿En qué provincias está más ajustado el último escaño?"
- "¿Qué municipios de Madrid tuvieron la participación más alta?"
- "¿Dónde creció más VOX respecto a 2023 en Badajoz?"
- "¿Cómo le va al PSOE en cada provincia?"
- "¿Cómo se compara el voto del PP de esta noche con el de la noche electoral de 2023?"
- "¿Quién ha sido elegido senador por Madrid?"
- "Enumera todos los senadores electos."
- "¿Se han publicado ya los archivos oficiales de resultados por mesa?"
- "¿Qué mesas tiene mi local electoral y puedo ver el acta de una de ellas?"
- "¿Cómo aparece Compromís en los resultados y cuáles son sus siglas y su color?"

## Herramientas disponibles

El servidor ofrece nueve herramientas de solo lectura. No guarda estado: las herramientas se encadenan pasando los valores `scope_id` que devuelve la búsqueda (y los códigos de mesa que devuelve `elecciones29n_get_polling_stations`). Todas las herramientas salvo `elecciones29n_get_status` reciben un único objeto `params`.

| Paso | Herramienta | Descripción |
| --- | --- | --- |
| 1 | `elecciones29n_get_status` | Estado de la publicación: fase actual (0 constitución, 1 participación, 2 escrutinio), avance de participación anunciado por la configuración (orientativo), origen de datos activo (`pro` provisional o `def` definitivo), si se publican las actas, aviso oficial, enlaces de descarga oficiales (`downloads`, cuando se publican) y versiones de los datos. No recibe argumentos. |
| 2 | `elecciones29n_search_scopes` | Busca territorios (ámbitos) por nombre o código oficial del territorio, sin distinguir tildes, mayúsculas ni orden de las palabras. Devuelve `scope_id`, `code`, nivel, `parents` (para distinguir homónimos), `child_levels` y la página oficial. Con `level=110` localiza locales electorales; con `parent_scope_id` (un municipio) y `level=110` lista los locales electorales de ese municipio (`polling_places` indica cuántos tiene). |
| 3 | `elecciones29n_get_scope_results` | Resultados de un territorio: mesas constituidas, avances de participación comparados con 2023 y, desde la fase 2, totales de votos, candidaturas (votos, %, escaños, variación respecto a 2023; en el Senado, solo escaños), candidatos al Senado y el escrutinio del Senado de 2023 como tabla aparte, el porcentaje del censo escrutado (el titular de la web) y, en las provincias del Congreso, la pugna por el último escaño. Opcionalmente resume cada territorio hijo de un nivel: ordenados (`children_sort_by`, los N primeros con `children_limit`), siguiendo a una candidatura (`children_party`) y, con `children_detail="full"`, con todas las candidaturas de cada hijo y su porcentaje de 2023. Las candidaturas del Congreso incluyen además las cifras de la noche electoral de 2023 (`provisional_*`) para una comparación homogénea esta noche. Durante el escrutinio, la constitución y la participación proceden de los datos de la jornada. |
| 4 | `elecciones29n_get_winners_map` | La candidatura ganadora o en cabeza de cada territorio hijo de un ámbito (por ejemplo, cada provincia de España), con sus escaños y el porcentaje del censo escrutado, más un recuento por candidatura. Cada entrada indica si es el ganador oficial, un líder calculado o un empate. Puede ordenar los territorios (`sort_by`, `order`, los N primeros con `limit`) y seguir a una candidatura (`party`). Solo en la fase 2. |
| 5 | `elecciones29n_get_party_breakdown` | Una candidatura, ampliada a su agrupación (PSOE incluye PSC), en España y en cada provincia: votos, %, escaños, posición, porcentaje de 2023 y diferencia, con una sola petición. Solo Congreso. Solo en la fase 2. |
| 6 | `elecciones29n_get_elected` | Todos los senadores electos (nombre, candidatura, votos, circunscripción), los senadores por candidatura y el avance de cada circunscripción del Senado, en una sola llamada y sin `scope_id`. Para el Congreso indica que no se publican los nombres de los diputados electos. Solo en la fase 2. |
| 7 | `elecciones29n_list_parties` | Candidaturas de la convocatoria del 29N (código, siglas, nombre, color y agrupación), con filtro opcional por una palabra del nombre o de las siglas. |
| 8 | `elecciones29n_get_polling_stations` | Mesas de un local electoral (nivel 110): código, etiqueta corta (distrito-sección-letra) y si cada una está escrutada. |
| 9 | `elecciones29n_get_tally_sheet` | Metadatos del acta de una mesa (fechas de envío y de procesamiento, tamaño, SHA-256) y la URI del recurso que sirve el PDF. Solo cuando la web publica las actas. |

Parámetros (todos dentro de `params`):

| Herramienta | Parámetros |
| --- | --- |
| `elecciones29n_search_scopes` | `queries` (1–15 términos; obligatorio salvo que se indique `parent_scope_id`), `chamber` (`congreso` por defecto \| `senado`), `level` (número o nombre, opcional), `parent_scope_id` (opcional: solo los territorios situados directamente debajo de ese ámbito), `limit` (1–100, por defecto 20) |
| `elecciones29n_get_scope_results` | `scope_id` (24 caracteres hexadecimales, obligatorio), `chamber`, `data_source` (`auto` por defecto \| `pro` \| `def`), `children_level` (número o nombre, opcional), `children_limit` (1–500, por defecto 60, se aplica después de ordenar), `children_sort_by` (`name`, `turnout_pct`, `delta_turnout_pct`, `census_counted_pct`, `total_votes`, `leader_votes_pct`, `party_votes_pct`, `party_delta_pct`, `last_seat_votes_short`), `children_order` (`asc` \| `desc`), `children_party` (código, siglas o palabras del nombre), `children_detail` (`summary` por defecto \| `full`); las opciones `children_*` requieren `children_level` |
| `elecciones29n_get_winners_map` | `scope_id` (obligatorio), `level` (número o nombre, obligatorio; `circunscripciones` para todas las circunscripciones del Senado), `chamber`, `data_source`, `limit` (1–1000, por defecto 200, se aplica después de ordenar), `sort_by` (`name`, `census_counted_pct`, `turnout_pct`, `winner_votes_pct`, `winner_seats`, `party_votes_pct`, `last_seat_votes_short`), `order` (`asc` \| `desc`), `party` |
| `elecciones29n_get_party_breakdown` | `party` (código, siglas o palabras del nombre, obligatorio), `chamber` (solo `congreso`), `data_source`, `sort_by` (`name`, `votes_pct`, `seats`, `delta_votes_pct`, `census_counted_pct`), `order` |
| `elecciones29n_get_elected` | `chamber` (`senado` \| `congreso`, obligatorio), `data_source` |
| `elecciones29n_list_parties` | `chamber`, `query` (opcional, hasta 100 caracteres) |
| `elecciones29n_get_polling_stations` | `scope_id` (un local electoral de nivel 110, obligatorio), `chamber`, `data_source` |
| `elecciones29n_get_tally_sheet` | `mesa_code` (código de mesa como `2807903650A`, obligatorio), `chamber` |

Los niveles se indican con un número o con un nombre en español o en inglés: `1` nacional, `20` comunidad, `30` provincia, `70` isla, `90` municipio, `100` distrito, `110` local. Véase el [catálogo](Resources/Catalogue.es.md#niveles).

El orden es descendente por defecto, salvo para `name` y `last_seat_votes_short` (primero los últimos escaños más ajustados); los territorios sin el valor van al final. Una candidatura indicada en `children_party` o `party` se amplía a su agrupación (PSOE incluye PSC, PSdeG-PSOE...). Véase [Ordenación y seguimiento de una candidatura](Resources/Catalogue.es.md#ordenación-y-seguimiento-de-una-candidatura).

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

Las nueve herramientas están anotadas con `readOnlyHint`, `idempotentHint` y `openWorldHint`, y sin `destructiveHint`.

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
| 5 | `elecciones29n_get_party_breakdown` | El código, las siglas o el nombre de una candidatura. Congreso, solo en la fase 2. |
| 6 | `elecciones29n_get_elected` | Un `chamber` (`senado` o `congreso`); sin `scope_id`. Solo en la fase 2. |
| 7 | `elecciones29n_list_parties` | Nada, o una palabra del nombre o de las siglas de un partido. En cualquier momento. |
| 8 | `elecciones29n_get_polling_stations` | El `scope_id` de un local electoral (nivel 110) del paso 2. |
| 9 | `elecciones29n_get_tally_sheet` | Un `code` de mesa del paso 8, cuando `scrutiny_records_available` sea `true`. |

## Datos disponibles

El servidor cubre las **2** cámaras de las elecciones generales del 29N (Congreso, 350 diputados;
Senado, 208 senadores), **3** fases de publicación y **8** niveles territoriales, desde España hasta
las mesas, con cada cifra en sus versiones provisional y definitiva y las elecciones de 2023 como
referencia de comparación.

El [`Resources/Catalogue.es.md`](Resources/Catalogue.es.md) recoge las cámaras, convocatorias, fases,
orígenes de datos, la comparación con 2023, niveles, claves de ordenación y seguimiento de una
candidatura, electos, descargas oficiales, identificadores de ejemplo, códigos de mesa, rutas de la web
oficial y endpoints de la API, junto con un glosario.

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
| `tools.py` | La instancia del servidor MCP, el recurso de instrucciones, la plantilla de recurso de actas y las nueve herramientas. |
| `client.py`, `cache.py` | Cliente HTTP de la API de resultados (reintentos, límite de concurrencia, caché sensible a versiones) y caché TTL en memoria. |
| `models.py` | Modelos Pydantic de entrada y salida (el origen de cada `outputSchema`). |
| `utils.py` | Búsqueda de territorios, selección de valores provisionales o definitivos y normalización de respuestas. |
| `config.py` | Variables de entorno, constantes de la elección y texto de instrucciones. |

`Resources/elecciones29n_mcp_instructions.md` es la guía de uso que el servidor envía al cliente; se incluye en el paquete. Sus primeros 600 caracteres contienen las reglas obligatorias y sus primeros 4.096 las nueve herramientas y la semántica clave, porque algunos clientes solo pasan al modelo el principio de las instrucciones (véase la columna **Instrucciones** de [Aplicaciones compatibles](#aplicaciones-compatibles)); debe mantenerse ese orden al editarla.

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
- **Ordenación y seguimiento de una candidatura.** `children_limit` y el `limit` del mapa de ganadores se aplican después de ordenar, así que conservan los N primeros; los territorios sin el valor de ordenación van al final. Las filas resumidas (el mapa de hijos de la noche y el mapa de ganadores) solo enumeran las 3 primeras candidaturas de cada territorio, así que `party_result: null` significa que la candidatura no está entre ellas, nunca cero. Una candidatura ambigua o desconocida produce un error.
- **Detalle completo de los hijos.** `children_detail="full"` da todas las candidaturas de cada hijo con su porcentaje de 2023 y la diferencia, y ocupa varias veces más que el resumen: en territorios amplios conviene indicar una candidatura y un `children_limit` pequeño. Sus filas no traen el marcador de ganador de la web, así que `leader_basis` es `inferred_leader` o `tie`, nunca `official`. Para las provincias de España (Congreso) se lee de los datos de la portada de la web en una sola petición (con la participación); el resumen sigue en el mapa de ganadores, que trae los marcadores de empate. Si no pueden leerse los datos completos, se devuelve el resumen con `children_warning`.
- **Desglose por candidatura.** `elecciones29n_get_party_breakdown` solo admite el Congreso (en el Senado se vota a cada candidato). Debe indicarse el `census_counted_pct` de cada territorio junto a sus cifras.
- **Electos.** `elecciones29n_get_elected` solo da nombres de senadores: la web nunca publica los nombres de los diputados electos (`names_published: false`). `elected` es `null` antes del escrutinio; mientras dura, las marcas de electo siguen el recuento actual y pueden cambiar, así que son provisionales. Las provincias de `unavailable_breakdowns` quedan pendientes (no se pudieron leer sus circunscripciones insulares). Eivissa y Formentera formaban una sola circunscripción en 2023 y en 2026 cada una elige un senador (su `note`). Los senadores designados por los parlamentos autonómicos no forman parte de estos resultados.
- **Comparación entre noches electorales.** Las cifras de la noche electoral no incluyen el voto exterior (CERA), que solo se suma en el escrutinio definitivo (`count.cera_note`). El escrutinio provisional de esta noche se compara con las cifras provisionales de 2023 (`provisional_turnout_pct` y, en cada candidatura del Congreso, `provisional_votes`, `provisional_votes_pct` y `provisional_seats`; los campos `provisional_delta_*` los calcula este servidor, solo con `pro` una vez iniciado el escrutinio) y el escrutinio final con las definitivas de 2023 (los `delta_*` oficiales, como en la web). En el Senado solo se conservan los escaños.
- **Descargas oficiales.** `elecciones29n_get_status` enumera los enlaces de descarga de la web (`downloads`, como los archivos de resultados por mesa «Resultados de mesa») cuando se publican, con `downloads_note` mientras tanto. Las herramientas no leen los archivos.
- **Mesas y actas.** `elecciones29n_get_polling_stations` y `elecciones29n_get_tally_sheet` usan endpoints deducidos del código de la web (`getScopesLocalMesa`, `getImagen`) que aún no estaban publicados cuando se escribieron: **no están validados en vivo**. Las actas tienen un límite de 10 MB, se aceptan en PDF, JPEG, PNG o TIFF (detectados por su firma; se tolera base64 URL-safe o sin relleno) y se sirven como recursos; sus cifras no se leen de forma automática. Se acepta una lista simple de mesas además de `{"mapa": [...]}`. Si durante el escrutinio no se puede leer la foto de participación del día, `next_step` indica el tipo de fallo (por ejemplo `Error 403`).
- **No disponible.** Resultados por local electoral o por mesa (la web no los publica: su API responde 403) y, por tanto, `official_url` de los locales electorales (`null` en `elecciones29n_search_scopes`; `source.official_url` es la página del municipio), logotipos y retratos de candidatos, geometría de los mapas, el contenido de los archivos de descarga (sus enlaces están en `downloads`) y otros recursos de presentación de la web: archivos de traducción (`/assets/locales/{lng}/{ns}.json`), recursos compartidos versionados (`/shared-assets/...`: logotipos, retratos `-leader`, mapas `topojson` con sus variantes `real_{level}`), la emisión de vídeo en directo y el marcado de los avisos oficiales (el texto del aviso lo devuelve `elecciones29n_get_status`).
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
