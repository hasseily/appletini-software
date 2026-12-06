#!/usr/bin/env python3
"""Run the speed dashboard on the py65 Apple //e model and save its screen.

    python tools/sim.py [--speed N] [--seconds S] [--text] [--keys "C"]
                        [--out build/screen.png]

The model is cycle exact, so at any --speed every speed row must read the
speed asked for and every cycle count must match the 65C02 column. This is
a check of the program's own arithmetic and cycle tables, not of the card.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(HERE))

import a2sim  # noqa: E402

BIN = "speedo.bin"
DEFAULT_ROM = ROOT.parents[2] / "appletini-one/docs/Apple2e_Enhanced.rom"


class Machine(a2sim.Machine):
    """The //e model plus the TransWarp speed register at $C074 and,
    with card set, the Appletini's slot 7 ROM fingerprint."""

    CARD_ROM = {0x01: 0x20, 0x03: 0x00, 0x05: 0x03, 0x07: 0x00,
                0x0B: 0x23, 0x0C: 0xC7, 0xFE: 0xD7}

    def __init__(self, rom, speed, c074=True, poll_wait=0, card=True):
        super().__init__(rom, speed=speed)
        self.card = card
        self.full_speed = speed
        self.c074 = c074
        self.poll_wait = poll_wait      # CPU cycles a $C019 read is held

    def __getitem__(self, address):
        if (self.card and (address & 0xFF00) == 0xC700
                and not self.sw["intcxrom"]):
            return self.CARD_ROM.get(address & 0xFF, 0xFF)
        return super().__getitem__(address)

    def _io_read(self, address):
        if (address & 0xFF) == 0x19 and self.speed > 1:
            self.mpu.processorCycles += self.poll_wait
        return super()._io_read(address)

    def _io_write(self, address, value):
        if (address & 0xFF) == 0x74 and self.c074:
            self.speed = 1 if value & 1 else self.full_speed
            self.frame_cycles = a2sim.FRAME_CYCLES_1MHZ * self.speed
            return
        super()._io_write(address, value)


def run(speed=1, seconds=14.0, text=False, keys="", rom=DEFAULT_ROM,
        c074=True, pal=False, poll_wait=0, card=True):
    a2sim.FRAME_CYCLES_1MHZ = 20280 if pal else 17030
    machine = Machine(rom, speed, c074, poll_wait, card)
    binary = (ROOT / "build" / BIN).read_bytes()
    machine.load(0x2000, binary)
    # ProDOS global page: a 128K //e, or a 64K machine for the text display
    machine.main[0xBF98] = 0x83 if text else 0xB3
    machine.mpu.pc = 0x2000
    if keys:
        machine.press(keys, at_cycle=int(seconds * 0.5 * 1020484 * speed),
                      gap=int(1020484 * speed * 0.3))
    quit_seen = machine.run(int(seconds * 1020484 * speed), stop_pc=0xBF00)
    return machine, quit_seen


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--speed", type=int, default=1)
    parser.add_argument("--seconds", type=float, default=14.0)
    parser.add_argument("--text", action="store_true")
    parser.add_argument("--pal", action="store_true")
    parser.add_argument("--no-c074", action="store_true")
    parser.add_argument("--no-card", action="store_true",
                        help="a stock 128K //e: no Super Hi-Res card")
    parser.add_argument("--poll-wait", type=int, default=0,
                        help="CPU cycles to hold each $C019 read above 1x")
    parser.add_argument("--keys", default="")
    parser.add_argument("--rom", default=str(DEFAULT_ROM))
    parser.add_argument("--out", default=str(ROOT / "build/screen.png"))
    args = parser.parse_args()
    machine, quit_seen = run(args.speed, args.seconds, args.text, args.keys,
                             args.rom, not args.no_c074, args.pal,
                             args.poll_wait, not args.no_card)
    print(f"cycles {machine.cycles}, pc ${machine.mpu.pc:04X}, "
          f"quit {quit_seen}, NEWVIDEO ${machine.newvideo:02X}")
    if machine.newvideo & 0x80:
        machine.shr_image().save(args.out)
        print("wrote", args.out)
    else:
        print(machine.text_screen())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
