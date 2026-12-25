"""Run the example server: stdio by default, Streamable HTTP on loopback with --http."""

from __future__ import annotations

import argparse
from collections.abc import Sequence

from example_server.server import build_server

HOST = "127.0.0.1"


def main(argv: Sequence[str] | None = None) -> None:
    parser = argparse.ArgumentParser(prog="python -m example_server")
    parser.add_argument("--http", action="store_true", help="serve Streamable HTTP, not stdio")
    parser.add_argument("--port", type=int, default=8000, help="HTTP port (default 8000)")
    args = parser.parse_args(argv)
    server = build_server()
    if args.http:
        # Stateless: spec 2026-07-28 has no sessions, so none are ever created.
        server.run("streamable-http", host=HOST, port=args.port, stateless_http=True)
    else:
        server.run("stdio")


if __name__ == "__main__":
    main()
