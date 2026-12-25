"""Decide which tools the server offers. Fails closed: read-only tools only, by default."""

from __future__ import annotations

from collections.abc import Callable, Iterable, Sequence
from dataclasses import dataclass
from typing import Any

from mcp.server.mcpserver.tools import Tool
from mcp.types import ToolAnnotations
from pydantic import ConfigDict


@dataclass(frozen=True)
class ToolSpec:
    function: Callable[..., Any]
    title: str
    annotations: ToolAnnotations

    @property
    def name(self) -> str:
        return self.function.__name__


def select_tools(specs: Sequence[ToolSpec], write_allow_list: Iterable[str]) -> list[Tool]:
    """Keep tools that declare themselves read-only, plus any the operator allow-listed."""
    allowed = frozenset(write_allow_list)
    unknown = allowed - {spec.name for spec in specs}
    if unknown:
        raise ValueError(f"write_allow_list names unknown tools: {', '.join(sorted(unknown))}")
    return [
        _strict_tool(spec)
        for spec in specs
        if spec.annotations.read_only_hint is True or spec.name in allowed
    ]


def _strict_tool(spec: ToolSpec) -> Tool:
    """Build the SDK tool so that it refuses unknown arguments; the SDK would ignore them."""
    tool = Tool.from_function(spec.function, title=spec.title, annotations=spec.annotations)
    base = tool.fn_metadata.arg_model
    tool.fn_metadata.arg_model = type(
        base.__name__, (base,), {"model_config": ConfigDict(extra="forbid")}
    )
    tool.parameters["additionalProperties"] = False
    return tool
