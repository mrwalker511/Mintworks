"""Eval settings, read from [tool.mintworks.evals] in pyproject.toml."""

from __future__ import annotations

import tomllib
from pathlib import Path
from typing import Literal, Self

from pydantic import BaseModel, ConfigDict, Field, model_validator

from harness.config import REPO_ROOT

Effort = Literal["low", "medium", "high", "xhigh", "max"]


class GgufPin(BaseModel):
    """The one model file a local server may serve."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    file: str = Field(pattern=r"^[^/\\]+\.gguf$")
    quantization: str = Field(min_length=1)
    sha256: str = Field(pattern=r"^[0-9a-f]{64}$")

    @model_validator(mode="after")
    def _file_names_quantization(self) -> Self:
        if self.quantization not in self.file:
            raise ValueError(f"{self.file} is not a {self.quantization} file")
        return self


class ModelSource(BaseModel):
    """Where a model runs. The API key is read from the environment, never from this file."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    provider: Literal["anthropic", "openai"]
    base_url: str = Field(pattern=r"^https?://")
    api_key_env: str | None = None
    gguf: GgufPin | None = None

    @model_validator(mode="after")
    def _gguf_needs_llama_server(self) -> Self:
        if self.gguf and self.provider != "openai":
            raise ValueError("gguf is for a local OpenAI-compatible server only")
        return self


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
    models: dict[str, ModelSource]
    suites: dict[str, SuiteTarget]

    @model_validator(mode="after")
    def _models_are_listed(self) -> Self:
        missing = {self.judge_model, self.agent_model} - set(self.models)
        if missing:
            raise ValueError(f"no entry in models for {', '.join(sorted(missing))}")
        return self


def load_eval_config(pyproject: Path = REPO_ROOT / "pyproject.toml") -> EvalConfig:
    with pyproject.open("rb") as handle:
        return EvalConfig.model_validate(tomllib.load(handle)["tool"]["mintworks"]["evals"])
