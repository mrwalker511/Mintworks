"""The eval runner, with the real SDK and server. Only the Claude API's replies are scripted."""

from __future__ import annotations

import asyncio
import json
import subprocess
import sys
from collections.abc import Callable
from pathlib import Path
from typing import Any

import httpx2
import pytest
from anthropic import AsyncAnthropic
from pydantic import ValidationError

from harness.config import REPO_ROOT
from harness.evals import __main__ as cli
from harness.evals.cases import Case, Expect, Suite, load_suite
from harness.evals.config import EvalConfig, SuiteTarget, load_eval_config
from harness.evals.fixture import Recipe, build_fixture, load_recipe
from harness.evals.report import exit_code, format_report, group, save
from harness.evals.runner import RunRecord, SuiteRunner
from harness.evals.skill import read_skill
from harness.evals.transcript import LOAD_SKILL, ToolCall, Transcript, check_expect

CASES = REPO_ROOT / "evals" / "cases"
SUITES = sorted(path.parent.name for path in CASES.glob("*/cases.yaml"))
RECIPE = load_recipe(CASES / "repo-insights" / "fixture.yaml")
SERVER = (
    "env",
    f"PYTHONPATH={REPO_ROOT / 'src/repo-insights/src'}",
    sys.executable,
    "-m",
    "repo_insights",
    "--root",
    "{root}",
)
Body = dict[str, Any]
Script = Callable[[Body], Body]


def reply(body: Body, content: list[Body], stop: str = "end_turn", model: str = "") -> Body:
    return {
        "id": "msg_1",
        "type": "message",
        "role": "assistant",
        "model": model or body["model"],
        "content": content,
        "stop_reason": stop,
        "stop_sequence": None,
        "usage": {"input_tokens": 10, "output_tokens": 5, "cache_read_input_tokens": 1},
    }


def text(value: str) -> Body:
    return {"type": "text", "text": value}


def use(name: str, number: int = 1, **arguments: Any) -> Body:
    return {"type": "tool_use", "id": f"toolu_{number}", "name": name, "input": arguments}


def verdicts(body: Body, *answers: bool) -> Body:
    items = [{"question": n, "reason": "Because.", "yes": a} for n, a in enumerate(answers, 1)]
    return reply(body, [text(json.dumps({"verdicts": items}))])


class FakeClaude:
    """Answers as the agent or the judge, by model, and keeps every request."""

    def __init__(self, config: EvalConfig, agent: Script, judge: Script) -> None:
        self.scripts = {config.agent_model: agent, config.judge_model: judge}
        self.requests: list[Body] = []

    def handle(self, request: httpx2.Request) -> httpx2.Response:
        body = json.loads(request.content)
        self.requests.append(body)
        return httpx2.Response(200, json=self.scripts[body["model"]](body))

    def client(self) -> AsyncAnthropic:
        http = httpx2.AsyncClient(transport=httpx2.MockTransport(self.handle))
        return AsyncAnthropic(api_key="test", http_client=http, max_retries=0)


def make_config(**changes: Any) -> EvalConfig:
    suites = {"demo": SuiteTarget(server=SERVER)}
    return load_eval_config().model_copy(update={"suites": suites, **changes})


def make_suite(**changes: Any) -> Suite:
    case = {"id": "one", "covers": "x", "task": "What changed?", "rubric": ["Is it right?"]}
    data = {"suite": "demo", "target": "server", "runs": 1, "pass_runs": 1, "cases": [case]}
    return Suite.model_validate({**data, **changes})


def run_one(
    agent: Script, judge: Script, config: EvalConfig | None = None, **changes: Any
) -> tuple[RunRecord, FakeClaude]:
    config = config or make_config()
    fake = FakeClaude(config, agent, judge)
    suite = make_suite(**changes)

    async def go() -> list[RunRecord]:
        async with fake.client() as claude:
            return await SuiteRunner(claude, config, suite, RECIPE).run_all(suite.cases)

    return asyncio.run(go())[0], fake


def say(value: str) -> Script:
    return lambda body: reply(body, [text(value)])


def yes(body: Body) -> Body:
    return verdicts(body, True)


def call_then_answer(*calls: Body) -> Script:
    def script(body: Body) -> Body:
        if len(body["messages"]) > 1:
            return reply(body, [text("Done.")])
        thinking = {"type": "thinking", "thinking": "", "signature": "sig"}
        return reply(body, [thinking, *calls], "tool_use")

    return script


# The case files


@pytest.mark.parametrize("name", SUITES)
def test_every_suite_loads_and_has_a_target(name: str) -> None:
    suite = load_suite(CASES / name)
    target = load_eval_config().suites[name]
    assert (suite.target == "skill") == (target.skill is not None)
    assert suite.fixture and load_recipe(CASES / name / suite.fixture)


def test_the_judge_is_the_one_in_decisions() -> None:
    decisions = (REPO_ROOT / "docs" / "DECISIONS.md").read_text(encoding="utf-8")
    latest = [line for line in decisions.splitlines() if "fixed eval judge is" in line][-1]
    assert f"({load_eval_config().judge_model})" in latest


@pytest.mark.parametrize(
    "changes",
    [
        {"runz": 3},
        {"pass_runs": 2},
        {"cases": []},
        {"cases": [{"id": "a", "covers": "x", "task": "t", "rubric": []}]},
        {"cases": [{"id": "a", "covers": "x", "task": "t", "rubric": ["q"]}] * 2},
        {
            "cases": [
                {
                    "id": "a",
                    "covers": "x",
                    "task": "t",
                    "rubric": ["q"],
                    "expect": {"should_trigger": True},
                }
            ]
        },
    ],
)
def test_bad_suites_are_refused(changes: Body) -> None:
    with pytest.raises(ValidationError):
        make_suite(**changes)


def test_no_tools_cannot_be_combined_with_tools() -> None:
    with pytest.raises(ValidationError):
        Expect(no_tools=True, tools=["x"])


def test_suite_name_must_match_the_folder(tmp_path: Path) -> None:
    source = CASES / "repo-insights" / "cases.yaml"
    (tmp_path / "cases.yaml").write_text(source.read_text(encoding="utf-8"), encoding="utf-8")
    with pytest.raises(ValueError, match="folder"):
        load_suite(tmp_path)


# The fixture


def git(root: Path, *args: str) -> str:
    return subprocess.run(
        ["git", *args], cwd=root, check=True, capture_output=True, text=True
    ).stdout


def test_fixture_matches_its_facts(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("GIT_DIR", "/nowhere")
    build_fixture(RECIPE, tmp_path / "a")
    build_fixture(RECIPE, tmp_path / "b")
    monkeypatch.delenv("GIT_DIR")
    log = git(tmp_path / "a", "log", "--format=%an|%as|%s").splitlines()
    facts = RECIPE.facts["log_newest_first"]
    assert log == [f"{f['author']}|{f['date']}|{f['subject']}" for f in facts]
    heads = {git(tmp_path / name, "rev-parse", "HEAD") for name in "ab"}
    assert len(heads) == 1
    assert git(tmp_path / "a", "status", "--porcelain") == "?? scratch.txt\n"


def test_fixture_cannot_write_outside_its_folder(tmp_path: Path) -> None:
    recipe = Recipe.model_validate({**RECIPE.model_dump(), "untracked": {"../out.txt": "x"}})
    with pytest.raises(ValueError, match="leaves"):
        build_fixture(recipe, tmp_path / "repo")
    assert not (tmp_path / "out.txt").exists()


# The exact checks


def called(tool: str, is_error: bool = False, **arguments: Any) -> ToolCall:
    return ToolCall(tool, arguments, "", is_error)


@pytest.mark.parametrize(
    ("expect", "calls", "ok"),
    [
        ({"tools": ["a"]}, [called("a")], True),
        ({"tools": ["a", "b"]}, [called("a")], False),
        ({"args": {"a": {"n": 3}}}, [called("a", n=1), called("a", n=3, x=1)], True),
        ({"args": {"a": {"n": 3}}}, [called("a", n=1), called("b", n=3)], False),
        ({"args": {"a": {"n": 3, "m": 1}}}, [called("a", n=3), called("a", m=1)], False),
        ({"args": {"a": {"n": None}}}, [called("a")], False),
        ({"args": {"a": {"l": ["x"]}}}, [called("a", l=["y", "x"])], True),
        ({"args": {"a": {"l": ["x", "z"]}}}, [called("a", l=["y", "x"])], False),
        ({"no_tools": True}, [], True),
        ({"no_tools": True}, [called(LOAD_SKILL)], True),
        ({"no_tools": True}, [called("a")], False),
        ({"should_trigger": True}, [called(LOAD_SKILL)], True),
        ({"should_trigger": True}, [called(LOAD_SKILL, is_error=True)], False),
        ({"should_trigger": False}, [called(LOAD_SKILL)], False),
        ({"should_trigger": False}, [called("a")], True),
    ],
)
def test_expect(expect: Body, calls: list[ToolCall], ok: bool) -> None:
    results = check_expect(Expect.model_validate(expect), Transcript(calls))
    assert results
    assert (not any(result.failed for result in results)) == ok


# A whole run


def test_a_run_uses_the_real_server_and_the_fixed_judge() -> None:
    agent = call_then_answer(use("recent_commits", 1, limit=2), use("recent_commits", 2, limit=999))
    record, fake = run_one(agent, yes)
    assert (record.status, record.error) == ("pass", "")
    good, bad = record.transcript.calls
    assert "Replace notes with usage guide" in good.result and not good.is_error
    assert bad.is_error

    first, second, judged = fake.requests
    assert first["messages"] == [{"role": "user", "content": "What changed?"}]
    assert [t["name"] for t in first["tools"]] == ["recent_commits", "diff_stats", "find_todos"]
    assert "fallbacks" not in first and "fallbacks" not in judged
    assert second["messages"][1]["content"][0]["signature"] == "sig"
    answers = second["messages"][2]["content"]
    assert [a["tool_use_id"] for a in answers] == ["toolu_1", "toolu_2"]

    assert judged["model"] == load_eval_config().judge_model
    prompt = judged["messages"][0]["content"]
    for part in ("What changed?", "Replace notes with usage guide", "Done.", "1. Is it right?"):
        assert part in prompt
    assert (record.agent_usage.input_tokens, record.judge_usage.output_tokens) == (22, 5)


def test_a_judge_no_fails_the_run() -> None:
    record, _ = run_one(say("Hi."), lambda body: verdicts(body, False))
    assert record.status == "fail"
    assert record.checks[0].detail == "Because."


def test_the_judge_cannot_overrule_an_exact_check() -> None:
    case = {"id": "a", "covers": "x", "task": "t", "rubric": ["q"], "expect": {"tools": ["x"]}}
    record, _ = run_one(say("Hi."), yes, cases=[case])
    assert [check.status for check in record.checks] == ["fail", "pass"]
    assert record.status == "fail"


ERRORS: dict[str, tuple[Script, Script, str]] = {
    "agent refuses": (lambda b: reply(b, [], "refusal"), yes, "refusal"),
    "agent cut off": (lambda b: reply(b, [text("x")], "max_tokens"), yes, "max_tokens"),
    "agent never stops": (
        lambda b: reply(b, [use("recent_commits")], "tool_use"),
        yes,
        "no answer in",
    ),
    "other model": (lambda b: reply(b, [text("x")], model="other"), yes, "other replied"),
    "other judge": (say("x"), lambda b: reply(b, [text("{}")], model="other"), "Error"),
    "judge refuses": (say("x"), lambda b: reply(b, [], "refusal"), "no verdict"),
    "judge skips one": (say("x"), lambda b: verdicts(b), "exactly once"),
    "judge adds one": (say("x"), lambda b: verdicts(b, True, True), "exactly once"),
}


@pytest.mark.parametrize("name", ERRORS)
def test_a_run_that_cannot_be_scored_is_an_error(name: str) -> None:
    agent, judge, message = ERRORS[name]
    record, _ = run_one(agent, judge, make_config(max_turns=2))
    assert record.status == "error"
    assert message in record.error


def test_a_valid_verdict_from_another_model_is_an_error() -> None:
    def judge(body: Body) -> Body:
        return {**verdicts(body, True), "model": "other"}

    record, _ = run_one(say("x"), judge)
    assert "other replied" in record.error


def test_a_server_that_does_not_start_is_an_error() -> None:
    target = {"demo": SuiteTarget(server=("false",))}
    record, fake = run_one(say("x"), yes, make_config(suites=target))
    assert record.status == "error"
    assert not fake.requests


def test_a_slow_run_times_out() -> None:
    record, _ = run_one(say("x"), yes, make_config(run_timeout_s=0.01))
    assert "TimeoutError" in record.error


# Skills


@pytest.fixture
def skill_folder(tmp_path: Path) -> Path:
    folder = tmp_path / "demo-skill"
    folder.mkdir()
    body = "---\nname: demo-skill\ndescription: Use when asked what changed.\n---\nBODY\n"
    (folder / "SKILL.md").write_text(body, encoding="utf-8")
    (tmp_path / "secret.txt").write_text("secret", encoding="utf-8")
    return folder


def test_a_skill_is_offered_and_loaded_on_demand(skill_folder: Path) -> None:
    config = make_config(suites={"demo": SuiteTarget(server=SERVER, skill=skill_folder)})
    agent = call_then_answer(use(LOAD_SKILL, skill="demo-skill"))
    record, fake = run_one(agent, yes, config, target="skill")
    assert record.status == "pass" and record.transcript.skill_loaded
    assert "BODY" in record.transcript.calls[0].result
    assert "Use when asked what changed." in fake.requests[0]["system"]
    assert "BODY" not in fake.requests[0]["system"]


@pytest.mark.parametrize("file", ["../secret.txt", "/etc/passwd", "missing.md", "."])
def test_a_skill_cannot_load_other_files(skill_folder: Path, file: str) -> None:
    call = read_skill(skill_folder).load({"skill": "demo-skill", "file": file})
    assert call.is_error and "secret" not in call.result


def test_the_repo_skills_can_be_read() -> None:
    for target in load_eval_config().suites.values():
        if target.skill:
            assert read_skill(REPO_ROOT / target.skill).name == target.skill.name


# Results


def records(*statuses: str) -> list[RunRecord]:
    made = [RunRecord("one", n) for n in range(1, len(statuses) + 1)]
    for record, status in zip(made, statuses, strict=True):
        if status == "fail":
            record.checks = check_expect(Expect(tools=["a"]), Transcript())
        record.error = "boom" if status == "error" else ""
    return made


@pytest.mark.parametrize(
    ("statuses", "status", "code"),
    [
        (("pass", "pass", "fail"), "pass", 0),
        (("pass", "pass", "error"), "pass", 0),
        (("pass", "fail", "fail"), "fail", 1),
        (("pass", "fail", "error"), "error", 2),
        (("fail", "fail", "error"), "fail", 1),
    ],
)
def test_two_of_three(statuses: tuple[str, ...], status: str, code: int, tmp_path: Path) -> None:
    results = group(records(*statuses), 2)
    assert (results[0].status, exit_code(results)) == (status, code)
    report = format_report(results, load_eval_config())
    assert status.upper() in report
    assert ("never called" in report) == ("fail" in statuses)
    save(results, load_eval_config(), tmp_path / "out")
    saved = json.loads((tmp_path / "out" / "one-1.json").read_text(encoding="utf-8"))
    assert saved["status"] == statuses[0]


def test_command_line(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    played: list[str] = []

    async def play(
        folder: Path, suite: Suite, cases: list[Case], config: EvalConfig
    ) -> list[RunRecord]:
        played.extend([config.agent_model, config.judge_model, *(case.id for case in cases)])
        return records("pass", "pass", "pass")

    monkeypatch.setattr(cli, "play", play)
    case = "recent-commits-find-fix"
    options = ["repo-insights", "--case", case, "--agent-model", "m", "--out"]
    assert cli.main([*options, str(tmp_path / "out")]) == 0
    assert played == ["m", load_eval_config().judge_model, case]
    assert "1 of 1 cases passed" in capsys.readouterr().out
    assert cli.main([*options, str(tmp_path / "out")]) == 2
    assert cli.main(["repo-insights", "--case", "nope"]) == 2
    assert "no such case: nope" in capsys.readouterr().err
