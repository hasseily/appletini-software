#!/usr/bin/env python3
"""Pack a standalone player or the selector and both players onto SmartPort."""

import argparse
from pathlib import Path
import sys

MUSIC = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(MUSIC))
from doom.tools.mkdisk import TYPES, Volume, extract_prodos


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("system", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--editions", type=Path, nargs=2, metavar=("1MHZ", "33MHZ"),
                        help="include both players with the WIRE.SYSTEM selector")
    args = parser.parse_args()

    boot, prodos = extract_prodos(MUSIC / "doom/assets/ProDOS_2_4_3.po")
    disk = Volume("IRON.WIRE", 1600)
    disk.put(0, boot)
    disk.add_file("PRODOS", prodos, TYPES["SYS"], 0)
    systems = [("WIRE.SYSTEM", args.system)]
    if args.editions:
        systems.extend(zip(("WIRE1.SYSTEM", "WIRE33.SYSTEM"), args.editions))
    for name, path in systems:
        player = path.read_bytes()
        # The 2.4.3 boot loader rejects a SYS file of exactly $9F00 bytes.
        if not 0 < len(player) < 0xBF00 - 0x2000:
            parser.error(f"{len(player)} bytes for {name}, expected 1 to 40703")
        disk.add_file(name, player, TYPES["SYS"], 0x2000)
        print(f"{args.output}  /IRON.WIRE/{name}  {len(player)} bytes")
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_bytes(disk.finish())


if __name__ == "__main__":
    main()
