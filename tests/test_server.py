import asyncio
import sys

from fastmcp import Client
from fastmcp.client.transports import StdioTransport


def test_server_advertises_read_tool_schemas_over_stdio():
    async def connect():
        transport = StdioTransport(command=sys.executable, args=["-m", "server.main"])
        async with Client(transport, timeout=10) as client:
            assert await client.ping()
            tools = {tool.name: tool for tool in await client.list_tools()}

            status = tools["machine_status"]
            assert status.inputSchema["required"] == ["machine_id"]
            assert status.inputSchema["properties"]["machine_id"]["type"] == "string"
            assert status.outputSchema is not None
            assert set(status.outputSchema["properties"]) == {
                "machine_id",
                "name",
                "status",
                "runtime_hours",
                "last_reading_at",
                "latest_sensors",
            }

            inventory = tools["inventory_check"]
            assert inventory.inputSchema.get("required", []) == []
            properties = inventory.inputSchema["properties"]
            assert set(properties) == {"part_id", "machine_id"}
            for field in properties.values():
                assert {option["type"] for option in field["anyOf"]} == {
                    "string",
                    "null",
                }

            assert inventory.outputSchema is not None
            assert inventory.outputSchema["properties"]["items"]["type"] == "array"

    asyncio.run(connect())
