"""Any OpenAI-compatible chat-completions endpoint, such as the Gemini API or llama-server."""

from __future__ import annotations

import json
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any, cast

from mcp.types import Tool
from openai import AsyncOpenAI, omit
from openai.types.chat import (
    ChatCompletion,
    ChatCompletionFunctionToolParam,
    ChatCompletionMessage,
    ChatCompletionMessageParam,
)
from openai.types.shared_params import ResponseFormatJSONSchema
from pydantic import BaseModel

from harness.evals.config import Effort, GgufPin
from harness.evals.llama import check_served
from harness.evals.model import (
    ANSWER,
    MAX_TOKENS,
    TOOLS,
    Reply,
    RunError,
    ToolUse,
    Turn,
    Usage,
)


@dataclass(frozen=True)
class OpenAIProvider:
    client: AsyncOpenAI
    model: str
    effort: Effort
    gguf: GgufPin | None = None

    async def check_ready(self) -> None:
        """A local server answers with whatever file it loaded, so check a pinned file first."""
        if self.gguf:
            await check_served(self.client, self.gguf)

    async def ask(
        self,
        system: str,
        history: Sequence[Turn],
        tools: Sequence[Tool] = (),
        schema: type[BaseModel] | None = None,
    ) -> Reply:
        first: list[ChatCompletionMessageParam] = (
            [{"role": "system", "content": system}] if system else []
        )
        completion = await self.client.chat.completions.create(
            model=self.model,
            max_tokens=MAX_TOKENS,
            reasoning_effort=self.effort,
            messages=first + [message for turn in history for message in _to_messages(turn)],
            tools=[_to_tool(tool) for tool in tools] or omit,
            response_format=_to_format(schema) if schema else omit,
        )
        return _to_reply(completion)


def _to_tool(tool: Tool) -> ChatCompletionFunctionToolParam:
    """The input schema goes out unchanged."""
    return {
        "type": "function",
        "function": {
            "name": tool.name,
            "description": tool.description or "",
            "parameters": tool.input_schema,
        },
    }


def _to_format(schema: type[BaseModel]) -> ResponseFormatJSONSchema:
    return {
        "type": "json_schema",
        "json_schema": {
            "name": schema.__name__,
            "strict": True,
            "schema": schema.model_json_schema(),
        },
    }


def _to_messages(turn: Turn) -> list[ChatCompletionMessageParam]:
    if isinstance(turn, str):
        return [{"role": "user", "content": turn}]
    if isinstance(turn, Reply):
        return [cast(ChatCompletionMessageParam, turn.raw)]
    return [{"role": "tool", "tool_call_id": r.id, "content": r.text} for r in turn]


def _to_reply(completion: ChatCompletion) -> Reply:
    if not completion.choices:
        raise RunError("the reply has no choices")
    choice = completion.choices[0]
    uses = _tool_uses(choice.message)
    return Reply(
        model=completion.model,
        stop=_stop(choice.finish_reason, choice.message, uses),
        text=choice.message.content or "",
        # Gemini puts a thought signature in each tool call and rejects a history without it.
        raw=choice.message.model_dump(exclude_none=True),
        tool_uses=uses,
        usage=_usage(completion),
    )


def _stop(reason: str, message: ChatCompletionMessage, uses: list[ToolUse]) -> str:
    """Some servers say "stop" when they mean "tool_calls", so the calls themselves decide."""
    if message.refusal:
        return "refusal"
    if reason not in ("stop", "tool_calls"):
        return reason
    if uses:
        return TOOLS
    return ANSWER if reason == "stop" else reason


def _tool_uses(message: ChatCompletionMessage) -> list[ToolUse]:
    return [
        ToolUse(call.id, call.function.name, _arguments(call.function.arguments))
        for call in message.tool_calls or []
        if call.type == "function"
    ]


def _arguments(text: str) -> dict[str, Any]:
    try:
        arguments = json.loads(text or "{}")
    except ValueError:
        arguments = None
    if not isinstance(arguments, dict):
        raise RunError(f"tool arguments are not a JSON object: {text!r}")
    return arguments


def _usage(completion: ChatCompletion) -> Usage:
    """Total minus prompt, because Gemini leaves thinking out of its completion count."""
    used = completion.usage
    if used is None:
        return Usage()
    return Usage(used.prompt_tokens, used.total_tokens - used.prompt_tokens)
