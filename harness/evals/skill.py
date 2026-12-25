"""Offer a skill to the agent the way clients do: name and description first, the body on demand."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml
from anthropic.types import ToolParam

from harness.evals.transcript import LOAD_SKILL, ToolCall


@dataclass(frozen=True)
class Skill:
    folder: Path
    name: str
    description: str

    @property
    def prompt(self) -> str:
        return (
            f"Skills hold instructions for some kinds of task. When a task matches a skill's "
            f"description, load it with {LOAD_SKILL} before you start.\n\n"
            f"- {self.name}: {self.description}"
        )

    @property
    def tool(self) -> ToolParam:
        return {
            "name": LOAD_SKILL,
            "description": "Load a skill's instructions, or one of the files they refer to.",
            "input_schema": {
                "type": "object",
                "properties": {
                    "skill": {"type": "string", "enum": [self.name]},
                    "file": {"type": "string", "description": "Default: SKILL.md"},
                },
                "required": ["skill"],
                "additionalProperties": False,
            },
        }

    def load(self, arguments: dict[str, Any]) -> ToolCall:
        root = self.folder.resolve()
        path = (root / str(arguments.get("file", "SKILL.md"))).resolve()
        found = arguments.get("skill") == self.name and path.is_relative_to(root) and path.is_file()
        result = path.read_text(encoding="utf-8") if found else "No such skill or file."
        return ToolCall(LOAD_SKILL, arguments, result, is_error=not found)


def read_skill(folder: Path) -> Skill:
    path = folder / "SKILL.md"
    parts = path.read_text(encoding="utf-8").split("---\n", 2)
    if len(parts) != 3 or parts[0]:
        raise ValueError(f"{path} does not start with frontmatter")
    fields = yaml.safe_load(parts[1])
    return Skill(folder, str(fields["name"]), str(fields["description"]))
