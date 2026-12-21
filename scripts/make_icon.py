"""Draw the MusicLens mark (as in favicon.svg) to a 1024 px PNG using only the standard library.

Usage: make_icon.py OUTPUT.png. `install_app.sh` scales it to every size macOS needs.
"""

import math
import struct
import sys
import zlib
from pathlib import Path

SIZE = 1024
GRID = 32  # The favicon is drawn on a 32-unit grid.
BACKGROUND = (0x28, 0x66, 0x5B)
FOREGROUND = (0xF6, 0xF5, 0xF1)
CORNER_RADIUS = 7
BAR_HALF_WIDTH = 1.5
BARS = ((6, 15, 11), (6, 26, 16), (18, 26, 21))  # x start, x end, y


def coverage(distance: float) -> float:
    """Anti-aliased share of a pixel inside a shape, from its signed distance in pixels."""
    return min(1.0, max(0.0, 0.5 - distance))


def rounded_square_distance(x: float, y: float, half: float, radius: float) -> float:
    qx, qy = abs(x - half) - (half - radius), abs(y - half) - (half - radius)
    return math.hypot(max(qx, 0), max(qy, 0)) + min(max(qx, qy), 0) - radius


def bar_distance(x: float, y: float, start: float, end: float, line: float, half_width: float) -> float:
    return math.hypot(max(start - x, 0, x - end), y - line) - half_width


def render() -> bytes:
    unit = SIZE / GRID
    bars = [(a * unit, b * unit, y * unit) for a, b, y in BARS]
    half_width = BAR_HALF_WIDTH * unit
    rows = []
    for row in range(SIZE):
        pixels = bytearray([0])  # PNG filter type: none
        for column in range(SIZE):
            x, y = column + 0.5, row + 0.5
            shape = coverage(rounded_square_distance(x, y, SIZE / 2, CORNER_RADIUS * unit))
            mark = max(coverage(bar_distance(x, y, a, b, line, half_width)) for a, b, line in bars)
            red, green, blue = (round(bg + (fg - bg) * mark) for bg, fg in zip(BACKGROUND, FOREGROUND, strict=True))
            pixels += bytes((red, green, blue, round(255 * shape)))
        rows.append(bytes(pixels))
    return b"".join(rows)


def chunk(kind: bytes, data: bytes) -> bytes:
    return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))


def write_png(path: Path) -> None:
    header = struct.pack(">IIBBBBB", SIZE, SIZE, 8, 6, 0, 0, 0)  # 8-bit RGBA
    path.write_bytes(
        b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", header) + chunk(b"IDAT", zlib.compress(render(), 9)) + chunk(b"IEND", b"")
    )


if __name__ == "__main__":
    write_png(Path(sys.argv[1]))
