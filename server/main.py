from fastmcp import FastMCP


mcp = FastMCP("mcp-industrial-server")


if __name__ == "__main__":
    mcp.run(transport="stdio")
