"""Direct protocol checks against a running server: discover, list, call, error cases.

These are fast sanity checks written by us. The official conformance tool (harness/official.py)
covers the protocol in depth.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from harness.results import CheckResult, failed, passed, skipped
from harness.wire import Reply, post

Probes = dict[str, list[dict[str, Any]]]
BOGUS_VERSION = "1999-01-01"


def load_probes(path: Path) -> Probes:
    """Probes map a tool name to a list of valid argument sets used for sample calls."""
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict) or not all(
        isinstance(v, list) and all(isinstance(a, dict) for a in v) for v in data.values()
    ):
        raise ValueError(
            f"{path}: expected an object mapping tool name to a list of argument objects"
        )
    return {str(k): list(v) for k, v in data.items()}


def is_tool_error(reply: Reply) -> bool:
    """A failed tool call is either a JSON-RPC error or a result with isError true."""
    if reply.error_code is not None:
        return True
    return bool(reply.result and reply.result.get("isError") is True)


def list_tools(url: str, version: str) -> list[dict[str, Any]]:
    reply = post(url, "tools/list", version=version)
    tools = reply.result.get("tools") if reply.result else None
    if reply.status != 200 or not isinstance(tools, list):
        raise RuntimeError(f"tools/list failed: HTTP {reply.status}, body {reply.body}")
    return [t for t in tools if isinstance(t, dict)]


def check_discover(url: str, version: str) -> CheckResult:
    name = "server/discover"
    reply = post(url, "server/discover", version=version)
    result = reply.result
    if reply.status != 200 or result is None:
        return failed(
            name, f"expected HTTP 200 with a result, got HTTP {reply.status}: {reply.body}"
        )
    if version not in result.get("supportedVersions", []):
        return failed(name, f"supportedVersions {result.get('supportedVersions')} lacks {version}")
    if not isinstance(result.get("capabilities"), dict):
        return failed(name, "result has no capabilities object")
    return passed(name, f"supports {result['supportedVersions']}")


def check_initialize_removed(url: str, version: str) -> CheckResult:
    name = "no initialize handshake"
    reply = post(url, "initialize", version=version)
    if reply.status == 404 and reply.error_code == -32601:
        return passed(name)
    return failed(
        name, f"initialize must be 404 / -32601, got HTTP {reply.status}, {reply.error_code}"
    )


def check_tools_list(url: str, version: str) -> CheckResult:
    name = "tools/list"
    try:
        tools = list_tools(url, version)
    except RuntimeError as exc:
        return failed(name, str(exc))
    bad = [
        str(t.get("name"))
        for t in tools
        if not isinstance(t.get("name"), str)
        or (t.get("inputSchema") or {}).get("type") != "object"
    ]
    if bad:
        return failed(name, f"tools missing a name or an object inputSchema: {bad}")
    return passed(name, f"{len(tools)} tools")


def check_call_probes(
    url: str, version: str, tools: list[dict[str, Any]], probes: Probes
) -> list[CheckResult]:
    """Call every tool with its probe arguments. A tool with no probe is a failure."""
    results: list[CheckResult] = []
    for tool in tools:
        tool_name = str(tool.get("name"))
        name = f"tools/call {tool_name}"
        samples = probes.get(tool_name)
        if not samples:
            results.append(failed(name, "no probe arguments supplied for this tool (see --probes)"))
            continue
        for args in samples:
            reply = post(url, "tools/call", {"name": tool_name, "arguments": args}, version=version)
            if reply.status != 200 or reply.result is None or reply.result.get("isError") is True:
                results.append(
                    failed(name, f"arguments {args} gave HTTP {reply.status}: {reply.body}")
                )
                break
        else:
            results.append(passed(name))
    return results


def check_unknown_tool(url: str, version: str) -> CheckResult:
    name = "error: unknown tool"
    reply = post(url, "tools/call", {"name": "no_such_tool", "arguments": {}}, version=version)
    if is_tool_error(reply):
        return passed(name)
    return failed(
        name, f"calling an unknown tool must be an error, got HTTP {reply.status}: {reply.body}"
    )


def check_invalid_arguments(url: str, version: str, tools: list[dict[str, Any]]) -> CheckResult:
    name = "error: invalid arguments"
    target = next((t for t in tools if (t.get("inputSchema") or {}).get("required")), None)
    if target is None:
        return skipped(name, "no tool declares required arguments")
    reply = post(url, "tools/call", {"name": target["name"], "arguments": {}}, version=version)
    if is_tool_error(reply):
        return passed(name, f"tool {target['name']}")
    return failed(
        name, f"{target['name']} accepted a call missing required arguments: {reply.body}"
    )


def check_unknown_method(url: str, version: str) -> CheckResult:
    name = "error: unknown method"
    reply = post(url, "no/such/method", version=version)
    if reply.status == 404 and reply.error_code == -32601:
        return passed(name)
    return failed(name, f"expected HTTP 404 / -32601, got HTTP {reply.status}, {reply.error_code}")


def check_unsupported_version(url: str, version: str) -> CheckResult:
    name = "error: unsupported protocol version"
    reply = post(url, "tools/list", version=BOGUS_VERSION)
    if reply.status == 400 and reply.error_code == -32022:
        return passed(name)
    return failed(name, f"expected HTTP 400 / -32022, got HTTP {reply.status}, {reply.error_code}")


def check_header_mismatch(url: str, version: str) -> CheckResult:
    name = "error: routing header mismatch"
    reply = post(url, "tools/list", version=version, headers={"mcp-method": "tools/call"})
    if reply.status == 400 and reply.error_code == -32020:
        return passed(name)
    return failed(name, f"expected HTTP 400 / -32020, got HTTP {reply.status}, {reply.error_code}")


def run_protocol_checks(url: str, version: str, probes: Probes) -> list[CheckResult]:
    results = [check_discover(url, version), check_initialize_removed(url, version)]
    listing = check_tools_list(url, version)
    results.append(listing)
    tools = list_tools(url, version) if not listing.failed else []
    results.extend(check_call_probes(url, version, tools, probes))
    results.append(check_unknown_tool(url, version))
    results.append(check_invalid_arguments(url, version, tools))
    results.append(check_unknown_method(url, version))
    results.append(check_unsupported_version(url, version))
    results.append(check_header_mismatch(url, version))
    return results
