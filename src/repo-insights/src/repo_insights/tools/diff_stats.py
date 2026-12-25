"""Count lines added and removed per file between two commits."""

from __future__ import annotations

from collections.abc import Callable
from typing import Annotated

from pydantic import Field

from repo_insights.arguments import Ref, RepoPath
from repo_insights.git import GitRepo
from repo_insights.output import Output

MAX_FILES = 500


class FileStats(Output):
    path: str
    added: int = Field(ge=0)
    deleted: int = Field(ge=0)
    binary: bool = Field(description="True for binary files; added and deleted are 0.")


class Totals(Output):
    files_changed: int = Field(ge=0)
    added: int = Field(ge=0)
    deleted: int = Field(ge=0)


class DiffStats(Output):
    base: str = Field(description="Full commit id that base resolved to.")
    head: str = Field(description="Full commit id that head resolved to.")
    files: list[FileStats] = Field(max_length=MAX_FILES)
    totals: Totals
    truncated: bool = Field(
        description="True when more than 500 files changed. Totals still count every file."
    )


def _parse(record: str) -> FileStats:
    added, deleted, path = record.split("\t", 2)
    if added == "-":
        return FileStats(path=path, added=0, deleted=0, binary=True)
    return FileStats(path=path, added=int(added), deleted=int(deleted), binary=False)


def make_diff_stats(repo: GitRepo) -> Callable[..., DiffStats]:
    def diff_stats(
        base: Annotated[
            Ref, Field(description='Older commit, branch or tag. Must not start with "-".')
        ] = "HEAD~1",
        head: Annotated[
            Ref, Field(description='Newer commit, branch or tag. Must not start with "-".')
        ] = "HEAD",
        path: Annotated[
            RepoPath | None,
            Field(
                description="Optional file or folder, relative to the repository root, to limit "
                "the diff to."
            ),
        ] = None,
    ) -> DiffStats:
        """Count lines added and removed per file between two commits, with totals. Compares
        commits only, not uncommitted changes. A renamed file counts as one
        deleted and one added."""
        limits = repo.path_args(path)
        base_sha = repo.resolve_commit(base, "base")
        head_sha = repo.resolve_commit(head, "head")
        options = ["-r", "-z", "--numstat", "--no-renames", "--no-ext-diff", "--no-textconv"]
        output = repo.run(["diff-tree", *options, base_sha, head_sha, *limits])
        files = [_parse(record) for record in output.split("\0") if record]
        if not files:
            repo.require_path_exists(path)
        totals = Totals(
            files_changed=len(files),
            added=sum(file.added for file in files),
            deleted=sum(file.deleted for file in files),
        )
        return DiffStats(
            base=base_sha,
            head=head_sha,
            files=files[:MAX_FILES],
            totals=totals,
            truncated=len(files) > MAX_FILES,
        )

    return diff_stats
