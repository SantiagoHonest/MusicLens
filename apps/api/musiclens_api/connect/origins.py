"""Origins trusted to pair with MusicLens Connect, besides loopback ones.

SynthMate can run as a published web app (https), so its Origin is not loopback. The person approves such an origin
explicitly in Settings; nothing is trusted on its own. Refused attempts are remembered (in memory, a few) so Settings
can show "SynthMate tried to connect from …" with an Allow button.
"""

from __future__ import annotations

import re
import time
from collections import deque
from threading import Lock

from ..config import get_settings
from ..database import session_scope
from ..models import Preference

PREFERENCE_KEY = "connectTrustedOrigins"
MAX_TRUSTED = 20
LOOPBACK_ORIGIN = re.compile(r"^http://(127\.0\.0\.1|localhost|\[::1\])(:\d{1,5})?$")
# Only a bare https origin (scheme, host, optional port): never a path, a wildcard or plain http to another host.
HTTPS_ORIGIN = re.compile(r"^https://[a-z0-9]([a-z0-9-]*[a-z0-9])?(\.[a-z0-9]([a-z0-9-]*[a-z0-9])?)+(:\d{1,5})?$")

_lock = Lock()
_trusted: set[str] | None = None
_refused: deque[dict] = deque(maxlen=5)


def valid_origin(origin: str) -> bool:
    return bool(HTTPS_ORIGIN.match(origin)) and len(origin) <= 200


def _load() -> set[str]:
    global _trusted
    if _trusted is None:
        with session_scope() as db:
            row = db.get(Preference, PREFERENCE_KEY)
            _trusted = {o for o in (row.value if row and isinstance(row.value, list) else []) if valid_origin(o)}
    return _trusted


def _save(origins: set[str]) -> None:
    with session_scope() as db:
        row = db.get(Preference, PREFERENCE_KEY) or Preference(key=PREFERENCE_KEY)
        row.value = sorted(origins)
        db.add(row)


def trusted() -> list[str]:
    with _lock:
        return sorted(_load())


def pairable(origin: str) -> bool:
    """Loopback on any port (SynthMate in development), configured origins, and the ones the person approved."""
    if LOOPBACK_ORIGIN.match(origin) or origin in get_settings().connect_origins:
        return True
    with _lock:
        return origin in _load()


def trust(origin: str) -> list[str]:
    origin = origin.strip().rstrip("/").lower()
    if not valid_origin(origin):
        raise ValueError("Escribe un origen https sin ruta, por ejemplo https://synthmate.ejemplo.com.")
    with _lock:
        origins = _load()
        if origin not in origins:
            if len(origins) >= MAX_TRUSTED:
                raise ValueError(f"Como máximo {MAX_TRUSTED} orígenes de confianza.")
            origins.add(origin)
            _save(origins)
        for item in list(_refused):
            if item["origin"] == origin:
                _refused.remove(item)
        return sorted(origins)


def distrust(origin: str) -> list[str]:
    with _lock:
        origins = _load()
        if origin in origins:
            origins.discard(origin)
            _save(origins)
        return sorted(origins)


def note_refused(origin: str) -> None:
    """Remember a refused origin only if it could be approved: arbitrary junk is not shown to the person."""
    origin = origin.lower()
    if not valid_origin(origin):
        return
    with _lock:
        for item in list(_refused):
            if item["origin"] == origin:
                _refused.remove(item)
        _refused.appendleft({"origin": origin, "at": time.time()})


def refused() -> list[dict]:
    with _lock:
        return [{"origin": item["origin"], "secondsAgo": round(time.time() - item["at"])} for item in _refused]


def reset_cache() -> None:
    """Tests use a fresh database per case: forget what was loaded."""
    global _trusted
    with _lock:
        _trusted = None
        _refused.clear()


__all__ = ["distrust", "note_refused", "pairable", "refused", "reset_cache", "trust", "trusted", "valid_origin"]
