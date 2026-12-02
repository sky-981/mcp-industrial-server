import asyncio
import os
import sys
from uuid import uuid4

import pytest
from fastmcp import Client
from fastmcp.client.transports import StdioTransport
from fastmcp.exceptions import ToolError
from sqlalchemy import select
from sqlalchemy.orm import Session

from server.core.config import get_database_url
from server.db.engine import get_engine
from server.db.models import ToolCallLog


@pytest.mark.skipif(os.getenv("TEST_AUDIT_DB") != "1", reason="requires PostgreSQL")
def test_audit_records_success_and_failure_over_stdio():
    machine_id = str(uuid4())

    async def call_tools():
        transport = StdioTransport(
            command=sys.executable,
            args=["-m", "server.main"],
            env={"DATABASE_URL": get_database_url()},
        )
        async with Client(transport, timeout=10) as client:
            await client.call_tool("inventory_check", {"machine_id": machine_id})
            with pytest.raises(ToolError, match="Machine not found"):
                await client.call_tool("machine_status", {"machine_id": machine_id})

    asyncio.run(call_tools())

    with Session(get_engine()) as session:
        rows = session.scalars(
            select(ToolCallLog).where(
                ToolCallLog.input.contains({"machine_id": machine_id})
            )
        ).all()
        assert len(rows) == 2
        records = {row.tool_name: row for row in rows}
        assert records["inventory_check"].success
        assert records["inventory_check"].output_summary == {"fields": ["items"]}
        assert not records["machine_status"].success
        assert records["machine_status"].output_summary == {}
        assert all(row.client_id is None and row.created_at for row in rows)
