"""What one run produced, and the exact checks (`expect`) that need no model."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from harness.evals.cases import Expect
from harness.results import CheckResult, failed, passed

LOAD_SKILL = "load_skill"


@dataclass(frozen=True)
class ToolCall:
    tool: str
    arguments: dict[str, Any]
    result: str
    is_error: bool


@dataclass
class Transcript:
    calls: list[ToolCall] = field(default_factory=list)
    answer: str = ""

    def server_calls(self, tool: str | None = None) -> list[ToolCall]:
        """Calls to the server under test. Loading a skill is not one of them."""
        return [c for c in self.calls if c.tool != LOAD_SKILL and tool in (None, c.tool)]

    @property
    def skill_loaded(self) -> bool:
        return any(c.tool == LOAD_SKILL and not c.is_error for c in self.calls)


def check_expect(expect: Expect, transcript: Transcript) -> list[CheckResult]:
    results = [_check_called(tool, transcript) for tool in expect.tools]
    results += [_check_args(tool, args, transcript) for tool, args in expect.args.items()]
    if expect.no_tools:
        results.append(_check_no_tools(transcript))
    if expect.should_trigger is not None:
        results.append(_check_trigger(expect.should_trigger, transcript))
    return results


def _check_called(tool: str, transcript: Transcript) -> CheckResult:
    name = f"calls {tool}"
    return passed(name) if transcript.server_calls(tool) else failed(name, "never called")


def _check_args(tool: str, wanted: dict[str, Any], transcript: Transcript) -> CheckResult:
    name = f"calls {tool} with {wanted}"
    used = [call.arguments for call in transcript.server_calls(tool)]
    if any(_has_args(arguments, wanted) for arguments in used):
        return passed(name)
    return failed(name, f"used {used}")


def _has_args(arguments: dict[str, Any], wanted: dict[str, Any]) -> bool:
    return all(key in arguments and _matches(arguments[key], v) for key, v in wanted.items())


def _matches(value: Any, wanted: Any) -> bool:
    if isinstance(wanted, list):
        return isinstance(value, list) and all(item in value for item in wanted)
    return bool(value == wanted)


def _check_no_tools(transcript: Transcript) -> CheckResult:
    used = [call.tool for call in transcript.server_calls()]
    return failed("calls no tool", f"called {used}") if used else passed("calls no tool")


def _check_trigger(wanted: bool, transcript: Transcript) -> CheckResult:
    name = "loads the skill" if wanted else "does not load the skill"
    if transcript.skill_loaded == wanted:
        return passed(name)
    return failed(name, "loaded" if transcript.skill_loaded else "not loaded")
