"""Call one MusicLens MCP tool the way an AI client does: over stdio with the official SDK.

    python scripts/mentor_call.py create_research_session '{"title": "Says"}'

Uses the data folder of MUSICLENS_DATA_DIR (default: the real one). Used by the E2E tests to play the mentor.
"""

import asyncio
import json
import os
import sys

from mcp import StdioServerParameters
from mcp.client.client import Client
from mcp.client.stdio import stdio_client


async def main(name: str, arguments: dict) -> int:
    parameters = StdioServerParameters(
        command=sys.executable,
        args=["-m", "musiclens_mcp.server"],
        env={k: v for k, v in os.environ.items() if k.startswith("MUSICLENS_") or k in ("PATH", "HOME", "TMPDIR")},
    )
    async with Client(stdio_client(parameters)) as client:
        result = await client.call_tool(name, arguments)
    print(result.content[0].text)
    return 1 if result.is_error else 0


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    sys.exit(asyncio.run(main(sys.argv[1], json.loads(sys.argv[2]))))
