"""Flag any commit on main that did not come from a merged pull request.

Runs in CI on every push to main. For each commit the push added, GitHub is asked which pull
requests the commit belongs to. The commit passes when one of them was merged and produced that
exact commit (merge commit or squash). Rebase merges rewrite commits, so they are flagged too:
use merge commits or squash.
"""

from __future__ import annotations

import json
import os

# Subprocesses use argv lists only, never a shell.
import subprocess  # nosec B404
import sys
import urllib.request
from collections.abc import Callable
from typing import Any

API = "https://api.github.com"
ZERO_SHA = "0" * 40

Fetch = Callable[[str], list[dict[str, Any]]]


def pushed_commits(before: str, after: str) -> list[str]:
    """Commits the push added to main's own history. A new branch or forced push checks the head.

    First-parent only: a merged PR brings its branch commits in as second parents. Those are
    covered by the merge commit, so they must not be checked (and flagged) one by one.
    """
    if before == ZERO_SHA:
        return [after]
    argv = ["git", "rev-list", "--first-parent", f"{before}..{after}"]
    out = subprocess.run(argv, capture_output=True, text=True, check=True)  # noqa: S603  # nosec B603
    return out.stdout.split()


def from_merged_pr(sha: str, pulls: list[dict[str, Any]]) -> bool:
    return any(pr.get("merged_at") and pr.get("merge_commit_sha") == sha for pr in pulls)


def github_fetch(repo: str, token: str) -> Fetch:
    def fetch(path: str) -> list[dict[str, Any]]:
        request = urllib.request.Request(  # noqa: S310
            f"{API}/repos/{repo}{path}",
            headers={
                "Authorization": f"Bearer {token}",
                "Accept": "application/vnd.github+json",
                "X-GitHub-Api-Version": "2022-11-28",
            },
        )
        with urllib.request.urlopen(request, timeout=30) as response:  # noqa: S310  # nosec B310
            data = json.loads(response.read())
        return data if isinstance(data, list) else []

    return fetch


def find_violations(shas: list[str], fetch: Fetch) -> list[str]:
    return [sha for sha in shas if not from_merged_pr(sha, fetch(f"/commits/{sha}/pulls"))]


def main() -> int:
    repo, token = os.environ["GITHUB_REPOSITORY"], os.environ["GITHUB_TOKEN"]
    shas = pushed_commits(os.environ["BEFORE_SHA"], os.environ["AFTER_SHA"])
    bad = find_violations(shas, github_fetch(repo, token))
    for sha in bad:
        print(f"FLAGGED: commit {sha} on main did not come from a merged pull request")
    print(f"checked {len(shas)} commit(s), {len(bad)} flagged")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
