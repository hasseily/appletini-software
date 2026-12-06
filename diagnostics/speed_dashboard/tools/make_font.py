#!/usr/bin/env python3
"""Make assets/font7x8.bin: the demo launcher's font plus the glyphs it lacks.

    python tools/make_font.py

The base font is demos/fatdog_magic/assets/font7x8.bin (ASCII 32-127, eight
rows per glyph, low bit at the left). The dashboard also needs $ # % and *.
"""

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT.parents[1] / "demos/fatdog_magic/assets/font7x8.bin"

EXTRA = {
    "$": ["..##...",
          ".#####.",
          "##.....",
          ".####..",
          "....##.",
          "#####..",
          "..##...",
          "......."],
    "#": [".##.##.",
          "######.",
          ".##.##.",
          ".##.##.",
          "######.",
          ".##.##.",
          ".......",
          "......."],
    "%": ["##..##.",
          "##..##.",
          "...##..",
          "..##...",
          ".##....",
          "##..##.",
          "##..##.",
          "......."],
    "*": [".......",
          "##..##.",
          ".####..",
          "######.",
          ".####..",
          "##..##.",
          ".......",
          "......."],
}


def main() -> None:
    font = bytearray(BASE.read_bytes())
    assert len(font) == 768
    for char, rows in EXTRA.items():
        start = (ord(char) - 32) * 8
        assert not any(font[start:start + 8]), f"{char} is already drawn"
        for index, row in enumerate(rows):
            assert len(row) == 7
            font[start + index] = sum(1 << bit for bit, dot in enumerate(row)
                                      if dot == "#")
    (ROOT / "assets/font7x8.bin").write_bytes(font)


if __name__ == "__main__":
    main()
