"""Pairing and tokens. MusicLens shows a short code; the person types it in SynthMate and chooses permissions.

The code is single-use and short-lived, and a few wrong attempts void it. The token is random, returned once and
stored only as its SHA-256; it is bound to the origin that paired. Revoking closes everything at once.
"""

from __future__ import annotations

import hashlib
import hmac
import secrets
import time
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta

from fastapi import HTTPException, Request
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..models import ConnectClient, now
from .contract import DEFAULT_PERMISSIONS, PERMISSIONS
from .security import pairable_origin

CODE_ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"  # no 0/O, 1/I: it is read and typed by a person
CODE_LENGTH = 6
CODE_TTL = 300
MAX_ATTEMPTS = 5
TOKEN_DAYS = 30


class ConnectRefused(HTTPException):
    """A refusal with a protocol error code, so the client can react (`unauthorized`, `permission-denied`…)."""

    def __init__(self, status: int, code: str, message: str):
        super().__init__(status, {"code": code, "message": message, "retryable": False})


@dataclass
class PairingCode:
    code: str
    permissions: tuple[str, ...]
    expires: float
    attempts: int = 0


@dataclass
class PairingDesk:
    """At most one live code: creating a new one voids the previous one."""

    current: PairingCode | None = None
    history: list[float] = field(default_factory=list)

    def issue(self, permissions: list[str]) -> PairingCode:
        allowed = tuple(p for p in PERMISSIONS if p in permissions) or DEFAULT_PERMISSIONS
        code = "".join(secrets.choice(CODE_ALPHABET) for _ in range(CODE_LENGTH))
        self.current = PairingCode(code, allowed, time.monotonic() + CODE_TTL)
        return self.current

    def cancel(self) -> None:
        self.current = None

    def redeem(self, typed: str) -> PairingCode:
        """The code's permissions, or a refusal. Constant-time comparison; wrong attempts are counted."""
        current = self.current
        if current is None or time.monotonic() > current.expires:
            self.current = None
            raise ConnectRefused(401, "unauthorized", "No hay ningún código de vinculación activo en MusicLens.")
        if not hmac.compare_digest(normalize(typed).encode(), current.code.encode()):
            current.attempts += 1
            if current.attempts >= MAX_ATTEMPTS:
                self.current = None
            raise ConnectRefused(401, "unauthorized", "El código de vinculación no es correcto.")
        self.current = None  # single use
        return current

    def view(self) -> dict | None:
        current = self.current
        if current is None or time.monotonic() > current.expires:
            return None
        return {
            "code": current.code,
            "permissions": list(current.permissions),
            "expiresIn": round(current.expires - time.monotonic()),
        }


desk = PairingDesk()


def normalize(code: str) -> str:
    return "".join(ch for ch in code.upper() if ch.isalnum())


def hash_token(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def grant(requested: list[str], offered: tuple[str, ...]) -> list[str]:
    """Only what the instrument asked for AND the person allowed when creating the code in MusicLens."""
    return [p for p in PERMISSIONS if p in requested and p in offered]


def pair(session: Session, body: dict, request_origin: str | None) -> dict:
    """Exchange a code for a token. The origin in the body must be the one the browser reports."""
    origin = body["origin"].rstrip("/")
    if request_origin and request_origin != origin:
        raise ConnectRefused(403, "unauthorized", "El origen declarado no coincide con el del navegador.")
    if not pairable_origin(origin):
        raise ConnectRefused(403, "unauthorized", "Este origen no puede vincularse. Añádelo en la configuración.")
    code = desk.redeem(body["code"])
    token = secrets.token_urlsafe(32)
    expires = datetime.now(UTC) + timedelta(days=TOKEN_DAYS)
    granted = grant(body["requestedPermissions"], code.permissions)
    session.add(ConnectClient(
        client_id=body["clientId"][:120],
        app_name=body["app"]["name"][:80],
        app_version=body["app"]["version"][:40],
        origin=origin[:300],
        token_hash=hash_token(token),
        permissions=granted,
        expires_at=expires.isoformat(),
    ))
    session.flush()
    return {"token": token, "expiresAt": expires.isoformat().replace("+00:00", "Z"), "grantedPermissions": granted}


def client_for_token(session: Session, token: str, origin: str | None) -> ConnectClient:
    client = session.scalar(select(ConnectClient).where(ConnectClient.token_hash == hash_token(token)))
    if client is None or client.revoked_at:
        raise ConnectRefused(401, "unauthorized", "Token no válido o revocado. Vuelve a vincular SynthMate.")
    if datetime.fromisoformat(client.expires_at) < datetime.now(UTC):
        raise ConnectRefused(401, "unauthorized", "El token ha caducado. Vuelve a vincular SynthMate.")
    if origin and origin != client.origin:
        raise ConnectRefused(403, "unauthorized", "Este token pertenece a otro origen.")
    client.last_seen_at = now()
    return client


def bearer(request: Request) -> str:
    header = request.headers.get("authorization", "")
    scheme, _, token = header.partition(" ")
    if scheme.lower() != "bearer" or not token:
        raise ConnectRefused(401, "unauthorized", "Falta «Authorization: Bearer <token>».")
    return token.strip()


def token_from_subprotocols(protocols: list[str]) -> str | None:
    """WebSocket: the token travels as the `bearer.<token>` subprotocol, never in the URL."""
    return next((p[len("bearer."):] for p in protocols if p.startswith("bearer.")), None)


def require_permission(client: ConnectClient, permission: str) -> None:
    if permission not in (client.permissions or []):
        raise ConnectRefused(403, "permission-denied", f"SynthMate no concedió el permiso {permission}.")
