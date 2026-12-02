import asyncio
import os
import sys
from uuid import UUID

import pytest
from fastmcp import Client
from fastmcp.client.transports import StdioTransport
from sqlalchemy import select
from sqlalchemy.orm import Session

from data_generator.generate import seed_id
from server.core.config import get_database_url
from server.db.engine import get_engine
from server.db.models import MaintenanceLog, ToolCallLog


@pytest.mark.skipif(
    os.getenv("TEST_MAINTENANCE_WRITE_DB") != "1", reason="requires seeded PostgreSQL"
)
def test_log_maintenance_event_over_stdio():
    machine_id = seed_id("machine-1")

    async def record():
        transport = StdioTransport(
            command=sys.executable,
            args=["-m", "server.main"],
            env={"DATABASE_URL": get_database_url()},
        )
        async with Client(transport, timeout=10) as client:
            result = await client.call_tool(
                "log_maintenance_event",
                {
                    "machine_id": str(machine_id),
                    "event_type": "repair",
                    "notes": " replaced worn bearing ",
                    "technician": " Sam ",
                },
            )
            return result.structured_content

    response = asyncio.run(record())
    assert response is not None
    record_id = UUID(response["record_id"])
    with Session(get_engine()) as session, session.begin():
        event = session.get(MaintenanceLog, record_id)
        audit_rows = session.scalars(
            select(ToolCallLog).where(
                ToolCallLog.output_summary.contains({"record_id": str(record_id)})
            )
        ).all()
        assert event is not None
        try:
            assert response["status"] == "recorded"
            assert event.machine_id == machine_id
            assert event.event_type == "repair"
            assert event.notes == "replaced worn bearing"
            assert event.technician == "Sam"
            (audit,) = audit_rows
            assert audit.success and audit.tool_name == "log_maintenance_event"
            assert audit.input == {
                "machine_id": str(machine_id),
                "event_type": "repair",
            }
        finally:
            session.delete(event)
            for audit in audit_rows:
                session.delete(audit)
            session.commit()
