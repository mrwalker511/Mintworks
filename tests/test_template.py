"""The server template from outside: real transports, the harness and the conformance suite.

Its own tests are in templates/server/tests.
"""

from __future__ import annotations

import asyncio
import os
import sys
import tomllib
from collections.abc import Iterator
from pathlib import Path

import pytest
from mcp import Client, MCPError, StdioServerParameters
from mcp.types import UNSUPPORTED_PROTOCOL_VERSION, CallToolResult, Tool

from example_server.spec_version import SPEC_VERSION
from harness.annotations import check_annotations, check_read_only_no_writes
from harness.config import HarnessConfig
from harness.official import run_official
from harness.protocol import list_tools, load_probes, run_protocol_checks
from harness.server_proc import running_server

REPO = Path(__file__).parent.parent
TEMPLATE = REPO / "templates" / "server"
SOURCE = TEMPLATE / "src"
FIXTURE = TEMPLATE / "tests" / "fixture"
SERVER_ARGS = ["-m", "example_server", "--root", str(FIXTURE)]
Target = StdioServerParameters | str


@pytest.fixture(scope="module")
def http_url(config: HarnessConfig) -> Iterator[str]:
    server = f"{sys.executable} {' '.join(SERVER_ARGS)} --http --port {{port}}"
    with running_server(f"env PYTHONPATH={SOURCE} {server}", config.spec_version) as url:
        yield url


@pytest.fixture(params=["stdio", "http"])
def target(request: pytest.FixtureRequest, http_url: str) -> Target:
    if request.param == "http":
        return http_url
    env = {**os.environ, "PYTHONPATH": str(SOURCE)}
    return StdioServerParameters(command=sys.executable, args=SERVER_ARGS, env=env)


async def _list_and_call(target: Target) -> tuple[str, list[Tool], CallToolResult]:
    async with Client(target) as client:
        tools = (await client.list_tools()).tools
        result = await client.call_tool("count_words", {"path": "hello.txt"})
        return client.protocol_version, tools, result


async def _connect_legacy(target: Target) -> None:
    async with Client(target, mode="legacy"):
        pass


def test_sdk_client_connects_lists_and_calls(target: Target) -> None:
    version, tools, result = asyncio.run(_list_and_call(target))
    assert version == SPEC_VERSION
    assert [tool.name for tool in tools] == ["count_words"]
    assert result.structured_content == {"words": 3, "characters": 15}


def test_legacy_handshake_is_refused(target: Target) -> None:
    # The client's task groups wrap the server's error.
    with pytest.raises(ExceptionGroup) as caught:
        asyncio.run(_connect_legacy(target))
    error: BaseException = caught.value
    while isinstance(error, BaseExceptionGroup):
        error = error.exceptions[0]
    assert isinstance(error, MCPError)
    assert error.code == UNSUPPORTED_PROTOCOL_VERSION


def test_harness_checks_pass(http_url: str, config: HarnessConfig) -> None:
    version = config.spec_version
    probes = load_probes(TEMPLATE / "tests" / "probes.json")
    tools = list_tools(http_url, version)
    results = run_protocol_checks(http_url, version, probes)
    results += check_annotations(tools, config.required_annotation_hints)
    results += check_read_only_no_writes(http_url, version, tools, probes, [FIXTURE])
    assert [result for result in results if result.failed] == []


def test_official_conformance_passes(http_url: str, config: HarnessConfig) -> None:
    assert [result for result in run_official(http_url, config) if result.failed] == []


def test_template_agrees_with_the_repo_on_versions(config: HarnessConfig) -> None:
    project = tomllib.loads((TEMPLATE / "pyproject.toml").read_text(encoding="utf-8"))
    pins = {*project["project"]["dependencies"], *project["dependency-groups"]["dev"]}
    repo_pins = set((REPO / "requirements-dev.txt").read_text(encoding="utf-8").splitlines())
    assert pins <= repo_pins
    assert config.spec_version == SPEC_VERSION
