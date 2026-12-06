#!/usr/bin/env python3
"""Draw the big speed digits: seven-segment figures, 13 x 21 in a 16-pixel cell.

    python tools/make_digits.py [--show]

Writes assets/bigdigits.bin: ten digits of 21 rows, two bytes a row (bit 7
of the first byte is the left pixel), then the decimal point, 21 rows of
one byte. The program lights a digit's own segments and shows the rest of
the figure 8 dimly behind it.
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
W, H, CELL = 13, 21, 16          # the figure, and the cell it sits in
SLANT = 0                        # pixels the top leans to the right

SEGMENTS = {"0": "abcdef", "1": "bc", "2": "abged", "3": "abgcd", "4": "fgbc",
            "5": "afgcd", "6": "afgedc", "7": "abc", "8": "abcdefg",
            "9": "abfgcd"}


def horizontal(row):
    """Three rows, the middle one a pixel longer at each end."""
    return ([(x, row) for x in range(3, W - 3)]
            + [(x, row + 1) for x in range(2, W - 2)]
            + [(x, row + 2) for x in range(3, W - 3)])


def vertical(col, top, bottom):
    """Three columns, the middle one a pixel longer at each end."""
    return ([(col, y) for y in range(top + 1, bottom)]
            + [(col + 1, y) for y in range(top, bottom + 1)]
            + [(col + 2, y) for y in range(top + 1, bottom)])


SHAPES = {
    "a": horizontal(0), "g": horizontal(9), "d": horizontal(18),
    "f": vertical(0, 2, 9), "b": vertical(W - 3, 2, 9),
    "e": vertical(0, 11, 18), "c": vertical(W - 3, 11, 18),
}


def glyph(digit):
    rows = [0] * H
    for segment in SEGMENTS[digit]:
        for x, y in SHAPES[segment]:
            lean = ((H - 1 - y) * SLANT + (H - 1) // 2) // (H - 1)
            rows[y] |= 0x8000 >> (x + lean)
    return rows


def point():
    rows = [0] * H
    for y in (18, 19, 20):
        rows[y] = 0x70 if y == 19 else 0x20
    rows[18] = rows[20] = 0x70
    return rows


def main() -> int:
    data = bytearray()
    for digit in "0123456789":
        rows = glyph(digit)
        assert all(row & ((1 << (CELL - W - SLANT)) - 1) == 0 for row in rows)
        for row in rows:
            data += bytes((row >> 8, row & 0xFF))
        if "--show" in sys.argv:
            print("\n".join(f"{row:016b}".replace("0", ".").replace("1", "#")
                            for row in rows), "\n")
    data += bytes(point())
    (ROOT / "assets/bigdigits.bin").write_bytes(data)
    print(f"bigdigits.bin: {len(data)} bytes")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
