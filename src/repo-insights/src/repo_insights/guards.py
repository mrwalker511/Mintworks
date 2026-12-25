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


def redact_credentials(text: str) -> str:
    """Remove credentials embedded in URLs. Use on any data a tool returns verbatim."""
    return _URL_CREDENTIALS.sub("[redacted]@", text)
