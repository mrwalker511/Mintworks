"""Command line entry: python -m harness <command>. See harness/README.md."""

from __future__ import annotations

import argparse
import sys
from collections.abc import Sequence
from contextlib import nullcontext
from pathlib import Path

from harness.annotations import check_annotations, check_read_only_no_writes
from harness.config import HarnessConfig, load_config
from harness.official import check_node, run_official
from harness.protocol import Probes, list_tools, load_probes, run_protocol_checks
from harness.results import CheckResult, failed, format_results
from harness.server_proc import running_server

COMMANDS = ("protocol", "annotations", "readonly", "official", "node", "all")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="python -m harness", description="Mintworks check harness"
    )
    parser.add_argument("command", choices=COMMANDS)
    target = parser.add_mutually_exclusive_group()
    target.add_argument("--url", help="URL of a server already running in HTTP mode")
    target.add_argument("--start", help="command that starts the server; {port} is replaced")
    parser.add_argument(
        "--probes", type=Path, help="JSON file: tool name -> list of valid argument objects"
    )
    parser.add_argument(
        "--watch",
        type=Path,
        action="append",
        default=[],
        help="directory the server may touch; must not change during read-only tools",
    )
    return parser  # fmt: skip


def run_against(
    command: str, url: str, config: HarnessConfig, probes: Probes, watch: Sequence[Path]
) -> list[CheckResult]:
    version = config.spec_version
    tools = list_tools(url, version)
    results: list[CheckResult] = []
    if command in ("protocol", "all"):
        results += run_protocol_checks(url, version, probes)
    if command in ("annotations", "all"):
        results += check_annotations(tools, config.required_annotation_hints)
    if command in ("readonly", "all"):
        if not watch:
            results.append(
                failed(
                    "read-only makes no writes",
                    "pass --watch DIR for each directory the server may touch",
                )
            )
        else:
            results += check_read_only_no_writes(url, version, tools, probes, watch)
    if command in ("official", "all"):
        results += run_official(url, config)
    return results


def main(argv: Sequence[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    config = load_config()
    if args.command == "node":
        results = [check_node(config.node_min_major)]
    elif not (args.url or args.start):
        print("error: give --url or --start", file=sys.stderr)
        return 2
    else:
        probes = load_probes(args.probes) if args.probes else {}
        launcher = (
            running_server(args.start, config.spec_version) if args.start else nullcontext(args.url)
        )
        with launcher as url:
            results = run_against(args.command, url, config, probes, args.watch)
    print(format_results(results))
    return 1 if any(r.failed for r in results) else 0


if __name__ == "__main__":
    sys.exit(main())
