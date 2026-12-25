"""The case format of evals/cases/README.md. Unknown keys are errors, so typos show."""

from __future__ import annotations

from pathlib import Path
from typing import Annotated, Any, Literal, Self

import yaml
from pydantic import BaseModel, ConfigDict, Field, model_validator

Slug = Annotated[str, Field(pattern=r"^[a-z0-9]+(-[a-z0-9]+)*$")]
Text = Annotated[str, Field(min_length=1)]


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)


class Expect(Strict):
    tools: list[Text] = []
    args: dict[str, dict[str, Any]] = {}
    no_tools: bool = False
    should_trigger: bool | None = None

    @model_validator(mode="after")
    def _no_contradiction(self) -> Self:
        if self.no_tools and (self.tools or self.args):
            raise ValueError("no_tools cannot be combined with tools or args")
        return self


class Case(Strict):
    id: Slug
    covers: Text
    task: Text
    expect: Expect = Expect()
    rubric: list[Text] = Field(min_length=1)


class Suite(Strict):
    suite: Slug
    target: Literal["server", "skill"]
    fixture: Text | None = None
    runs: int = Field(ge=1)
    pass_runs: int = Field(ge=1)
    cases: list[Case] = Field(min_length=1)

    @model_validator(mode="after")
    def _consistent(self) -> Self:
        if self.pass_runs > self.runs:
            raise ValueError("pass_runs is larger than runs")
        ids = [case.id for case in self.cases]
        if len(set(ids)) != len(ids):
            raise ValueError("case ids must be unique")
        if self.target == "server" and any(
            case.expect.should_trigger is not None for case in self.cases
        ):
            raise ValueError("should_trigger is for skill suites only")
        return self


def load_yaml(path: Path) -> Any:
    return yaml.safe_load(path.read_text(encoding="utf-8"))


def load_suite(folder: Path) -> Suite:
    suite = Suite.model_validate(load_yaml(folder / "cases.yaml"))
    if suite.suite != folder.name:
        raise ValueError(f"suite is {suite.suite!r} but the folder is {folder.name!r}")
    return suite
