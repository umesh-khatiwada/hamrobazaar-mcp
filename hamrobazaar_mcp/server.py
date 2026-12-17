"""Hamrobazaar MCP server (FastMCP 4).

Reads hamrobazaar.com's public, server-rendered pages:
  * schema.org JSON-LD (ItemList on category pages, Product on detail pages)
  * product cards (data-testid="product-card") on the home and category pages

Everything here is read-only and anonymous.
"""

from __future__ import annotations

import json
import re
from typing import Annotated, Any

import httpx
from bs4 import BeautifulSoup
from fastmcp import Context, FastMCP
from fastmcp.exceptions import ToolError
from fastmcp.server.lifespan import lifespan
from mcp.types import ToolAnnotations
from pydantic import Field

BASE_URL = "https://hamrobazaar.com"
USER_AGENT = "Mozilla/5.0 (compatible; hamrobazaar-mcp/0.1; +https://gofastmcp.com)"
UUID_RE = re.compile(r"[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}")
CATEGORY_RE = re.compile(r"^/category/([a-z0-9-]+)/(" + UUID_RE.pattern + r")$")
READ_ONLY = ToolAnnotations(readOnlyHint=True, destructiveHint=False, idempotentHint=True, openWorldHint=True)


# --------------------------------------------------------------------------- HTTP


@lifespan
async def http_lifespan(server):
    async with httpx.AsyncClient(
        base_url=BASE_URL,
        headers={"User-Agent": USER_AGENT, "Accept-Language": "en"},
        follow_redirects=True,
        timeout=20.0,
    ) as client:
        yield {"client": client}


async def _get_html(ctx: Context, path: str) -> BeautifulSoup:
    client: httpx.AsyncClient = ctx.lifespan_context["client"]
    try:
        resp = await client.get(path)
    except httpx.HTTPError as exc:
        raise ToolError(f"Could not reach hamrobazaar.com: {exc}") from exc
    if resp.status_code == 404:
        raise ToolError(f"Not found on hamrobazaar.com: {path}")
    if resp.status_code >= 400:
        raise ToolError(f"hamrobazaar.com returned HTTP {resp.status_code} for {path}")
    return BeautifulSoup(resp.text, "html.parser")


# --------------------------------------------------------------------------- parsing


def _json_ld(soup: BeautifulSoup) -> list[dict[str, Any]]:
    out = []
    for tag in soup.find_all("script", type="application/ld+json"):
        try:
            data = json.loads(tag.string or "")
        except json.JSONDecodeError:
            continue
        out.extend(data if isinstance(data, list) else [data])
    return out


def _schema_tail(value: str | None) -> str | None:
    """'https://schema.org/UsedCondition' -> 'UsedCondition'."""
    return value.rsplit("/", 1)[-1] if isinstance(value, str) else value


def _abs(url: str | None) -> str | None:
    if not url:
        return None
    return url if url.startswith("http") else BASE_URL + url


def _product_from_ld(item: dict[str, Any]) -> dict[str, Any]:
    offers = item.get("offers") or {}
    if isinstance(offers, list):
        offers = offers[0] if offers else {}
    seller = offers.get("seller") or {}
    brand = item.get("brand")
    images = item.get("image")
    url = offers.get("url") or item.get("url")
    return {
        "id": item.get("sku") or (UUID_RE.search(url or "") or [None])[0],
        "name": item.get("name"),
        "price": offers.get("price"),
        "currency": offers.get("priceCurrency"),
        "condition": _schema_tail(offers.get("itemCondition")),
        "availability": _schema_tail(offers.get("availability")),
        "category": item.get("category"),
        "brand": brand.get("name") if isinstance(brand, dict) else brand,
        "seller": seller.get("name") if isinstance(seller, dict) else seller,
        "description": item.get("description"),
        "images": images if isinstance(images, list) else ([images] if images else []),
        "url": url,
    }


def _cards(soup: BeautifulSoup) -> list[dict[str, Any]]:
    """Parse the product cards rendered on the home and category pages."""
    seen: dict[str, dict[str, Any]] = {}
    for card in soup.select('[data-testid="product-card"]'):
        pid = card.get("data-product-id")
        title = card.select_one('[data-testid="product-card-title"]')
        if not pid or not title or pid in seen:
            continue
        price = card.select_one('[data-testid="product-card-price"]')
        creator = card.select_one('[data-testid="product-card-creator"]')
        badge = card.select_one('[data-testid="product-card-item-badge"]')
        img = card.select_one('img[src^="http"]')
        price_text = price.get_text(strip=True) if price else None
        digits = re.sub(r"[^\d]", "", price_text or "")
        seen[pid] = {
            "id": pid,
            "name": title.get_text(strip=True),
            "price": int(digits) if digits else None,
            "price_text": price_text,
            "condition": badge.get_text(strip=True) if badge else None,
            "seller": creator.get_text(strip=True) if creator else None,
            "seller_url": _abs(creator.get("href")) if creator else None,
            "image": img.get("src") if img else None,
            "url": _abs(title.get("href")),
        }
    return list(seen.values())


def _categories(soup: BeautifulSoup) -> list[dict[str, str]]:
    cats: dict[str, dict[str, str]] = {}
    for a in soup.find_all("a", href=CATEGORY_RE):
        slug, cid = CATEGORY_RE.match(a["href"]).groups()
        name = a.get_text(" ", strip=True) or slug.replace("-", " ").title()
        cats.setdefault(cid.upper(), {"id": cid.upper(), "slug": slug, "name": name, "url": _abs(a["href"])})
    return list(cats.values())


def _matches(product: dict[str, Any], words: list[str]) -> bool:
    hay = " ".join(str(product.get(k) or "") for k in ("name", "category", "brand", "description")).lower()
    return all(w in hay for w in words)


def _in_price(product: dict[str, Any], lo: int | None, hi: int | None) -> bool:
    p = product.get("price")
    if p is None:
        return lo is None and hi is None
    return (lo is None or p >= lo) and (hi is None or p <= hi)


# --------------------------------------------------------------------------- server

mcp = FastMCP(
    "Hamrobazaar",
    instructions=(
        "Read-only access to hamrobazaar.com, Nepal's classifieds marketplace. "
        "Prices are in Nepali rupees (NPR). Start with list_categories, then "
        "browse_category or find_listings; use get_product for full details."
    ),
    lifespan=http_lifespan,
)


@mcp.tool(annotations=READ_ONLY)
async def list_categories(ctx: Context) -> dict:
    """List Hamrobazaar's top-level categories (id, slug, name, url).

    Sub-category ids also work with browse_category; they appear in product URLs
    and category pages.
    """
    soup = await _get_html(ctx, "/")
    return {"categories": _categories(soup)}


@mcp.tool(annotations=READ_ONLY)
async def latest_listings(
    ctx: Context,
    limit: Annotated[int, Field(description="Max listings to return", ge=1, le=100)] = 30,
) -> dict:
    """Latest and featured listings shown on the Hamrobazaar home page."""
    soup = await _get_html(ctx, "/")
    items = _cards(soup)[:limit]
    return {"count": len(items), "listings": items}


async def _category_path(ctx: Context, category: str) -> str:
    """Turn a category URL, '/category/slug/ID' path or bare id into a page path.

    Hamrobazaar only renders a category when the slug matches, so bare ids are
    resolved against the categories linked from the home page.
    """
    category = category.strip()
    path = re.sub(r"^https?://(www\.)?hamrobazaar\.com", "", category).split("?")[0]
    if CATEGORY_RE.match(path):
        slug, cid = CATEGORY_RE.match(path).groups()
        return f"/category/{slug}/{cid.upper()}"
    if not UUID_RE.fullmatch(category):
        raise ToolError("category must be a category UUID or a hamrobazaar.com/category/... URL")
    for cat in _categories(await _get_html(ctx, "/")):
        if cat["id"] == category.upper():
            return f"/category/{cat['slug']}/{cat['id']}"
    raise ToolError(
        "Unknown category id. For a sub-category pass its full URL, "
        "e.g. https://hamrobazaar.com/category/mobile-phone-handsets/2A2C15D9-9A08-4E77-A292-F8AD803C2490"
    )


@mcp.tool(annotations=READ_ONLY)
async def browse_category(
    ctx: Context,
    category: Annotated[
        str, Field(description="Category UUID from list_categories, or any hamrobazaar.com/category/... URL (sub-categories)")
    ],
    keyword: Annotated[str | None, Field(description="Only keep listings whose text contains all these words")] = None,
    min_price: Annotated[int | None, Field(description="Minimum price in NPR", ge=0)] = None,
    max_price: Annotated[int | None, Field(description="Maximum price in NPR", ge=0)] = None,
) -> dict:
    """Current listings in a category (the first page Hamrobazaar renders, about 27 items)."""
    path = await _category_path(ctx, category)
    soup = await _get_html(ctx, path)
    products: list[dict[str, Any]] = []
    for block in _json_ld(soup):
        if block.get("@type") == "ItemList":
            products = [_product_from_ld(e.get("item", {})) for e in block.get("itemListElement", [])]
            break
    if not products:  # fall back to the rendered cards
        products = _cards(soup)
    words = keyword.lower().split() if keyword else []
    products = [p for p in products if _matches(p, words) and _in_price(p, min_price, max_price)]
    return {"category_url": BASE_URL + path, "count": len(products), "listings": products}


@mcp.tool(annotations=READ_ONLY)
async def find_listings(
    ctx: Context,
    keyword: Annotated[str, Field(description="Words that must all appear, e.g. 'iphone 13'")],
    min_price: Annotated[int | None, Field(description="Minimum price in NPR", ge=0)] = None,
    max_price: Annotated[int | None, Field(description="Maximum price in NPR", ge=0)] = None,
) -> dict:
    """Find listings matching a keyword across the home page and every top-level category.

    This scans the listings Hamrobazaar currently shows on those pages; it is not the
    site's full-text search, so older listings will not appear.
    """
    words = keyword.lower().split()
    if not words:
        raise ToolError("keyword must not be empty")
    home = await _get_html(ctx, "/")
    pool: dict[str, dict[str, Any]] = {p["id"]: p for p in _cards(home)}
    cats = _categories(home)
    for i, cat in enumerate(cats):
        await ctx.report_progress(i, len(cats))
        result = await browse_category(ctx, cat["url"])
        for p in result["listings"]:
            pool.setdefault(p["id"], p)
    hits = [p for p in pool.values() if _matches(p, words) and _in_price(p, min_price, max_price)]
    return {"keyword": keyword, "scanned": len(pool), "count": len(hits), "listings": hits}


@mcp.tool(annotations=READ_ONLY)
async def get_product(
    ctx: Context,
    product: Annotated[str, Field(description="Product UUID or a hamrobazaar.com/detail/... URL")],
) -> dict:
    """Full details of one listing: description, price, condition, brand, seller, images."""
    match = UUID_RE.search(product)
    if not match:
        raise ToolError("Give a product UUID or a hamrobazaar.com/detail/... URL")
    pid = match.group(0).upper()
    soup = await _get_html(ctx, f"/detail/p/p/{pid}")
    for block in _json_ld(soup):
        if block.get("@type") == "Product":
            data = _product_from_ld(block)
            data["id"] = data["id"] or pid
            creator = soup.select_one('a[href^="/user/"]')
            if creator:
                data["seller_url"] = _abs(creator["href"])
            return data
    raise ToolError(f"No product data found for {pid}; the listing may have been removed.")


@mcp.resource("hamrobazaar://categories", mime_type="application/json")
async def categories_resource(ctx: Context) -> str:
    """Top-level Hamrobazaar categories as JSON."""
    return json.dumps(_categories(await _get_html(ctx, "/")), ensure_ascii=False)


@mcp.prompt
def shopping_assistant(item: str, budget_npr: int | None = None) -> str:
    """Find good deals for an item on Hamrobazaar."""
    budget = f" with a budget of NPR {budget_npr:,}" if budget_npr else ""
    return (
        f"Help me buy {item}{budget} on Hamrobazaar. Use find_listings (and browse_category "
        "for the most relevant category), open the best candidates with get_product, and "
        "compare price, condition and seller. Summarise the top 5 with links."
    )


def main() -> None:
    mcp.run()


if __name__ == "__main__":
    main()
