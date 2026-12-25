"""Shared fixtures: the fixture repository, a server on it, and an in-memory MCP client."""

from __future__ import annotations

import asyncio
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest
from mcp import Client
from mcp.server import MCPServer
from mcp.types import CallToolResult, Tool

from fixture_repo import build
from repo_insights.config import ServerConfig, load_config

CallTool = Callable[[MCPServer, str, dict[str, Any]], CallToolResult]
ListTools = Callable[[MCPServer], list[Tool]]


@pytest.fixture
def repo(tmp_path: Path) -> Path:
    return build(tmp_path / "repo")


@pytest.fixture
def config(repo: Path) -> ServerConfig:
    return load_config(None, repo)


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
