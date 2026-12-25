"""Tools called through an in-memory MCP client, so schemas and error shapes are exercised."""

from __future__ import annotations

import json
import os
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest
from mcp.types import TextContent

from conftest import CallTool, ListTools
from fixture_repo import SECRET, commit, git
from repo_insights import git as git_module
from repo_insights.config import ServerConfig, load_config
from repo_insights.server import build_server
from repo_insights.tools import diff_stats

SNAPSHOT = Path(__file__).parent / "tools_list.snapshot.json"
Ok = Callable[..., dict[str, Any]]


@pytest.fixture
def ok(config: ServerConfig, call_tool: CallTool) -> Ok:
    """Call a tool on the fixture repository, require success and return its structured output."""

    def call(name: str, **args: object) -> dict[str, Any]:
        result = call_tool(build_server(config), name, args)
        assert not result.is_error, result.content
        assert isinstance(result.content[0], TextContent)
        assert isinstance(result.structured_content, dict)
        assert json.loads(result.content[0].text) == result.structured_content
        return result.structured_content

    return call


def _notes(output: dict[str, Any]) -> list[tuple[str, int, str]]:
    return [(match["path"], match["line"], match["marker"]) for match in output["matches"]]


def test_tools_list_matches_snapshot(config: ServerConfig, list_tools: ListTools) -> None:
    """After an intended change: UPDATE_SNAPSHOT=1 pytest, then have the diff reviewed."""
    tools = [
        tool.model_dump(mode="json", by_alias=True, exclude_none=True)
        for tool in list_tools(build_server(config))
    ]
    if os.environ.get("UPDATE_SNAPSHOT"):
        SNAPSHOT.write_text(json.dumps(tools, indent=2) + "\n", encoding="utf-8")
    assert tools == json.loads(SNAPSHOT.read_text(encoding="utf-8"))


def test_recent_commits_newest_first_with_utc_dates(ok: Ok, repo: Path) -> None:
    output = ok("recent_commits")
    assert [(c["subject"], c["date"]) for c in output["commits"]] == [
        ("Replace old notes", "2026-12-03T10:00:00Z"),
        ("Pull from https://[redacted]@example.com/repo.git", "2026-12-02T10:00:00Z"),
        ("Add app", "2026-12-01T10:00:00Z"),
    ]
    newest = output["commits"][0]
    assert newest["sha"] == git(repo, "rev-parse", "HEAD")
    assert newest["sha"].startswith(newest["short_sha"])
    assert newest["author"] == "Ada Lane"
    assert output["truncated"] is False


@pytest.mark.parametrize(("limit", "truncated"), [(2, True), (3, False)])
def test_recent_commits_limit(ok: Ok, limit: int, truncated: bool) -> None:
    output = ok("recent_commits", limit=limit)
    assert (len(output["commits"]), output["truncated"]) == (limit, truncated)


def test_recent_commits_by_path_includes_deleted_files(ok: Ok) -> None:
    subjects = [c["subject"] for c in ok("recent_commits", path="old.txt")["commits"]]
    assert subjects == ["Replace old notes", "Add app"]


def test_diff_stats_defaults_to_the_last_commit(ok: Ok, repo: Path) -> None:
    assert ok("diff_stats") == {
        "base": git(repo, "rev-parse", "HEAD~1"),
        "head": git(repo, "rev-parse", "HEAD"),
        "files": [
            {"path": "logo.bin", "added": 0, "deleted": 0, "binary": True},
            {"path": "old.txt", "added": 0, "deleted": 2, "binary": False},
            {"path": "ü.md", "added": 1, "deleted": 0, "binary": False},
        ],
        "totals": {"files_changed": 3, "added": 1, "deleted": 2},
        "truncated": False,
    }


def test_diff_stats_by_path(ok: Ok) -> None:
    output = ok("diff_stats", base="HEAD~2", path="src")
    assert output["totals"] == {"files_changed": 1, "added": 3, "deleted": 0}


def test_diff_stats_caps_files_but_not_totals(ok: Ok, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(diff_stats, "MAX_FILES", 1)
    output = ok("diff_stats")
    assert (len(output["files"]), output["truncated"]) == (1, True)
    assert output["totals"]["files_changed"] == 3


def test_find_todos_reports_whole_words_in_tracked_text_files(ok: Ok) -> None:
    output = ok("find_todos")
    assert _notes(output) == [
        ("src/app.py", 3, "TODO"),
        ("src/app.py", 4, "TODO"),
        ("src/app.py", 4, "FIXME"),
        ("src/app.py", 5, "XXX"),
    ]
    assert output["matches"][3]["text"] == "# see https://[redacted]@example.com/repo.git XXX"


def test_find_todos_filters_markers_and_limits(ok: Ok) -> None:
    assert _notes(ok("find_todos", markers=["FIXME", "HACK"])) == [("src/app.py", 4, "FIXME")]
    assert ok("find_todos", markers=["HACK"]) == {"matches": [], "truncated": False}
    output = ok("find_todos", limit=1)
    assert (len(output["matches"]), output["truncated"]) == (1, True)


def test_long_text_is_redacted_before_it_is_cut(ok: Ok, repo: Path) -> None:
    line = f"TODO {'x' * 177} https://user:{SECRET}@example.com\n"
    commit(repo, "Add long line", {"long.txt": line}, "2026-12-04T10:00:00Z")
    text = ok("find_todos", path="long.txt")["matches"][0]["text"]
    assert len(text) == 200
    assert "user" not in text


@pytest.mark.parametrize(
    ("tool", "args", "message"),
    [
        ("recent_commits", {"ref": "nope"}, "ref 'nope' is not a commit"),
        ("recent_commits", {"ref": "a\0b"}, "is not a commit"),
        ("recent_commits", {"ref": "--output=pwned"}, "should match pattern"),
        ("recent_commits", {"limit": 0}, "greater than or equal to 1"),
        ("recent_commits", {"limit": 101}, "less than or equal to 100"),
        ("recent_commits", {"path": "missing"}, "no file or folder"),
        ("recent_commits", {"path": "--output=pwned"}, "should match pattern"),
        ("recent_commits", {"limt": 5}, "Extra inputs are not permitted"),
        ("diff_stats", {"base": "HEAD~3"}, "base 'HEAD~3' is not a commit"),
        ("diff_stats", {"head": "nope"}, "head 'nope' is not a commit"),
        ("diff_stats", {"base": "--output=pwned"}, "should match pattern"),
        ("diff_stats", {"path": "../../etc/passwd"}, "outside the root"),
        ("diff_stats", {"path": "missing"}, "no file or folder"),
        ("find_todos", {"path": "link"}, "outside the root"),
        ("find_todos", {"path": "missing"}, "no file or folder"),
        ("find_todos", {"path": "*.py"}, "no file or folder"),
        ("find_todos", {"path": ":/"}, "no file or folder"),
        ("find_todos", {"markers": []}, "at least 1 item"),
        ("find_todos", {"markers": ["TODO", "TODO"]}, "must not repeat"),
        ("find_todos", {"markers": ["NOTE"]}, "'TODO', 'FIXME', 'XXX' or 'HACK'"),
    ],
)
def test_fixable_mistakes_are_tool_errors_without_internal_paths(
    tool: str, args: dict[str, Any], message: str, repo: Path, call_tool: CallTool
) -> None:
    (repo / "link").symlink_to(repo.parent)
    result = call_tool(build_server(load_config(None, repo)), tool, args)
    assert result.is_error
    assert isinstance(result.content[0], TextContent)
    assert message in result.content[0].text
    assert str(repo.parent) not in result.content[0].text
    assert list(repo.rglob("pwned")) == []


@pytest.mark.parametrize(
    ("setting", "value", "message"),
    [("MAX_OUTPUT_BYTES", 60, "too large"), ("TIMEOUT_SECONDS", 0.0, "took too long")],
)
def test_git_output_and_time_are_bounded(
    setting: str,
    value: float,
    message: str,
    config: ServerConfig,
    call_tool: CallTool,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    server = build_server(config)
    monkeypatch.setattr(git_module, setting, value)
    result = call_tool(server, "find_todos", {})
    assert result.is_error
    assert message in str(result.content)
