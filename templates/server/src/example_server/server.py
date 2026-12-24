"""Wiring only: build the server and register its tools."""

from __future__ import annotations

from mcp.server import MCPServer

from example_server.annotations import READ_ONLY
from example_server.spec_version import require_spec_version
from example_server.tools.count_words import count_words


def build_server() -> MCPServer:
    server = MCPServer("mintworks-example", version="0.1.0", middleware=[require_spec_version])
    server.tool(title="Count words", annotations=READ_ONLY)(count_words)
    return server
