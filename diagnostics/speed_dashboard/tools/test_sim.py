#!/usr/bin/env python3
"""Check the dashboard's arithmetic on the cycle-exact py65 //e model.

    python tools/test_sim.py

At each speed factor the model is exact, so the program must report that
factor on every speed row and the 65C02 cycle count for every instruction.
py65 itself is one cycle off for three instructions (BRA, ASL abs,X and
decimal ADC); the Appletini 65C02 core is not (see tools/rtl_test.sh).
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(HERE))

import sim  # noqa: E402

PY65_OFF = {"ASL ABS,X", "SED ADC CL", "BRA"}
NWL, NCY, WLSIZE, CYSIZE = 13, 42, 17, 18


def symbols():
    table = {}
    for line in (ROOT / "build/speedo.sym").read_text().splitlines():
        match = re.match(r"\s*(\w+)\s*=\s*\$([0-9a-fA-F]+)", line)
        if match:
            table[match.group(1)] = int(match.group(2), 16)
    return table


def check(speed, pal=False, text=False, poll_wait=0):
    sym = symbols()
    machine, _ = sim.run(speed=speed, seconds=30.0, pal=pal, text=text,
                         poll_wait=poll_wait)
    mem = machine.main

    def u24(address):
        return mem[address] | (mem[address + 1] << 8) | (mem[address + 2] << 16)

    clock = 1.015657 if pal else 1.020484
    errors = []
    assert mem[sym["std"]] == (1 if pal else 0), "frame rate not recognised"
    factor = u24(sym["hdfac"]) / 100
    if abs(factor - speed) > speed * 0.005 + 0.006:
        errors.append(f"factor {factor} at speed {speed}")
    # the wait of a $C019 read, which the two-run measure must cancel
    wait = u24(sym["pollv"]) / 100
    want_wait = poll_wait / (speed * clock) if speed > 1 else 0.0
    if not mem[sym["pollvalid"]] or abs(wait - want_wait) > 0.5:
        errors.append(f"$C019 wait {wait} us, want {want_wait:.2f}")
    # the model's speed is exact, so the spread must be zero
    spread = u24(sym["jitv"]) / 1000
    if not mem[sym["jitvalid"]] or spread != 0:
        errors.append(f"spread {spread} %")
    rows, worst = 0, 0.0
    for index in range(NWL):
        entry = sym["wl_tab"] + index * WLSIZE
        name = bytes(mem[entry + 7:entry + 17]).decode().strip()
        if mem[sym["wl_slot"] + index] == 0xFF:
            continue
        if not mem[sym["wl_state"] + index]:
            errors.append(f"{name}: not measured")
            continue
        rows += 1
        if mem[entry + 5] & 0x80:
            continue                      # microseconds, not MHz
        mhz = u24(sym["wl_val"] + index * 3) / 100
        want = speed * clock
        worst = max(worst, abs(mhz - want) / want)
        if abs(mhz - want) > want * 0.005 + 0.006:
            errors.append(f"{name}: {mhz} MHz, want {want:.2f}")
    off, cells = set(), 0
    for index in range(NCY):
        entry = sym["cy_tab"] + index * CYSIZE
        name = bytes(mem[entry + 8:entry + 18]).decode().strip()
        if mem[sym["cy_slot"] + index] == 0xFF:
            continue
        state = mem[sym["cy_state"] + index]
        if state == 0:
            errors.append(f"{name}: not measured")
        cells += 1
        if state == 2:
            off.add(name)
    if off != PY65_OFF:
        errors.append(f"cycle counts off: {sorted(off)}")
    label = (f"speed {speed}{' 50 Hz' if pal else ''}{' text' if text else ''}"
             f"{f' poll wait {poll_wait}' if poll_wait else ''}")
    print(f"{label}: factor {factor}, {rows} speed rows (worst {worst * 100:.2f} %), "
          f"$C019 wait {wait}, {cells} cycle counts"
          f"{'' if not errors else ' FAIL'}")
    for error in errors:
        print("  " + error)
    return not errors


def display():
    """Super Hi-Res starts only where it shows; T switches only there."""
    ok = True
    for card, keys, want in ((True, "", True), (False, "", False),
                             (True, "T", False), (False, "T", False),
                             (False, "V", True)):
        machine, _ = sim.run(speed=8, seconds=6.0, card=card, keys=keys)
        shr = bool(machine.newvideo & 0x80)
        good = shr == want
        ok &= good
        print(f"display card={card} keys={keys!r}: "
              f"{'SHR' if shr else 'text'}{'' if good else ' FAIL'}")
    return ok


def main() -> int:
    ok = display()
    ok &= check(1)
    ok &= check(1, text=True)
    ok &= check(1, pal=True)
    ok &= check(4)
    ok &= check(8, poll_wait=20)
    print("SPEED DASHBOARD SIM", "PASS" if ok else "FAIL")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
