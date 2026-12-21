"""Protocol checks, proven against the fixture server (good) and by direct unit tests."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from harness.config import HarnessConfig
from harness.protocol import (
    check_invalid_arguments,
    is_tool_error,
    list_tools,
    load_probes,
    run_protocol_checks,
)
from harness.wire import Reply, post
from tests.conftest import PROBES, Served


def test_all_protocol_checks_pass_on_good_server(good: Served, config: HarnessConfig) -> None:
    results = run_protocol_checks(good.url, config.spec_version, PROBES)
    failures = [r for r in results if r.failed]
    assert not failures, failures
    assert {r.name for r in results} >= {"server/discover", "tools/list", "tools/call add"}


def test_missing_probe_fails_the_call_check(good: Served, config: HarnessConfig) -> None:
    results = run_protocol_checks(good.url, config.spec_version, {})
    by_name = {r.name: r for r in results}
    assert by_name["tools/call add"].failed
    assert "no probe" in by_name["tools/call add"].detail


def test_server_answers_legacy_handshake_with_404(good: Served, config: HarnessConfig) -> None:
    reply = post(good.url, "initialize", version=config.spec_version)
    assert (reply.status, reply.error_code) == (404, -32601)


def test_invalid_arguments_skipped_when_no_required_args(
    good: Served, config: HarnessConfig
) -> None:
    result = check_invalid_arguments(
        good.url, config.spec_version, [{"name": "x", "inputSchema": {}}]
    )
    assert result.status == "skip"


def test_list_tools_raises_on_bad_url_path(good: Served, config: HarnessConfig) -> None:
    with pytest.raises(RuntimeError):
        list_tools(good.url.replace("/mcp", "/nope"), config.spec_version)


def test_is_tool_error_covers_both_error_shapes() -> None:
    assert is_tool_error(Reply(200, {"result": {"isError": True}}))
    assert is_tool_error(Reply(400, {"error": {"code": -32602}}))
    assert not is_tool_error(Reply(200, {"result": {"isError": False}}))


def test_load_probes_validates_shape(tmp_path: Path) -> None:
    good_file = tmp_path / "p.json"
    good_file.write_text(json.dumps({"add": [{"a": 1}]}), encoding="utf-8")
    assert load_probes(good_file) == {"add": [{"a": 1}]}
    bad_file = tmp_path / "bad.json"
    bad_file.write_text(json.dumps({"add": [1]}), encoding="utf-8")
    with pytest.raises(ValueError, match="expected an object"):
        load_probes(bad_file)


def test_post_rejects_non_http_urls() -> None:
    with pytest.raises(ValueError, match="unsupported server URL"):
        post("file:///etc/passwd", "server/discover", version="2026-07-28")


def test_reply_properties_handle_missing_body() -> None:
    reply = Reply(500, None)
    assert reply.result is None
    assert reply.error_code is None
