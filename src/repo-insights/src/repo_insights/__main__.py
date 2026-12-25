"""Run the server: stdio by default, Streamable HTTP on loopback with --http."""

from __future__ import annotations

import argparse
from collections.abc import Sequence
from pathlib import Path

from repo_insights.config import load_config
from repo_insights.server import build_server

# There is no option to bind elsewhere: the server has no authentication.
HOST = "127.0.0.1"


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="repo-insights")
    parser.add_argument("--root", type=Path, help="top folder of the git repository to read")
    parser.add_argument("--config", type=Path, help="config file, see config.example.toml")
    parser.add_argument("--http", action="store_true", help="serve Streamable HTTP, not stdio")
    parser.add_argument("--port", type=int, default=8000, help="HTTP port (default 8000)")
    return parser


def main(argv: Sequence[str] | None = None) -> None:
    parser = _parser()
    args = parser.parse_args(argv)
    try:
        server = build_server(load_config(args.config, args.root))
    except (OSError, ValueError) as exc:
        parser.error(str(exc))
    if args.http:
        # Stateless: spec 2026-07-28 has no sessions, so none are ever created.
        server.run("streamable-http", host=HOST, port=args.port, stateless_http=True)
    else:
        server.run("stdio")


if __name__ == "__main__":
    main()
