import asyncio
import json

from fastmcp import Client

from hamrobazaar_mcp.server import mcp


async def main():
    async with Client(mcp) as c:
        print("tools:", [t.name for t in await c.list_tools()])
        cats = (await c.call_tool("list_categories", {})).data["categories"]
        print("categories:", [(x["name"], x["id"][:8]) for x in cats])
        latest = (await c.call_tool("latest_listings", {"limit": 3})).data
        print("latest:", [(x["name"][:40], x["price"]) for x in latest["listings"]])
        mob = (
            await c.call_tool("browse_category", {"category": "0618E1EF-00AF-4EAC-8E07-4978A2C7BB5E", "max_price": 60000})
        ).data
        print("mobiles<=60k:", mob["count"], [(x["name"][:35], x["price"]) for x in mob["listings"][:3]])
        hits = (await c.call_tool("find_listings", {"keyword": "iphone"})).data
        print("find iphone:", hits["scanned"], hits["count"])
        pid = mob["listings"][0]["id"]
        p = (await c.call_tool("get_product", {"product": pid})).data
        print(
            "product:",
            json.dumps({k: (v[:60] if isinstance(v, str) else v) for k, v in p.items() if k != "images"}, ensure_ascii=False)[
                :600
            ],
        )
        bad = await c.call_tool("get_product", {"product": "nope"}, raise_on_error=False)
        print("error path:", bad.is_error)
        print("prompt ok:", len((await c.get_prompt("shopping_assistant", {"item": "laptop"})).messages))


asyncio.run(main())


async def sub():
    async with Client(mcp) as c:
        r = (
            await c.call_tool(
                "browse_category",
                {
                    "category": "https://hamrobazaar.com/category/mobile-phone-handsets/2A2C15D9-9A08-4E77-A292-F8AD803C2490",
                    "keyword": "iphone",
                },
            )
        ).data
        print("subcategory iphone:", r["count"])


asyncio.run(sub())
