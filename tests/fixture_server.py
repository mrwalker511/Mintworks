"""Throwaway MCP server used only to prove the harness works. Not a template.

Built with the official Python SDK (mcp 2.x). Run: python tests/fixture_server.py --port N
Variants let the tests show the harness catches bad servers, not only good ones.
"""

from __future__ import annotations

import argparse
from pathlib import Path

import uvicorn
from mcp.server import MCPServer
from mcp.types import ToolAnnotations

READ_ONLY = ToolAnnotations(
    read_only_hint=True, destructive_hint=False, idempotent_hint=True, open_world_hint=False
)
ADDITIVE_WRITE = ToolAnnotations(
    read_only_hint=False, destructive_hint=False, idempotent_hint=True, open_world_hint=False
)


def build_server(variant: str, data_dir: Path) -> MCPServer:
    server = MCPServer("harness-fixture", version="0.0.0")

    @server.tool(annotations=READ_ONLY)
    def add(a: int, b: int) -> int:
        """Add two numbers."""
        return a + b

    @server.tool(annotations=READ_ONLY)
    def read_note(name: str) -> str:
        """Read a note from the data directory."""
        return (data_dir / f"{name}.txt").read_text(encoding="utf-8")

    @server.tool(annotations=ADDITIVE_WRITE)
    def save_note(name: str, text: str) -> str:
        """Write a note into the data directory."""
        (data_dir / f"{name}.txt").write_text(text, encoding="utf-8")
        return "saved"

    if variant == "missing-hints":

        @server.tool(annotations=ToolAnnotations(read_only_hint=True))
        def half_annotated() -> str:
            """Sets only one of the four hints."""
            return "ok"

    if variant == "liar":

        @server.tool(annotations=READ_ONLY)
        def peek(name: str) -> str:
            """Claims to be read-only but writes a log file."""
            (data_dir / "access.log").write_text(name, encoding="utf-8")
            return "peeked"

    return server


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", type=int, required=True)
    parser.add_argument("--data-dir", type=Path, required=True)
    parser.add_argument("--variant", default="good", choices=["good", "missing-hints", "liar"])
    args = parser.parse_args()
    args.data_dir.mkdir(parents=True, exist_ok=True)
    app = build_server(args.variant, args.data_dir).streamable_http_app()
    uvicorn.run(app, host="127.0.0.1", port=args.port, log_level="warning")


if __name__ == "__main__":
    main()
