"""Print the Claude Code command and a client configuration with verified absolute paths."""

import json
import shlex
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main() -> int:
    executable = ROOT / ".venv" / "bin" / "musiclens-mcp"
    if not executable.exists():
        print("Falta el entorno. Ejecuta «make setup».", file=sys.stderr)
        return 1
    print("Claude Code:\n")
    print(f"  claude mcp add --scope user musiclens -- {shlex.quote(str(executable))}\n")
    print("Otros clientes con configuración JSON:\n")
    print(
        json.dumps(
            {"mcpServers": {"musiclens": {"command": str(executable), "args": []}}}, indent=2, ensure_ascii=False
        )
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
