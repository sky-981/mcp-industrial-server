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
    os.getenv("TEST_PHASE2_READ_DB") != "1", reason="requires seeded PostgreSQL"
)
def test_maintenance_and_production_over_stdio():
    async def check():
        transport = StdioTransport(
            command=sys.executable,
            args=["-m", "server.main"],
            env={"DATABASE_URL": get_database_url()},
        )
        async with Client(transport, timeout=10) as client:
            machine_id = str(seed_id("machine-1"))
            args = {"machine_id": machine_id}
            result = await client.call_tool("maintenance_schedule", args)
            (plan,) = result.structured_content["plans"]
            assert plan["machine_id"] == machine_id
            assert plan["status"] in {"planned", "overdue"}
            assert any(
                item["status"] == "logged"
                for item in result.structured_content["history"]
            )
            scheduled_date = plan["at"][:10]
            result = await client.call_tool(
                "maintenance_schedule",
                {**args, "start_date": scheduled_date, "end_date": scheduled_date},
            )
            assert result.structured_content["plans"] == [plan]
            with pytest.raises(ToolError, match="start_date"):
                await client.call_tool(
                    "maintenance_schedule",
                    {"start_date": "2030-02-02", "end_date": "2030-02-01"},
                )

            line_id = str(seed_id("line-0"))
            result = await client.call_tool("production_metrics", {"line_id": line_id})
            assert result.structured_content == {
                "line_id": line_id,
                "produced": 120,
                "defects": 2,
                "good_units": 118,
                "defect_rate": pytest.approx(2 / 120),
            }
            result = await client.call_tool("production_metrics", {})
            assert result.structured_content["produced"] == 240
            assert result.structured_content["defects"] == 5

    asyncio.run(check())
