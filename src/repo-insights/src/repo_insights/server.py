"""Wiring only: list the tools and build the server."""

from __future__ import annotations

from mcp.server import MCPServer

from repo_insights.annotations import READ_ONLY
from repo_insights.config import ServerConfig
from repo_insights.git import GitRepo
from repo_insights.registry import ToolSpec, select_tools
from repo_insights.spec_version import require_spec_version
from repo_insights.tools.diff_stats import make_diff_stats
from repo_insights.tools.find_todos import make_find_todos
from repo_insights.tools.recent_commits import make_recent_commits


def tool_specs(config: ServerConfig) -> tuple[ToolSpec, ...]:
    """Every tool, in the order that tools/list returns them."""
    repo = GitRepo(config.root)
    return (
        ToolSpec(make_recent_commits(repo), "Recent commits", READ_ONLY),
        ToolSpec(make_diff_stats(repo), "Diff statistics", READ_ONLY),
        ToolSpec(make_find_todos(repo), "Find TODO notes", READ_ONLY),
    )


def build_server(config: ServerConfig) -> MCPServer:
    return MCPServer(
        "repo-insights",
        version="0.1.0",
        tools=select_tools(tool_specs(config), config.write_allow_list),
        middleware=[require_spec_version],
    )
