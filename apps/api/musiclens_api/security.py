"""Loopback-only protection: Host and Origin checks plus a local token for every change."""

from __future__ import annotations

import hmac

from starlette.datastructures import Headers
from starlette.responses import JSONResponse
from starlette.types import ASGIApp, Receive, Scope, Send

from .config import get_settings
from .connect.security import is_connect_path
from .services.storage import access_token

LOCAL_HOSTS = {"127.0.0.1", "localhost"}
SAFE_METHODS = {"GET", "HEAD", "OPTIONS"}
TOKEN_HEADER = "x-musiclens-token"


class LocalOnlyMiddleware:
    def __init__(self, app: ASGIApp):
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] == "http" and not is_connect_path(scope["path"]):
            problem = self._problem(scope["method"], Headers(scope=scope))
            if problem:
                await JSONResponse({"detail": problem}, status_code=403)(scope, receive, send)
                return
        await self.app(scope, receive, send)

    def _problem(self, method: str, headers: Headers) -> str | None:
        # A rebinding attack reaches this server with the attacker's domain in Host.
        host = headers.get("host", "").rsplit(":", 1)[0]
        if host not in LOCAL_HOSTS:
            return "Host no permitido."
        origin = headers.get("origin")
        if origin and origin not in get_settings().allowed_origins:
            return "Origen no permitido."
        if method not in SAFE_METHODS:
            token = headers.get(TOKEN_HEADER, "")
            if not hmac.compare_digest(token.encode(), access_token().encode()):
                return "Falta el token local o no es válido."
        return None
