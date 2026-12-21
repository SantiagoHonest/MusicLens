"""musiclens-connect 1.0.0: the contract with SynthMate.

The JSON Schemas in `schemas/` are copied from SynthMate (`scripts/sync_connect_contract.py`), which owns them. Every
message MusicLens receives is validated against them, and every message it sends is validated in the tests. The
command registry mirrors SynthMate's `packages/connect/src/commands.ts`; the manifest a client sends is preferred
when it declares commands, so MusicLens follows the instrument instead of a copy.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

from jsonschema import Draft7Validator
from referencing import Registry, Resource

PROTOCOL_NAME = "musiclens-connect"
PROTOCOL_VERSION = "1.0.0"
PPQ = 960
API_BASE = "/api/connect/v1"
SOCKET_SUBPROTOCOL = "musiclens-connect.v1"
SCHEMAS = Path(__file__).parent / "schemas"

PERMISSIONS = ("read.structure", "capture.events", "capture.audio", "control.playback", "experiment.temporary",
               "apply.changes")
DEFAULT_PERMISSIONS = ("read.structure", "capture.events")
# Never granted implicitly: the user switches them on in MusicLens, and SynthMate asks again at the instrument.
SENSITIVE_PERMISSIONS = ("experiment.temporary", "apply.changes")


@dataclass(frozen=True)
class CommandSpec:
    id: str
    permission: str
    permanent: bool
    timeout_ms: int
    revision_free: bool


COMMANDS: dict[str, CommandSpec] = {spec.id: spec for spec in (
    CommandSpec("transport.play", "control.playback", False, 3000, True),
    CommandSpec("transport.pause", "control.playback", False, 3000, True),
    CommandSpec("transport.stop", "control.playback", False, 3000, True),
    CommandSpec("transport.seek", "control.playback", False, 3000, True),
    CommandSpec("transport.loop", "control.playback", False, 3000, True),
    CommandSpec("layer.solo", "control.playback", False, 3000, False),
    CommandSpec("layer.mute", "control.playback", False, 3000, False),
    CommandSpec("layer.setGain", "control.playback", False, 3000, False),
    CommandSpec("layer.select", "control.playback", False, 3000, False),
    CommandSpec("loop.audition", "control.playback", False, 5000, False),
    CommandSpec("scene.audition", "control.playback", False, 5000, False),
    CommandSpec("patch.audition", "control.playback", False, 5000, False),
    CommandSpec("audio.render", "capture.audio", False, 600_000, False),
    CommandSpec("experiment.preview", "experiment.temporary", False, 30_000, False),
    CommandSpec("experiment.cancel", "experiment.temporary", False, 5000, True),
    CommandSpec("experiment.commit", "apply.changes", True, 120_000, False),
    CommandSpec("annotation.show", "read.structure", False, 3000, True),
    CommandSpec("state.restore", "experiment.temporary", False, 10_000, True),
)}

# Experiment change kinds SynthMate can build faithfully (packages/connect/src/experiments.ts).
EXPERIMENT_KINDS = ("transpose-layer", "set-register", "reduce-density", "simplify-pattern", "shift-rhythm",
                    "vary-notes", "change-sound", "set-params", "set-volume", "mute-layers")


class ContractError(ValueError):
    """A message that does not follow the contract. `errors` lists where and why, for the `error` reply."""

    def __init__(self, errors: list[str]):
        super().__init__("; ".join(errors[:5]))
        self.errors = errors


@lru_cache
def _registry() -> Registry:
    resources = []
    for path in SCHEMAS.glob("*.schema.json"):
        schema = json.loads(path.read_text())
        resources.append((schema["$id"], Resource.from_contents(schema)))
    return Registry().with_resources(resources)


@lru_cache
def _validator(schema_file: str, definition: str | None = None) -> Draft7Validator:
    base = json.loads((SCHEMAS / schema_file).read_text())
    schema = {"$ref": f"{base['$id']}#/definitions/{definition}"} if definition else base
    return Draft7Validator(schema, registry=_registry())


def errors(instance: object, schema_file: str, definition: str | None = None, limit: int = 8) -> list[str]:
    found = sorted(_validator(schema_file, definition).iter_errors(instance), key=lambda e: list(e.absolute_path))
    return [f"{'/'.join(str(p) for p in error.absolute_path) or '(raíz)'}: {error.message[:200]}" for error in found[:limit]]


def check(instance: object, schema_file: str, definition: str | None = None) -> None:
    found = errors(instance, schema_file, definition)
    if found:
        raise ContractError(found)


def check_envelope(envelope: object) -> dict:
    check(envelope, "envelope.schema.json")
    return envelope  # type: ignore[return-value]


def compatible(version: str) -> bool:
    return version.split(".")[0] == PROTOCOL_VERSION.split(".")[0]


def negotiate(offered: list[str]) -> str | None:
    """The best version both sides speak (same major; never a minor above ours)."""
    ours = tuple(int(x) for x in PROTOCOL_VERSION.split("."))
    usable = []
    for version in offered:
        try:
            parts = tuple(int(x) for x in version.split("."))
        except ValueError:
            continue
        if parts[0] == ours[0]:
            usable.append(min(parts, ours))
    return ".".join(str(x) for x in max(usable)) if usable else None


def contract_hash() -> str:
    return (SCHEMAS / "CONTRACT.sha256").read_text().strip()


def our_capabilities() -> dict:
    """What MusicLens can do as the analyst; said out loud, including what it cannot."""
    return {
        "supported": [
            {"id": "snapshot", "version": "1.0.0"},
            {"id": "events.live", "version": "1.0.0"},
            {"id": "assets.audio", "version": "1.0.0", "note": "WAV PCM16/24/float32"},
            {"id": "analysis.native", "version": "1.0.0"},
            {"id": "command.request", "version": "1.0.0"},
            {"id": "resync", "version": "1.0.0"},
        ],
        "unsupported": [
            {"id": "state.patch.apply", "reason": "MusicLens guarda los parches, pero rehace el proyecto desde el "
                                                  "siguiente snapshot completo."},
        ],
        "commands": sorted(COMMANDS),
        "captureProfiles": ["symbolic", "standard", "deep"],
        "audioFormats": ["wav-pcm16", "wav-pcm24", "wav-float32"],
        "ppq": PPQ,
    }
