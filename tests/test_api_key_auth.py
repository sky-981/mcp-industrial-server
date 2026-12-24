import asyncio
import os
import secrets
import sys
from uuid import uuid4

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
from server.db.models import ApiClient, MaintenanceLog


@pytest.mark.skipif(
    os.getenv("TEST_MACHINE_STATUS_DB") != "1", reason="requires seeded PostgreSQL"
)
def test_stdio_requires_valid_api_key():
    key = secrets.token_hex(32)
    client_id = uuid4()
    with Session(get_engine()) as session, session.begin():
        session.add(
            ApiClient(
                id=client_id,
                name="auth test",
                key_hash=hash_api_key(key),
                role="reader",
                allowed_tools=["machine_status"],
            )
        )

    async def call_with_key(token: str | None) -> None:
        env = {"MCP_AUTH_REQUIRED": "1", "DATABASE_URL": get_database_url()}
        if token is not None:
            env["MCP_API_KEY"] = token
        transport = StdioTransport(
            command=sys.executable, args=["-m", "server.main"], env=env
        )
        async with Client(transport, timeout=10) as client:
            args = {"machine_id": str(seed_id("machine-1"))}
            if token == key:
                result = await client.call_tool("machine_status", args)
                assert result.structured_content["machine_id"] == args["machine_id"]
                with pytest.raises(ToolError, match="^permission_denied:"):
                    await client.call_tool(
                        "log_maintenance_event",
                        {
                            **args,
                            "event_type": "repair",
                            "notes": "Check write permissions",
                            "technician": "Demo",
                        },
                    )
            else:
                with pytest.raises(
                    ToolError, match="^auth_failed: missing or invalid API key$"
                ):
                    await client.call_tool("machine_status", args)
                assert await client.ping()

    count = select(func.count()).select_from(MaintenanceLog)
    with Session(get_engine()) as session:
        before = session.scalar(count)
    try:
        for token in (key, None, secrets.token_hex(32)):
            asyncio.run(call_with_key(token))
        with Session(get_engine()) as session:
            assert session.scalar(count) == before
    finally:
        with Session(get_engine()) as session, session.begin():
            row = session.get(ApiClient, client_id)
            if row is not None:
                session.delete(row)
