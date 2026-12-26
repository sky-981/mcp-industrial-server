import asyncio
import os
import secrets
import sys
from uuid import UUID, uuid4

import pytest
from fastmcp import Client
from fastmcp.client.transports import StdioTransport
from fastmcp.exceptions import ToolError
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from data_generator.generate import seed_id
from server.auth.verify import hash_api_key
from server.core.config import get_database_url
from server.db.engine import get_engine
from server.db.models import ApiClient, MaintenanceLog, ToolCallLog


@pytest.mark.skipif(
    os.getenv("TEST_MACHINE_STATUS_DB") != "1", reason="requires seeded PostgreSQL"
)
def test_stdio_enforces_reader_and_operator_permissions():
    reader_key, operator_key = (secrets.token_hex(32) for _ in range(2))
    reader_id, operator_id = uuid4(), uuid4()
    record_id: UUID | None = None
    with Session(get_engine()) as session, session.begin():
        session.add_all(
            [
                ApiClient(
                    id=reader_id,
                    name="auth test reader",
                    key_hash=hash_api_key(reader_key),
                    role="reader",
                    allowed_tools=["machine_status"],
                ),
                ApiClient(
                    id=operator_id,
                    name="auth test operator",
                    key_hash=hash_api_key(operator_key),
                    role="operator",
                    allowed_tools=["machine_status", "log_maintenance_event"],
                ),
            ]
        )

    async def call_with_key(token: str | None) -> None:
        nonlocal record_id
        env = {"MCP_AUTH_REQUIRED": "1", "DATABASE_URL": get_database_url()}
        if token is not None:
            env["MCP_API_KEY"] = token
        transport = StdioTransport(
            command=sys.executable, args=["-m", "server.main"], env=env
        )
        async with Client(transport, timeout=10) as client:
            args = {"machine_id": str(seed_id("machine-1"))}
            write_args = {
                **args,
                "event_type": "repair",
                "notes": "Check write permissions",
                "technician": "Demo",
            }
            if token in (reader_key, operator_key):
                result = await client.call_tool("machine_status", args)
                assert result.structured_content["machine_id"] == args["machine_id"]
            if token == reader_key:
                with pytest.raises(ToolError, match="^permission_denied:"):
                    await client.call_tool("log_maintenance_event", write_args)
            elif token == operator_key:
                result = await client.call_tool("log_maintenance_event", write_args)
                record_id = UUID(result.structured_content["record_id"])
                assert result.structured_content["status"] == "recorded"
            else:
                for name, arguments in (
                    ("machine_status", args),
                    ("log_maintenance_event", write_args),
                ):
                    with pytest.raises(ToolError, match="^auth_failed:"):
                        await client.call_tool(name, arguments)
                assert await client.ping()

    count = select(func.count()).select_from(MaintenanceLog)
    with Session(get_engine()) as session:
        before = session.scalar(count)
    try:
        for token in (reader_key, None, secrets.token_hex(32)):
            asyncio.run(call_with_key(token))
        with Session(get_engine()) as session:
            assert session.scalar(count) == before
        asyncio.run(call_with_key(operator_key))
        with Session(get_engine()) as session:
            assert record_id is not None
            row = session.get(MaintenanceLog, record_id)
            assert row is not None and row.machine_id == seed_id("machine-1")
            assert row.event_type == "repair"
            assert before is not None and session.scalar(count) == before + 1
    finally:
        with Session(get_engine()) as session, session.begin():
            if record_id is not None:
                record = session.get(MaintenanceLog, record_id)
                if record is not None:
                    session.delete(record)
                audits = select(ToolCallLog).where(
                    ToolCallLog.output_summary.contains({"record_id": str(record_id)})
                )
                for audit in session.scalars(audits):
                    session.delete(audit)
            for client_id in (reader_id, operator_id):
                client = session.get(ApiClient, client_id)
                if client is not None:
                    session.delete(client)
