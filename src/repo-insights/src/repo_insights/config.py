"""Operator configuration, fixed at launch. Annotation hints can never be set here."""

from __future__ import annotations

import tomllib
from pathlib import Path

from pydantic import BaseModel, ConfigDict


class ServerConfig(BaseModel):
    # Unknown keys are an error, so a typo or an attempt to set hints never passes silently.
    model_config = ConfigDict(extra="forbid", frozen=True)

    root: Path
    write_allow_list: frozenset[str] = frozenset()


def load_config(config_file: Path | None, root: Path | None) -> ServerConfig:
    """Read the config file, if any. A root given on the command line wins."""
    values: dict[str, object] = {}
    if config_file is not None:
        with config_file.open("rb") as handle:
            values = tomllib.load(handle)
    if root is not None:
        values["root"] = root
    if "root" not in values:
        raise ValueError("no root folder: pass --root or set root in the config file")
    config = ServerConfig.model_validate(values)
    resolved = config.root.expanduser().resolve()
    if not resolved.is_dir():
        raise ValueError(f"root is not a folder: {config.root}")
    return config.model_copy(update={"root": resolved})
