import os

from fastmcp import FastMCP

from server.audit import AuditMiddleware
from server.auth.verify import ApiKeyMiddleware
from server.prompts.maintenance_briefing import maintenance_briefing
from server.prompts.shift_health_report import shift_health_report
from server.resources.factory_layout import factory_layout
from server.resources.machine_spec import machine_spec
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
mcp.resource("factory://layout", mime_type="application/json")(factory_layout)
mcp.resource("machine://{id}/spec", mime_type="application/json")(machine_spec)
mcp.prompt()(shift_health_report)
mcp.prompt()(maintenance_briefing)


if __name__ == "__main__":
    mcp.run(transport="stdio")
