from fastmcp import FastMCP

from server.audit import AuditMiddleware
from server.tools.inventory_check import inventory_check
from server.tools.machine_status import machine_status

mcp = FastMCP("mcp-industrial-server")
mcp.add_middleware(AuditMiddleware())
mcp.tool()(machine_status)
mcp.tool()(inventory_check)


if __name__ == "__main__":
    mcp.run(transport="stdio")
