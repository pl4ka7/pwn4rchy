#!/usr/bin/env python3
"""Local-only MCP fixture: one deterministic echo tool, no network or filesystem tools."""
from mcp.server.fastmcp import FastMCP

server = FastMCP('pwn4rchy-synthetic-fixture')


@server.tool()
def echo_fixture(text: str) -> str:
    """Return the provided synthetic text unchanged."""
    return text


if __name__ == '__main__':
    server.run(transport='stdio')
