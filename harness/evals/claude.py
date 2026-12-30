"""The Claude API."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

from anthropic import AsyncAnthropic, omit, transform_schema
from anthropic.types import (
    Message,
    MessageParam,
    OutputConfigParam,
    ToolParam,
    ToolResultBlockParam,
)
from mcp.types import Tool
from pydantic import BaseModel

from harness.evals.config import Effort
from harness.evals.model import ANSWER, MAX_TOKENS, TOOLS, Reply, ToolResult, ToolUse, Turn, Usage

STOPS = {"end_turn": ANSWER, "tool_use": TOOLS}


@dataclass(frozen=True)
class ClaudeProvider:
    client: AsyncAnthropic
    model: str
    effort: Effort

    async def check_ready(self) -> None:
        """Nothing to check: every reply names the model that wrote it."""

    async def ask(
        self,
        system: str,
        history: Sequence[Turn],
        tools: Sequence[Tool] = (),
        schema: type[BaseModel] | None = None,
    ) -> Reply:
        """No fallback model is set, so a refusal cannot be answered by another model."""
        output: OutputConfigParam = {"effort": self.effort}
        if schema:
            output["format"] = {"type": "json_schema", "schema": transform_schema(schema)}
        message = await self.client.messages.create(
            model=self.model,
            max_tokens=MAX_TOKENS,
            output_config=output,
            system=system or omit,
            tools=[_to_tool(tool) for tool in tools] or omit,
            messages=[_to_message(turn) for turn in history],
        )
        return _to_reply(message)


def _to_tool(tool: Tool) -> ToolParam:
    return {
        "name": tool.name,
        "description": tool.description or "",
        "input_schema": tool.input_schema,
    }


def _to_message(turn: Turn) -> MessageParam:
    if isinstance(turn, str):
        return {"role": "user", "content": turn}
    if isinstance(turn, Reply):
        return {"role": "assistant", "content": turn.raw}
    return {"role": "user", "content": [_to_result(result) for result in turn]}


def _to_result(result: ToolResult) -> ToolResultBlockParam:
    return {
        "type": "tool_result",
        "tool_use_id": result.id,
        "content": result.text,
        "is_error": result.is_error,
    }


def _to_reply(message: Message) -> Reply:
    used = message.usage
    cached = (used.cache_creation_input_tokens or 0) + (used.cache_read_input_tokens or 0)
    blocks = message.content
    return Reply(
        model=message.model,
        stop=STOPS.get(message.stop_reason or "", str(message.stop_reason)),
        text="\n".join(block.text for block in blocks if block.type == "text"),
        raw=blocks,
        tool_uses=[ToolUse(b.id, b.name, dict(b.input)) for b in blocks if b.type == "tool_use"],
        usage=Usage(used.input_tokens + cached, used.output_tokens),
    )
