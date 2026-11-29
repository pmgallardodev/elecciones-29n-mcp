# SPDX-License-Identifier: MIT
"""MCP server for the official results of Spain's general election of 29 November 2026.

Entry point of the package. The server logic is split into modules:
- config.py: environment configuration, election constants and instruction text.
- client.py / cache.py: HTTP client for the results API and TTL cache.
- models.py: Pydantic input and output models of the tools.
- utils.py: nomenclator search, {pro, def} value selection and payload normalizers.
- tools.py: the MCP server instance, the resources and the tools.

Available tools (stateless; chain them with the 'scope_id' values they return):
1. elecciones29n_get_status: current phase, turnout update, data source and versions.
2. elecciones29n_search_scopes: find territories (country, region, province, municipality...).
3. elecciones29n_get_scope_results: constitution, turnout and count results of one territory.
4. elecciones29n_get_winners_map: winning party of every child territory.
   elecciones29n_get_party_breakdown: one candidacy's Congreso results in every province.
5. elecciones29n_list_parties: candidacies (name, acronym, color) of the 29N call.
6. elecciones29n_get_polling_stations: polling stations of one polling place.
7. elecciones29n_get_tally_sheet: tally sheet metadata of one polling station; the PDF is
   served by the resource template elecciones29n://tally-sheet/{chamber}/{mesa_code}.
8. elecciones29n_get_elected: every elected senator (Congreso deputies' names are not published).
"""

from .config import HTTP_HOST, HTTP_PORT_RAW, MCP_TRANSPORT

__all__ = ["main"]

# Accepted values of MCP_TRANSPORT -> transport name expected by the MCP SDK.
_TRANSPORTS = {"stdio": "stdio", "http": "streamable-http", "streamable-http": "streamable-http"}


def main() -> None:
    """Starts the MCP server with the transport set in MCP_TRANSPORT."""
    transport = _TRANSPORTS.get(MCP_TRANSPORT.strip().lower())
    if transport is None:
        raise SystemExit(f"MCP_TRANSPORT='{MCP_TRANSPORT}' is not valid: use 'stdio' or 'http'.")

    # Importing the tools module registers the tools and resources on 'mcp'. It is imported
    # here so an invalid transport configuration fails before any tool is built.
    from .tools import mcp

    if transport == "stdio":
        mcp.run(transport="stdio")
        return
    try:
        port = int(HTTP_PORT_RAW)
    except ValueError:
        raise SystemExit(f"MCP_PORT='{HTTP_PORT_RAW}' is not valid: use a port number.") from None
    mcp.run(transport="streamable-http", host=HTTP_HOST, port=port)


if __name__ == "__main__":
    main()
