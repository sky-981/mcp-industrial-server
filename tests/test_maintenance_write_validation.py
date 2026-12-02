import asyncio
import os
import sys
from uuid import uuid4

import pytest
from fastmcp import Client
from fastmcp.client.transports import StdioTransport
from fastmcp.exceptions import ToolError
from sqlalchemy import event, func, select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from data_generator.generate import seed_id
from server.core.config import get_database_url
from server.db.engine import get_engine
from server.db.models import MaintenanceLog, ToolCallLog
from server.tools.log_maintenance_event import (
    MaintenanceEventType,
    log_maintenance_event,
)

pytestmark = pytest.mark.skipif(
    os.getenv("TEST_MAINTENANCE_WRITE_DB") != "1", reason="requires seeded PostgreSQL"
)


def _maintenance_count() -> int:
    with Session(get_engine()) as session:
        return session.scalar(select(func.count()).select_from(MaintenanceLog)) or 0


def test_invalid_maintenance_calls_leave_history_unchanged():
    machine_id = str(seed_id("machine-1"))
    valid = {
        "machine_id": machine_id,
        "event_type": "repair",
        "notes": "Replaced bearing",
        "technician": "Sam",
    }
    missing_notes = {key: value for key, value in valid.items() if key != "notes"}
    cases = [
        (missing_notes, "notes"),
        ({**valid, "notes": 123}, "notes"),
        ({**valid, "event_type": "unknown"}, "event_type"),
        ({**valid, "notes": "a" * 501}, "notes"),
        ({**valid, "technician": "a" * 101}, "technician"),
        ({**valid, "technician": "  "}, "technician"),
        ({**valid, "notes": "bad\x00input"}, "null characters"),
        ({**valid, "machine_id": "motor-1"}, "machine_id"),
        ({**valid, "machine_id": str(uuid4())}, "Machine not found"),
    ]

    async def check():
        transport = StdioTransport(
            command=sys.executable,
            args=["-m", "server.main"],
            env={"DATABASE_URL": get_database_url()},
        )
        async with Client(transport, timeout=10) as client:
            for arguments, expected in cases:
                with pytest.raises(ToolError, match=expected):
                    await client.call_tool("log_maintenance_event", arguments)
            assert await client.ping()

    before = _maintenance_count()
    asyncio.run(check())
    assert _maintenance_count() == before


def test_audit_failure_rolls_back_maintenance_event():
    def reject_audit_insert(mapper, connection, target):
        raise SQLAlchemyError("simulated audit failure")

    before = _maintenance_count()
    event.listen(ToolCallLog, "before_insert", reject_audit_insert)
    try:
        with pytest.raises(SQLAlchemyError, match="simulated audit failure"):
            log_maintenance_event(
                seed_id("machine-1"),
                MaintenanceEventType.REPAIR,
                "Replaced bearing",
                "Sam",
            )
    finally:
        event.remove(ToolCallLog, "before_insert", reject_audit_insert)
    assert _maintenance_count() == before
