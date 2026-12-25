"""Wiring only: list the tools and build the server."""

from __future__ import annotations

from mcp.server import MCPServer

from example_server.annotations import READ_ONLY
from example_server.config import ServerConfig
from example_server.registry import ToolSpec, select_tools
from example_server.spec_version import require_spec_version
from example_server.tools.count_words import make_count_words


def tool_specs(config: ServerConfig) -> tuple[ToolSpec, ...]:
    """Every tool, in the order that tools/list returns them."""
    return (ToolSpec(make_count_words(config.root), "Count words", READ_ONLY),)


def build_server(config: ServerConfig) -> MCPServer:
    return MCPServer(
        "example-server",
        version="0.1.0",
        tools=select_tools(tool_specs(config), config.write_allow_list),
        middleware=[require_spec_version],
    )
