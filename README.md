# hamrobazaar-mcp

[![CI](https://github.com/umesh-khatiwada/hamrobazaar-mcp/actions/workflows/ci.yml/badge.svg)](https://github.com/umesh-khatiwada/hamrobazaar-mcp/actions/workflows/ci.yml)
[![Live smoke test](https://github.com/umesh-khatiwada/hamrobazaar-mcp/actions/workflows/live-smoke.yml/badge.svg)](https://github.com/umesh-khatiwada/hamrobazaar-mcp/actions/workflows/live-smoke.yml)
[![Release](https://img.shields.io/github/v/release/umesh-khatiwada/hamrobazaar-mcp)](https://github.com/umesh-khatiwada/hamrobazaar-mcp/releases)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)

A read-only [Model Context Protocol](https://modelcontextprotocol.io) (MCP) server for
[hamrobazaar.com](https://hamrobazaar.com), Nepal's classifieds marketplace. It lets AI assistants
such as Claude browse categories, search current listings and read product details.

Built with **FastMCP 4** (Python ≥ 3.11). It reads the site's public, server-rendered pages
(schema.org JSON-LD and product cards), so no login or API key is needed.

> This is a community project and is not affiliated with or endorsed by Hamrobazaar.

## Tools

| Tool | What it does |
|---|---|
| `list_categories` | Top-level categories (id, slug, name, url) |
| `latest_listings(limit)` | Listings on the home page |
| `browse_category(category, keyword?, min_price?, max_price?)` | ~27 current listings in a category; `category` = UUID or any `/category/...` URL (sub-categories) |
| `find_listings(keyword, min_price?, max_price?)` | Keyword match across the home page + all top-level categories (currently shown listings only, not full-site search) |
| `get_product(product)` | Full detail by UUID or `/detail/...` URL |

Also: resource `hamrobazaar://categories`, prompt `shopping_assistant(item, budget_npr?)`.
Prices are in Nepali rupees (NPR).

## Install

Requires [uv](https://docs.astral.sh/uv/).

```bash
git clone https://github.com/umesh-khatiwada/hamrobazaar-mcp.git
cd hamrobazaar-mcp
uv sync
```

Or install a released wheel from the [Releases](https://github.com/umesh-khatiwada/hamrobazaar-mcp/releases) page:

```bash
uv tool install https://github.com/umesh-khatiwada/hamrobazaar-mcp/releases/download/v0.1.0/hamrobazaar_mcp-0.1.0-py3-none-any.whl
```

## Use it with an MCP client

Replace `/path/to/hamrobazaar-mcp` with the folder you cloned.

**Claude Code**

```bash
claude mcp add hamrobazaar -- uv --directory /path/to/hamrobazaar-mcp run hamrobazaar-mcp
```

**Claude Desktop, Cursor and other clients** (JSON config):

```json
{
  "mcpServers": {
    "hamrobazaar": {
      "command": "uv",
      "args": ["--directory", "/path/to/hamrobazaar-mcp", "run", "hamrobazaar-mcp"]
    }
  }
}
```

## Transports

- **stdio** (default): the client starts the server as a subprocess.
  `uv run fastmcp run`
- **Streamable HTTP**: serves at `http://localhost:8000/mcp`.
  `uv run fastmcp run fastmcp.json --transport http --port 8000`
  Connect Claude Code with `claude mcp add --transport http hamrobazaar http://localhost:8000/mcp`.

## Development

```bash
uv run pytest                  # offline tests
uv run ruff check .            # lint
uv run python tests/smoke.py   # live test against hamrobazaar.com
```

See [CONTRIBUTING.md](CONTRIBUTING.md) for guidelines and the release process.

## Limitations

- **No site search, pagination or login.** Hamrobazaar's JSON API (`/api/products/search`, `/api/products/list/latest`, …)
  rejects requests whose `Origin` isn't hamrobazaar.com, so it is not used here. Account features (saved ads,
  posting, chat) would need that API plus a login flow, which is not implemented.
- `find_listings` only sees the ~150 listings currently shown on the home and category pages.
- Parsing depends on the site's HTML; a redesign can break it. A weekly CI job runs the live smoke test to catch this.

## License

[MIT](LICENSE)
