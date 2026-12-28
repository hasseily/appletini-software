#!/usr/bin/env python3
"""Assemble the Appletini desk accessory and make a 140 KiB ProDOS data disk."""

import hashlib
import os
from pathlib import Path
import struct
import subprocess

ROOT = Path(__file__).resolve().parent
BUILD = ROOT / "build"
DIST = ROOT / "dist"
DISK = "AppletiniA2D.po"
BLOCK = 512
BLOCKS = 280


def make_disk(panel):
    """A single sapling file. Fix the date so identical builds match."""
    aux, main = struct.unpack_from("<HH", panel)
    if not (0 < aux < 0x1400 and 0 < main < 0x1400 and len(panel) == 4 + aux + main):
        raise ValueError("Bad DeskTop accessory header or segment size")
    image = bytearray(BLOCKS * BLOCK)
    stamp = struct.pack("<HH", (26 << 9) | (12 << 5) | 28, 0)  # 2026-12-28
    # Blocks 0 and 1 have no boot code. The root directory spans 2..5.
    for n in range(2, 6):
        struct.pack_into("<HH", image, n * BLOCK, n - 1 if n > 2 else 0,
                         n + 1 if n < 5 else 0)
    root = 2 * BLOCK + 4
    image[root:root+14] = b"\xfdAPPLETINI.A2D"
    image[root+24:root+28] = stamp
    struct.pack_into("<BBBHHH", image, root + 30, 0xC3, 39, 13, 1, 6, BLOCKS)

    # File entry. The version bytes carry the mixed-case flags for Appletini.
    entry = root + 39
    count = (len(panel) + BLOCK - 1) // BLOCK
    image[entry:entry+10] = b"\x29APPLETINI"
    struct.pack_into("<BHH", image, entry + 16, 0xF1, 7, count + 1)
    image[entry+21:entry+24] = len(panel).to_bytes(3, "little")
    struct.pack_into("<4sHBH4sH", image, entry + 24, stamp, 0xBFC0, 0xE3,
                     0x0642, stamp, 2)

    # Block 6 holds the volume bitmap. Block 7 indexes the data at block 8.
    for n in range(count):
        image[7 * BLOCK + n] = 8 + n  # all block numbers fit in a byte
    image[8 * BLOCK:8 * BLOCK + len(panel)] = panel
    for n in range(8 + count, BLOCKS):
        image[6 * BLOCK + n // 8] |= 0x80 >> (n % 8)
    return image


def main():
    BUILD.mkdir(exist_ok=True)
    DIST.mkdir(exist_ok=True)
    tools = Path(os.environ.get("CC65_BIN", ""))
    obj = BUILD / "Appletini.o"
    panel = BUILD / "Appletini.da"
    subprocess.run([tools / "ca65", "--warnings-as-errors", "--listing",
                    BUILD / "Appletini.list", "-o", obj, ROOT / "src/appletini.s"], check=True)
    subprocess.run([tools / "ld65", "--warnings-as-errors", "-C", ROOT / "src/panel.cfg",
                    "-o", panel, obj], check=True)
    image = make_disk(panel.read_bytes())
    (DIST / DISK).write_bytes(image)
    print(f"{hashlib.sha256(image).hexdigest()}  dist/{DISK}")


if __name__ == "__main__":
    main()
