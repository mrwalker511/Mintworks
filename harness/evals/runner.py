"""Run every case of a suite several times and score each run."""

from __future__ import annotations

import asyncio
import tempfile
from dataclasses import dataclass, field
from pathlib import Path
from typing import Literal

from mcp import Client, StdioServerParameters

from harness.config import REPO_ROOT, load_config
from harness.evals.agent import Agent
from harness.evals.cases import Case, Suite
from harness.evals.config import EvalConfig, SuiteTarget
from harness.evals.fixture import Recipe, build_fixture
from harness.evals.judge import Judge
from harness.evals.model import Provider, Usage
from harness.evals.skill import Skill, read_skill
from harness.evals.transcript import Transcript, check_expect
from harness.results import CheckResult

Status = Literal["pass", "fail", "error"]


@dataclass
class RunRecord:
    """One run. `error` is set when it could not be scored, which is not a wrong answer."""

    case: str
    run: int
    checks: list[CheckResult] = field(default_factory=list)
    transcript: Transcript = field(default_factory=Transcript)
    agent_usage: Usage = field(default_factory=Usage)
    judge_usage: Usage = field(default_factory=Usage)
    error: str = ""

    @property
    def status(self) -> Status:
        if self.error:
            return "error"
        return "fail" if any(check.failed for check in self.checks) else "pass"


@dataclass
class SuiteRunner:
    agent: Provider
    judge: Provider
    config: EvalConfig
    suite: Suite
    recipe: Recipe | None

    def __post_init__(self) -> None:
        self.target: SuiteTarget = self.config.suites[self.suite.suite]
        if (self.suite.target == "skill") != (self.target.skill is not None):
            raise ValueError(f"{self.suite.suite}: set `skill` in pyproject.toml for skill suites")
        self.skill: Skill | None = (
            read_skill(REPO_ROOT / self.target.skill) if self.target.skill else None
        )
        self.spec_version = load_config().spec_version

    async def run_all(self, cases: list[Case]) -> list[RunRecord]:
        numbers = range(1, self.suite.runs + 1)
        try:
            await self.judge.check_ready()
            await self.agent.check_ready()
        except Exception as exc:
            error = describe(exc)
            return [RunRecord(case.id, n, error=error) for case in cases for n in numbers]
        slots = asyncio.Semaphore(self.config.concurrency)

        async def limited(case: Case, number: int) -> RunRecord:
            async with slots:
                return await self.run_once(case, number)

        return await asyncio.gather(*(limited(case, n) for case in cases for n in numbers))

    async def run_once(self, case: Case, number: int) -> RunRecord:
        """One run must not stop the others, so any exception is recorded as an error."""
        record = RunRecord(case.id, number)
        try:
            async with asyncio.timeout(self.config.run_timeout_s):
                await self._play(case, record)
        except Exception as exc:
            record.error = describe(exc)
        return record

    async def _play(self, case: Case, record: RunRecord) -> None:
        with tempfile.TemporaryDirectory(prefix="mintworks-eval-") as parent:
            root = self._make_root(Path(parent))
            async with Client(self._server(root), mode=self.spec_version) as server:
                agent = Agent(
                    self.agent, server, self.config.max_turns, self.skill, record.agent_usage
                )
                record.transcript = await agent.run(case.task)
        judge = Judge(self.judge, record.judge_usage)
        verdicts = await judge.score(case, record.transcript)
        record.checks = check_expect(case.expect, record.transcript) + verdicts

    def _make_root(self, parent: Path) -> Path:
        """Named after the fixture, because the agent can see the name in error messages."""
        root = parent / (self.recipe.name if self.recipe else "root")
        if self.recipe:
            build_fixture(self.recipe, root)
        else:
            root.mkdir()
        return root

    def _server(self, root: Path) -> StdioServerParameters:
        command, *args = [part.replace("{root}", str(root)) for part in self.target.server]
        return StdioServerParameters(command=command, args=args, cwd=REPO_ROOT)


def describe(exc: BaseException) -> str:
    """The real cause: task groups wrap the exceptions of what runs inside them."""
    while isinstance(exc, BaseExceptionGroup):
        exc = exc.exceptions[0]
    return f"{type(exc).__name__}: {exc}"
