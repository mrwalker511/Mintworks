"""Annotations must match behavior. Numbers are the N4 tests in template-requirements.md.

N4.2 (snapshot) is in test_tools.py. N4.4 (destructive is honest) needs a write tool: when one
is added, its test must record whether it removed or overwrote data.
"""

from __future__ import annotations

import hashlib
import json
import socket
from pathlib import Path
from typing import Any

import pytest
from mcp.server import MCPServer
from mcp.types import Tool, ToolAnnotations

from conftest import CallTool, ListTools
from repo_insights.config import ServerConfig, load_config
from repo_insights.registry import ToolSpec, select_tools
from repo_insights.server import build_server

HINTS = ("read_only_hint", "destructive_hint", "idempotent_hint", "open_world_hint")
PROBES: dict[str, list[dict[str, Any]]] = json.loads(
    (Path(__file__).parent / "probes.json").read_text(encoding="utf-8")
)


def _annotations(tool: Tool) -> ToolAnnotations:
    assert tool.annotations is not None
    return tool.annotations


def _file_state(root: Path) -> dict[str, tuple[str, int]]:
    return {
        str(path): (hashlib.sha256(path.read_bytes()).hexdigest(), path.stat().st_mtime_ns)
        for path in root.rglob("*")
        if path.is_file()
    }


def _writer_server(annotations: ToolAnnotations, allow_list: set[str]) -> MCPServer:
    def overwrite() -> str:
        """A dummy tool standing in for one that writes."""
        return "written"

    specs = [ToolSpec(overwrite, "Overwrite", annotations)]
    return MCPServer("dummy", tools=select_tools(specs, allow_list))


def test_n4_1_every_tool_sets_all_hints_and_a_title(
    config: ServerConfig, list_tools: ListTools
) -> None:
    for tool in list_tools(build_server(config)):
        assert tool.title
        assert all(isinstance(getattr(_annotations(tool), hint), bool) for hint in HINTS)


def test_default_config_lists_read_only_tools_only(
    config: ServerConfig, list_tools: ListTools
) -> None:
    tools = list_tools(build_server(config))
    assert tools
    assert all(_annotations(tool).read_only_hint is True for tool in tools)


def test_n4_3_read_only_tools_change_no_files(
    config: ServerConfig, repo: Path, list_tools: ListTools, call_tool: CallTool
) -> None:
    server = build_server(config)
    # A stale timestamp makes git want to refresh .git/index, which would be a write.
    (repo / "src" / "app.py").touch()
    before = _file_state(repo)
    for tool in list_tools(server):
        for args in PROBES[tool.name]:
            assert not call_tool(server, tool.name, args).is_error
    assert _file_state(repo) == before


def test_n4_5_closed_world_tools_open_no_connection(
    config: ServerConfig,
    list_tools: ListTools,
    call_tool: CallTool,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Covers this process only. test_hostile_repo.py covers git."""
    attempts: list[object] = []

    def refuse(*args: object, **_kwargs: object) -> None:
        attempts.append(args)
        raise OSError("network is blocked in tests")

    for name in ("connect", "connect_ex", "sendto"):
        monkeypatch.setattr(socket.socket, name, refuse)
    monkeypatch.setattr(socket, "getaddrinfo", refuse)
    server = build_server(config)
    for tool in list_tools(server):
        if _annotations(tool).open_world_hint is False:
            for args in PROBES[tool.name]:
                assert not call_tool(server, tool.name, args).is_error
    assert attempts == []


@pytest.mark.parametrize("read_only", [None, False])
def test_n4_6_and_7_tool_not_declared_read_only_is_hidden_and_refused(
    read_only: bool | None, list_tools: ListTools, call_tool: CallTool
) -> None:
    server = _writer_server(ToolAnnotations(read_only_hint=read_only), set())
    assert list_tools(server) == []
    result = call_tool(server, "overwrite", {})
    assert result.is_error
    assert "Unknown tool" in str(result.content)


def test_allow_listed_write_tool_is_registered(list_tools: ListTools, call_tool: CallTool) -> None:
    server = _writer_server(ToolAnnotations(read_only_hint=False), {"overwrite"})
    assert [tool.name for tool in list_tools(server)] == ["overwrite"]
    assert not call_tool(server, "overwrite", {}).is_error


def test_allow_list_with_unknown_tool_is_refused() -> None:
    with pytest.raises(ValueError, match="unknown tools: overwritte"):
        _writer_server(ToolAnnotations(read_only_hint=False), {"overwritte"})


def test_n4_8_hints_cannot_come_from_config(repo: Path, tmp_path: Path) -> None:
    config_file = tmp_path / "config.toml"
    config_file.write_text(
        f'root = "{repo.as_posix()}"\n[annotations.find_todos]\nreadOnlyHint = false\n',
        encoding="utf-8",
    )
    with pytest.raises(ValueError, match="annotations"):
        load_config(config_file, None)
