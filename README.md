# hamrobazaar-mcp

Read-only MCP server for [hamrobazaar.com](https://hamrobazaar.com), built with **FastMCP 4** (Python ≥ 3.11).

It reads the site's public, server-rendered pages (schema.org JSON-LD + product cards). No login needed.

## Tools

| Tool | What it does |
|---|---|
| `list_categories` | Top-level categories (id, slug, name, url) |
| `latest_listings(limit)` | Listings on the home page |
| `browse_category(category, keyword?, min_price?, max_price?)` | ~27 current listings in a category; `category` = UUID or any `/category/...` URL (sub-categories) |
| `find_listings(keyword, min_price?, max_price?)` | Keyword match across the home page + all top-level categories (currently shown listings only, not full-site search) |
| `get_product(product)` | Full detail by UUID or `/detail/...` URL |

Also: resource `hamrobazaar://categories`, prompt `shopping_assistant(item, budget_npr?)`.

## Run

```bash
uv sync
uv run fastmcp run            # stdio, uses fastmcp.json
uv run fastmcp run fastmcp.json --transport http --port 8000   # HTTP at /mcp
uv run python tests/smoke.py  # live smoke test
```

## Add to Claude Code

```bash
claude mcp add hamrobazaar -- uv --directory /Users/umeshkhatiwada/Desktop/wordspace/hamrobazaar-mcp run hamrobazaar-mcp
```

## Not included

- **Site search / pagination / login.** Hamrobazaar's JSON API (`/api/products/search`, `/api/products/list/latest`, …)
  rejects requests whose `Origin` isn't hamrobazaar.com, so it is not used here. Account features (saved ads,
  posting, chat) would need that API plus a login flow, which is not implemented.
