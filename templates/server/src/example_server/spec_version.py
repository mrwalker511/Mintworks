"""Serve MCP spec 2026-07-28 only.

The SDK also answers the older `initialize` handshake by default. This middleware refuses
every request from that era before any handler runs, on stdio and HTTP alike.
"""

from __future__ import annotations

from typing import Any

from mcp.server.context import CallNext, HandlerResult, ServerRequestContext
from mcp.shared.exceptions import MCPError
from mcp.types import UNSUPPORTED_PROTOCOL_VERSION, UnsupportedProtocolVersionErrorData

SPEC_VERSION = "2026-07-28"


def _requested_version(ctx: ServerRequestContext[Any, Any]) -> str:
    """The version the client asked for: `initialize` carries it in its params."""
    offered = (ctx.params or {}).get("protocolVersion")
    return offered if isinstance(offered, str) else ctx.protocol_version


async def require_spec_version(
    ctx: ServerRequestContext[Any, Any], call_next: CallNext
) -> HandlerResult:
    if ctx.protocol_version == SPEC_VERSION:
        return await call_next(ctx)
    data = UnsupportedProtocolVersionErrorData(
        supported=[SPEC_VERSION], requested=_requested_version(ctx)
    )
    raise MCPError(
        code=UNSUPPORTED_PROTOCOL_VERSION,
        message=f"This server supports MCP {SPEC_VERSION} only",
        data=data.model_dump(mode="json"),
    )
