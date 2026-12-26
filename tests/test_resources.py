import asyncio
import json
import os
import secrets
import sys
from uuid import uuid4

import pytest
from fastmcp import Client
from fastmcp.client.transports import StdioTransport
from mcp import McpError
from mcp.types import TextResourceContents
from sqlalchemy.orm import Session

from data_generator.generate import seed_id
from server.auth.verify import hash_api_key
from server.core.config import get_database_url
from server.db.engine import get_engine
from server.db.models import ApiClient


@pytest.mark.skipif(
    os.getenv("TEST_MACHINE_STATUS_DB") != "1", reason="requires seeded PostgreSQL"
)
def test_stdio_factory_context_requires_auth():
    key = secrets.token_hex(32)
    client_id = uuid4()
    machine_id = str(seed_id("machine-1"))
    layout_uri = "factory://layout"
    spec_uri = f"machine://{machine_id}/spec"

    def transport(token: str) -> StdioTransport:
        return StdioTransport(
            command=sys.executable,
            args=["-m", "server.main"],
            env={
                "DATABASE_URL": get_database_url(),
                "MCP_AUTH_REQUIRED": "1",
                "MCP_API_KEY": token,
            },
        )

    async def read_json(client: Client, uri: str):
        (content,) = await client.read_resource(uri)
        assert isinstance(content, TextResourceContents)
        assert content.mimeType == "application/json"
        return json.loads(content.text)

    async def check():
        async with Client(transport(key), timeout=10) as client:
            assert layout_uri in {
                str(item.uri) for item in await client.list_resources()
            }
            assert "machine://{id}/spec" in {
                item.uriTemplate for item in await client.list_resource_templates()
            }
            layout = await read_json(client, layout_uri)
            assert len(layout["lines"]) == 2
            assert sum(len(line["machines"]) for line in layout["lines"]) == 6
            spec = await read_json(client, spec_uri)
            assert spec["machine_id"] == machine_id
            assert spec["name"] == "Motor 01"
            line = next(
                line for line in layout["lines"] if line["line_id"] == spec["line_id"]
            )
            assert {"machine_id": machine_id, "name": "Motor 01"} in line["machines"]
            with pytest.raises(McpError, match="Machine not found"):
                await client.read_resource(f"machine://{uuid4()}/spec")

            prompts = {prompt.name: prompt for prompt in await client.list_prompts()}
            for name, arguments in (
                (
                    "shift_health_report",
                    {"line_id": spec["line_id"], "date": "2026-12-26"},
                ),
                ("maintenance_briefing", {"machine_id": machine_id}),
            ):
                assert {
                    arg.name for arg in prompts[name].arguments if arg.required
                } == set(arguments)
                result = await client.get_prompt(name, arguments)
                (message,) = result.messages
                assert message.content.type == "text"
                assert all(
                    value in message.content.text for value in arguments.values()
                )

        async with Client(transport(""), timeout=10) as client:
            for uri in (layout_uri, spec_uri):
                with pytest.raises(McpError, match="auth_failed"):
                    await client.read_resource(uri)
            with pytest.raises(McpError, match="auth_failed"):
                await client.get_prompt(
                    "maintenance_briefing", {"machine_id": machine_id}
                )

    with Session(get_engine()) as session, session.begin():
        session.add(
            ApiClient(
                id=client_id,
                name="resource test",
                role="reader",
                key_hash=hash_api_key(key),
            )
        )
    try:
        asyncio.run(check())
    finally:
        with Session(get_engine()) as session, session.begin():
            row = session.get(ApiClient, client_id)
            if row is not None:
                session.delete(row)
