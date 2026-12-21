"""Harness configuration, read from [tool.mintworks] in pyproject.toml."""

from __future__ import annotations

import tomllib
from dataclasses import dataclass
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent


@dataclass(frozen=True)
class HarnessConfig:
    spec_version: str
    required_annotation_hints: tuple[str, ...]
    conformance_package: str
    node_min_major: int
    conformance_scenarios: tuple[str, ...]
    conformance_baseline: Path


def load_config(pyproject: Path | None = None) -> HarnessConfig:
    path = pyproject or REPO_ROOT / "pyproject.toml"
    with path.open("rb") as handle:
        section = tomllib.load(handle)["tool"]["mintworks"]
    return HarnessConfig(
        spec_version=str(section["spec_version"]),
        required_annotation_hints=tuple(section["required_annotation_hints"]),
        conformance_package=str(section["conformance_package"]),
        node_min_major=int(section["node_min_major"]),
        conformance_scenarios=tuple(section["conformance_scenarios"]),
        conformance_baseline=path.parent / str(section["conformance_baseline"]),
    )
