"""Gateway guard for /api/connect/v1: loopback Host, bound Origin, CORS only for pairable origins, and PNA.

The interface API uses the local `x-musiclens-token`; the gateway instead uses the Bearer token obtained by pairing,
checked in the routes (`auth.require_client`). This middleware only decides which origins may talk at all.
"""

from __future__ import annotations

import re

from starlette.datastructures import Headers, MutableHeaders
from starlette.responses import JSONResponse, Response
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from ..config import get_settings
from .contract import API_BASE

LOCAL_HOSTS = {"127.0.0.1", "localhost", "[::1]"}
LOOPBACK_ORIGIN = re.compile(r"^http://(127\.0\.0\.1|localhost|\[::1\])(:\d{1,5})?$")
ALLOWED_HEADERS = "authorization, content-type"


def is_connect_path(path: str) -> bool:
    return path == API_BASE or path.startswith(API_BASE + "/")


def pairable_origin(origin: str) -> bool:
    """Origins that may pair: loopback on any port (SynthMate in development) and the configured ones."""
    return bool(LOOPBACK_ORIGIN.match(origin)) or origin in get_settings().connect_origins


def _host_ok(headers: Headers) -> bool:
    host = headers.get("host", "")
    name = host if host.startswith("[") and host.endswith("]") else host.rsplit(":", 1)[0]
    return name in LOCAL_HOSTS


class ConnectMiddleware:
    def __init__(self, app: ASGIApp):
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] not in ("http", "websocket") or not is_connect_path(scope["path"]):
            await self.app(scope, receive, send)
            return
        headers = Headers(scope=scope)
        origin = headers.get("origin")
        problem = None if _host_ok(headers) else "Host no permitido."
        if not problem and origin and not pairable_origin(origin):
            problem = "Origen no permitido para MusicLens Connect."
        if problem:
            await self._refuse(scope, receive, send, problem)
            return
        if scope["type"] == "http" and scope["method"] == "OPTIONS":
            await self._preflight(headers, origin)(scope, receive, send)
            return
        await self.app(scope, receive, self._with_cors(send, origin))

    async def _refuse(self, scope: Scope, receive: Receive, send: Send, problem: str) -> None:
        if scope["type"] == "websocket":
            await send({"type": "websocket.close", "code": 1008, "reason": problem[:120]})
            return
        await JSONResponse({"detail": problem}, status_code=403)(scope, receive, send)

    def _preflight(self, headers: Headers, origin: str | None) -> Response:
        response = Response(status_code=204)
        if origin:
            response.headers.update({
                "access-control-allow-origin": origin,
                "access-control-allow-methods": "GET, POST, OPTIONS",
                "access-control-allow-headers": ALLOWED_HEADERS,
                "access-control-max-age": "600",
                "vary": "Origin",
            })
            # Chrome's Private Network Access: a public page asking for loopback must be explicitly allowed.
            if headers.get("access-control-request-private-network") == "true":
                response.headers["access-control-allow-private-network"] = "true"
        return response

    def _with_cors(self, send: Send, origin: str | None) -> Send:
        async def wrapped(message: Message) -> None:
            if origin and message["type"] == "http.response.start":
                headers = MutableHeaders(scope=message)
                if "access-control-allow-origin" not in headers:
                    headers["access-control-allow-origin"] = origin
                    headers.append("vary", "Origin")
            await send(message)

        return wrapped
