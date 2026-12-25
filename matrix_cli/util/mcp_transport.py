# matrix_cli/util/mcp_transport.py
from __future__ import annotations

from contextlib import asynccontextmanager
from typing import Any, AsyncIterator, Tuple
from urllib.parse import urlparse


def is_sse_url(url: str) -> bool:
    """SSE servers use '/sse' or '/messages'; other MCP URLs are Streamable HTTP."""
    return urlparse(url).path.rstrip("/").endswith(("/sse", "/messages"))


@asynccontextmanager
async def http_transport(url: str, timeout: float = 5.0) -> AsyncIterator[Tuple[Any, Any]]:
    """(read, write) streams for an http(s) MCP URL, with mcp 1.x or 2.x."""
    if is_sse_url(url):
        from mcp.client.sse import sse_client

        ctx = sse_client(url, timeout=timeout)
    else:
        import mcp.client.streamable_http as sh

        # mcp 2.x renamed the function; 1.x also yields a session-id getter.
        connect = getattr(sh, "streamable_http_client", None) or sh.streamablehttp_client
        ctx = connect(url)
    async with ctx as streams:
        yield streams[0], streams[1]
