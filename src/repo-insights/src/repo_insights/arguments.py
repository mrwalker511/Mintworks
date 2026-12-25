"""Argument types shared by the tools. Bounds here are published in each tool's input schema."""

from __future__ import annotations

from typing import Annotated

from pydantic import Field

Ref = Annotated[str, Field(min_length=1, max_length=200, pattern="^[^-]")]
RepoPath = Annotated[str, Field(min_length=1, max_length=500, pattern="^[^-]")]
