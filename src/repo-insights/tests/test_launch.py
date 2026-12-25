"""Configuration, the command line and the protocol version guard."""

from __future__ import annotations

import asyncio
from pathlib import Path

import pytest
from mcp import Client, MCPError
from mcp.types import UNSUPPORTED_PROTOCOL_VERSION

from repo_insights.__main__ import main
from repo_insights.config import ServerConfig, load_config
from repo_insights.server import build_server
from repo_insights.spec_version import SPEC_VERSION

PROJECT = Path(__file__).parent.parent


def test_example_config_loads_with_an_empty_allow_list(tmp_path: Path) -> None:
    config = load_config(PROJECT / "config.example.toml", tmp_path)
    assert config == ServerConfig(root=tmp_path.resolve(), write_allow_list=frozenset())


@pytest.mark.parametrize(
    ("argv", "message"),
    [
        ([], "no root folder"),
        (["--root", "/does/not/exist"], "root is not a folder"),
        (["--root", "/"], "not a git repository"),
        (["--config", "/does/not/exist.toml"], "No such file"),
    ],
)
def test_bad_launch_options_exit_with_a_message(
    argv: list[str], message: str, capsys: pytest.CaptureFixture[str]
) -> None:
    with pytest.raises(SystemExit) as caught:
        main(argv)
    captured = capsys.readouterr()
    assert caught.value.code == 2
    assert message in captured.err
    assert captured.out == ""  # stdout carries MCP messages only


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
    argv: list[str], expected: object, repo: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    calls: list[object] = []
    monkeypatch.setattr(
        "mcp.server.MCPServer.run", lambda _self, *args, **kwargs: calls.append((args, kwargs))
    )
    main(["--root", str(repo), *argv])
    assert calls == [expected]


def test_older_handshake_is_refused(config: ServerConfig) -> None:
    async def connect() -> None:
        async with Client(build_server(config), mode="legacy"):
            pass

    # The client's task groups wrap the server's error.
    with pytest.raises(ExceptionGroup) as caught:
        asyncio.run(connect())
    error: BaseException = caught.value
    while isinstance(error, BaseExceptionGroup):
        error = error.exceptions[0]
    assert isinstance(error, MCPError)
    assert error.code == UNSUPPORTED_PROTOCOL_VERSION
    assert error.error.data == {"supported": [SPEC_VERSION], "requested": "2025-11-25"}
