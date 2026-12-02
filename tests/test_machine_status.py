import asyncio
import os
import sys
from uuid import UUID

import pytest
from fastmcp import Client
from fastmcp.client.transports import StdioTransport
from fastmcp.exceptions import ToolError

from data_generator.generate import seed_id
from server.core.config import get_database_url


@pytest.mark.skipif(
    os.getenv("TEST_MACHINE_STATUS_DB") != "1",
    reason="requires the local seeded factory database",
)
def test_machine_status_over_stdio():
    async def check():
        transport = StdioTransport(
            command=sys.executable,
            args=["-m", "server.main"],
            env={"DATABASE_URL": get_database_url()},
        )
        async with Client(transport, timeout=10) as client:
            machine_id = str(seed_id("machine-1"))
            result = await client.call_tool(
                "machine_status", {"machine_id": machine_id}
            )
            status = result.structured_content
            assert status["machine_id"] == machine_id
            assert status["name"] == "Motor 01"
            assert status["status"] == "running"
            assert status["runtime_hours"] >= 101
            assert status["last_reading_at"]
            assert "temperature_c" in status["latest_sensors"]

            with pytest.raises(ToolError, match="Machine not found"):
                await client.call_tool(
                    "machine_status", {"machine_id": str(UUID(int=0))}
                )
            with pytest.raises(ToolError, match="machine_id must be a UUID"):
                await client.call_tool("machine_status", {"machine_id": "motor"})

    asyncio.run(check())
