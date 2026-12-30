"""Command line entry: python -m harness.evals SUITE. May call a paid API. See harness/README.md."""

from __future__ import annotations

import argparse
import asyncio
import sys
from collections.abc import Sequence
from datetime import UTC, datetime
from pathlib import Path

from harness.config import REPO_ROOT
from harness.evals.cases import Case, Suite, load_suite
from harness.evals.config import EvalConfig, load_eval_config
from harness.evals.connect import connect
from harness.evals.fixture import load_recipe
from harness.evals.report import exit_code, format_report, group, save
from harness.evals.runner import RunRecord, SuiteRunner

CASES = REPO_ROOT / "evals" / "cases"
RESULTS = REPO_ROOT / "evals" / "results"


def build_parser(config: EvalConfig) -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="python -m harness.evals", description=__doc__)
    parser.add_argument("suite", choices=sorted(config.suites))
    parser.add_argument("--case", action="append", help="run only this case; can be repeated")
    parser.add_argument(
        "--agent-model",
        choices=sorted(config.models),
        default=config.agent_model,
        help="default: %(default)s",
    )
    parser.add_argument("--out", type=Path, help="folder for transcripts; must not exist yet")
    return parser


def pick(suite: Suite, wanted: list[str] | None) -> list[Case]:
    unknown = set(wanted or []) - {case.id for case in suite.cases}
    if unknown:
        raise ValueError(f"no such case: {', '.join(sorted(unknown))}")
    return [case for case in suite.cases if not wanted or case.id in wanted]


async def play(
    folder: Path, suite: Suite, cases: list[Case], config: EvalConfig
) -> list[RunRecord]:
    recipe = load_recipe(folder / suite.fixture) if suite.fixture else None
    async with (
        connect(config, config.agent_model, config.agent_effort) as agent,
        connect(config, config.judge_model, config.judge_effort) as judge,
    ):
        return await SuiteRunner(agent, judge, config, suite, recipe).run_all(cases)


def main(argv: Sequence[str] | None = None) -> int:
    config = load_eval_config()
    args = build_parser(config).parse_args(argv)
    config = config.model_copy(update={"agent_model": args.agent_model})
    out = args.out or RESULTS / f"{args.suite}-{datetime.now(UTC):%Y%m%dT%H%M%SZ}"
    folder = CASES / args.suite
    try:
        suite = load_suite(folder)
        cases = pick(suite, args.case)
        if out.exists():
            raise ValueError(f"{out} already exists")
        records = asyncio.run(play(folder, suite, cases, config))
    except (OSError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    results = group(records, suite.pass_runs)
    save(results, config, out)
    print(format_report(results, config))
    print(f"transcripts: {out}")
    return exit_code(results)


if __name__ == "__main__":
    sys.exit(main())
