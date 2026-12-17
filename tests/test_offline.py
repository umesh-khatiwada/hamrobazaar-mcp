"""Offline tests: parsing and server wiring, no network."""

import json

from bs4 import BeautifulSoup
from fastmcp import Client

from hamrobazaar_mcp.server import _cards, _categories, _in_price, _json_ld, _matches, _product_from_ld, mcp

PID = "D476C876-1742-49B6-8E22-822A932931DF"
CID = "0618E1EF-00AF-4EAC-8E07-4978A2C7BB5E"

HOME = f"""
<a href="/category/mobile-phones-accessories/{CID}">Mobile Phones</a>
<a href="/category/mobile-phones-accessories/{CID}">dup</a>
<div data-testid="product-card" data-product-id="{PID}">
  <a data-testid="product-card-title" href="/detail/x/y/{PID}">Samsung S10e</a>
  <span data-testid="product-card-price">रू. 18,000</span>
  <a data-testid="product-card-creator" href="/user/someone/ABC">Someone</a>
  <span data-testid="product-card-item-badge">Used</span>
  <img src="https://img.example/1.jpg">
</div>
"""

PRODUCT_LD = {
    "@type": "Product",
    "name": "Samsung S10e",
    "sku": PID,
    "brand": {"@type": "Brand", "name": "Samsung"},
    "image": "https://img.example/1.jpg",
    "offers": {
        "price": 18000,
        "priceCurrency": "NPR",
        "itemCondition": "https://schema.org/UsedCondition",
        "availability": "https://schema.org/InStock",
        "seller": {"name": "Someone"},
        "url": f"https://hamrobazaar.com/detail/x/y/{PID}",
    },
}


def test_categories_dedupe():
    cats = _categories(BeautifulSoup(HOME, "html.parser"))
    assert cats == [
        {
            "id": CID,
            "slug": "mobile-phones-accessories",
            "name": "Mobile Phones",
            "url": f"https://hamrobazaar.com/category/mobile-phones-accessories/{CID}",
        }
    ]


def test_cards():
    [card] = _cards(BeautifulSoup(HOME, "html.parser"))
    assert card["id"] == PID and card["price"] == 18000 and card["condition"] == "Used"
    assert card["url"].startswith("https://hamrobazaar.com/detail/")


def test_json_ld_and_product():
    html = (
        f'<script type="application/ld+json">{json.dumps(PRODUCT_LD)}</script><script type="application/ld+json">{{bad</script>'
    )
    [block] = _json_ld(BeautifulSoup(html, "html.parser"))
    p = _product_from_ld(block)
    assert p["id"] == PID and p["brand"] == "Samsung" and p["condition"] == "UsedCondition"
    assert p["images"] == ["https://img.example/1.jpg"]


def test_filters():
    p = {"name": "Apple iPhone 13", "price": 50000}
    assert _matches(p, ["iphone", "13"]) and not _matches(p, ["samsung"])
    assert _in_price(p, 40000, 60000) and not _in_price(p, None, 40000)
    assert _in_price({"price": None}, None, None) and not _in_price({"price": None}, 1, None)


async def test_server_exposes_tools():
    async with Client(mcp) as c:
        names = {t.name for t in await c.list_tools()}
        assert names == {"list_categories", "latest_listings", "browse_category", "find_listings", "get_product"}
        bad = await c.call_tool("get_product", {"product": "nope"}, raise_on_error=False)
        assert bad.is_error
