"""Shared fixtures: start the throwaway fixture server in each variant."""

from __future__ import annotations

import sys
from collections.abc import Callable, Iterator
from contextlib import AbstractContextManager
from dataclasses import dataclass
from pathlib import Path

import pytest

from harness.config import HarnessConfig, load_config
from harness.protocol import Probes
from harness.server_proc import running_server

FIXTURE = Path(__file__).parent / "fixture_server.py"
PROBES: Probes = {
    "add": [{"a": 1, "b": 2}],
    "read_note": [{"name": "hello"}],
    "save_note": [{"name": "scratch", "text": "x"}],
    "peek": [{"name": "hello"}],
    "half_annotated": [{}],
}


@dataclass(frozen=True)
class Served:
    url: str
    data_dir: Path


@pytest.fixture(scope="session")
def config() -> HarnessConfig:
    return load_config()


def _serve(variant: str, data_dir: Path, version: str) -> AbstractContextManager[str]:
    command = (
        f"{sys.executable} {FIXTURE} --port {{port}} --data-dir {data_dir} --variant {variant}"
    )
    return running_server(command, version)


@pytest.fixture(scope="session")
def serve_variant(
    tmp_path_factory: pytest.TempPathFactory, config: HarnessConfig
) -> Iterator[Callable[[str], Served]]:
    stack: list[AbstractContextManager[str]] = []

    def start(variant: str) -> Served:
        data_dir = tmp_path_factory.mktemp(f"data-{variant}")
        (data_dir / "hello.txt").write_text("hi", encoding="utf-8")
        manager = _serve(variant, data_dir, config.spec_version)
        stack.append(manager)
        return Served(manager.__enter__(), data_dir)

    yield start
    for manager in reversed(stack):
        manager.__exit__(None, None, None)


@pytest.fixture(scope="session")
def good(serve_variant: Callable[[str], Served]) -> Served:
    return serve_variant("good")


@pytest.fixture(scope="session")
def missing_hints(serve_variant: Callable[[str], Served]) -> Served:
    return serve_variant("missing-hints")


@pytest.fixture(scope="session")
def liar(serve_variant: Callable[[str], Served]) -> Served:
    return serve_variant("liar")
