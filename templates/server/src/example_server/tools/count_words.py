"""Example read-only tool: count the words and characters in a text file."""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path
from typing import Annotated

from pydantic import BaseModel, Field

from example_server.guards import read_text, resolve_in_root

MAX_FILE_BYTES = 1_000_000

RelativePath = Annotated[
    str,
    Field(
        min_length=1,
        max_length=500,
        description="Text file to count, relative to the root folder.",
    ),
]


class WordCount(BaseModel):
    words: int = Field(description="Number of whitespace-separated words.")
    characters: int = Field(description="Number of characters, including spaces and newlines.")


def make_count_words(root: Path) -> Callable[[str], WordCount]:
    """Bind the tool to the operator's root, so that no argument can name another folder."""

    def count_words(path: RelativePath) -> WordCount:
        """Count the words and characters in one text file under the root folder."""
        text = read_text(resolve_in_root(root, path), MAX_FILE_BYTES)
        return WordCount(words=len(text.split()), characters=len(text))

    return count_words
