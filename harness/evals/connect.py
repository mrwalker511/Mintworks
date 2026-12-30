"""Open the provider that the config names for a model."""

from __future__ import annotations

import os
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from anthropic import AsyncAnthropic
from openai import AsyncOpenAI

from harness.evals.claude import ClaudeProvider
from harness.evals.config import Effort, EvalConfig, ModelSource
from harness.evals.model import Provider
from harness.evals.openai_chat import OpenAIProvider


@asynccontextmanager
async def connect(config: EvalConfig, model: str, effort: Effort) -> AsyncIterator[Provider]:
    source = config.models[model]
    key = _api_key(source)
    if source.provider == "anthropic":
        async with AsyncAnthropic(api_key=key, base_url=source.base_url) as claude:
            yield ClaudeProvider(claude, model, effort)
    else:
        async with AsyncOpenAI(api_key=key, base_url=source.base_url) as client:
            yield OpenAIProvider(client, model, effort, source.gguf)


def _api_key(source: ModelSource) -> str:
    """Never let a client pick up another provider's key: say so when none is needed."""
    if source.api_key_env is None:
        return "not-needed"
    key = os.environ.get(source.api_key_env)
    if not key:
        raise ValueError(f"set {source.api_key_env} in the environment to use {source.base_url}")
    return key
