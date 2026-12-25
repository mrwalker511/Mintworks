"""Eval settings, read from [tool.mintworks.evals] in pyproject.toml."""

from __future__ import annotations

import tomllib
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from harness.config import REPO_ROOT

Effort = Literal["low", "medium", "high", "xhigh", "max"]


class SuiteTarget(BaseModel):
    """What a suite tests: the command that starts the server, and the skill if there is one."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    server: tuple[str, ...] = Field(min_length=1)
    skill: Path | None = None


class EvalConfig(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    judge_model: str
    judge_effort: Effort
    agent_model: str
    agent_effort: Effort
    max_turns: int = Field(ge=1)
    run_timeout_s: float = Field(gt=0)
    concurrency: int = Field(ge=1)
    suites: dict[str, SuiteTarget]


def load_eval_config(pyproject: Path = REPO_ROOT / "pyproject.toml") -> EvalConfig:
    with pyproject.open("rb") as handle:
        return EvalConfig.model_validate(tomllib.load(handle)["tool"]["mintworks"]["evals"])
