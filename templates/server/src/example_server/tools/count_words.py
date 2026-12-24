"""Example read-only tool: count the words and characters in a text."""

from __future__ import annotations

from typing import Annotated

from pydantic import BaseModel, Field

MAX_TEXT_LENGTH = 10_000


class WordCount(BaseModel):
    words: int = Field(description="Number of whitespace-separated words.")
    characters: int = Field(description="Number of characters, including spaces.")


def count_words(
    text: Annotated[str, Field(max_length=MAX_TEXT_LENGTH, description="The text to count.")],
) -> WordCount:
    """Count the words and characters in a text."""
    return WordCount(words=len(text.split()), characters=len(text))
