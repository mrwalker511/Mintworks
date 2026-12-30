"""Check that a local llama-server serves exactly the pinned GGUF file."""

from __future__ import annotations

import asyncio
import hashlib
from pathlib import Path, PureWindowsPath

from openai import APIError, AsyncOpenAI

from harness.evals.config import GgufPin
from harness.evals.model import RunError


async def check_served(client: AsyncOpenAI, pin: GgufPin) -> None:
    """The name is a quick, clear check. The hash proves the content, so it must be readable."""
    served = await _model_path(client)
    # Windows rules split on both kinds of slash.
    name = PureWindowsPath(served).name
    if name != pin.file:
        raise RunError(f"llama-server serves {name or 'an unknown model'}, not {pin.file}")
    path = Path(served)
    if not path.is_absolute() or not path.is_file():
        raise RunError(f"cannot read {served} to check it; start llama-server with a full path")
    found = await asyncio.to_thread(_sha256, path)
    if found != pin.sha256:
        raise RunError(f"{name} has SHA-256 {found}, not the pinned {pin.sha256}")


async def _model_path(client: AsyncOpenAI) -> str:
    url = str(client.base_url.join("/props"))
    try:
        props = await client.get(url, cast_to=object)
    except APIError as exc:
        raise RunError(f"no llama-server model at {url}: {exc}") from exc
    return str(props.get("model_path", "")) if isinstance(props, dict) else ""


def _sha256(path: Path) -> str:
    with path.open("rb") as handle:
        return hashlib.file_digest(handle, "sha256").hexdigest()
