"""Hint presets. Every tool sets all four hints explicitly by using one of these."""

from __future__ import annotations

from mcp.types import ToolAnnotations

# Hints inform clients; they enforce nothing. Real limits live in the tool code.
READ_ONLY = ToolAnnotations(
    read_only_hint=True,
    destructive_hint=False,
    idempotent_hint=True,
    open_world_hint=False,
)
