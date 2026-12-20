"""The official conformance tool through the runner. Needs Node, see harness/README.md."""

from __future__ import annotations

import threading
from collections.abc import Iterator
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest

from harness.config import HarnessConfig
from harness.official import check_node, run_official, run_scenario, tail
from tests.conftest import Served


class _Broken(BaseHTTPRequestHandler):
    """Answers every request with 200 and a body that is not a JSON-RPC response."""

    def do_POST(self) -> None:  # noqa: N802
        body = b'{"hello": "world"}'
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, format: str, *args: object) -> None:  # noqa: A002
        return


@pytest.fixture
def broken_url() -> Iterator[str]:
    httpd = HTTPServer(("127.0.0.1", 0), _Broken)
    thread = threading.Thread(target=httpd.serve_forever, daemon=True)
    thread.start()
    yield f"http://127.0.0.1:{httpd.server_port}/mcp"
    httpd.shutdown()
    httpd.server_close()


def test_node_requirement_is_met(config: HarnessConfig) -> None:
    result = check_node(config.node_min_major)
    assert not result.failed, result.detail


def test_node_missing_gives_install_instructions(
    config: HarnessConfig, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr("harness.official.shutil.which", lambda _name: None)
    result = check_node(config.node_min_major)
    assert result.failed and "Install Node" in result.detail
    results = run_official("http://127.0.0.1:1/mcp", config)
    assert len(results) == 1 and results[0].failed
    assert run_scenario("http://127.0.0.1:1/mcp", "tools-list", config).failed


def test_old_node_is_rejected(config: HarnessConfig) -> None:
    result = check_node(config.node_min_major + 100)
    assert result.failed and "need" in result.detail


def test_official_scenarios_pass_on_good_server(good: Served, config: HarnessConfig) -> None:
    results = run_official(good.url, config)
    failures = [r for r in results if r.failed]
    assert not failures, [(r.name, r.detail) for r in failures]
    assert len(results) == 1 + len(config.conformance_scenarios)


def test_official_tool_fails_a_broken_server(broken_url: str, config: HarnessConfig) -> None:
    result = run_scenario(broken_url, "tools-list", config)
    assert result.failed
    assert result.detail


def test_tail_strips_color_codes_and_keeps_last_lines() -> None:
    text = "\n".join(f"\x1b[31mline {i}\x1b[0m" for i in range(100))
    out = tail(text, lines=3)
    assert out.splitlines() == ["line 97", "line 98", "line 99"]
