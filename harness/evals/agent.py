"""The agent under test: Claude with one MCP server's tools, and a skill for skill suites."""

from __future__ import annotations

import json
from dataclasses import dataclass, field

from anthropic import AsyncAnthropic, omit
from anthropic.types import (
    Message,
    MessageParam,
    ToolParam,
    ToolResultBlockParam,
    ToolUseBlock,
)
from mcp import Client, MCPError
from mcp.types import CallToolResult, TextContent, Tool

from harness.evals.config import EvalConfig
from harness.evals.model import MAX_TOKENS, RunError, Usage, require_model, text_of
from harness.evals.skill import Skill
from harness.evals.transcript import LOAD_SKILL, ToolCall, Transcript


@dataclass
class Agent:
    claude: AsyncAnthropic
    server: Client
    config: EvalConfig
    skill: Skill | None = None
    usage: Usage = field(default_factory=Usage)

    async def run(self, task: str) -> Transcript:
        """Send the task as is, run the tools Claude asks for, and stop at its final answer."""
        tools = await self._tools()
        transcript = Transcript()
        messages: list[MessageParam] = [{"role": "user", "content": task}]
        for _ in range(self.config.max_turns):
            reply = await self._ask(messages, tools)
            if reply.stop_reason == "end_turn":
                transcript.answer = text_of(reply)
                return transcript
            if reply.stop_reason != "tool_use":
                raise RunError(f"the agent stopped early: {reply.stop_reason}")
            messages.append({"role": "assistant", "content": reply.content})
            messages.append({"role": "user", "content": await self._answer(reply, transcript)})
        raise RunError(f"the agent gave no answer in {self.config.max_turns} turns")

    async def _ask(self, messages: list[MessageParam], tools: list[ToolParam]) -> Message:
        """No fallback model is set, so a refusal cannot be answered by another model."""
        reply = await self.claude.messages.create(
            model=self.config.agent_model,
            max_tokens=MAX_TOKENS,
            output_config={"effort": self.config.agent_effort},
            system=self._system() or omit,
            tools=tools,
            messages=messages,
        )
        self.usage.add(reply)
        require_model(reply, self.config.agent_model)
        return reply

    def _system(self) -> str:
        """Only what a real client adds: the server's own instructions and the skill list."""
        parts = [self.server.instructions, self.skill.prompt if self.skill else None]
        return "\n\n".join(part for part in parts if part)

    async def _tools(self) -> list[ToolParam]:
        listed = (await self.server.list_tools()).tools
        return [_to_claude(tool) for tool in listed] + ([self.skill.tool] if self.skill else [])

    async def _answer(self, reply: Message, transcript: Transcript) -> list[ToolResultBlockParam]:
        """Run every call in the reply and return all the results together."""
        results: list[ToolResultBlockParam] = []
        for block in reply.content:
            if block.type == "tool_use":
                call = await self._call(block)
                transcript.calls.append(call)
                results.append(_to_result(block.id, call))
        return results

    async def _call(self, block: ToolUseBlock) -> ToolCall:
        arguments = dict(block.input)
        if self.skill and block.name == LOAD_SKILL:
            return self.skill.load(arguments)
        try:
            result = await self.server.call_tool(block.name, arguments)
        except MCPError as exc:
            return ToolCall(block.name, arguments, str(exc), is_error=True)
        return ToolCall(block.name, arguments, _result_text(result), bool(result.is_error))


def _to_claude(tool: Tool) -> ToolParam:
    return {
        "name": tool.name,
        "description": tool.description or "",
        "input_schema": tool.input_schema,
    }


def _to_result(tool_use_id: str, call: ToolCall) -> ToolResultBlockParam:
    return {
        "type": "tool_result",
        "tool_use_id": tool_use_id,
        "content": call.result,
        "is_error": call.is_error,
    }


def _result_text(result: CallToolResult) -> str:
    texts = [block.text for block in result.content if isinstance(block, TextContent)]
    return "\n".join(texts) or json.dumps(result.structured_content)
