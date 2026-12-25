"""Each server project from outside: real transports, the harness and the conformance suite.

Their own tests are in each project's tests folder and run with `make servers`.
"""

from __future__ import annotations

import asyncio
import os
import subprocess
import sys
import tomllib
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import pytest
from mcp import Client, MCPError, StdioServerParameters
from mcp.types import UNSUPPORTED_PROTOCOL_VERSION, CallToolResult, Tool

from harness.annotations import check_annotations, check_read_only_no_writes
from harness.config import HarnessConfig
from harness.official import run_official
from harness.protocol import list_tools, load_probes, run_protocol_checks
from harness.server_proc import running_server

REPO = Path(__file__).parent.parent
Target = StdioServerParameters | str


@dataclass(frozen=True)
class Project:
    folder: Path
    module: str
    tools: tuple[str, ...]

    @property
    def source(self) -> Path:
        return self.folder / "src"

    def make_root(self, parent: Path) -> Path:
        """The folder to serve: built by the project's own script, or its static fixture."""
        script = self.folder / "tests" / "fixture_repo.py"
        if not script.exists():
            return self.folder / "tests" / "fixture"
        root = parent / "repo"
        subprocess.run([sys.executable, str(script), str(root)], check=True)
        return root


PROJECTS = [
    Project(REPO / "templates" / "server", "example_server", ("count_words",)),
    Project(
        REPO / "src" / "repo-insights",
        "repo_insights",
        ("recent_commits", "diff_stats", "find_todos"),
    ),
]


@dataclass(frozen=True)
class Served:
    project: Project
    root: Path
    url: str
    stdio: StdioServerParameters

    @property
    def probes(self) -> dict[str, list[dict[str, Any]]]:
        return load_probes(self.project.folder / "tests" / "probes.json")


@pytest.fixture(scope="module", params=PROJECTS, ids=lambda project: project.module)
def served(
    request: pytest.FixtureRequest,
    config: HarnessConfig,
    tmp_path_factory: pytest.TempPathFactory,
) -> Iterator[Served]:
    project: Project = request.param
    root = project.make_root(tmp_path_factory.mktemp(project.module))
    args = ["-m", project.module, "--root", str(root)]
    env = {**os.environ, "PYTHONPATH": str(project.source)}
    stdio = StdioServerParameters(command=sys.executable, args=args, env=env)
    http = f"env PYTHONPATH={project.source} {sys.executable} {' '.join(args)} --http"
    with running_server(f"{http} --port {{port}}", config.spec_version) as url:
        yield Served(project, root, url, stdio)


@pytest.fixture(params=["stdio", "http"])
def target(request: pytest.FixtureRequest, served: Served) -> Target:
    return served.url if request.param == "http" else served.stdio


async def _list_and_call(
    target: Target, probes: dict[str, list[dict[str, Any]]]
) -> tuple[str, list[Tool], list[CallToolResult]]:
    async with Client(target) as client:
        tools = (await client.list_tools()).tools
        results = [await client.call_tool(name, args[0]) for name, args in probes.items()]
        return client.protocol_version, tools, results


async def _connect_legacy(target: Target) -> None:
    async with Client(target, mode="legacy"):
        pass


def test_sdk_client_connects_lists_and_calls_every_tool(
    target: Target, served: Served, config: HarnessConfig
) -> None:
    version, tools, results = asyncio.run(_list_and_call(target, served.probes))
    assert version == config.spec_version
    assert tuple(tool.name for tool in tools) == served.project.tools == tuple(served.probes)
    assert all(result.structured_content and not result.is_error for result in results)


def test_legacy_handshake_is_refused(target: Target) -> None:
    # The client's task groups wrap the server's error.
    with pytest.raises(ExceptionGroup) as caught:
        asyncio.run(_connect_legacy(target))
    error: BaseException = caught.value
    while isinstance(error, BaseExceptionGroup):
        error = error.exceptions[0]
    assert isinstance(error, MCPError)
    assert error.code == UNSUPPORTED_PROTOCOL_VERSION


def test_harness_checks_pass(served: Served, config: HarnessConfig) -> None:
    version = config.spec_version
    tools = list_tools(served.url, version)
    results = run_protocol_checks(served.url, version, served.probes)
    results += check_annotations(tools, config.required_annotation_hints)
    results += check_read_only_no_writes(served.url, version, tools, served.probes, [served.root])
    assert [result for result in results if result.failed] == []


def test_official_conformance_passes(served: Served, config: HarnessConfig) -> None:
    assert [result for result in run_official(served.url, config) if result.failed] == []


@pytest.mark.parametrize("project", PROJECTS, ids=lambda project: project.module)
def test_project_pins_agree_with_the_repo(project: Project) -> None:
    settings = tomllib.loads((project.folder / "pyproject.toml").read_text(encoding="utf-8"))
    pins = {*settings["project"]["dependencies"], *settings["dependency-groups"]["dev"]}
    repo_pins = set((REPO / "requirements-dev.txt").read_text(encoding="utf-8").splitlines())
    assert pins <= repo_pins
