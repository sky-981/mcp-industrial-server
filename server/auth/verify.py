import asyncio
import hashlib
import logging
import os

from fastmcp.exceptions import PromptError, ResourceError, ToolError
from fastmcp.prompts.base import PromptResult
from fastmcp.resources.base import ResourceResult
from fastmcp.server.middleware import Middleware, MiddlewareContext
from fastmcp.server.middleware.middleware import CallNext
from fastmcp.tools.base import ToolResult
from mcp.types import (
    CallToolRequestParams,
    GetPromptRequestParams,
    ReadResourceRequestParams,
)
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
    @staticmethod
    async def _get_client() -> ApiClient | None:
        # Local stdio credentials belong to the server process, outside tool inputs.
        key = os.getenv("MCP_API_KEY", "")
        try:
            return await asyncio.to_thread(find_client, key)
        except SQLAlchemyError:
            logger.warning("Could not verify MCP client identity")
            return None

    async def on_call_tool(
        self,
        context: MiddlewareContext[CallToolRequestParams],
        call_next: CallNext[CallToolRequestParams, ToolResult],
    ) -> ToolResult:
        client = await self._get_client()
        if client is None:
            raise ToolError("auth_failed: missing or invalid API key")
        if context.message.name not in (client.allowed_tools or []):
            raise ToolError("permission_denied: client cannot call this tool")
        return await call_next(context)

    async def on_read_resource(
        self,
        context: MiddlewareContext[ReadResourceRequestParams],
        call_next: CallNext[ReadResourceRequestParams, ResourceResult],
    ) -> ResourceResult:
        if await self._get_client() is None:
            raise ResourceError("auth_failed: missing or invalid API key")
        return await call_next(context)

    async def on_get_prompt(
        self,
        context: MiddlewareContext[GetPromptRequestParams],
        call_next: CallNext[GetPromptRequestParams, PromptResult],
    ) -> PromptResult:
        if await self._get_client() is None:
            raise PromptError("auth_failed: missing or invalid API key")
        return await call_next(context)
