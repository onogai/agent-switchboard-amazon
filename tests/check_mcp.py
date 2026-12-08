"""Verify the deployed MCP catalog over Streamable HTTP."""

import asyncio
import json
from pathlib import Path
import sys

from fastmcp import Client


async def check(endpoint, *, stdin_contracts=False):
    expected = (json.load(sys.stdin) if stdin_contracts else
                json.loads(Path(__file__).with_name("contracts.json").read_text(encoding="utf-8")))
    async with Client(endpoint, timeout=15) as client:
        tools = await client.list_tools()
        catalog = {tool.name: tool for tool in tools}
        assert len(tools) == len(catalog) == len(expected)
        assert catalog.keys() == expected.keys(), sorted(catalog.keys() ^ expected.keys())
        for name, tool in catalog.items():
            raw = tool.model_dump(by_alias=True)
            contract = {key: raw.get(key) for key in ("description", "inputSchema", "outputSchema")}
            assert contract == expected[name], f"Contract drift for {name}"
            assert raw["annotations"] is not None, f"Missing annotations for {name}"
            hints = {key: value for key, value in raw["annotations"].items() if value is not None}
            assert hints == {
                "readOnlyHint": True,
                "destructiveHint": False,
                "idempotentHint": True,
                "openWorldHint": name != "status",
            }, (name, hints)

        result = await client.call_tool("status", {})
        assert result.structured_content == {"status": "ok"}, result
        invalid = await client.call_tool("product_details", {"product": "invalid"}, raise_on_error=False)
        assert invalid.is_error and "Invalid parameters" in invalid.content[0].text, invalid
    print(f"Verified {len(catalog)} tool contracts, all MCP annotations, status and argument validation.")


if __name__ == "__main__":
    asyncio.run(check(sys.argv[1], stdin_contracts=sys.argv[2:] == ["--stdin-contracts"]))
