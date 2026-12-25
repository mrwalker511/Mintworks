"""Safety checks that tools call on their inputs and outputs.

Each refusal is a ToolError: the model sees the message and can correct the call, so messages
say what to change and never include an absolute path.
"""

from __future__ import annotations

import re
from pathlib import Path

from mcp.server.mcpserver.exceptions import ToolError

# user:password@ or token@ in a URL.
_URL_CREDENTIALS = re.compile(r"(?<=://)[^/\s@]+(?:@[^/\s@]+)*@")


def reject_option(value: str, name: str) -> str:
    """Refuse a value that a command line would read as an option."""
    if value.startswith("-"):
        raise ToolError(f'{name} must not start with "-"')
    return value


def resolve_in_root(root: Path, relative: str) -> Path:
    """Resolve a path argument, symlinks included, and refuse it if it leaves the root."""
    reject_option(relative, "path")
    try:
        resolved = (root / relative).resolve()
    except (OSError, RuntimeError, ValueError) as exc:
        raise ToolError("path is not valid; give a path relative to the root folder") from exc
    if not resolved.is_relative_to(root):
        raise ToolError("path is outside the root folder; give a path relative to it")
    return resolved


def read_text(path: Path, max_bytes: int) -> str:
    """Read a regular UTF-8 file of at most `max_bytes`."""
    if not path.is_file():
        raise ToolError("path is not a file; check the spelling")
    try:
        with path.open("rb") as handle:
            data = handle.read(max_bytes + 1)
    except OSError as exc:
        raise ToolError("the file cannot be read") from exc
    if len(data) > max_bytes:
        raise ToolError(f"the file is larger than {max_bytes} bytes; choose a smaller one")
    try:
        return data.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise ToolError("the file is not UTF-8 text") from exc


def redact_credentials(text: str) -> str:
    """Remove credentials embedded in URLs. Use on any data a tool returns verbatim."""
    return _URL_CREDENTIALS.sub("[redacted]@", text)
