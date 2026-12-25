"""Find TODO-style notes in tracked files."""

from __future__ import annotations

import re
from collections.abc import Callable, Iterator
from typing import Annotated, Literal

from mcp.server.mcpserver.exceptions import ToolError
from pydantic import AfterValidator, Field

from repo_insights.arguments import RepoPath
from repo_insights.git import GitRepo
from repo_insights.guards import resolve_in_root
from repo_insights.output import MAX_TEXT, Output, clean_text

MAX_MATCHES = 500
Marker = Literal["TODO", "FIXME", "XXX", "HACK"]
ALL_MARKERS: tuple[Marker, ...] = ("TODO", "FIXME", "XXX", "HACK")
_NO_MATCH = 1  # git grep's exit code when it finds nothing


class Match(Output):
    path: str
    line: int = Field(ge=1)
    marker: Marker
    text: str = Field(
        max_length=MAX_TEXT,
        description="The line, trimmed and cut at 200 characters, credentials redacted.",
    )


class Todos(Output):
    matches: list[Match] = Field(max_length=MAX_MATCHES)
    truncated: bool = Field(description="True when more matches exist beyond the limit.")


def _unique(markers: list[Marker]) -> list[Marker]:
    if len(set(markers)) != len(markers):
        raise ValueError("markers must not repeat")
    return markers


def _is_inside(repo: GitRepo, path: str) -> bool:
    """git follows a tracked folder that was replaced by a symlink, even out of the repository."""
    try:
        resolve_in_root(repo.root, f"./{path}")
    except ToolError:
        return False
    return True


def _parse(repo: GitRepo, output: str, markers: list[Marker]) -> Iterator[Match]:
    """One match per marker on a line, so that each marker asked for is reported."""
    records = re.findall(r"([^\0]+)\0(\d+)[\0:]([^\n]*)\n", output)
    inside = {path: _is_inside(repo, path) for path in {path for path, _, _ in records}}
    for path, line, text in records:
        if not inside[path]:
            continue
        for marker in markers:
            if re.search(rf"\b{marker}\b", text, re.ASCII):
                yield Match(path=path, line=int(line), marker=marker, text=clean_text(text))


def make_find_todos(repo: GitRepo) -> Callable[..., Todos]:
    def find_todos(
        markers: Annotated[
            list[Marker],
            Field(
                min_length=1,
                max_length=len(ALL_MARKERS),
                description="Which markers to look for. Matched as whole words.",
                json_schema_extra={"uniqueItems": True},
            ),
            AfterValidator(_unique),
        ] = list(ALL_MARKERS),  # noqa: B006
        path: Annotated[
            RepoPath | None,
            Field(
                description="Optional file or folder, relative to the repository root, to search "
                "in."
            ),
        ] = None,
        limit: Annotated[
            int, Field(ge=1, le=MAX_MATCHES, description="Most matches to return.")
        ] = 100,
    ) -> Todos:
        """Find TODO, FIXME, XXX and HACK notes in files tracked by git, with file and line number.
        Untracked and ignored files are never searched."""
        limits = repo.path_args(path)
        options = ["-z", "-n", "-I", "-w", "-E", "--full-name", "--no-color", "--no-column"]
        options += ["--no-heading", "--no-break", "--no-textconv", "--no-recurse-submodules"]
        command = ["grep", *options, "-e", "|".join(markers), *limits]
        output = repo.run(command, ok_codes=(0, _NO_MATCH))
        matches = list(_parse(repo, output, markers))
        if not matches:
            repo.require_path_exists(path)
        return Todos(matches=matches[:limit], truncated=len(matches) > limit)

    return find_todos
