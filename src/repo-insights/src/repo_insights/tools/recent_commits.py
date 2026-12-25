"""List recent commits, newest first."""

from __future__ import annotations

from collections.abc import Callable
from datetime import UTC, datetime
from typing import Annotated

from pydantic import Field

from repo_insights.arguments import Ref, RepoPath
from repo_insights.git import GitRepo
from repo_insights.output import MAX_TEXT, Output, clean_text

MAX_COMMITS = 100
_FORMAT = "%H%x00%h%x00%an%x00%at%x00%s"


class Commit(Output):
    sha: str = Field(description="Full commit id.")
    short_sha: str = Field(description="Abbreviated commit id.")
    author: str = Field(description="Author name. Email addresses are not returned.")
    date: datetime = Field(description="Author date in UTC, ISO 8601.")
    subject: str = Field(
        max_length=MAX_TEXT, description="First line of the message, cut at 200 characters."
    )


class RecentCommits(Output):
    commits: list[Commit] = Field(max_length=MAX_COMMITS)
    truncated: bool = Field(description="True when more commits exist beyond the limit.")


def _parse(line: str) -> Commit:
    sha, short_sha, author, timestamp, subject = line.split("\0")
    return Commit(
        sha=sha,
        short_sha=short_sha,
        author=clean_text(author),
        date=datetime.fromtimestamp(int(timestamp), UTC),
        subject=clean_text(subject),
    )


def make_recent_commits(repo: GitRepo) -> Callable[..., RecentCommits]:
    def recent_commits(
        limit: Annotated[
            int,
            Field(
                ge=1, le=MAX_COMMITS, description="Number of commits to return, newest first."
            ),
        ] = 10,
        ref: Annotated[
            Ref,
            Field(description='Branch, tag or commit to start from. Must not start with "-".'),
        ] = "HEAD",
        path: Annotated[
            RepoPath | None,
            Field(
                description="Optional file or folder, relative to the repository root. "
                "Only commits that changed it are listed."
            ),
        ] = None,
    ) -> RecentCommits:
        """List the most recent commits reachable from a ref, newest first, optionally only those
        that changed a given path."""
        limits = repo.path_args(path)
        start = repo.resolve_commit(ref, "ref")
        # rev-list, unlike log, cannot be told by config to run gpg. One extra shows truncation.
        options = [f"--max-count={limit + 1}", "--no-commit-header", "--encoding=UTF-8"]
        output = repo.run(["rev-list", *options, f"--format={_FORMAT}", start, *limits])
        lines = [line for line in output.split("\n") if line]
        if not lines:
            repo.require_path_exists(path)
        return RecentCommits(
            commits=[_parse(line) for line in lines[:limit]], truncated=len(lines) > limit
        )

    return recent_commits
