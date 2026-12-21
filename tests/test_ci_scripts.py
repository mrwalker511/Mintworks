"""Main-branch safeguards: the pre-push hook and the provenance check."""

from __future__ import annotations

import io
import json
import subprocess
import sys
import urllib.request
from pathlib import Path
from typing import Any

import pytest

from ci import block_push_to_main as block
from ci import check_main_provenance as prov

ROOT = Path(__file__).parent.parent


def test_main_is_blocked_and_feature_branches_are_not() -> None:
    assert block.targets_main(["refs/heads/main"])
    assert block.targets_main(["main"])
    assert not block.targets_main(["refs/heads/claude/work", "refs/heads/domain"])


def test_remote_refs_prefer_pre_commit_env_then_stdin() -> None:
    assert block.remote_refs_from({"PRE_COMMIT_REMOTE_BRANCH": "refs/heads/main"}, []) == [
        "refs/heads/main"
    ]
    stdin = ["refs/heads/x abc refs/heads/main def", "garbage"]
    assert block.remote_refs_from({}, stdin) == ["refs/heads/main"]


def _run_hook(env_branch: str) -> subprocess.CompletedProcess[str]:
    env = {"PATH": "/usr/bin:/bin", "PRE_COMMIT_REMOTE_BRANCH": env_branch}
    return subprocess.run(
        [sys.executable, str(ROOT / "ci" / "block_push_to_main.py")],
        capture_output=True, text=True, env=env, stdin=subprocess.DEVNULL, check=False,
    )  # fmt: skip


def test_hook_script_exit_codes() -> None:
    blocked = _run_hook("refs/heads/main")
    assert blocked.returncode == 1 and "BLOCKED" in blocked.stderr
    assert _run_hook("refs/heads/duet/topic").returncode == 0


def test_hook_reads_git_stdin(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("PRE_COMMIT_REMOTE_BRANCH", raising=False)
    monkeypatch.setattr(sys, "stdin", io.StringIO("refs/heads/a 1 refs/heads/main 2\n"))
    assert block.main() == 1
    monkeypatch.setattr(sys, "stdin", io.StringIO("refs/heads/a 1 refs/heads/a 2\n"))
    assert block.main() == 0


def test_merged_pr_that_produced_the_commit_passes() -> None:
    merged = [{"merged_at": "2026-12-20T00:00:00Z", "merge_commit_sha": "abc"}]
    assert prov.from_merged_pr("abc", merged)
    assert not prov.from_merged_pr("abc", [])
    assert not prov.from_merged_pr("abc", [{"merged_at": None, "merge_commit_sha": "abc"}])
    assert not prov.from_merged_pr("abc", [{"merged_at": "t", "merge_commit_sha": "other"}])


def test_direct_commit_is_flagged() -> None:
    pulls = {"/commits/good/pulls": [{"merged_at": "t", "merge_commit_sha": "good"}]}
    flagged = prov.find_violations(["good", "direct"], lambda path: pulls.get(path, []))
    assert flagged == ["direct"]


def _git(repo: Path, *args: str) -> str:
    done = subprocess.run(["git", *args], cwd=repo, capture_output=True, text=True, check=True)
    return done.stdout.strip()


def test_pushed_commits_lists_only_new_commits(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _git(tmp_path, "init", "-q")
    _git(tmp_path, "config", "user.email", "t@example.com")
    _git(tmp_path, "config", "user.name", "t")
    shas = []
    for i in range(3):
        _git(tmp_path, "commit", "-q", "--allow-empty", "-m", f"c{i}")
        shas.append(_git(tmp_path, "rev-parse", "HEAD"))
    monkeypatch.chdir(tmp_path)
    assert prov.pushed_commits(shas[0], shas[2]) == [shas[2], shas[1]]
    assert prov.pushed_commits(prov.ZERO_SHA, shas[2]) == [shas[2]]


def test_pushed_commits_ignores_commits_brought_in_by_a_merge(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Regression: a merged PR's branch commits must not be flagged one by one."""
    _git(tmp_path, "init", "-q", "-b", "main")
    _git(tmp_path, "config", "user.email", "t@example.com")
    _git(tmp_path, "config", "user.name", "t")
    _git(tmp_path, "commit", "-q", "--allow-empty", "-m", "base")
    base = _git(tmp_path, "rev-parse", "HEAD")
    _git(tmp_path, "checkout", "-q", "-b", "feature")
    _git(tmp_path, "commit", "-q", "--allow-empty", "-m", "f1")
    _git(tmp_path, "commit", "-q", "--allow-empty", "-m", "f2")
    _git(tmp_path, "checkout", "-q", "main")
    _git(tmp_path, "merge", "-q", "--no-ff", "-m", "Merge pull request #1", "feature")
    merge = _git(tmp_path, "rev-parse", "HEAD")
    monkeypatch.chdir(tmp_path)
    assert prov.pushed_commits(base, merge) == [merge]


class _Response(io.BytesIO):
    def __enter__(self) -> _Response:
        return self

    def __exit__(self, *_exc: object) -> None:
        self.close()


def test_github_fetch_sends_token_and_parses_list(monkeypatch: pytest.MonkeyPatch) -> None:
    seen: dict[str, Any] = {}

    def fake_urlopen(request: Any, timeout: int) -> _Response:
        seen["url"] = request.full_url
        seen["auth"] = request.get_header("Authorization")
        return _Response(json.dumps([{"merged_at": "t"}]).encode())

    monkeypatch.setattr(urllib.request, "urlopen", fake_urlopen)
    assert prov.github_fetch("o/r", "tok")("/commits/abc/pulls") == [{"merged_at": "t"}]
    assert seen == {
        "url": "https://api.github.com/repos/o/r/commits/abc/pulls",
        "auth": "Bearer tok",
    }
    monkeypatch.setattr(urllib.request, "urlopen", lambda *_a, **_k: _Response(b'{"x": 1}'))
    assert prov.github_fetch("o/r", "tok")("/x") == []


def test_main_reports_flagged_commits(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setenv("GITHUB_REPOSITORY", "o/r")
    monkeypatch.setenv("GITHUB_TOKEN", "tok")
    monkeypatch.setenv("BEFORE_SHA", prov.ZERO_SHA)
    monkeypatch.setenv("AFTER_SHA", "deadbeef")
    monkeypatch.setattr(prov, "github_fetch", lambda _repo, _token: lambda _path: [])
    assert prov.main() == 1
    assert "FLAGGED: commit deadbeef" in capsys.readouterr().out
    merged = [{"merged_at": "t", "merge_commit_sha": "deadbeef"}]
    monkeypatch.setattr(prov, "github_fetch", lambda _repo, _token: lambda _path: merged)
    assert prov.main() == 0
