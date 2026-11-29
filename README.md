<div align="center">

# 29N Elections MCP

**Official results of Spain's general election of 29 November 2026, for any AI assistant.**

A [Model Context Protocol](https://modelcontextprotocol.io) server for the public results website of the
**29N general election** (Congreso de los Diputados and Senado), published by the Ministerio del Interior.

[![Python](https://img.shields.io/badge/python-3.11%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![MCP](https://img.shields.io/badge/MCP-2026--07--28-6E56CF)](https://modelcontextprotocol.io)
![Transport](https://img.shields.io/badge/transport-stdio%20%7C%20Streamable%20HTTP-0A7EA4)
[![License: EUPL 1.2](https://img.shields.io/badge/license-EUPL%201.2-blue.svg)](LICENSE.md)
![Read-only](https://img.shields.io/badge/tools-read--only-lightgrey.svg)

[Quick start](#quick-start) ·
[Connect a client](#connect-a-client) ·
[Available tools](#available-tools) ·
[Catalogue](Resources/Catalogue.md)

**English** · [Spanish](README.es.md)

</div>

---

Give your AI assistant direct access to the official 29N results.

This server lets any MCP client (Claude, Codex, Cursor, VS Code, Windsurf, Gemini CLI, Zed and others) read the results that the Ministerio del Interior publishes on [resultados.29neleccionesgenerales.com](https://resultados.29neleccionesgenerales.com). Ask in plain language, for example *"What was the turnout in Madrid at 18:00, compared with 2023?"*, and the assistant will check the publication phase, find the territory, and answer with the official figures and a link to the official page.

> **Unofficial project.** This server is **not affiliated with, endorsed by or sponsored by the Ministerio del Interior** or any other public body. It reads the same public data that the official website shows. See [Data source and attribution](#data-source-and-attribution).

| | |
| --- | --- |
| **Transport** | `stdio` (default) or Streamable HTTP |
| **Protocol** | MCP revision `2026-07-28` (stateless); earlier revisions through the `initialize` handshake |
| **Authentication** | None, the data is public |
| **Coverage** | Congreso and Senado: Spain, autonomous communities, provinces, islands, municipalities, municipal districts and polling places |
| **Phases** | Constitution of polling stations, turnout updates (14:00 and 18:00) and vote count (from 20:00) |
| **Language** | Tool descriptions in English; territory and party names in Spanish, as the website publishes them |
| **Reference** | Chambers, levels, phases and identifiers in the [catalogue](Resources/Catalogue.md) |

**Why use it**

- **Real data, not memory.** Every figure is read from the official results website when the tool is called.
- **Phase-aware.** The server knows whether turnout or votes are being published and tells the assistant not to report party results before the count starts.
- **Always sourced.** Each result carries a `source` object with the publisher, the official page, the API URLs read, the phase, the data source (provisional or definitive) and the fetch time.
- **Typed.** Every tool declares an `outputSchema` and returns `structuredContent`, plus a `next_step` hint for the assistant.

## Contents

- [Quick start](#quick-start)
- [Installation](#installation)
  - [Run locally](#run-locally)
  - [Connect a client](#connect-a-client)
- [Example questions](#example-questions)
- [Available tools](#available-tools)
  - [Typical flow](#typical-flow)
- [Configuration](#configuration)
- [MCP protocol compliance](#mcp-protocol-compliance)
- [Development](#development)
- [Troubleshooting](#troubleshooting)
- [Limitations](#limitations)
- [Privacy](#privacy)
- [Data source and attribution](#data-source-and-attribution)
- [Links](#links)
- [Disclaimer](#disclaimer)
- [Licensing](#licensing)

## Quick start

1. Install [`uv`](https://docs.astral.sh/uv/) and clone the repository ([details](#run-locally)).
2. Register the server in your client, for example with Claude Code:

   ```bash
   claude mcp add elecciones29n -- uv run --directory /path/to/elecciones29n-mcp elecciones29n-mcp
   ```

3. Ask a question: *"What is the latest turnout in Spain for the 29N election?"*

## Installation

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

In the snippets below, replace `/path/to/elecciones29n-mcp` with the absolute path of your clone.

#### Command-line clients (one line)

| Client | Command |
| --- | --- |
| Claude Code | `claude mcp add elecciones29n -- uv run --directory /path/to/elecciones29n-mcp elecciones29n-mcp` |
| Codex (OpenAI) | `codex mcp add elecciones29n -- uv run --directory /path/to/elecciones29n-mcp elecciones29n-mcp` |
| VS Code | `code --add-mcp '{"name":"elecciones29n","command":"uv","args":["run","--directory","/path/to/elecciones29n-mcp","elecciones29n-mcp"]}'` |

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
| Cursor | `~/.cursor/mcp.json` (global) or `.cursor/mcp.json` (project) |
| Windsurf | `~/.codeium/windsurf/mcp_config.json` |
| Gemini CLI | `~/.gemini/settings.json` |
| Cline, LM Studio and others | The client's MCP settings file (same `mcpServers` block) |

Some clients use a different format:

<details>
<summary>VS Code (<code>.vscode/mcp.json</code>): key <code>servers</code> and a <code>type</code></summary>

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

</details>

## Example questions

- "What was the turnout in Spain at 18:00, and how does it compare with 2023?"
- "How many polling stations opened in the province of Sevilla?"
- "Give me the turnout of every province of Andalucía."
- "How many seats does each party have in the Congreso right now, and how much has been counted?"
- "Which party is winning in each province?"
- "Who was elected senator for Madrid?"
- "How does Compromís appear in the results, and what is its acronym and color?"

## Available tools

The server exposes five read-only tools. It is stateless: the tools are chained by passing the `scope_id` values that the search returns. Every tool except `elecciones29n_get_status` takes a single `params` object.

| Step | Tool | Description |
| --- | --- | --- |
| 1 | `elecciones29n_get_status` | Publication status: current phase (0 constitution, 1 turnout, 2 count), latest turnout update, active data source (`pro` provisional or `def` definitive), official alert and data versions. Takes no arguments. |
| 2 | `elecciones29n_search_scopes` | Finds territories (scopes) by name or official territory code, ignoring accents, case and word order. Returns `scope_id`, `code`, level, `parents` (to tell homonyms apart), `child_levels` and the official page. |
| 3 | `elecciones29n_get_scope_results` | Results of one territory: polling stations constituted, turnout updates compared with 2023 and, from phase 2, vote totals, parties (votes, %, seats, change vs 2023) and Senate candidates. Optionally summarizes every child territory of one level. |
| 4 | `elecciones29n_get_winners_map` | The winning candidacy of every child territory of a scope (for example, each province of Spain), with its seats and the percentage counted, plus a tally per candidacy. Phase 2 only. |
| 5 | `elecciones29n_list_parties` | Candidacies of the 29N call (code, acronym, name, color and group), optionally filtered by a word of the name or acronym. |

Parameters (all inside `params`):

| Tool | Parameters |
| --- | --- |
| `elecciones29n_search_scopes` | `queries` (1–15 terms, required), `chamber` (`congreso` default \| `senado`), `level` (number or name, optional), `limit` (1–100, default 20) |
| `elecciones29n_get_scope_results` | `scope_id` (24 hex characters, required), `chamber`, `data_source` (`auto` default \| `pro` \| `def`), `children_level` (number or name, optional), `children_limit` (1–500, default 60) |
| `elecciones29n_get_winners_map` | `scope_id` (required), `level` (number or name, required; `circunscripciones` for every Senate constituency), `chamber`, `data_source`, `limit` (1–1000, default 200) |
| `elecciones29n_list_parties` | `chamber`, `query` (optional, up to 100 characters) |

Levels can be given as a number or a name in Spanish or English: `1` nacional, `20` comunidad, `30` provincia, `70` isla, `90` municipio, `100` distrito, `110` local. See the [catalogue](Resources/Catalogue.md#levels).

The server also publishes its usage guide as the resource `elecciones29n://instructions` (the same text it sends as server instructions).

All five tools are annotated `readOnlyHint`, `idempotentHint` and `openWorldHint`, and not `destructiveHint`.

### Typical flow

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
    S->>W: getScopeData
    S-->>A: constitution, turnout or count + source

    Note over A,S: Step 4 (phase 2) · winners by territory
    A->>S: elecciones29n_get_winners_map(scope_id, level=30)
    S->>W: getScopeDataTopPartidosGanadores
    S-->>A: winner of each child territory + tally
```

Every result includes `next_step`, a short instruction that tells the assistant what to report and what to call next (for example, not to report party results while the count has not started).

## Configuration

The server is configured with environment variables. All of them are optional.

| Variable | Default | Description |
| --- | --- | --- |
| `MCP_TRANSPORT` | `stdio` | `stdio`, or `http` (also `streamable-http`) for Streamable HTTP. |
| `MCP_HOST` | `127.0.0.1` | Bind address in HTTP mode. Set `0.0.0.0` only to expose the server on purpose (for example, inside a container behind a reverse proxy): it has no authentication. |
| `MCP_PORT` | `8000` | Port in HTTP mode. The endpoint path is `/mcp`. |
| `ELECCIONES29N_BASE_URL` | `https://resultados.29neleccionesgenerales.com` | Origin of the results website and its API. Also used to build the official page links. |
| `ELECCIONES29N_USER_AGENT` | A current desktop Chrome User-Agent | User-Agent sent to the website. The website firewall rejects non-browser agents (see [Troubleshooting](#troubleshooting)). |

Built-in behaviour (not configurable):

- **Caching.** Responses are cached in memory: the website configuration for 10 seconds; territory results for the website polling interval (30 seconds today); the territory tree and the candidacies catalogue for 6 hours, or until the configuration announces a new version.
- **Retries.** Up to 3 attempts with exponential backoff on HTTP 429, 502, 503 and 504, timeouts and connection errors. At most 8 requests run at the same time.

## MCP protocol compliance

The server targets MCP specification revision **`2026-07-28`** and is built on the official Python SDK (`mcp[cli]>=2.3.0,<3`).

- **Stateless.** No session state is kept between requests; tools are chained through explicit `scope_id` values, not through a server-side flow. Clients negotiate with `server/discover`. Clients on earlier revisions (`2024-11-05` to `2025-11-25`) can still connect through the `initialize` handshake that the SDK keeps.
- **Typed results.** Every tool returns a Pydantic model: the SDK publishes its JSON Schema as the tool `outputSchema` and sends the result as `structuredContent` (with a JSON text copy in `content` for clients that ignore structured output).
- **Cache hints.** `tools/list`, `resources/list` and `resources/read` carry `ttlMs` = 3,600,000 (one hour) and `cacheScope` = `public`, because they do not change while the server runs.
- **Errors.** Upstream failures become tool errors (`isError`) with an actionable message, never protocol errors.
- **No subscriptions.** The server sends no change notifications; clients call `elecciones29n_get_status` again to learn about new data.

## Development

The server is a small package under `src/elecciones29n_mcp/`:

| File | Role |
| --- | --- |
| `server.py` | Entry point (`elecciones29n-mcp`) and transport selection. |
| `tools.py` | The MCP server instance, the instructions resource and the five tools. |
| `client.py`, `cache.py` | HTTP client for the results API (retries, concurrency limit, version-aware cache) and in-memory TTL cache. |
| `models.py` | Pydantic input and output models (the source of every `outputSchema`). |
| `utils.py` | Territory search, provisional/definitive value selection and payload normalization. |
| `config.py` | Environment variables, election constants and the instruction text. |

`Resources/elecciones29n_mcp_instructions.md` is the usage guide the server sends to the client; it is bundled into the package.

Install the dependencies (including the development group) and run the tests:

```bash
uv sync
```

```bash
uv run pytest
```

The tests use trimmed copies of real responses in `tests/fixtures/` and a fake API, so they never call the website.

Contributions are welcome through issues and pull requests. Please include tests and update the documentation when behaviour changes.

## Troubleshooting

| Symptom | Fix |
| --- | --- |
| The server does not appear in the client | Check that `/path/to/elecciones29n-mcp` is absolute and that `uv` is on the client's `PATH`, then restart the client completely. |
| `Error 403` (CloudFront WAF) | The website firewall rejected the request: it blocks clients that do not look like a browser and may rate limit. Set `ELECCIONES29N_USER_AGENT` to a current desktop browser User-Agent, restart the server, or wait a few minutes. |
| `Error 404` | The data is not published yet for the current phase, or the identifier does not exist. Check the phase with `elecciones29n_get_status` and take `scope_id` from `elecciones29n_search_scopes`. |
| A response that is not JSON | The website returned an HTML error page, usually for data that is not published yet. Try again later. |
| Timeouts or `Error 5xx` on election night | The website is under heavy load. The server already retries; try again in a moment. |
| No party results or empty winners map | Expected before phase 2 (polls close at 20:00) or while `count.started` is `false`. |
| `Unknown scope_id` | The identifier does not belong to the chosen chamber, or was typed by hand. Search again with the same `chamber`. |

## Limitations

- **Phases.** Phase 0 publishes the constitution of polling stations, phase 1 the turnout updates (14:00 and 18:00) and phase 2 the vote count. Party results and winners exist only in phase 2.
- **Senado before the count.** Polling stations and turnout are common to both chambers and are published only under the Congreso; Senado results start in phase 2.
- **Provisional vs definitive.** Every figure exists as `pro` (provisional count on election night) and `def` (definitive count, published days later). `data_source="auto"` uses the source the website marks as active. Provisional figures can change.
- **Turnout update number.** `turnout_update` comes from the website configuration and can lag behind the territory data; `turnout.latest_published` is the update to report.
- **Not exposed.** Polling-station tally sheets (scanned records), polling-station level results, logos, map geometry and downloadable files.
- **Official links.** `official_url` points to routes of the website's single-page app. The website answers those URLs with HTTP 404 and the app shell, which then renders the page in a browser; tools that only check the HTTP status may report them as broken.
- **Unofficial client.** The API is the website's own backend. It is not documented as a public API and can change or block automated clients without notice.
- **Comparisons.** Previous-election figures refer to the general election of 23 July 2023 (call `07-23`).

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

## Disclaimer

This repository and its contents are provided for informational and technical purposes only. Use of this code is at your own risk.

The software is provided **"as is"**, without warranty of any kind, either expressed or implied. The figures it returns are copied from the official website at request time and may be incomplete, provisional or out of date.

By using this repository, you acknowledge that:
- You are responsible for reviewing and testing the code before using it in any production or critical environment.
- You must check any figure that matters against the official website before relying on it.
- The authors are **not liable** for any direct, indirect or consequential damages arising from the use of this software.

## Licensing

The code of this project is licensed under the [European Union Public Licence v. 1.2 (EUPL-1.2)](LICENSE.md).
