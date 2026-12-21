"""Copy the musiclens-connect JSON Schemas from a SynthMate checkout (read-only) into MusicLens.

SynthMate owns the contract: `integration/musiclens-connect/schemas/` is the source of truth. MusicLens keeps a copy
so it works (and is tested) without SynthMate on disk, plus `CONTRACT.sha256` to notice drift.

    python scripts/sync_connect_contract.py [path/to/SynthMate]
"""

from __future__ import annotations

import hashlib
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TARGET = ROOT / "apps" / "api" / "musiclens_api" / "connect" / "schemas"
EXAMPLES = ROOT / "apps" / "api" / "tests" / "fixtures" / "connect"
DEFAULT_SOURCE = ROOT.parent / "SynthMate"


def contract_hash(folder: Path) -> str:
    digest = hashlib.sha256()
    for path in sorted(folder.glob("*.schema.json")):
        digest.update(path.name.encode())
        digest.update(path.read_bytes())
    return digest.hexdigest()


def main() -> int:
    source_root = Path(sys.argv[1]) if len(sys.argv) > 1 else DEFAULT_SOURCE
    source = source_root / "integration" / "musiclens-connect" / "schemas"
    files = sorted(source.glob("*.schema.json"))
    if not files:
        print(f"No schemas in {source}")
        return 1
    TARGET.mkdir(parents=True, exist_ok=True)
    for old in TARGET.glob("*.schema.json"):
        old.unlink()
    for path in files:
        shutil.copy2(path, TARGET / path.name)
    (TARGET / "CONTRACT.sha256").write_text(contract_hash(TARGET) + "\n")
    # SynthMate's published examples become test fixtures: real messages, not ones MusicLens imagines.
    EXAMPLES.mkdir(parents=True, exist_ok=True)
    for path in sorted((source.parent / "examples").glob("*.json")):
        shutil.copy2(path, EXAMPLES / path.name)
    print(f"Copied {len(files)} schemas · {contract_hash(TARGET)[:12]}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
