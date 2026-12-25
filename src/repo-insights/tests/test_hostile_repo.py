"""The repository is untrusted: its config, links and data must not reach past the tools.

The first two tests are the subprocess half of N4.5 (closed world): the socket test in
test_annotations.py sees only this process, not git.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from conftest import CallTool
from fixture_repo import SECRET, commit, git
from repo_insights.config import ServerConfig, load_config
from repo_insights.server import build_server
from test_annotations import PROBES


@pytest.fixture
def program(tmp_path: Path) -> tuple[Path, Path]:
    """A program that leaves a marker file behind when anything runs it."""
    marker = tmp_path / "ran"
    script = tmp_path / "program.sh"
    script.write_text(f"#!/bin/sh\ntouch {marker}\n", encoding="utf-8")
    script.chmod(0o755)
    return script, marker


def _sign_last_commit(repo: Path) -> None:
    """Give HEAD a signature header, so that showing signatures would run gpg.program."""
    raw = git(repo, "cat-file", "commit", "HEAD") + "\n"
    begin, end = "-----BEGIN PGP SIGNATURE-----", "-----END PGP SIGNATURE-----"
    signed = raw.replace("\n\n", f"\ngpgsig {begin}\n \n x\n {end}\n\n", 1)
    signed_file = repo.parent / "signed-commit"
    signed_file.write_text(signed, encoding="utf-8")
    sha = git(repo, "hash-object", "-t", "commit", "-w", str(signed_file))
    git(repo, "update-ref", "refs/heads/main", sha)


def _probe_every_tool(config: ServerConfig, call_tool: CallTool) -> str:
    server = build_server(config)
    results = [call_tool(server, name, args) for name, calls in PROBES.items() for args in calls]
    return json.dumps([result.model_dump(mode="json") for result in results])


def test_repo_config_cannot_run_a_program(
    repo: Path, program: tuple[Path, Path], call_tool: CallTool
) -> None:
    script, marker = program
    commit(repo, "Use drivers", {".gitattributes": "*.py diff=evil\n"}, "2026-12-04T10:00:00Z")
    commit(repo, "Edit app", {"src/app.py": "# TODO: new\n"}, "2026-12-05T10:00:00Z")
    _sign_last_commit(repo)
    for key in (
        "core.fsmonitor",
        "core.pager",
        "pager.grep",
        "diff.external",
        "diff.evil.command",
        "diff.evil.textconv",
        "gpg.program",
    ):
        git(repo, "config", key, str(script))
    git(repo, "config", "log.showSignature", "true")
    assert '"is_error": true' not in _probe_every_tool(load_config(None, repo), call_tool)
    assert not marker.exists()


def test_missing_objects_are_not_fetched(
    repo: Path, program: tuple[Path, Path], call_tool: CallTool
) -> None:
    """In a partial clone, git contacts the remote for any missing object, here via a program."""
    script, marker = program
    blob = git(repo, "rev-parse", "HEAD~1:old.txt")
    (repo / ".git" / "objects" / blob[:2] / blob[2:]).unlink()
    for key, value in (
        ("core.repositoryformatversion", "1"),
        ("extensions.partialClone", "origin"),
        ("remote.origin.promisor", "true"),
        ("remote.origin.url", f"ext::{script}"),
        ("protocol.ext.allow", "always"),
    ):
        git(repo, "config", key, value)
    _probe_every_tool(load_config(None, repo), call_tool)
    assert not marker.exists()


def test_credentials_never_appear_in_any_output(config: ServerConfig, call_tool: CallTool) -> None:
    output = _probe_every_tool(config, call_tool)
    assert "[redacted]" in output
    assert SECRET not in output


def test_folder_replaced_by_a_symlink_is_not_searched(
    repo: Path, tmp_path: Path, call_tool: CallTool
) -> None:
    outside = tmp_path / "outside"
    outside.mkdir()
    (outside / "app.py").write_text("TODO: outside\n", encoding="utf-8")
    (repo / "src").rename(tmp_path / "moved")
    (repo / "src").symlink_to(outside)
    result = call_tool(build_server(load_config(None, repo)), "find_todos", {})
    assert result.structured_content == {"matches": [], "truncated": False}


def test_git_environment_cannot_redirect_the_server(
    repo: Path, tmp_path: Path, call_tool: CallTool, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("GIT_DIR", str(tmp_path / "elsewhere"))
    result = call_tool(build_server(load_config(None, repo)), "recent_commits", {"limit": 1})
    assert not result.is_error


@pytest.mark.parametrize("kind", ["subfolder", "not a repository", "redirected work tree"])
def test_root_must_be_the_top_of_a_repository(kind: str, repo: Path, tmp_path: Path) -> None:
    root = {"subfolder": repo / "src", "not a repository": tmp_path}.get(kind, repo)
    if kind == "redirected work tree":
        git(repo, "config", "core.worktree", str(tmp_path))
    with pytest.raises(ValueError, match="git repository"):
        build_server(load_config(None, root))
