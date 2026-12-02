import asyncio
import logging
from uuid import UUID

from fastmcp.server.middleware import Middleware, MiddlewareContext
from fastmcp.server.middleware.middleware import CallNext
from fastmcp.tools.base import ToolResult
from mcp.types import CallToolRequestParams
from sqlalchemy.orm import Session

from server.db.engine import get_engine
from server.db.models import ToolCallLog

logger = logging.getLogger(__name__)


def _record_call(request: CallToolRequestParams, result: ToolResult | None) -> None:
    if request.name == "log_maintenance_event" and result is not None:
        # Successful writes already commit their audit row with the event.
        return
    arguments = request.arguments or {}
    inputs: dict[str, object] = {
        "filters": sorted({"machine_id", "part_id"} & arguments.keys())
    }
    machine_id = arguments.get("machine_id")
    if isinstance(machine_id, str):
        try:
            inputs["machine_id"] = str(UUID(machine_id))
        except ValueError:
            pass

    summary = {"fields": sorted(result.structured_content or {})} if result else {}
    with Session(get_engine()) as session, session.begin():
        session.add(
            ToolCallLog(
                tool_name=request.name,
                input=inputs,
                output_summary=summary,
                success=result is not None,
            )
        )


class AuditMiddleware(Middleware):
    async def on_call_tool(
        self,
        context: MiddlewareContext[CallToolRequestParams],
        call_next: CallNext[CallToolRequestParams, ToolResult],
    ) -> ToolResult:
        result = None
        try:
            result = await call_next(context)
            return result
        finally:
            try:
                await asyncio.to_thread(_record_call, context.message, result)
            except Exception:
                # A failed audit write should preserve the original tool result.
                logger.warning("Could not record a tool call in the audit log")
