"""The agent under test: a model with one MCP server's tools, and a skill for skill suites."""

from __future__ import annotations

import json
from dataclasses import dataclass, field

from mcp import Client, MCPError
from mcp.types import CallToolResult, TextContent, Tool

from harness.evals.model import (
    ANSWER,
    TOOLS,
    Provider,
    Reply,
    RunError,
    ToolResult,
    ToolUse,
    Turn,
    Usage,
    require_model,
)
from harness.evals.skill import Skill
from harness.evals.transcript import LOAD_SKILL, ToolCall, Transcript


@dataclass
class Agent:
    provider: Provider
    server: Client
    max_turns: int
    skill: Skill | None = None
    usage: Usage = field(default_factory=Usage)

    async def run(self, task: str) -> Transcript:
        """Send the task as is, run the tools the model asks for, and stop at its final answer."""
        tools = await self._tools()
        transcript = Transcript()
        history: list[Turn] = [task]
        for _ in range(self.max_turns):
            reply = await self._ask(history, tools)
            if reply.stop == ANSWER:
                transcript.answer = reply.text
                return transcript
            if reply.stop != TOOLS:
                raise RunError(f"the agent stopped early: {reply.stop}")
            history += [reply, await self._answer(reply, transcript)]
        raise RunError(f"the agent gave no answer in {self.max_turns} turns")

    async def _ask(self, history: list[Turn], tools: list[Tool]) -> Reply:
        reply = await self.provider.ask(self._system(), history, tools)
        self.usage.add(reply.usage)
        require_model(reply, self.provider.model)
        return reply

    def _system(self) -> str:
        """Only what a real client adds: the server's own instructions and the skill list."""
        parts = [self.server.instructions, self.skill.prompt if self.skill else None]
        return "\n\n".join(part for part in parts if part)

    async def _tools(self) -> list[Tool]:
        listed = (await self.server.list_tools()).tools
        return [*listed, self.skill.tool] if self.skill else list(listed)

    async def _answer(self, reply: Reply, transcript: Transcript) -> list[ToolResult]:
        """Run every call in the reply and return all the results together."""
        results: list[ToolResult] = []
        for use in reply.tool_uses:
            call = await self._call(use)
            transcript.calls.append(call)
            results.append(ToolResult(use.id, call.result, call.is_error))
        return results

    async def _call(self, use: ToolUse) -> ToolCall:
        if self.skill and use.name == LOAD_SKILL:
            return self.skill.load(use.arguments)
        try:
            result = await self.server.call_tool(use.name, use.arguments)
        except MCPError as exc:
            return ToolCall(use.name, use.arguments, str(exc), is_error=True)
        return ToolCall(use.name, use.arguments, _result_text(result), bool(result.is_error))


def _result_text(result: CallToolResult) -> str:
    texts = [block.text for block in result.content if isinstance(block, TextContent)]
    return "\n".join(texts) or json.dumps(result.structured_content)
