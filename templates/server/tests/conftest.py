"""Shared fixtures: the example config, and an in-memory MCP client."""

from __future__ import annotations

import asyncio
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest
from mcp import Client
from mcp.server import MCPServer
from mcp.types import CallToolResult, Tool

from example_server.config import ServerConfig, load_config

FIXTURE = Path(__file__).parent / "fixture"
CallTool = Callable[[MCPServer, str, dict[str, Any]], CallToolResult]
ListTools = Callable[[MCPServer], list[Tool]]


@pytest.fixture
def config() -> ServerConfig:
    return load_config(None, FIXTURE)


@pytest.fixture
def call_tool() -> CallTool:
    async def call(server: MCPServer, name: str, args: dict[str, Any]) -> CallToolResult:
        async with Client(server) as client:
            return await client.call_tool(name, args)

    return lambda server, name, args: asyncio.run(call(server, name, args))


@pytest.fixture
def list_tools() -> ListTools:
    async def listed(server: MCPServer) -> list[Tool]:
        async with Client(server) as client:
            return (await client.list_tools()).tools

    return lambda server: asyncio.run(listed(server))
