"""What the agent and the judge need from a model, whichever provider serves it."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, field
from typing import Any, Protocol

from mcp.types import Tool
from pydantic import BaseModel

MAX_TOKENS = 16_000
# The two normal ways a reply ends. Any other `Reply.stop` is the provider's own word for it.
ANSWER = "answer"
TOOLS = "tools"


class RunError(Exception):
    """The run could not be scored. This is never counted as a wrong answer."""


@dataclass
class Usage:
    input_tokens: int = 0
    output_tokens: int = 0

    def add(self, other: Usage) -> None:
        self.input_tokens += other.input_tokens
        self.output_tokens += other.output_tokens


@dataclass(frozen=True)
class ToolUse:
    id: str
    name: str
    arguments: dict[str, Any]


@dataclass(frozen=True)
class ToolResult:
    id: str
    text: str
    is_error: bool


@dataclass(frozen=True)
class Reply:
    """`raw` is the provider's own message. It goes back unchanged, with any signatures in it."""

    model: str
    stop: str
    text: str
    raw: Any
    tool_uses: list[ToolUse] = field(default_factory=list)
    usage: Usage = field(default_factory=Usage)


# The user's text, the model's reply, or the results of the tools it asked for.
Turn = str | Reply | list[ToolResult]


class Provider(Protocol):
    @property
    def model(self) -> str: ...

    async def check_ready(self) -> None:
        """Raise RunError when the model must not be used, before anything is spent."""

    async def ask(
        self,
        system: str,
        history: Sequence[Turn],
        tools: Sequence[Tool] = (),
        schema: type[BaseModel] | None = None,
    ) -> Reply:
        """One reply. With `schema`, its text is JSON that the provider holds to that schema."""


def require_model(reply: Reply, wanted: str) -> None:
    """A score from another model than the one asked for measures nothing."""
    if reply.model != wanted:
        raise RunError(f"asked for {wanted} but {reply.model} replied")
