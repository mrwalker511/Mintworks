"""Shared handling of Claude API replies."""

from __future__ import annotations

from dataclasses import dataclass

from anthropic.types import Message

MAX_TOKENS = 16_000


class RunError(Exception):
    """The run could not be scored. This is never counted as a wrong answer."""


@dataclass
class Usage:
    input_tokens: int = 0
    output_tokens: int = 0

    def add(self, reply: Message) -> None:
        used = reply.usage
        cached = (used.cache_creation_input_tokens or 0) + (used.cache_read_input_tokens or 0)
        self.input_tokens += used.input_tokens + cached
        self.output_tokens += used.output_tokens


def require_model(reply: Message, wanted: str) -> None:
    """A score from another model than the one asked for measures nothing."""
    if reply.model != wanted:
        raise RunError(f"asked for {wanted} but {reply.model} replied")


def text_of(reply: Message) -> str:
    return "\n".join(block.text for block in reply.content if block.type == "text")
