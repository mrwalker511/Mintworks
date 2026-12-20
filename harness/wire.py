"""Minimal JSON-RPC over HTTP client for the stateless 2026-07-28 wire.

There is no initialize handshake and no session: every request carries the protocol
version and client capabilities in `_meta`, plus routing headers.
"""

from __future__ import annotations

import http.client
import json
from dataclasses import dataclass
from typing import Any
from urllib.parse import urlsplit

PROTOCOL_VERSION_META_KEY = "io.modelcontextprotocol/protocolVersion"
CLIENT_CAPABILITIES_META_KEY = "io.modelcontextprotocol/clientCapabilities"
NAME_PARAM_BY_METHOD = {"tools/call": "name", "prompts/get": "name", "resources/read": "uri"}


@dataclass(frozen=True)
class Reply:
    status: int
    body: dict[str, Any] | None

    @property
    def result(self) -> dict[str, Any] | None:
        value = self.body.get("result") if self.body else None
        return value if isinstance(value, dict) else None

    @property
    def error_code(self) -> int | None:
        error = self.body.get("error") if self.body else None
        code = error.get("code") if isinstance(error, dict) else None
        return code if isinstance(code, int) else None


def _parse_body(content_type: str, raw: str) -> dict[str, Any] | None:
    text = raw
    if "text/event-stream" in content_type:
        data = [ln[5:].strip() for ln in raw.splitlines() if ln.startswith("data:")]
        text = data[0] if data else ""
    try:
        value = json.loads(text)
    except ValueError:
        return None
    return value if isinstance(value, dict) else None


def post(
    url: str,
    method: str,
    params: dict[str, Any] | None = None,
    *,
    version: str,
    headers: dict[str, str] | None = None,
    include_meta: bool = True,
    timeout: float = 10.0,
) -> Reply:
    """POST one JSON-RPC request. `headers` overrides the routing headers (for error cases)."""
    body_params = dict(params or {})
    if include_meta:
        body_params["_meta"] = {
            PROTOCOL_VERSION_META_KEY: version,
            CLIENT_CAPABILITIES_META_KEY: {},
        }
    message = {"jsonrpc": "2.0", "id": 1, "method": method, "params": body_params}
    sent = {
        "Content-Type": "application/json",
        "Accept": "application/json, text/event-stream",
        "mcp-protocol-version": version,
        "mcp-method": method,
    }
    name_key = NAME_PARAM_BY_METHOD.get(method)
    if name_key and name_key in body_params:
        sent["mcp-name"] = str(body_params[name_key])
    sent.update(headers or {})
    parts = urlsplit(url)
    if parts.scheme not in ("http", "https") or not parts.hostname:
        raise ValueError(f"unsupported server URL: {url}")
    connect = http.client.HTTPSConnection if parts.scheme == "https" else http.client.HTTPConnection
    conn = connect(parts.hostname, parts.port, timeout=timeout)
    try:
        conn.request("POST", parts.path or "/", json.dumps(message), sent)
        response = conn.getresponse()
        raw = response.read().decode("utf-8", errors="replace")
        return Reply(response.status, _parse_body(response.getheader("content-type") or "", raw))
    finally:
        conn.close()
