import asyncio
import sys

from fastmcp import Client
from fastmcp.client.transports import StdioTransport


def test_server_starts_over_stdio():
    async def connect():
        transport = StdioTransport(command=sys.executable, args=["-m", "server.main"])
        async with Client(transport, timeout=10) as client:
            assert await client.ping()
            assert isinstance(await client.list_tools(), list)

    asyncio.run(connect())
