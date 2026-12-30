"""The eval runner, with the real SDKs and server. Only the model APIs' replies are scripted."""

from __future__ import annotations

import asyncio
import hashlib
import json
import subprocess
import sys
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import httpx2
import pytest
from anthropic import AsyncAnthropic
from openai import AsyncOpenAI
from pydantic import ValidationError

from harness.config import REPO_ROOT
from harness.evals import __main__ as cli
from harness.evals.cases import Case, Expect, Suite, load_suite
from harness.evals.claude import ClaudeProvider
from harness.evals.config import EvalConfig, GgufPin, ModelSource, SuiteTarget, load_eval_config
from harness.evals.connect import connect
from harness.evals.fixture import Recipe, build_fixture, load_recipe
from harness.evals.model import Provider, RunError
from harness.evals.openai_chat import OpenAIProvider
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


@dataclass
class Answer:
    """What a scripted model replies, before it is put in a provider's format."""

    text: str = ""
    uses: list[Body] = field(default_factory=list)
    stop: str = ""
    model: str = ""


# Gets the number of messages after the system prompt: 1 is the first request of a run.
Script = Callable[[int], Answer]


def use(name: str, number: int = 1, **arguments: Any) -> Body:
    return {"id": f"call_{number}", "name": name, "arguments": arguments}


def verdicts(*answers: bool, model: str = "") -> Answer:
    items = [{"question": n, "reason": "Because.", "yes": a} for n, a in enumerate(answers, 1)]
    return Answer(json.dumps({"verdicts": items}), model=model)


def claude_reply(body: Body, answer: Answer) -> Body:
    thinking = {"type": "thinking", "thinking": "", "signature": "sig"}
    calls = [
        {"type": "tool_use", "id": u["id"], "name": u["name"], "input": u["arguments"]}
        for u in answer.uses
    ]
    return {
        "id": "msg_1",
        "type": "message",
        "role": "assistant",
        "model": answer.model or body["model"],
        "content": [thinking, {"type": "text", "text": answer.text}, *calls],
        "stop_reason": answer.stop or ("tool_use" if calls else "end_turn"),
        "stop_sequence": None,
        "usage": {"input_tokens": 10, "output_tokens": 5, "cache_read_input_tokens": 1},
    }


def openai_reply(body: Body, answer: Answer) -> Body:
    calls = [
        {
            "id": u["id"],
            "type": "function",
            "function": {"name": u["name"], "arguments": json.dumps(u["arguments"])},
            "extra_content": {"google": {"thought_signature": "sig"}},
        }
        for u in answer.uses
    ]
    message: Body = {"role": "assistant", "content": answer.text or None}
    if calls:
        message["tool_calls"] = calls
    stop = answer.stop or ("tool_calls" if calls else "stop")
    return {
        "id": "chatcmpl-1",
        "object": "chat.completion",
        "created": 1,
        "model": answer.model or body["model"],
        "choices": [{"index": 0, "message": message, "finish_reason": stop}],
        # Three of the five output tokens are thinking, which Gemini counts only in the total.
        "usage": {"prompt_tokens": 11, "completion_tokens": 2, "total_tokens": 16},
    }


REPLIES = {"anthropic": claude_reply, "openai": openai_reply}


class FakeModels:
    """Answers as the agent or the judge, by model, and keeps every request."""

    def __init__(self, config: EvalConfig, agent: Script, judge: Script, wire: str) -> None:
        self.config = config
        self.scripts = {config.agent_model: agent, config.judge_model: judge}
        self.wire = wire
        self.requests: list[Body] = []

    def handle(self, request: httpx2.Request) -> httpx2.Response:
        body = json.loads(request.content)
        self.requests.append(body)
        count = sum(message["role"] != "system" for message in body["messages"])
        answer = self.scripts[body["model"]](count)
        return httpx2.Response(200, json=REPLIES[self.wire](body, answer))

    def provider(self, model: str) -> Provider:
        http = httpx2.AsyncClient(transport=httpx2.MockTransport(self.handle))
        if self.wire == "anthropic":
            claude = AsyncAnthropic(api_key="test", http_client=http, max_retries=0)
            return ClaudeProvider(claude, model, "medium")
        client = AsyncOpenAI(
            api_key="test", base_url="http://model.test/v1/", http_client=http, max_retries=0
        )
        return OpenAIProvider(client, model, "medium")


@pytest.fixture(params=sorted(REPLIES))
def wire(request: pytest.FixtureRequest) -> str:
    return str(request.param)


def make_config(**changes: Any) -> EvalConfig:
    suites = {"demo": SuiteTarget(server=SERVER)}
    return load_eval_config().model_copy(update={"suites": suites, **changes})


def make_suite(**changes: Any) -> Suite:
    case = {"id": "one", "covers": "x", "task": "What changed?", "rubric": ["Is it right?"]}
    data = {"suite": "demo", "target": "server", "runs": 1, "pass_runs": 1, "cases": [case]}
    return Suite.model_validate({**data, **changes})


def run_one(
    agent: Script, judge: Script, wire: str, config: EvalConfig | None = None, **changes: Any
) -> tuple[RunRecord, FakeModels]:
    config = config or make_config()
    fake = FakeModels(config, agent, judge, wire)
    suite = make_suite(**changes)
    providers = fake.provider(config.agent_model), fake.provider(config.judge_model)
    runner = SuiteRunner(*providers, config, suite, RECIPE)
    return asyncio.run(runner.run_all(suite.cases))[0], fake


def say(value: str, **changes: Any) -> Script:
    return lambda _: Answer(value, **changes)


def yes(_: int) -> Answer:
    return verdicts(True)


def call_then_answer(*calls: Body) -> Script:
    return lambda count: Answer("Done.") if count > 1 else Answer(uses=list(calls))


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


def test_a_run_uses_the_real_server_and_the_fixed_judge(wire: str) -> None:
    agent = call_then_answer(use("recent_commits", 1, limit=2), use("recent_commits", 2, limit=999))
    record, fake = run_one(agent, yes, wire)
    assert (record.status, record.error) == ("pass", "")
    good, bad = record.transcript.calls
    assert "Replace notes with usage guide" in good.result and not good.is_error
    assert bad.is_error

    first, _, judged = fake.requests
    assert first["messages"][-1] == {"role": "user", "content": "What changed?"}
    assert "fallbacks" not in first and "fallbacks" not in judged
    assert judged["model"] == load_eval_config().judge_model
    prompt = judged["messages"][-1]["content"]
    for part in ("What changed?", "Replace notes with usage guide", "Done.", "1. Is it right?"):
        assert part in prompt
    assert (record.agent_usage.input_tokens, record.judge_usage.output_tokens) == (22, 5)


def test_claude_gets_its_signature_and_all_results_back() -> None:
    agent = call_then_answer(use("recent_commits", 1), use("recent_commits", 2, limit=999))
    _, fake = run_one(agent, yes, "anthropic")
    asked, answers = fake.requests[1]["messages"][1:]
    assert asked["content"][0]["signature"] == "sig"
    assert [a["tool_use_id"] for a in answers["content"]] == ["call_1", "call_2"]
    assert [a["is_error"] for a in answers["content"]] == [False, True]
    assert fake.requests[2]["output_config"]["format"]["type"] == "json_schema"


def test_openai_gets_its_signature_and_all_results_back() -> None:
    agent = call_then_answer(use("recent_commits", 1), use("recent_commits", 2, limit=999))
    _, fake = run_one(agent, yes, "openai")
    asked, *answers = fake.requests[1]["messages"][-3:]
    assert asked["tool_calls"][0]["extra_content"] == {"google": {"thought_signature": "sig"}}
    assert [(a["role"], a["tool_call_id"]) for a in answers] == [
        ("tool", "call_1"),
        ("tool", "call_2"),
    ]
    schema = fake.requests[2]["response_format"]["json_schema"]
    assert schema["strict"] and "verdicts" in schema["schema"]["properties"]


def test_tool_schemas_are_passed_unchanged(wire: str) -> None:
    _, fake = run_one(say("Hi."), yes, wire)
    tools = fake.requests[0]["tools"]
    if wire == "openai":
        tools = [{**t["function"], "input_schema": t["function"]["parameters"]} for t in tools]
    schemas = {tool["name"]: tool["input_schema"] for tool in tools}
    assert list(schemas) == ["recent_commits", "diff_stats", "find_todos"]
    # Keywords that a translation would be most likely to drop.
    assert schemas["find_todos"]["additionalProperties"] is False
    assert schemas["find_todos"]["properties"]["markers"]["uniqueItems"] is True
    assert schemas["recent_commits"]["properties"]["path"]["anyOf"][1] == {"type": "null"}


def test_tool_calls_count_even_when_the_server_says_stop() -> None:
    def agent(count: int) -> Answer:
        return Answer("Done.") if count > 1 else Answer(uses=[use("recent_commits")], stop="stop")

    record, _ = run_one(agent, yes, "openai")
    assert record.status == "pass" and len(record.transcript.calls) == 1


def test_a_judge_no_fails_the_run(wire: str) -> None:
    record, _ = run_one(say("Hi."), lambda _: verdicts(False), wire)
    assert record.status == "fail"
    assert record.checks[0].detail == "Because."


def test_the_judge_cannot_overrule_an_exact_check(wire: str) -> None:
    case = {"id": "a", "covers": "x", "task": "t", "rubric": ["q"], "expect": {"tools": ["x"]}}
    record, _ = run_one(say("Hi."), yes, wire, cases=[case])
    assert [check.status for check in record.checks] == ["fail", "pass"]
    assert record.status == "fail"


REFUSED = {"anthropic": "refusal", "openai": "content_filter"}
CUT_OFF = {"anthropic": "max_tokens", "openai": "length"}
ERRORS: dict[str, Callable[[str], tuple[Script, Script, str]]] = {
    "agent refuses": lambda w: (say("", stop=REFUSED[w]), yes, REFUSED[w]),
    "agent cut off": lambda w: (say("x", stop=CUT_OFF[w]), yes, CUT_OFF[w]),
    "agent never stops": lambda w: (
        lambda _: Answer(uses=[use("recent_commits")]),
        yes,
        "no answer in",
    ),
    "other model": lambda w: (say("x", model="other"), yes, "other replied"),
    "other judge": lambda w: (say("x"), lambda _: verdicts(True, model="other"), "other replied"),
    "judge refuses": lambda w: (say("x"), say("", stop=REFUSED[w]), "no verdict"),
    "judge cut off": lambda w: (say("x"), say('{"ver', stop=CUT_OFF[w]), "no verdict"),
    "judge breaks the schema": lambda w: (say("x"), say("{}"), "ValidationError"),
    "judge skips one": lambda w: (say("x"), lambda _: verdicts(), "exactly once"),
    "judge adds one": lambda w: (say("x"), lambda _: verdicts(True, True), "exactly once"),
}


@pytest.mark.parametrize("name", ERRORS)
def test_a_run_that_cannot_be_scored_is_an_error(name: str, wire: str) -> None:
    agent, judge, message = ERRORS[name](wire)
    record, _ = run_one(agent, judge, wire, make_config(max_turns=2))
    assert record.status == "error"
    assert message in record.error


def test_a_server_that_does_not_start_is_an_error(wire: str) -> None:
    target = {"demo": SuiteTarget(server=("false",))}
    record, fake = run_one(say("x"), yes, wire, make_config(suites=target))
    assert record.status == "error"
    assert not fake.requests


def test_a_slow_run_times_out(wire: str) -> None:
    record, _ = run_one(say("x"), yes, wire, make_config(run_timeout_s=0.01))
    assert "TimeoutError" in record.error


def openai_client(handle: Callable[[httpx2.Request], httpx2.Response]) -> AsyncOpenAI:
    http = httpx2.AsyncClient(transport=httpx2.MockTransport(handle))
    return AsyncOpenAI(
        api_key="test", base_url="http://model.test/v1/", http_client=http, max_retries=0
    )


@pytest.mark.parametrize("arguments", ["{not json", "[1]"])
def test_unreadable_tool_arguments_are_an_error(arguments: str) -> None:
    def handle(request: httpx2.Request) -> httpx2.Response:
        reply = openai_reply(json.loads(request.content), Answer(uses=[use("x")]))
        call = reply["choices"][0]["message"]["tool_calls"][0]
        call["function"]["arguments"] = arguments
        return httpx2.Response(200, json=reply)

    provider = OpenAIProvider(openai_client(handle), "m", "medium")
    with pytest.raises(RunError, match="not a JSON object"):
        asyncio.run(provider.ask("", ["x"]))


# The local judge


@pytest.fixture
def gguf(tmp_path: Path) -> Path:
    path = tmp_path / "judge-Q4.gguf"
    path.write_bytes(b"weights")
    return path


def pin_for(path: Path) -> GgufPin:
    digest = hashlib.sha256(path.read_bytes()).hexdigest()
    return GgufPin(file=path.name, quantization="Q4", sha256=digest)


def judged_by(pin: GgufPin, props: httpx2.Response) -> tuple[RunRecord, FakeModels, list[str]]:
    """One run on a judge whose server reports `props`."""
    asked: list[str] = []

    def handle(request: httpx2.Request) -> httpx2.Response:
        asked.append(request.url.path)
        return props if request.url.path == "/props" else fake.handle(request)

    config, suite = make_config(), make_suite()
    fake = FakeModels(config, say("x"), yes, "openai")
    judge = OpenAIProvider(openai_client(handle), config.judge_model, "medium", pin)
    runner = SuiteRunner(fake.provider(config.agent_model), judge, config, suite, RECIPE)
    return asyncio.run(runner.run_all(suite.cases))[0], fake, asked


def test_the_pinned_model_file_may_score(gguf: Path) -> None:
    props = httpx2.Response(200, json={"model_path": str(gguf)})
    record, _, asked = judged_by(pin_for(gguf), props)
    assert (record.status, record.error) == ("pass", "")
    assert asked == ["/props", "/v1/chat/completions"]


def test_a_changed_model_file_is_an_error(gguf: Path) -> None:
    pin = pin_for(gguf)
    gguf.write_bytes(b"other weights")
    record, fake, _ = judged_by(pin, httpx2.Response(200, json={"model_path": str(gguf)}))
    assert record.status == "error" and "SHA-256" in record.error
    assert not fake.requests  # Nothing was spent on the agent.


@pytest.mark.parametrize(
    ("status", "props", "message"),
    [
        (200, {"model_path": "C:\\models\\other.gguf"}, "serves other.gguf, not"),
        (200, {"model_path": "/models/other.gguf"}, "serves other.gguf, not"),
        (200, {"model_path": "judge-Q4.gguf"}, "full path"),
        (200, {}, "an unknown model"),
        (503, {"error": {"message": "Loading model"}}, "Loading model"),
    ],
)
def test_a_server_with_another_model_is_an_error(
    gguf: Path, status: int, props: Body, message: str
) -> None:
    record, fake, _ = judged_by(pin_for(gguf), httpx2.Response(status, json=props))
    assert record.status == "error" and message in record.error
    assert not fake.requests


# The config


def test_the_judge_is_a_pinned_file() -> None:
    config = load_eval_config()
    pin = config.models[config.judge_model].gguf
    assert pin and pin.file == f"{config.judge_model}.gguf"


@pytest.mark.parametrize(
    "changes",
    [
        {"file": "folder/judge-Q4.gguf"},
        {"file": "judge-Q8.gguf"},
        {"sha256": "abc"},
    ],
)
def test_a_bad_pin_is_refused(changes: Body) -> None:
    pin = {"file": "judge-Q4.gguf", "quantization": "Q4", "sha256": "0" * 64}
    assert GgufPin.model_validate(pin)
    with pytest.raises(ValidationError):
        GgufPin.model_validate({**pin, **changes})


def test_a_pinned_file_needs_a_local_server() -> None:
    pin = GgufPin(file="judge-Q4.gguf", quantization="Q4", sha256="0" * 64)
    with pytest.raises(ValidationError, match="local"):
        ModelSource(provider="anthropic", base_url="https://api.anthropic.com", gguf=pin)


def test_a_model_without_an_entry_is_refused() -> None:
    config = load_eval_config().model_dump()
    with pytest.raises(ValidationError, match="no entry in models for m"):
        EvalConfig.model_validate({**config, "agent_model": "m"})


def connected(model: str) -> Provider:
    async def go() -> Provider:
        async with connect(load_eval_config(), model, "high") as provider:
            return provider

    return asyncio.run(go())


def test_each_model_gets_its_own_provider_and_key(monkeypatch: pytest.MonkeyPatch) -> None:
    config = load_eval_config()
    for name in ("ANTHROPIC_API_KEY", "GEMINI_API_KEY", "OPENAI_API_KEY"):
        monkeypatch.setenv(name, name.lower())
    kinds = {"anthropic": ClaudeProvider, "openai": OpenAIProvider}
    for model, source in config.models.items():
        provider = connected(model)
        assert isinstance(provider, ClaudeProvider | OpenAIProvider)
        assert isinstance(provider, kinds[source.provider])
        assert str(provider.client.base_url).rstrip("/") == source.base_url.rstrip("/")
        assert provider.client.api_key == (source.api_key_env or "not-needed").lower()


def test_a_missing_key_is_named(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    with pytest.raises(ValueError, match="set ANTHROPIC_API_KEY"):
        connected("claude-opus-5-6")


# Skills


@pytest.fixture
def skill_folder(tmp_path: Path) -> Path:
    folder = tmp_path / "demo-skill"
    folder.mkdir()
    body = "---\nname: demo-skill\ndescription: Use when asked what changed.\n---\nBODY\n"
    (folder / "SKILL.md").write_text(body, encoding="utf-8")
    (tmp_path / "secret.txt").write_text("secret", encoding="utf-8")
    return folder


def test_a_skill_is_offered_and_loaded_on_demand(skill_folder: Path, wire: str) -> None:
    config = make_config(suites={"demo": SuiteTarget(server=SERVER, skill=skill_folder)})
    agent = call_then_answer(use(LOAD_SKILL, skill="demo-skill"))
    record, fake = run_one(agent, yes, wire, config, target="skill")
    assert record.status == "pass" and record.transcript.skill_loaded
    assert "BODY" in record.transcript.calls[0].result
    first = fake.requests[0]
    system = first["system"] if wire == "anthropic" else first["messages"][0]["content"]
    assert "Use when asked what changed." in system
    assert "BODY" not in system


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
    options = ["repo-insights", "--case", case, "--agent-model", "claude-opus-5-6", "--out"]
    assert cli.main([*options, str(tmp_path / "out")]) == 0
    assert played == ["claude-opus-5-6", load_eval_config().judge_model, case]
    assert "1 of 1 cases passed" in capsys.readouterr().out
    assert cli.main([*options, str(tmp_path / "out")]) == 2
    assert cli.main(["repo-insights", "--case", "nope"]) == 2
    assert "no such case: nope" in capsys.readouterr().err
