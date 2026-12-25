"""The example server, driven by the official SDK client in memory, over stdio and over HTTP."""

from __future__ import annotations

import asyncio
import os
import sys
from collections.abc import Iterator
from pathlib import Path

import pytest
from mcp import Client, MCPError, StdioServerParameters
from mcp.server import MCPServer
from mcp.types import UNSUPPORTED_PROTOCOL_VERSION, CallToolResult, Tool

from example_server.__main__ import main
from example_server.server import build_server
from example_server.spec_version import SPEC_VERSION
from example_server.tools.count_words import MAX_TEXT_LENGTH
from harness.annotations import check_annotations, check_read_only_no_writes
from harness.config import HarnessConfig
from harness.official import run_official
from harness.protocol import Probes, list_tools, run_protocol_checks
from harness.server_proc import running_server

SOURCE = Path(__file__).parent.parent / "templates" / "server" / "src"
ARGS = {"text": "one two  three"}
PROBES: Probes = {"count_words": [ARGS]}
Target = MCPServer | StdioServerParameters | str


@pytest.fixture(scope="module")
def http_url(config: HarnessConfig) -> Iterator[str]:
    command = f"env PYTHONPATH={SOURCE} {sys.executable} -m example_server --http --port {{port}}"
    with running_server(command, config.spec_version) as url:
        yield url


@pytest.fixture(params=["memory", "stdio", "http"])
def target(request: pytest.FixtureRequest, http_url: str) -> Target:
    if request.param == "memory":
        return build_server()
    if request.param == "http":
        return http_url
    env = {**os.environ, "PYTHONPATH": str(SOURCE)}
    return StdioServerParameters(command=sys.executable, args=["-m", "example_server"], env=env)


async def _list_and_call(target: Target) -> tuple[str, list[Tool], CallToolResult]:
    async with Client(target) as client:
        tools = (await client.list_tools()).tools
        return client.protocol_version, tools, await client.call_tool("count_words", ARGS)


async def _connect_legacy(target: Target) -> None:
    async with Client(target, mode="legacy"):
        pass


def _only_leaf(error: BaseException | None) -> MCPError:
    while isinstance(error, BaseExceptionGroup):
        assert len(error.exceptions) == 1
        error = error.exceptions[0]
    assert isinstance(error, MCPError)
    return error


def _call_in_memory(text: str) -> CallToolResult:
    async def call() -> CallToolResult:
        async with Client(build_server()) as client:
            return await client.call_tool("count_words", {"text": text})

    return asyncio.run(call())


def test_sdk_client_connects_lists_and_calls(target: Target) -> None:
    version, tools, result = asyncio.run(_list_and_call(target))
    assert version == SPEC_VERSION
    assert [tool.name for tool in tools] == ["count_words"]
    assert not result.is_error
    assert result.structured_content == {"words": 3, "characters": 14}


def test_legacy_handshake_is_refused(target: Target) -> None:
    # The client's task groups wrap the server's error, so look inside the group.
    with pytest.raises(ExceptionGroup) as caught:
        asyncio.run(_connect_legacy(target))
    error = _only_leaf(caught.value)
    assert error.code == UNSUPPORTED_PROTOCOL_VERSION
    assert error.error.data == {"supported": [SPEC_VERSION], "requested": "2025-11-25"}


def test_served_version_matches_harness_config(config: HarnessConfig) -> None:
    assert config.spec_version == SPEC_VERSION


def test_text_length_is_bounded() -> None:
    assert not _call_in_memory("x" * MAX_TEXT_LENGTH).is_error
    assert _call_in_memory("x" * (MAX_TEXT_LENGTH + 1)).is_error


def test_harness_checks_pass(http_url: str, config: HarnessConfig, tmp_path: Path) -> None:
    version = config.spec_version
    tools = list_tools(http_url, version)
    results = run_protocol_checks(http_url, version, PROBES)
    results += check_annotations(tools, config.required_annotation_hints)
    results += check_read_only_no_writes(http_url, version, tools, PROBES, [tmp_path])
    assert [result for result in results if result.failed] == []


def test_official_conformance_passes(http_url: str, config: HarnessConfig) -> None:
    assert [result for result in run_official(http_url, config) if result.failed] == []


@pytest.mark.parametrize(
    ("argv", "expected"),
    [
        ([], (("stdio",), {})),
        (
            ["--http", "--port", "9001"],
            (("streamable-http",), {"host": "127.0.0.1", "port": 9001, "stateless_http": True}),
        ),
    ],
)
def test_main_selects_transport(
    argv: list[str], expected: object, monkeypatch: pytest.MonkeyPatch
) -> None:
    calls: list[object] = []
    monkeypatch.setattr(
        "mcp.server.MCPServer.run", lambda _self, *args, **kwargs: calls.append((args, kwargs))
    )
    main(argv)
    assert calls == [expected]
