"""Tools called through an in-memory MCP client, so schemas and error shapes are exercised."""

from __future__ import annotations

import json
import os
from pathlib import Path

import pytest
from mcp.types import TextContent

from conftest import CallTool, ListTools
from example_server.config import ServerConfig, load_config
from example_server.server import build_server
from example_server.tools.count_words import MAX_FILE_BYTES

SNAPSHOT = Path(__file__).parent / "tools_list.snapshot.json"


def test_tools_list_matches_snapshot(config: ServerConfig, list_tools: ListTools) -> None:
    """After an intended change: UPDATE_SNAPSHOT=1 pytest, then have the diff reviewed."""
    tools = [
        tool.model_dump(mode="json", by_alias=True, exclude_none=True)
        for tool in list_tools(build_server(config))
    ]
    if os.environ.get("UPDATE_SNAPSHOT"):
        SNAPSHOT.write_text(json.dumps(tools, indent=2) + "\n", encoding="utf-8")
    assert tools == json.loads(SNAPSHOT.read_text(encoding="utf-8"))


def test_result_is_structured_and_repeated_as_json_text(
    config: ServerConfig, call_tool: CallTool
) -> None:
    result = call_tool(build_server(config), "count_words", {"path": "hello.txt"})
    assert not result.is_error
    assert result.structured_content == {"words": 3, "characters": 15}
    assert isinstance(result.content[0], TextContent)
    assert json.loads(result.content[0].text) == result.structured_content


@pytest.mark.parametrize(
    ("args", "message"),
    [
        ({"path": "-hello.txt"}, 'must not start with "-"'),
        ({"path": "../secret.txt"}, "outside the root"),
        ({"path": "/etc/passwd"}, "outside the root"),
        ({"path": "link.txt"}, "outside the root"),
        ({"path": "missing.txt"}, "not a file"),
        ({"path": "big.txt"}, "larger than"),
        ({"path": "binary"}, "not UTF-8"),
        ({"path": "a\0b"}, "not valid"),
        ({"path": ""}, "at least 1 character"),
        ({"path": "x" * 501}, "at most 500 characters"),
        ({"path": "ok.txt", "pth": "typo"}, "Extra inputs are not permitted"),
        ({}, "Field required"),
    ],
)
def test_fixable_mistakes_are_tool_errors_without_internal_paths(
    args: dict[str, str], message: str, tmp_path: Path, call_tool: CallTool
) -> None:
    root = tmp_path / "root"
    root.mkdir()
    (tmp_path / "secret.txt").write_text("secret", encoding="utf-8")
    (root / "ok.txt").write_text("ok", encoding="utf-8")
    (root / "link.txt").symlink_to(tmp_path / "secret.txt")
    (root / "big.txt").write_bytes(b"x" * (MAX_FILE_BYTES + 1))
    (root / "binary").write_bytes(b"\xff\xfe")
    result = call_tool(build_server(load_config(None, root)), "count_words", args)
    assert result.is_error
    assert isinstance(result.content[0], TextContent)
    assert message in result.content[0].text
    assert str(tmp_path) not in result.content[0].text
