import asyncio
import hashlib
import logging
import os

from fastmcp.exceptions import ToolError
from fastmcp.server.middleware import Middleware, MiddlewareContext
from fastmcp.server.middleware.middleware import CallNext
from fastmcp.tools.base import ToolResult
from mcp.types import CallToolRequestParams
from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from server.db.engine import get_engine
from server.db.models import ApiClient

logger = logging.getLogger(__name__)


def hash_api_key(key: str) -> str:
    return hashlib.sha256(key.encode("utf-8")).hexdigest()


def find_client(key: str) -> ApiClient | None:
    if not key:
        return None
    with Session(get_engine()) as session:
        matches = session.scalars(
            select(ApiClient).where(ApiClient.key_hash == hash_api_key(key)).limit(2)
        ).all()
        return matches[0] if len(matches) == 1 else None


class ApiKeyMiddleware(Middleware):
    async def on_call_tool(
        self,
        context: MiddlewareContext[CallToolRequestParams],
        call_next: CallNext[CallToolRequestParams, ToolResult],
    ) -> ToolResult:
        # Local stdio credentials belong to the server process, outside tool inputs.
        key = os.getenv("MCP_API_KEY", "")
        try:
            client = await asyncio.to_thread(find_client, key)
        except SQLAlchemyError:
            logger.warning("Could not verify MCP client identity")
            client = None
        if client is None:
            raise ToolError("auth_failed: missing or invalid API key")
        if context.message.name not in (client.allowed_tools or []):
            raise ToolError("permission_denied: client cannot call this tool")
        return await call_next(context)
