import asyncio
import os
import sys

import pytest
from fastmcp import Client
from fastmcp.client.transports import StdioTransport
from fastmcp.exceptions import ToolError

from data_generator.generate import seed_id
from server.core.config import get_database_url


@pytest.mark.skipif(
    os.getenv("TEST_INVENTORY_DB") != "1",
    reason="requires the local seeded factory database",
)
def test_inventory_check_over_stdio():
    async def check():
        transport = StdioTransport(
            command=sys.executable,
            args=["-m", "server.main"],
            env={"DATABASE_URL": get_database_url()},
        )
        async with Client(transport, timeout=10) as client:
            result = await client.call_tool("inventory_check", {"part_id": "BRG-6205"})
            items = result.structured_content["items"]
            assert sorted(item["quantity"] for item in items) == list(range(1, 7))
            assert sorted(
                item["quantity"] for item in items if item["reorder_needed"]
            ) == [1, 2]

            machine_id = str(seed_id("machine-1"))
            result = await client.call_tool(
                "inventory_check", {"machine_id": machine_id}
            )
            (item,) = result.structured_content["items"]
            assert item["machine_id"] == machine_id
            assert item["location"] == "Rack 1"

            result = await client.call_tool(
                "inventory_check", {"part_id": "UNKNOWN-PART"}
            )
            assert result.structured_content == {"items": []}

            with pytest.raises(ToolError, match="exactly one"):
                await client.call_tool("inventory_check", {})
            with pytest.raises(ToolError, match="must be a UUID"):
                await client.call_tool("inventory_check", {"machine_id": "motor"})

    asyncio.run(check())
