<div align="center">

# 29N Elections MCP

**Official results of Spain's general election of 29 November 2026, for any AI assistant.**

A [Model Context Protocol](https://modelcontextprotocol.io) server for the public results website of the
**29N general election** (Congreso de los Diputados and Senado), published by the Ministerio del Interior.

[![Python](https://img.shields.io/badge/python-3.11%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![MCP](https://img.shields.io/badge/MCP-2026--07--28-6E56CF)](https://modelcontextprotocol.io)
![Transport](https://img.shields.io/badge/transport-stdio%20%7C%20Streamable%20HTTP-0A7EA4)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)
![Read-only](https://img.shields.io/badge/tools-read--only-lightgrey.svg)

[Quick start](#quick-start) ·
[Connect a client](#connect-a-client) ·
[Compatible applications](#compatible-applications) ·
[Available tools](#available-tools) ·
[Available data](#available-data)

**English** · [Spanish](README.es.md)

</div>

---

Give your AI assistant direct access to the official 29N results.

This server lets any MCP client (Claude, Codex, Cursor, VS Code, Gemini CLI, Zed and [many others](#compatible-applications)) read the results that the Ministerio del Interior publishes on [resultados.29neleccionesgenerales.com](https://resultados.29neleccionesgenerales.com). Ask in plain language, for example *"What was the turnout in Madrid at 18:00, compared with 2023?"*, and the assistant will check the publication phase, find the territory, and answer with the official figures and a link to the official page.

> **Unofficial project.** This server is **not affiliated with, endorsed by or sponsored by the Ministerio del Interior** or any other public body. It reads the same public data that the official website shows. See [Data source and attribution](#data-source-and-attribution).

| | |
| --- | --- |
| **Hosted endpoint** | Available soon (meanwhile, [run it locally](#run-locally)) |
| **Transport** | `stdio` (default) or Streamable HTTP |
| **Protocol** | MCP revision `2026-07-28` (stateless); earlier revisions through the `initialize` handshake |
| **Authentication** | None, the data is public |
| **Coverage** | Congreso and Senado: Spain, autonomous communities, provinces, islands, municipalities, municipal districts, polling places and their polling stations (tally sheets as PDF) |
| **Phases** | Constitution of polling stations, turnout updates (14:00 and 18:00) and vote count (after polls close; first results usually from 21:00 peninsular time) |
| **Language** | Tool descriptions in English; territory and party names in Spanish, as the website publishes them |
| **Reference** | Chambers, levels, phases and identifiers in the [catalogue](Resources/Catalogue.md) |

**Why use it**

- **Real data, not memory.** Every figure is read from the official results website when the tool is called.
- **Phase-aware.** The server knows whether turnout or votes are being published and tells the assistant not to report party results before the count starts.
- **Built for election night.** Sort territories and keep the top N, follow one party everywhere, break a party down by province, list every elected senator and compare tonight's count with the 2023 election night.
- **Always sourced.** Each result carries a `source` object with the publisher, the official page, the API URLs read, the phase, the data source (provisional or definitive) and the time the data was retrieved.
- **Typed.** Every tool declares an `outputSchema` and returns `structuredContent`, plus a `next_step` hint for the assistant.

## Contents

- [Quick start](#quick-start)
- [Installation](#installation)
  - [Hosted server](#hosted-server)
  - [Run locally](#run-locally)
  - [Connect a client](#connect-a-client)
  - [Configuration](#configuration)
- [Compatible applications](#compatible-applications)
- [Example questions](#example-questions)
- [Available tools](#available-tools)
  - [Recommended order](#recommended-order)
- [Available data](#available-data)
- [MCP protocol compliance](#mcp-protocol-compliance)
- [Development](#development)
- [Troubleshooting](#troubleshooting)
- [Limitations](#limitations)
- [Privacy](#privacy)
- [Data source and attribution](#data-source-and-attribution)
- [Links](#links)
- [WIP and disclaimer](#wip-and-disclaimer)
  - [Work in progress](#work-in-progress)
  - [Disclaimer](#disclaimer)
- [Package maintenance and contributing](#package-maintenance-and-contributing)
- [Licensing](#licensing)

## Quick start

1. Install [`uv`](https://docs.astral.sh/uv/) and clone the repository ([details](#run-locally)).
2. Register the server in your client, for example with Claude Code:

   ```bash
   claude mcp add -s user elecciones29n -- uv run --directory /path/to/elecciones29n-mcp elecciones29n-mcp
   ```

3. Ask a question: *"What is the latest turnout in Spain for the 29N election?"*

## Installation

Two ways to use the server: the hosted endpoint (**available soon**) or a local
copy running on your machine. The local setup is available today.

### Hosted server

> **Available soon.** A public endpoint has not been published yet. Once it is,
> this section will list the URL and the configuration snippets for each client.

| | |
| --- | --- |
| **Endpoint** | *Available soon* |
| **Transport** | Streamable HTTP |
| **Authentication** | None |

### Run locally

**Requirements:** Python 3.11 or later, and [`uv`](https://docs.astral.sh/uv/).

```bash
git clone <repository-url> elecciones29n-mcp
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

The server starts on the `stdio` transport and waits for an MCP client. It prints nothing until a client connects; that is expected.

To serve Streamable HTTP instead (for example, for a shared deployment), set `MCP_TRANSPORT=http`. The server listens on `MCP_HOST:MCP_PORT` (by default `127.0.0.1:8000`, reachable only from the same machine) and the endpoint path is `/mcp`, so a local client connects to `http://localhost:8000/mcp`:

```bash
MCP_TRANSPORT=http MCP_PORT=8000 uv run elecciones29n-mcp
```

To update an existing clone, run `git pull` and then `uv sync` again.

### Connect a client

In the snippets below, replace `/path/to/elecciones29n-mcp` with the absolute path of your clone. To see what each application supports, check [Compatible applications](#compatible-applications).

#### Command-line clients (one line)

| Client | Command |
| --- | --- |
| Claude Code | `claude mcp add -s user elecciones29n -- uv run --directory /path/to/elecciones29n-mcp elecciones29n-mcp` |
| Codex (OpenAI) | `codex mcp add elecciones29n -- uv run --directory /path/to/elecciones29n-mcp elecciones29n-mcp` |
| Gemini CLI | `gemini mcp add -s user elecciones29n uv run --directory /path/to/elecciones29n-mcp elecciones29n-mcp` |
| Qwen Code | `qwen mcp add elecciones29n uv run --directory /path/to/elecciones29n-mcp elecciones29n-mcp` |
| GitHub Copilot CLI | `copilot mcp add elecciones29n -- uv run --directory /path/to/elecciones29n-mcp elecciones29n-mcp` |
| Grok Build (xAI) | `grok mcp add elecciones29n -- uv run --directory /path/to/elecciones29n-mcp elecciones29n-mcp` |
| OpenCode | `opencode mcp add --global elecciones29n -- uv run --directory /path/to/elecciones29n-mcp elecciones29n-mcp` |
| Amp | `amp mcp add elecciones29n -- uv run --directory /path/to/elecciones29n-mcp elecciones29n-mcp` |
| Devin Desktop (formerly Windsurf) | `devin mcp add elecciones29n -s user -- uv run --directory /path/to/elecciones29n-mcp elecciones29n-mcp` |
| Factory Droid | `droid mcp add elecciones29n "uv run --directory /path/to/elecciones29n-mcp elecciones29n-mcp"` |
| Kiro CLI | `kiro-cli mcp add --name elecciones29n --command uv --args '["run","--directory","/path/to/elecciones29n-mcp","elecciones29n-mcp"]' --scope global` |
| Auggie (Augment CLI) | `auggie mcp add elecciones29n --command uv --args "run --directory /path/to/elecciones29n-mcp elecciones29n-mcp"` |
| VS Code (Local harness, deprecated) | `code --add-mcp '{"name":"elecciones29n","type":"stdio","command":"uv","args":["run","--directory","/path/to/elecciones29n-mcp","elecciones29n-mcp"]}'` |

- Without `-s user`, Claude Code and Gemini CLI register the server for the current project only. Qwen Code already uses the user scope by default.
- Grok Build also loads the servers in `~/.claude.json`, `.cursor/mcp.json` and `.mcp.json`, so it needs no extra step if the server is already set up for Claude Code or Cursor.
- The Cursor CLI (the `agent` command) has no `mcp add`: it reads the Cursor file listed below, and `agent mcp list` shows whether the server loaded.
- `code --add-mcp` writes the configuration of the VS Code Local harness, which VS Code deprecates and removes in February 2027. Prefer the [`.mcp.json` file](#clients-with-their-own-format) of the default Copilot harness.

#### Clients with a JSON file

Most clients read the same block. Paste it into the file for your client and restart it:

```json
{
	"mcpServers": {
		"elecciones29n": {
			"command": "uv",
			"args": ["run", "--directory", "/path/to/elecciones29n-mcp", "elecciones29n-mcp"]
		}
	}
}
```

| Client | Configuration file |
| --- | --- |
| Claude Desktop (macOS) | `~/Library/Application Support/Claude/claude_desktop_config.json` |
| Claude Desktop (Windows) | `%APPDATA%\Claude\claude_desktop_config.json` |
| Claude Desktop (Microsoft Store) | `%LOCALAPPDATA%\Packages\Claude_pzs8sxrjxfjjc\LocalCache\Roaming\Claude\claude_desktop_config.json` |
| Claude Desktop (Linux) | `~/.config/Claude/claude_desktop_config.json` |
| Cursor (editor and CLI) | `~/.cursor/mcp.json` (global) or `.cursor/mcp.json` (project) |
| Devin Desktop (formerly Windsurf) | `~/.config/devin/mcp_config.json` (Windows: `%APPDATA%\devin\mcp_config.json`) or `.devin/mcp_config.json` (project) |
| Gemini CLI and Gemini Code Assist (VS Code) | `~/.gemini/settings.json` |
| Kiro (IDE and CLI) | `~/.kiro/settings/mcp.json` (user) or `.kiro/settings/mcp.json` (workspace) |
| Antigravity | `~/.gemini/config/mcp_config.json` (global) or `.agents/mcp_config.json` (workspace) |
| Junie (JetBrains) | `~/.junie/mcp/mcp.json` (user) or `.junie/mcp/mcp.json` (project) |
| Trae | `.trae/mcp.json` (project; turn on **Enable Project MCP**) |
| Cline | `cline_mcp_settings.json`, opened from **MCP Servers › Configure › Configure MCP Servers** (Cline CLI: `~/.cline/data/settings/cline_mcp_settings.json`) |
| Continue | Any `.json` file with this block in `.continue/mcpServers/` (MCP works in agent mode only) |
| LM Studio | `~/.lmstudio/mcp.json` (Windows: `%USERPROFILE%\.lmstudio\mcp.json`), also opened from **Program › Install › Edit mcp.json** |
| BoltAI (macOS) | `~/.boltai/mcp.json` |
| AnythingLLM | `anythingllm_mcp_servers.json` in the `storage/plugins` folder |
| Warp | `~/.warp/.mcp.json` |
| Kimi Code CLI | `~/.kimi-code/mcp.json` (user) or `.kimi-code/mcp.json` (project) |

- If Claude Desktop cannot start the server, set `"command"` to the absolute path of `uv` (the output of `which uv` on macOS and Linux, or `where uv` on Windows).
- To use the [local HTTP mode](#run-locally) in Cline, set `"type": "streamableHttp"` next to `"url"`; without it, Cline connects with SSE.

#### Clients with their own format

<details>
<summary>VS Code with GitHub Copilot (<code>.mcp.json</code> or <code>~/.copilot/mcp-config.json</code>): key <code>mcpServers</code> with <code>type</code> and <code>tools</code></summary>

This is the format of the default Copilot harness. Put it in `.mcp.json` at the root of the workspace, or in `~/.copilot/mcp-config.json` (the file GitHub Copilot CLI also uses) to load it in every workspace. `"tools": ["*"]` enables all the tools of the server.

```json
{
	"mcpServers": {
		"elecciones29n": {
			"type": "stdio",
			"command": "uv",
			"args": ["run", "--directory", "/path/to/elecciones29n-mcp", "elecciones29n-mcp"],
			"tools": ["*"]
		}
	}
}
```

</details>

<details>
<summary>VS Code Local harness (deprecated), Visual Studio and GitHub Copilot for JetBrains, Eclipse and Xcode: key <code>servers</code> and a <code>type</code></summary>

| Client | Where |
| --- | --- |
| VS Code, Local harness | `.vscode/mcp.json` (workspace) or the user-profile `mcp.json`. Deprecated: VS Code removes the Local harness in February 2027. |
| Visual Studio 2022 17.14 or later, Visual Studio 2026 | `%USERPROFILE%\.mcp.json`, or `.mcp.json` next to the solution |
| GitHub Copilot for JetBrains | Copilot chat › **Agent** › tools icon › **Add MCP Tools** |
| GitHub Copilot for Eclipse | **Preferences › GitHub Copilot › MCP** |
| GitHub Copilot for Xcode | GitHub Copilot settings › **MCP** › **Edit Config** |

On Copilot Business and Enterprise plans, an administrator must enable the **MCP servers in Copilot** policy, which is off by default.

```json
{
	"servers": {
		"elecciones29n": {
			"type": "stdio",
			"command": "uv",
			"args": ["run", "--directory", "/path/to/elecciones29n-mcp", "elecciones29n-mcp"]
		}
	}
}
```

</details>

<details>
<summary>Codex (<code>~/.codex/config.toml</code>): TOML instead of JSON</summary>

```toml
[mcp_servers.elecciones29n]
command = "uv"
args = ["run", "--directory", "/path/to/elecciones29n-mcp", "elecciones29n-mcp"]
```

Codex waits 10 seconds for a server to start. If the first start times out while `uv` installs the dependencies, add `startup_timeout_sec = 30` to the entry. This tip has not been tested with this server.

</details>

<details>
<summary>OpenCode (<code>opencode.json</code>): key <code>mcp.servers</code>, <code>type: "local"</code> and <code>command</code> as a list</summary>

```json
{
	"$schema": "https://opencode.ai/config.json",
	"mcp": {
		"servers": {
			"elecciones29n": {
				"type": "local",
				"command": ["uv", "run", "--directory", "/path/to/elecciones29n-mcp", "elecciones29n-mcp"]
			}
		}
	}
}
```

</details>

<details>
<summary>Kilo Code (<code>kilo.jsonc</code>): key <code>mcp</code>, <code>type: "local"</code> and <code>command</code> as a list</summary>

Put it in `kilo.json` or `kilo.jsonc` at the root of the project (or in `.kilo/`), or in `~/.config/kilo/kilo.jsonc` to load it in every project. The server can also be added from **Settings › MCP**.

```json
{
	"mcp": {
		"elecciones29n": {
			"type": "local",
			"command": ["uv", "run", "--directory", "/path/to/elecciones29n-mcp", "elecciones29n-mcp"],
			"enabled": true
		}
	}
}
```

</details>

<details>
<summary>Muse Code (<code>~/.config/muse/settings.json</code>): key <code>mcpServers</code> with <code>type</code> and <code>schema_version</code></summary>

The file must include `"schema_version": 1`; if it already exists, add only the `mcpServers` entry. Older files use the legacy key `mcp_servers` (with `transport`); do not keep both keys in one file, because Muse Code then disables MCP for the session. A server's `mode` defaults to `required`, and the whole run aborts if a required server fails to start; set `"mode": "optional"` on the entry if the run should go on without it.

```json
{
	"schema_version": 1,
	"mcpServers": {
		"elecciones29n": {
			"type": "stdio",
			"command": "uv",
			"args": ["run", "--directory", "/path/to/elecciones29n-mcp", "elecciones29n-mcp"]
		}
	}
}
```

</details>

<details>
<summary>Zed (settings file, <code>zed: open settings file</code>): key <code>context_servers</code></summary>

```json
{
	"context_servers": {
		"elecciones29n": {
			"command": "uv",
			"args": ["run", "--directory", "/path/to/elecciones29n-mcp", "elecciones29n-mcp"]
		}
	}
}
```

</details>

<details>
<summary>Goose (<code>~/.config/goose/config.yaml</code>): YAML under <code>extensions</code></summary>

On Windows the file is `%APPDATA%\Block\goose\config\config.yaml`. Alternatively, run `goose configure` and choose **Add Extension › Command-line Extension**.

```yaml
extensions:
  elecciones29n:
    name: elecciones29n
    cmd: uv
    args: ["run", "--directory", "/path/to/elecciones29n-mcp", "elecciones29n-mcp"]
    enabled: true
    type: stdio
    timeout: 300
```

</details>

<details>
<summary>Crush (<code>~/.config/crush/crushrc</code>): an <code>mcp add</code> line in the file</summary>

Add this line to `~/.config/crush/crushrc` (Windows: `%USERPROFILE%\.config\crush\crushrc`). It is a crushrc builtin, not a shell command. `--args` is repeated once per argument.

```bash
mcp add elecciones29n --command uv --args run --args --directory --args /path/to/elecciones29n-mcp --args elecciones29n-mcp
```

</details>

#### Clients configured in the app

These clients add the server from their own settings screen. Use `uv` as the command and `run --directory /path/to/elecciones29n-mcp elecciones29n-mcp` as the arguments, or paste the [JSON block](#clients-with-a-json-file) where the app offers an import.

| Client | Where |
| --- | --- |
| Jan | **Settings › MCP Servers › +** |
| Msty Studio | **Toolbox › Tools › Add New Tool**, then add the tool to a toolset |
| Cherry Studio | **Settings › MCP Servers › Add**, or import the JSON block |
| 5ire | The **Tools** screen |
| Raycast | The **Install MCP Server** command (Raycast Pro) |
| Chatbox | **Settings › MCP › Add Server** (Chatbox 1.14 or later) |
| JetBrains AI Assistant | **Settings › Tools › AI Assistant › Model Context Protocol (MCP) › Add**, then paste the JSON block |
| Augment Code | **Settings › MCP › Import from JSON**, then paste the JSON block |
| Amazon Q Developer (IDE plugins) | Chat › tools icon › **+** |
| LibreChat | **MCP Settings › Add MCP** for HTTP servers, or `mcpServers` in `librechat.yaml` for stdio |
| Open WebUI | **Admin Settings › Integrations › External Tool Servers**, with the [local HTTP](#run-locally) URL `http://localhost:8000/mcp` (Open WebUI does not start stdio servers) |

### Configuration

The server is configured with environment variables. All of them are optional.

| Variable | Default | Description |
| --- | --- | --- |
| `MCP_TRANSPORT` | `stdio` | `stdio`, or `http` (also `streamable-http`) for Streamable HTTP. |
| `MCP_HOST` | `127.0.0.1` | Bind address in HTTP mode. Set `0.0.0.0` only to expose the server on purpose (for example, inside a container behind a reverse proxy): it has no authentication. |
| `MCP_PORT` | `8000` | Port in HTTP mode. The endpoint path is `/mcp`. |
| `ELECCIONES29N_BASE_URL` | `https://resultados.29neleccionesgenerales.com` | Origin of the results website and its API. Also used to build the official page links. |
| `ELECCIONES29N_USER_AGENT` | A current desktop Chrome User-Agent | User-Agent sent to the website. The website firewall rejects non-browser agents (see [Troubleshooting](#troubleshooting)). |

Built-in behaviour (not configurable):

- **Caching.** Responses are cached in memory (at most 256 entries; expired entries are dropped first, then the least recently used): the website configuration for 10 seconds; territory results for the website polling interval (30 seconds today); the territory tree and the candidacies catalogue for 6 hours, or until the configuration announces a new version. If a refreshed catalogue still carries the old version (the website copy lags behind its configuration), it is kept for 60 seconds before checking again. Concurrent requests for the same data share one upstream request. Tally sheet PDFs are kept for 5 minutes (at most 4).
- **Retrieval time.** `source.fetched_at` is the time the data was actually retrieved from the website, so a cached answer keeps its original time.
- **Retries.** Up to 3 attempts on HTTP 429, 502, 503 and 504 and on transport errors (timeouts, refused, reset or truncated connections), with exponential backoff or the `Retry-After` delay of 429/503 answers (at most 10 seconds). At most 8 requests run at the same time.

## Compatible applications

> **Verified on 2026-11-29** against each vendor's documentation, release notes or source code (see [Sources](#sources)). MCP support changes quickly: check the source before relying on a cell.

Every application listed here can call the nine tools. The tables show what else works:

| Column | Meaning |
| --- | --- |
| **Local stdio** | Starts the server on your machine with `uv run` ([Run locally](#run-locally)). |
| **Local HTTP** | Connects to `http://localhost:8000/mcp` (`MCP_TRANSPORT=http`). |
| **Hosted** | Connects to a public Streamable HTTP endpoint. Usable once the [hosted server](#hosted-server) is published. |
| **Tally sheets** | The model can open a tally sheet by itself ([details](#tally-sheets-need-resource-support)). |
| **Instructions** | The server's usage guide (`instructions`) reaches the model. |
| **Setup** | Where the configuration is described in [Connect a client](#connect-a-client). |

| Symbol | Meaning |
| --- | --- |
| ✅ | Supported. |
| ◐ | Partial: the model can read resources, but the PDF does not reach it as a document (it is dropped, replaced by a placeholder or returned as base64 text). |
| U | Only when you attach the resource or @-mention it yourself. |
| ❌ | Not supported. |
| ? | Unknown: not documented and not confirmed. |
| ✂ 4,096 | Only the first 4,096 characters of the instructions reach the model. |
| (512) | Passed to the model; the client's documentation says the first 512 characters should stand on their own. |
| On demand | Instructions are loaded up front only for allowlisted servers. |
| \* | Likely: seen in source code, release notes or issue reports, not stated in the documentation. |

### Desktop chat apps

| Application | Local stdio | Local HTTP | Hosted | Tally sheets | Instructions | Setup |
| --- | --- | --- | --- | --- | --- | --- |
| Claude Desktop (macOS, Windows, Linux) | ✅ | ❌ | ✅ | ❌\* | ? local, ❌\* remote | [JSON file](#clients-with-a-json-file) |
| LM Studio | ✅ | ✅\* | ✅ | ? | ? | [JSON file](#clients-with-a-json-file) |
| Jan | ✅ | ✅ | ✅ | ? | ? | [In the app](#clients-configured-in-the-app) |
| Msty Studio | ✅ | ✅ | ✅ | ? | ? | [In the app](#clients-configured-in-the-app) |
| Cherry Studio | ✅\* | ✅\* | ✅\* | ? | ? | [In the app](#clients-configured-in-the-app) |
| 5ire | ✅ | ✅\* | ✅\* | ✅\* | ? | [In the app](#clients-configured-in-the-app) |
| BoltAI (macOS) | ✅ | ? | ? | ? | ? | [JSON file](#clients-with-a-json-file) |
| Raycast (macOS, Windows) | ✅ | ✅ | ✅ | ? | ? | [In the app](#clients-configured-in-the-app) |
| Chatbox | ✅ | ✅\* | ✅\* | ? | ? | [In the app](#clients-configured-in-the-app) |
| AnythingLLM | ✅ | ✅ | ✅ | ? | ? | [JSON file](#clients-with-a-json-file) |
| LibreChat (self-hosted) | ✅ | ✅ | ✅ | ? | ✅ | [In the app](#clients-configured-in-the-app) |
| Open WebUI (self-hosted) | ❌ | ✅ | ✅ | ❌ | ✅ | [In the app](#clients-configured-in-the-app) |

Claude Desktop reaches remote servers through custom connectors, which connect from Anthropic's cloud: they need the hosted endpoint, not a localhost URL. Its tally-sheet and instructions marks come from open issue reports ([#1247](https://github.com/anthropics/claude-ai-mcp/issues/1247), [#93](https://github.com/anthropics/claude-ai-mcp/issues/93)).

### Web chat apps (remote only)

| Application | Local stdio | Local HTTP | Hosted | Tally sheets | Instructions | Setup |
| --- | --- | --- | --- | --- | --- | --- |
| Claude.ai | ❌ | ❌ | ✅ | U\* | ❌\* | [Hosted](#waiting-for-the-hosted-endpoint) |
| ChatGPT | ❌ | ❌ | ✅ | ? | ✅ (512) | [Hosted](#waiting-for-the-hosted-endpoint) |
| Perplexity (web, Mac) | ❌ | ❌ | ✅ | ? | ? | [Hosted](#waiting-for-the-hosted-endpoint) |
| Le Chat (Mistral) | ❌ | ❌ | ✅ | ❌ | ? | [Hosted](#waiting-for-the-hosted-endpoint) |
| Gemini app | ❌ | ❌ | ✅\* | ? | ✅\* | [Hosted](#waiting-for-the-hosted-endpoint) |

### IDEs and editors

| Application | Local stdio | Local HTTP | Hosted | Tally sheets | Instructions | Setup |
| --- | --- | --- | --- | --- | --- | --- |
| VS Code with GitHub Copilot | ✅ | ✅ | ✅ | ? | On demand\* | [Own format](#clients-with-their-own-format) |
| VS Code, Local harness (deprecated) | ✅ | ✅ | ✅ | U | ✅ | [Own format](#clients-with-their-own-format) |
| Visual Studio 2022 17.14+ and 2026 (Windows) | ✅ | ✅ | ✅ | U | ✅\* | [Own format](#clients-with-their-own-format) |
| JetBrains AI Assistant | ✅ | ✅ | ✅ | ? | ? | [In the app](#clients-configured-in-the-app) |
| Junie (JetBrains) | ✅ | ✅ | ✅ | ? | ? | [JSON file](#clients-with-a-json-file) |
| Cursor | ✅ | ✅ | ✅ | ✅\* | ? | [JSON file](#clients-with-a-json-file) |
| Devin Desktop (formerly Windsurf) | ✅ | ✅ | ✅ | ? | ? | [Command line](#command-line-clients-one-line) |
| Zed | ✅ | ✅ | ✅ | ❌ | ❌ | [Own format](#clients-with-their-own-format) |
| Kiro | ✅ | ✅ | ✅ | U | ? | [JSON file](#clients-with-a-json-file) |
| Antigravity | ✅ | ✅ | ✅ | ✅ CLI (`agy`), ? app | ✅\* | [JSON file](#clients-with-a-json-file) |
| Trae (Windows, macOS) | ✅ | ✅ | ✅ | ❌ | ❌ | [JSON file](#clients-with-a-json-file) |
| Eclipse (GitHub Copilot) | ✅ | ✅ | ✅ | ? | ? | [Own format](#clients-with-their-own-format) |

Xcode 26.3 and later can likely use MCP servers through its built-in Claude Agent and Codex integrations; this was not confirmed in Apple's documentation. GitHub Copilot for Xcode is listed with the IDE extensions.

### IDE extensions

| Application | Local stdio | Local HTTP | Hosted | Tally sheets | Instructions | Setup |
| --- | --- | --- | --- | --- | --- | --- |
| Cline (VS Code, CLI) | ✅ | ✅ | ✅ | ? | ❌\* | [JSON file](#clients-with-a-json-file) |
| Kilo Code | ✅ | ✅ | ✅ | ✅ | ✅ | [Own format](#clients-with-their-own-format) |
| Continue (VS Code, JetBrains) | ✅ | ✅ | ✅ | ❌ (text resources only, through @-mention) | ❌\* | [JSON file](#clients-with-a-json-file) |
| Augment Code (VS Code, JetBrains) | ✅ | ✅ | ✅ | ? | ? | [In the app](#clients-configured-in-the-app) |
| GitHub Copilot for JetBrains | ✅ | ✅ | ✅ | ? | ? | [Own format](#clients-with-their-own-format) |
| GitHub Copilot for Xcode (macOS) | ✅ | ✅ | ✅ | ? | ? | [Own format](#clients-with-their-own-format) |
| Gemini Code Assist (VS Code, IntelliJ; preview) | ✅ | ✅ | ✅ | ? | ? | [JSON file](#clients-with-a-json-file) |
| Amazon Q Developer (IDE plugins) | ✅ | ✅ | ✅ | ? | ? | [In the app](#clients-configured-in-the-app) |

Cline is rolling out a new SDK-based extension that exposes only tools to the model; the legacy extension still has an `access_mcp_resource` tool. Amazon Q Developer IDE plugins are reported to reach end of support on 30 April 2027, with users moving to Kiro; this was not confirmed in the AWS documentation.

### Command-line agents

| Application | Local stdio | Local HTTP | Hosted | Tally sheets | Instructions | Setup |
| --- | --- | --- | --- | --- | --- | --- |
| Claude Code | ✅ | ✅ | ✅ | ✅\* | ✂ 4,096 | [Command line](#command-line-clients-one-line) |
| Codex CLI | ✅ | ✅ | ✅ | ◐ | ✅ (512) | [Command line](#command-line-clients-one-line) |
| Gemini CLI | ✅ | ✅ | ✅ | ❌ (listed resources only) | ✅ | [Command line](#command-line-clients-one-line) |
| Qwen Code | ✅ | ✅ | ✅ | ✅\* | ✅ | [Command line](#command-line-clients-one-line) |
| GitHub Copilot CLI | ✅ | ✅ | ✅ | ? | On demand | [Command line](#command-line-clients-one-line) |
| Grok Build (xAI) | ✅ | ✅ | ✅ | ✅\* | ✅\* | [Command line](#command-line-clients-one-line) |
| OpenCode | ✅ | ✅ | ✅ | ✅ | ✅ | [Command line](#command-line-clients-one-line) |
| Amp | ✅ | ✅ | ✅ | ? | ? | [Command line](#command-line-clients-one-line) |
| Cursor CLI | ✅ | ✅ | ✅ | ? | ? | [JSON file](#clients-with-a-json-file) |
| Goose | ✅ | ✅ | ✅ | ◐ | ✅ | [Own format](#clients-with-their-own-format) |
| Crush | ✅ | ✅ | ✅ | ◐ | ❌\* | [Own format](#clients-with-their-own-format) |
| Muse Code (Meta) | ✅ | ✅ | ✅ | ? | ? | [Own format](#clients-with-their-own-format) |
| Warp | ✅ | ✅ | ✅ | ? | ? | [JSON file](#clients-with-a-json-file) |
| Kimi Code CLI | ✅ | ✅ | ✅ | ❌ | ? | [JSON file](#clients-with-a-json-file) |
| Factory Droid | ✅ | ✅ | ✅ | ? | ? | [Command line](#command-line-clients-one-line) |
| Kiro CLI | ✅ | ✅ | ✅ | U | ? | [Command line](#command-line-clients-one-line) |
| Auggie (Augment CLI) | ✅ | ✅ | ✅ | ? | ? | [Command line](#command-line-clients-one-line) |

### Frameworks and SDKs

For programmatic use. In the **Tally sheets** column, *model tool* means the framework gives the model a tool to read resources, and *your code* means it reads them only when your code asks.

| Framework | Local stdio | Local HTTP | Hosted | Tally sheets | Instructions | How to connect |
| --- | --- | --- | --- | --- | --- | --- |
| Claude Agent SDK | ✅ | ✅ | ✅ | Model tool (`ReadMcpResourceTool`, saves binary files to disk) | ✂ 4,096 | `mcpServers` option of `query()` |
| OpenAI Agents SDK | ✅ | ✅ | ✅ | Your code (`read_resource`) | ? | `MCPServerStdio`, `MCPServerStreamableHttp` |
| Google ADK | ✅ | ✅ | ✅ | Model tool with `use_mcp_resources=True` | ? | `McpToolset` |
| Pydantic AI | ✅ | ✅ | ✅ | Your code (`read_resource`) | ✅ (`include_instructions=True`) | `MCPToolset` |
| LlamaIndex | ✅ | ✅ | ✅ | Your code (`read_resource`) | ? | `McpToolSpec` with `BasicMCPClient` |
| Vercel AI SDK | ✅ | ✅ | ✅ | Your code (`readResource`) | ✅ (`client.instructions`) | `createMCPClient` |
| Microsoft Agent Framework | ✅ | ✅ | ✅ | ? | ? | `MCPStdioTool`, `MCPStreamableHTTPTool` |
| LangChain | ✅ | ✅ | ✅ | ❌ (no resource wrapper yet) | ? | `MCPAdapter` in `langchain[mcp]` (beta) |
| mcp-use | ✅ | ✅ | ✅ | Your code (`read_resource`) | ? | `MCPClient` |
| Anthropic API (MCP connector) | ❌ | ❌ | ✅ | ❌ (tools only) | ? | `mcp_servers` with an `mcp_toolset` tool |
| OpenAI Responses API (remote MCP) | ❌ | ❌ | ✅ | ? | ? | A tool of type `mcp` with `server_url` |

### Tally sheets need resource support

`elecciones29n_get_tally_sheet` returns the metadata of a tally sheet and a `resource_link`. The document itself (a PDF or an image) is a [resource](#available-tools) that the client must read with `resources/read`, and only some clients let the model do that on its own. Everything else works in every application above; only opening the tally sheet depends on this.

- **The model opens the tally sheet itself:** OpenCode, Kilo Code and the Antigravity CLI; likely also Claude Code, Qwen Code, Grok Build, Cursor and 5ire. The Claude Agent SDK and Google ADK give the model a resource tool.
- **The model reads resources, but the PDF does not reach it as a document:** Codex CLI, Goose and Crush.
- **Only when you attach it yourself:** VS Code (Local harness), Visual Studio, Kiro and Kiro CLI; likely also Claude.ai.
- **Not at all:** Zed, Trae, Continue (text resources only), Gemini CLI (listed resources only), Le Chat, Open WebUI and Kimi Code CLI; likely also Claude Desktop.

### Waiting for the hosted endpoint

These services connect to MCP servers from their own cloud, so they cannot reach `http://localhost:8000/mcp` or a stdio server. They can use this server once the [hosted endpoint](#hosted-server) is published:

| Service | Where to add it | Requirements |
| --- | --- | --- |
| Claude.ai, and custom connectors in Claude Desktop | **Customize › Connectors › Add custom connector** | The Free plan allows one custom connector; on Team and Enterprise plans an Owner adds it |
| ChatGPT | **Plugins › + › Add custom MCP server** (developer mode) | Business, Enterprise or Edu plan (Pro: read and fetch only) and the admin permission to create plugins with MCP servers |
| Perplexity | **Plugins › Add custom › Add MCP connector** | In organizations, an admin must turn on "Allow members to add custom connectors" (off by default) |
| Le Chat (Mistral) | **Connectors › + Add Connector › Custom MCP Connector** | Admins only |
| Gemini app | Developer mode (`gemini.google.com/devmode`) | Limited rollout |
| Anthropic API | `mcp_servers` parameter of the MCP connector (beta) | The URL must start with `https://` |
| OpenAI Responses API | A tool of type `mcp` | A public URL, or a Secure MCP Tunnel |

**Not listed:** Roo Code (repository archived in May 2026), Void (archived in June 2026), Aider (no built-in MCP client) and the Python `kimi-cli` (replaced by Kimi Code CLI). Windsurf is now Devin Desktop.

### Sources

One primary source per application, checked on 2026-11-29.

- **Desktop chat apps:** [Claude Desktop](https://modelcontextprotocol.io/docs/develop/connect-local-servers) · [LM Studio](https://lmstudio.ai/docs/app/mcp) · [Jan](https://docs.jan.ai/desktop/mcp) · [Msty Studio](https://docs.msty.ai/studio/v3/toolbox/tools) · [Cherry Studio](https://github.com/CherryHQ/cherry-studio) · [5ire](https://github.com/nanbingxyz/5ire) · [BoltAI](https://help.boltai.com/en/articles/0378405-use-web-search-and-local-file-tools-in-boltai-v2) · [Raycast](https://manual.raycast.com/ai/model-context-protocol) · [Chatbox](https://docs.chatboxai.app/en/guides/mcp) · [AnythingLLM](https://docs.anythingllm.com/mcp-compatibility/overview) · [LibreChat](https://www.librechat.ai/docs/features/mcp) · [Open WebUI](https://docs.openwebui.com/features/extensibility/mcp.md)
- **Web chat apps:** [Claude.ai](https://claude.com/docs/connectors/custom/remote-mcp) · [ChatGPT](https://help.openai.com/en/articles/12584461-developer-mode-and-mcp-connectors) · [Perplexity](https://www.perplexity.ai/help-center/en/articles/11502712-local-and-remote-mcps-for-perplexity) · [Le Chat](https://docs.mistral.ai/le-chat/knowledge-integrations/connectors/mcp-connectors) · [Gemini app](https://developers.google.com/connected-apps/mcp)
- **IDEs and editors:** [VS Code](https://code.visualstudio.com/docs/agents/reference/mcp-configuration) · [Visual Studio](https://learn.microsoft.com/en-us/visualstudio/ide/mcp-servers) · [JetBrains AI Assistant](https://www.jetbrains.com/help/ai-assistant/mcp.html) · [Junie](https://junie.jetbrains.com/docs/junie-cli-mcp-configuration.html) · [Cursor](https://cursor.com/docs/context/mcp) · [Devin Desktop](https://docs.devin.ai/cli/extensibility/mcp/configuration) · [Zed](https://zed.dev/docs/ai/mcp) · [Kiro](https://kiro.dev/docs/mcp/configuration/) · [Antigravity](https://antigravity.google/docs/mcp) · [Trae](https://docs.trae.ai/ide/add-mcp-servers) · [Eclipse](https://docs.github.com/en/copilot/how-tos/provide-context/use-mcp/extend-copilot-chat-with-mcp?tool=eclipse)
- **IDE extensions:** [Cline](https://docs.cline.bot/mcp/configuring-mcp-servers) · [Kilo Code](https://kilo.ai/docs/features/mcp/using-mcp-in-kilo-code) · [Continue](https://docs.continue.dev/customize/deep-dives/mcp) · [Augment Code](https://docs.augmentcode.com/setup-augment/mcp) · [GitHub Copilot for JetBrains and Xcode](https://docs.github.com/en/copilot/how-tos/copilot-in-your-ide/customize-copilot/extend-copilot-with-tools-and-context/extend-copilot-chat-with-mcp) · [Gemini Code Assist](https://docs.cloud.google.com/gemini/docs/codeassist/use-agentic-chat-pair-programmer) · [Amazon Q Developer](https://docs.aws.amazon.com/amazonq/latest/qdeveloper-ug/mcp-ide.html)
- **Command-line agents:** [Claude Code](https://code.claude.com/docs/en/mcp) · [Codex CLI](https://learn.chatgpt.com/docs/extend/mcp?surface=cli) · [Gemini CLI](https://geminicli.com/docs/tools/mcp-server/) · [Qwen Code](https://qwenlm.github.io/qwen-code-docs/en/users/features/mcp/) · [GitHub Copilot CLI](https://docs.github.com/en/copilot/how-tos/copilot-cli/customize-copilot/add-mcp-servers) · [Grok Build](https://docs.x.ai/build/features/mcp-servers) · [OpenCode](https://opencode.ai/docs/mcp-servers/) · [Amp](https://ampcode.com/docs/customize/mcp) · [Cursor CLI](https://cursor.com/docs/cli/mcp) · [Goose](https://goose-docs.ai/docs/getting-started/using-extensions) · [Crush](https://github.com/charmbracelet/crush/blob/main/docs/config/README.md) · [Muse Code](https://dev.meta.ai/docs/muse-code/extending) · [Warp](https://docs.warp.dev/agents/capabilities/mcp/) · [Kimi Code CLI](https://moonshotai.github.io/kimi-code/en/customization/mcp) · [Factory Droid](https://docs.factory.com/cli/configuration/mcp) · [Kiro CLI](https://kiro.dev/docs/reference/cli-commands/) · [Auggie](https://docs.augmentcode.com/cli/integrations)
- **Frameworks and SDKs:** [Claude Agent SDK](https://code.claude.com/docs/en/agent-sdk/mcp) · [OpenAI Agents SDK](https://openai.github.io/openai-agents-python/mcp/) · [Google ADK](https://adk.dev/tools-custom/mcp-tools/) · [Pydantic AI](https://pydantic.dev/docs/ai/mcp/client/) · [LlamaIndex](https://developers.llamaindex.ai/python/framework-api-reference/tools/mcp/) · [Vercel AI SDK](https://ai-sdk.dev/docs/ai-sdk-core/mcp-tools) · [Microsoft Agent Framework](https://learn.microsoft.com/en-us/agent-framework/agents/tools/local-mcp-tools) · [LangChain](https://docs.langchain.com/oss/python/langchain/mcp/index) · [mcp-use](https://docs.mcp-use.com/python/client/client-configuration) · [Anthropic API](https://platform.claude.com/docs/en/agents-and-tools/mcp-connector) · [OpenAI Responses API](https://developers.openai.com/api/docs/guides/tools-connectors-mcp)

## Example questions

- "What was the turnout in Spain at 18:00, and how does it compare with 2023?"
- "How many polling stations opened in the province of Sevilla?"
- "Give me the turnout of every province of Andalucía."
- "How many seats does each party have in the Congreso right now, and how much has been counted?"
- "Which party is winning in each province?"
- "In which provinces is the last seat closest?"
- "Which municipalities of Madrid had the highest turnout?"
- "Where did VOX grow most vs 2023 in Badajoz?"
- "How is PSOE doing in each province?"
- "How does PP's vote tonight compare with the 2023 election night?"
- "Who was elected senator for Madrid?"
- "List every elected senator."
- "Are the official per-polling-station results files published yet?"
- "Which polling stations does my polling place have, and can I see the tally sheet of one of them?"
- "How does Compromís appear in the results, and what is its acronym and color?"

## Available tools

The server exposes nine read-only tools. It is stateless: the tools are chained by passing the `scope_id` values that the search returns (and the polling station codes that `elecciones29n_get_polling_stations` returns). Every tool except `elecciones29n_get_status` takes a single `params` object.

| Step | Tool | Description |
| --- | --- | --- |
| 1 | `elecciones29n_get_status` | Publication status: current phase (0 constitution, 1 turnout, 2 count), turnout update announced by the configuration (indicative), active data source (`pro` provisional or `def` definitive), whether tally sheets are published, official alert, official download links (`downloads`, once published) and data versions. Takes no arguments. |
| 2 | `elecciones29n_search_scopes` | Finds territories (scopes) by name or official territory code, ignoring accents, case and word order. Returns `scope_id`, `code`, level, `parents` (to tell homonyms apart), `child_levels` and the official page. With `level=110` it finds polling places; with `parent_scope_id` (a municipality) and `level=110` it lists the polling places of that municipality (`polling_places` gives how many it has). |
| 3 | `elecciones29n_get_scope_results` | Results of one territory: polling stations constituted, turnout updates compared with 2023 and, from phase 2, vote totals, parties (votes, %, seats, change vs 2023; Senate candidacies give seats only), Senate candidates and the 2023 Senate count as a separate table, the share of the census counted (the website headline) and, in Congreso provinces, the duel for the last seat. Optionally summarizes every child territory of one level: sorted (`children_sort_by`, top N with `children_limit`), following one party (`children_party`) and, with `children_detail="full"`, with every candidacy of each child and its 2023 share. Congreso parties also carry the 2023 election-night figures (`provisional_*`) for a like-for-like comparison tonight. During the count, constitution and turnout come from the election-day snapshot. |
| 4 | `elecciones29n_get_winners_map` | The winning or leading candidacy of every child territory of a scope (for example, each province of Spain), with its seats and the share of the census counted, plus a tally per candidacy. Each entry says whether it is the official winner, an inferred leader or a tie. It can sort the territories (`sort_by`, `order`, top N with `limit`) and follow one party (`party`). Phase 2 only. |
| 5 | `elecciones29n_get_party_breakdown` | One candidacy, widened to its group (PSOE includes PSC), in España and in every province: votes, %, seats, rank, 2023 share and change, from one request. Congreso only. Phase 2 only. |
| 6 | `elecciones29n_get_elected` | Every elected senator (name, candidacy, votes, constituency), the senators per candidacy and the progress of every Senate constituency, in one call and without a `scope_id`. For the Congreso it says that the names of elected deputies are not published. Phase 2 only. |
| 7 | `elecciones29n_list_parties` | Candidacies of the 29N call (code, acronym, name, color and group), optionally filtered by a word of the name or acronym. |
| 8 | `elecciones29n_get_polling_stations` | Polling stations of one polling place (level 110): code, short label (district-section-letter) and whether each one has been counted. |
| 9 | `elecciones29n_get_tally_sheet` | Metadata of the tally sheet (*acta*) of one polling station (send and processing dates, size, SHA-256) and the URI of the resource that serves the PDF. Only when the website publishes tally sheets. |

Parameters (all inside `params`):

| Tool | Parameters |
| --- | --- |
| `elecciones29n_search_scopes` | `queries` (1–15 terms; required unless `parent_scope_id` is given), `chamber` (`congreso` default \| `senado`), `level` (number or name, optional), `parent_scope_id` (optional: only the territories directly below that scope), `limit` (1–100, default 20) |
| `elecciones29n_get_scope_results` | `scope_id` (24 hex characters, required), `chamber`, `data_source` (`auto` default \| `pro` \| `def`), `children_level` (number or name, optional), `children_limit` (1–500, default 60, applied after the sort), `children_sort_by` (`name`, `turnout_pct`, `delta_turnout_pct`, `census_counted_pct`, `total_votes`, `leader_votes_pct`, `party_votes_pct`, `party_delta_pct`, `last_seat_votes_short`), `children_order` (`asc` \| `desc`), `children_party` (code, acronym or name words), `children_detail` (`summary` default \| `full`); the `children_*` options need `children_level` |
| `elecciones29n_get_winners_map` | `scope_id` (required), `level` (number or name, required; `circunscripciones` for every Senate constituency), `chamber`, `data_source`, `limit` (1–1000, default 200, applied after the sort), `sort_by` (`name`, `census_counted_pct`, `turnout_pct`, `winner_votes_pct`, `winner_seats`, `party_votes_pct`, `last_seat_votes_short`), `order` (`asc` \| `desc`), `party` |
| `elecciones29n_get_party_breakdown` | `party` (code, acronym or name words, required), `chamber` (`congreso` only), `data_source`, `sort_by` (`name`, `votes_pct`, `seats`, `delta_votes_pct`, `census_counted_pct`), `order` |
| `elecciones29n_get_elected` | `chamber` (`senado` \| `congreso`, required), `data_source` |
| `elecciones29n_list_parties` | `chamber`, `query` (optional, up to 100 characters) |
| `elecciones29n_get_polling_stations` | `scope_id` (a level-110 polling place, required), `chamber`, `data_source` |
| `elecciones29n_get_tally_sheet` | `mesa_code` (polling station code such as `2807903650A`, required), `chamber` |

Levels can be given as a number or a name in Spanish or English: `1` nacional, `20` comunidad, `30` provincia, `70` isla, `90` municipio, `100` distrito, `110` local. See the [catalogue](Resources/Catalogue.md#levels).

Sorting is descending by default, except `name` and `last_seat_votes_short` (closest last-seat races first); territories without the value go last. A party given as `children_party` or `party` is widened to its group (PSOE includes PSC, PSdeG-PSOE...). See [Sorting and following a party](Resources/Catalogue.md#sorting-and-following-a-party).

The server also publishes two resources:

| Resource | Content |
| --- | --- |
| `elecciones29n://instructions` | The usage guide (the same text it sends as server instructions), Markdown. |
| `elecciones29n://tally-sheet/{chamber}/{mesa_code}` | Resource template: the tally sheet of one polling station (declared as `application/pdf`; `elecciones29n_get_tally_sheet` reports the detected `mime_type` when the website serves a JPEG, PNG or TIFF image instead). Its URI is returned by `elecciones29n_get_tally_sheet`, which never puts the file itself in its result. |

How it uses the tools (simple case):

```mermaid
sequenceDiagram
    participant A as AI assistant
    participant S as 29N MCP server
    participant W as Results website API

    Note over A,S: Step 1 · what is published?
    A->>S: elecciones29n_get_status()
    S->>W: getConfig
    S-->>A: phase, turnout update, data source, alert

    Note over A,S: Step 2 · find the territory
    A->>S: elecciones29n_search_scopes(queries=["Madrid"])
    S->>W: getNomenclator (cached)
    S-->>A: scopes (scope_id, parents, child_levels)

    Note over A,S: Step 3 · get the figures
    A->>S: elecciones29n_get_scope_results(scope_id, children_level?)
    S->>W: getScopeData (phase 2 with children: getScopeDataTopPartidosGanadores)
    S->>W: phase 2: getScopeData day snapshot (turnout)
    S-->>A: constitution, turnout or count + source

    Note over A,S: Step 4 (phase 2) · winners by territory
    A->>S: elecciones29n_get_winners_map(scope_id, level=30)
    S->>W: getScopeDataTopPartidosGanadores
    S-->>A: winner, leader or tie of each child territory + tally

    Note over A,S: Step 5 (optional) · polling stations and tally sheets
    A->>S: elecciones29n_get_polling_stations(scope_id of a polling place)
    S->>W: getScopesLocalMesa
    A->>S: elecciones29n_get_tally_sheet(mesa_code)
    S->>W: getImagen
    S-->>A: metadata + resource URI
    A->>S: resources/read elecciones29n://tally-sheet/...
    S-->>A: PDF blob
```

Every result includes `next_step`, a short instruction that tells the assistant what to report and what to call next (for example, not to report party results while the count has not started).

All nine tools are annotated `readOnlyHint`, `idempotentHint` and `openWorldHint`, and not `destructiveHint`.

### Recommended order

The server is stateless, so this order is recommended, not enforced: each tool validates its own
inputs and, when one is missing or wrong, answers with an error that says which tool to call first.

| Step | Tool | Input it expects |
| --- | --- | --- |
| 1 | `elecciones29n_get_status` | Nothing. Call it at the start and again to learn about new data. |
| 2 | `elecciones29n_search_scopes` | Names or official territory codes of the places the user mentions. |
| 3 | `elecciones29n_get_scope_results` | A `scope_id` from step 2 and, optionally, a `children_level` from its `child_levels`. |
| 4 | `elecciones29n_get_winners_map` | A `scope_id` from step 2 and a `level` from its `child_levels`. Phase 2 only. |
| 5 | `elecciones29n_get_party_breakdown` | A party code, acronym or name. Congreso, phase 2 only. |
| 6 | `elecciones29n_get_elected` | A `chamber` (`senado` or `congreso`); no `scope_id`. Phase 2 only. |
| 7 | `elecciones29n_list_parties` | Nothing, or a word of a party name or acronym. Any time. |
| 8 | `elecciones29n_get_polling_stations` | The `scope_id` of a polling place (level 110) from step 2. |
| 9 | `elecciones29n_get_tally_sheet` | A polling station `code` from step 8, once `scrutiny_records_available` is `true`. |

## Available data

The server covers the **2** chambers of the 29N general election (Congreso, 350 deputies; Senado,
208 senators), **3** publication phases and **8** territory levels, from Spain down to polling
stations, with every figure in its provisional and definitive versions and the 2023 election as
the comparison baseline.

See [`Resources/Catalogue.md`](Resources/Catalogue.md) for the chambers, election calls, phases, data
sources, the comparison with 2023, levels, sort keys and party focus, elected members, official
downloads, example identifiers, polling station codes, official website routes and API endpoints, plus
a glossary.

## MCP protocol compliance

The server targets MCP specification revision **`2026-07-28`** and is built on the official Python SDK (`mcp[cli]>=2.3.0,<3`).

- **Stateless.** No session state is kept between requests; tools are chained through explicit `scope_id` values, not through a server-side flow. Clients negotiate with `server/discover`. Clients on earlier revisions (`2024-11-05` to `2025-11-25`) can still connect through the `initialize` handshake that the SDK keeps.
- **Typed results.** Every tool returns a Pydantic model: the SDK publishes its JSON Schema as the tool `outputSchema` and sends the result as `structuredContent` (with a JSON text copy in `content` for clients that ignore structured output).
- **Cache hints.** `tools/list`, `resources/list` and `resources/templates/list` carry `ttlMs` = 3,600,000 (one hour) and `cacheScope` = `public`, because they do not change while the server runs; `resources/read` carries `ttlMs` = 300,000 (five minutes), because tally sheets can be resent.
- **Binary resources.** The tally sheet template returns the document as a `blob`; the template declares `application/pdf`, and `elecciones29n_get_tally_sheet` adds a `resource_link` content block with the type detected from the file signature (PDF, JPEG, PNG or TIFF) next to its structured metadata.
- **Errors.** Upstream failures become tool errors (`isError`) with an actionable message, never protocol errors.
- **No subscriptions.** The server sends no change notifications; clients call `elecciones29n_get_status` again to learn about new data.

## Development

The server is a small package under `src/elecciones29n_mcp/`:

| File | Role |
| --- | --- |
| `server.py` | Entry point (`elecciones29n-mcp`) and transport selection. |
| `tools.py` | The MCP server instance, the instructions resource, the tally sheet resource template and the nine tools. |
| `client.py`, `cache.py` | HTTP client for the results API (retries, concurrency limit, version-aware cache) and in-memory TTL cache. |
| `models.py` | Pydantic input and output models (the source of every `outputSchema`). |
| `utils.py` | Territory search, provisional/definitive value selection and payload normalization. |
| `config.py` | Environment variables, election constants and the instruction text. |

`Resources/elecciones29n_mcp_instructions.md` is the usage guide the server sends to the client; it is bundled into the package. Its first 600 characters hold the mandatory rules and its first 4,096 the nine tools and the key semantics, because some clients pass only the start of the instructions to the model (see the **Instructions** column of [Compatible applications](#compatible-applications)); keep that order when you edit it.

Install the dependencies (including the development group) and run the tests:

```bash
uv sync
```

```bash
uv run pytest
```

The tests use trimmed copies of real responses in `tests/fixtures/`, synthetic payloads (`synthetic_*.json`, including a tiny PDF) for the endpoints not published yet, and a fake API, so they never call the website.

## Troubleshooting

| Symptom | Fix |
| --- | --- |
| The server does not appear in the client | Check that `/path/to/elecciones29n-mcp` is absolute and that `uv` is on the client's `PATH`, then restart the client completely. |
| `Error 403` (CloudFront WAF) | The website firewall rejected the request: it blocks clients that do not look like a browser and may rate limit. Set `ELECCIONES29N_USER_AGENT` to a current desktop browser User-Agent, restart the server, or wait a few minutes. For a polling place (level 110) the 403 means something else: the website does not publish results per polling place (it answers 403 to its own pages too), so the tool says so and points to `elecciones29n_get_polling_stations`, the tally sheets and the municipality results. |
| `Error 404` | The data is not published yet for the current phase, or the identifier does not exist. Check the phase with `elecciones29n_get_status` and take `scope_id` from `elecciones29n_search_scopes`. |
| A response that is not JSON | The website returned a web page instead of data (an error, maintenance or firewall challenge page). It does not prove the data is unpublished: try again later. An answer with an unexpected structure is also reported as an error, never as an empty result. |
| Timeouts or `Error 5xx` on election night | The website is under heavy load. The server already retries; try again in a moment. |
| No party results or empty winners map | Expected before the count is published (first results usually from 21:00 peninsular time, when polls close in the Canary Islands) or while `count.started` is `false`. From 20:00 the tools also read the count data while the configuration still announces phase 1, and set `count_published: true` when it already has figures. |
| `Unknown scope_id` | The identifier does not belong to the chosen chamber, or was typed by hand. Search again with the same `chamber`. |
| `incomplete configuration` | The website returned a configuration without a valid phase or data source. It is usually a transient glitch: try again in about 10 seconds. |
| Polling stations or tally sheets `not published yet` | The website publishes them late (usually after the count). Tally sheets are not requested while `scrutiny_records_available` is `false`; when the flag is missing (`null`) it is unknown and the request is tried. Polling stations with an unknown scrutiny state are counted in `scrutiny_unknown_count`, not in `scrutinized_count`. |

## Limitations

- **Phases.** Phase 0 publishes the constitution of polling stations, phase 1 the turnout updates (14:00 and 18:00) and phase 2 the vote count. Party results and winners exist only once the count is published; the configuration can lag behind the data, so `count_published` (with `phase_note`) can be `true` while `phase` is still 1.
- **Senado before the count.** Polling stations and turnout are common to both chambers and are published only under the Congreso; Senado results start in phase 2.
- **Senate votes.** Senate votes are cast per candidate (the website flag `flagVotaCandidato`; the national payload carries it false but its party rows read 0 votes as well). Candidacies carry seats only: their `votes`, `votes_pct` and vote deltas are `null`, never 0, also for Senate winners and children leaders, and `count.votes_per_candidate` is `true`; the votes are in `count.candidates`.
- **Provisional vs definitive.** Every figure exists as `pro` (provisional count on election night) and `def` (definitive count, published days later). `data_source="auto"` uses the source the website marks as active. Provisional figures can change.
- **Share counted.** The website headline ("Totalizado") is the share of the census counted, `count.census_counted_pct`; `count.counted_pct` is the share of polling stations counted, which runs ahead early in the night (for example 35.14 % of polling stations for 29.45 % of the census). `next_step` asks the assistant to give the census share first.
- **Turnout update number.** `turnout_update` comes from the website configuration and can lag behind the territory data; `turnout.latest_published` is the update to report.
- **Baselines.** Previous-election figures (totals, turnout and party comparisons) are always the definitive 2023 count, as on the website; current figures and their deltas use the selected data source. Every baseline carries `baseline_source: "def"`; turnout baselines also carry `provisional_turnout_pct`, the 2023 election-night figure, which is the like-for-like comparison for tonight's provisional turnout (the definitive one includes voters abroad). When several 2023 candidacies map to one 29N candidacy their figures are summed (`codes` lists them); candidacies that do not run again have no deltas. No official pairing of 2023 and 29N Senate candidacies exists (the website switches the Senate to the whole 2023 table instead): a Senado candidacy's `previous` is always `null`, meaning not comparable, never a new candidacy. Its 2023 candidacies are listed in `previous_unpaired` (2023 seats, no deltas, not known to be withdrawn) instead of `withdrawn_previous`; do not match them by name. `count.previous_call` is the whole 2023 Senate count as a separate table (`comparable: false`): seats per 2023 candidacy and votes and elected flag per 2023 candidate, with 2023 codes; `previous_unpaired` is kept for compatibility. A row with code `9999` that no candidacy of the catalogue carries is ignored. A Senate candidate's `elected` is `null` until the selected source has started counting.
- **Winners.** A territory has no winner until the selected data source shows positive current figures (census or polling stations counted, or votes). `winner_basis` says whether the winner is the one marked by the website (`official`), a leader computed from seats and votes (`inferred_leader`), a `tie` (the website marks a tie by seats, as it shows "Empate": winner marker `0`, `tied_by_seats` of 2 or more, or the two best rows level in seats; also when the two best rows are equal in seats and votes; no winner is reported and the tally skips it), or `no_party_data` (counting started but no candidacy row has votes or seats yet). Children summaries of `elecciones29n_get_scope_results` use the same decision (`leader_basis`).
- **Last seat.** When the website publishes the duel for the last seat (Congreso provinces), `count.last_seat` gives the candidacy that holds it (`holder`), the closest challenger (`challenger`), the votes and percentage points it lacks (`challenger_votes_short`, `challenger_pct_short`) and the website rating of that margin (`margin_level`: `very_tight`, `tight` or `comfortable`, from `ajuste` 0, 1 and 2). Night children and winners map entries carry the same `last_seat` per province, read from the map already fetched (no extra request). It is `null` where the website does not publish it (for example Senate constituencies) and before counting.
- **Children and hidden counts.** Each child gives the 2023 turnout to compare with: `previous_turnout_pct` (on day maps the one at the same time of day; on night maps the final 2023 turnout, definitive, with voters abroad), `previous_provisional_turnout_pct` (2023 election night) and `delta_turnout_pct` (the website change against `previous_turnout_pct`). Day maps also give each child its `census` and `polling_stations`; night children are percentage-only (those fields are `null`): never average child percentages or turn them into absolute figures to rebuild a parent result. When a territory payload carries `showEscrutinio: false`, `website_shows_count` is `false` and `count_published` stays `false`: the official website does not display that count, so do not present it as published.
- **Sorting and party focus.** `children_limit` and the winners map `limit` apply after the sort, so they keep the top N; territories without the sort value go last. Summary rows (the night children map and the winners map) list only the top 3 candidacies of each territory, so `party_result: null` there means the party is not among them, never zero. An ambiguous or unknown party is an error.
- **Full children detail.** `children_detail="full"` gives every candidacy of each child with its 2023 share and change, several times larger than the summary: on large areas pass a party and a small `children_limit`. Its rows carry no website winner marker, so `leader_basis` is `inferred_leader` or `tie`, never `official`. For the provinces of España (Congreso) it is read from the website home payload in one request (turnout included); the summary stays on the winners map, which carries the tie markers. If the full data cannot be read the summary is returned with `children_warning`.
- **Party breakdown.** `elecciones29n_get_party_breakdown` is Congreso only (Senate votes are per candidate). State each territory's `census_counted_pct` with its figures.
- **Elected members.** `elecciones29n_get_elected` names senators only: the website never publishes the names of elected deputies (`names_published: false`). `elected` is `null` before counting; while counting the elected flags follow the current count and can change, so they are provisional. Provinces in `unavailable_breakdowns` are missing (their island constituencies could not be read). Eivissa and Formentera formed one constituency in 2023 and elect one senator each in 2026 (their `note`). Senators designated by the regional parliaments are not part of these results.
- **Night-to-night comparison.** Election-night figures leave out the vote from abroad (CERA), which only the definitive count adds (`count.cera_note`). Compare tonight's provisional count with the 2023 provisional figures (`provisional_turnout_pct` and each Congreso party's `provisional_votes`, `provisional_votes_pct`, `provisional_seats`; the `provisional_delta_*` fields are computed by this server, only for `pro` once counting has started) and the final count with the 2023 definitive ones (the official `delta_*`, as on the website). For the Senado only seats are kept.
- **Official downloads.** `elecciones29n_get_status` lists the download links of the website (`downloads`, such as the "Resultados de mesa" per-polling-station results files) once they are published, with `downloads_note` until then. The tools do not read the files.
- **Polling stations and tally sheets.** `elecciones29n_get_polling_stations` and `elecciones29n_get_tally_sheet` use endpoints inferred from the website code (`getScopesLocalMesa`, `getImagen`) that were not published yet when they were written: they are **not validated live**. Tally sheets are capped at 10 MB, accepted as PDF, JPEG, PNG or TIFF (detected by signature; URL-safe or unpadded base64 is tolerated) and served as resources; their figures are not machine-read. A bare list of polling stations is accepted as well as `{"mapa": [...]}`. If the election-day turnout snapshot cannot be read during the count, `next_step` states the failure class (for example `Error 403`).
- **Not exposed.** Results per polling place or polling station (the website does not publish them: its API answers 403), and therefore no `official_url` for polling places (`null` in `elecciones29n_search_scopes`; `source.official_url` is the municipality page), logos and candidate portraits, map geometry, the contents of the downloadable files (their links are in `downloads`), and other presentation-only assets of the website: translation files (`/assets/locales/{lng}/{ns}.json`), versioned shared assets (`/shared-assets/...`: logos, `-leader` portraits, `topojson` maps including `real_{level}` variants), the live video stream and the markup of official alerts (the alert text is returned by `elecciones29n_get_status`).
- **Official links.** `official_url` points to routes of the website's single-page app. The website answers those URLs with HTTP 404 and the app shell, which then renders the page in a browser; tools that only check the HTTP status may report them as broken.
- **Unofficial client.** The API is the website's own backend. It is not documented as a public API and can change or block automated clients without notice.
- **Comparisons.** Previous-election figures refer to the general election of 23 July 2023 (call `07-23`).
- **Hosted endpoint.** It is not available yet; use the local setup.

## Privacy

No authentication and no personal data are needed. The server only forwards the requests required to answer the question to the public results website, with a browser User-Agent and a `Referer` header pointing to the website itself. It stores nothing on disk and sends no telemetry; its only log output is the list of API requests written to the server's standard error. Candidate names in Senate results are public electoral information, as published by the website.

## Data source and attribution

The results are published by the **Ministerio del Interior (Gobierno de España)** on the official results website of the 29N general election, [resultados.29neleccionesgenerales.com](https://resultados.29neleccionesgenerales.com). When you reuse the figures, cite the Ministerio del Interior as the source and link to the `official_url` returned with each result; check the website's legal notice for the reuse conditions.

**This project is independent. It is not affiliated with, endorsed by or sponsored by the Ministerio del Interior, the Government of Spain or any electoral authority.** The provisional results published on election night are informative; the definitive results come from the general count (escrutinio general) carried out by the electoral boards.

## Links

- [Official results website](https://resultados.29neleccionesgenerales.com)
- [Model Context Protocol](https://modelcontextprotocol.io)
- [Catalogue of chambers, levels, phases and identifiers](Resources/Catalogue.md)
- [Usage guide sent to the client](Resources/elecciones29n_mcp_instructions.md)

## WIP and disclaimer

### Work in progress

This project is currently under active development. The polling station and tally sheet tools rely on
endpoints that the website had not published yet when they were written.

### Disclaimer

This repository and its contents are provided for informational and technical purposes only. Use of this code is at your own risk.

The software is provided **"as is"**, without warranty of any kind, either expressed or implied. The figures it returns are copied from the official website at request time and may be incomplete, provisional or out of date.

By using this repository, you acknowledge that:
- You are responsible for reviewing and testing the code before using it in any production or critical environment.
- You must check any figure that matters against the official website before relying on it.
- The authors are **not liable** for any direct, indirect or consequential damages arising from the use of this software.

## Package maintenance and contributing

Any contribution is welcome and should be done through pull requests and/or issues. Pull requests
should include updated tests and updated documentation. If functionality is changed, the tool
docstrings (the descriptions that the assistant reads) should be added or updated.

## Licensing

The code of this project is licensed under the [MIT License](LICENSE).
