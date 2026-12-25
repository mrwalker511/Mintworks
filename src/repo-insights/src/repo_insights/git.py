"""Run git on one repository, without letting that repository run programs or reach the network.

A repository's own config can name programs (pager, external diff, textconv, fsmonitor, gpg) and
remotes that git contacts on its own to fill in missing objects. So this module uses plumbing
commands, which ignore most of that config, and switches the rest off.
"""

from __future__ import annotations

import os

# Argument lists only, never a shell.
import subprocess  # nosec B404
import threading
from pathlib import Path

from mcp.server.mcpserver.exceptions import ToolError

from repo_insights.guards import reject_option, resolve_in_root

MAX_OUTPUT_BYTES = 10_000_000
TIMEOUT_SECONDS = 30.0
_FIXED_OPTIONS = ("--no-pager", "--literal-pathspecs", "-c", "core.fsmonitor=false")
_FIXED_ENV = {
    "GIT_OPTIONAL_LOCKS": "0",  # a read never rewrites .git/index
    "GIT_ALLOW_PROTOCOL": "none",  # no transport matches, so a fetch cannot start
    "GIT_TERMINAL_PROMPT": "0",
    "LC_ALL": "C",
}


class GitRepo:
    """One repository, whose top folder is the operator's root."""

    def __init__(self, root: Path) -> None:
        self.root = root
        try:
            top = self._run(["rev-parse", "--show-toplevel"])
        except ToolError as exc:
            raise ValueError(f"root is not a git repository that git can open: {root}") from exc
        if Path(os.fsdecode(top.removesuffix(b"\n"))) != root:
            raise ValueError(f"root must be the top folder of its git repository: {root}")

    def resolve_commit(self, ref: str, name: str) -> str:
        """Turn a ref into a full commit id, so that nothing after this parses the ref."""
        reject_option(ref, name)
        args = ["rev-parse", "--verify", "--quiet", "--end-of-options", f"{ref}^{{commit}}"]
        try:
            return self.run(args).strip()
        except ToolError as exc:
            raise ToolError(
                f"{name} {ref!r} is not a commit in this repository; give a branch, tag or commit"
            ) from exc

    def path_args(self, path: str | None) -> list[str]:
        """The end of a git command line that limits it to a confined path, if one is given."""
        if path is None:
            return ["--"]
        resolve_in_root(self.root, path)
        return ["--", path]

    def require_path_exists(self, path: str | None) -> None:
        """Call when a command found nothing: a misspelled path must not look like no results."""
        if path is not None and not os.path.lexists(self.root / path):
            raise ToolError("no file or folder at this path; check the spelling")

    def run(self, args: list[str], ok_codes: tuple[int, ...] = (0,)) -> str:
        return self._run(args, ok_codes).decode("utf-8", errors="replace")

    def _run(self, args: list[str], ok_codes: tuple[int, ...] = (0,)) -> bytes:
        command = ["git", *_FIXED_OPTIONS, *args]
        try:
            process = subprocess.Popen(  # noqa: S603  # nosec B603
                command,
                cwd=self.root,
                env=self._environment(),
                stdin=subprocess.DEVNULL,
                stdout=subprocess.PIPE,
                stderr=subprocess.DEVNULL,
            )
        except ValueError as exc:
            raise ToolError("arguments must not contain null characters") from exc
        output, timed_out = _read_capped(process)
        if timed_out:
            raise ToolError("git took too long; narrow the request with path")
        if len(output) > MAX_OUTPUT_BYTES:
            raise ToolError("the result is too large; narrow the request with path")
        if process.returncode not in ok_codes:
            raise ToolError("git could not complete the request; check the arguments")
        return output

    def _environment(self) -> dict[str, str]:
        """The caller's environment without its GIT_* settings, which could redirect git."""
        kept = {name: value for name, value in os.environ.items() if not name.startswith("GIT_")}
        return {**kept, **_FIXED_ENV, "GIT_CEILING_DIRECTORIES": str(self.root.parent)}


def _read_capped(process: subprocess.Popen[bytes]) -> tuple[bytes, bool]:
    """Read at most one byte over the limit, then stop git. Returns output and a timeout flag."""
    timed_out = threading.Event()

    def stop() -> None:
        timed_out.set()
        process.kill()

    timer = threading.Timer(TIMEOUT_SECONDS, stop)
    timer.start()
    try:
        with process:
            assert process.stdout is not None  # noqa: S101  # nosec B101
            output = process.stdout.read(MAX_OUTPUT_BYTES + 1)
            if len(output) > MAX_OUTPUT_BYTES:
                process.kill()
    finally:
        timer.cancel()
    return output, timed_out.is_set()
