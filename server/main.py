import os

from fastmcp import FastMCP

from server.audit import AuditMiddleware
from server.auth.verify import ApiKeyMiddleware
from server.tools.inventory_check import inventory_check
from server.tools.log_maintenance_event import log_maintenance_event
from server.tools.machine_status import machine_status
from server.tools.maintenance_schedule import maintenance_schedule
from server.tools.predict_failure_risk import predict_failure_risk
from server.tools.production_metrics import production_metrics

mcp = FastMCP("mcp-industrial-server")
mcp.add_middleware(AuditMiddleware())
if os.getenv("MCP_AUTH_REQUIRED") == "1":
    mcp.add_middleware(ApiKeyMiddleware())
mcp.tool()(machine_status)
mcp.tool()(inventory_check)
mcp.tool()(maintenance_schedule)
mcp.tool()(production_metrics)
mcp.tool(annotations={"readOnlyHint": False, "destructiveHint": False})(
    log_maintenance_event
)
mcp.tool(annotations={"readOnlyHint": True})(predict_failure_risk)


if __name__ == "__main__":
    mcp.run(transport="stdio")
