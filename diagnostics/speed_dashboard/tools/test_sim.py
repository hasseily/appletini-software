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


def check(speed, pal=False, text=False, poll_wait=0, env=1.0, rtc=True):
    sym = symbols()
    machine, _ = sim.run(speed=speed, seconds=30.0 + 6.0 * env, pal=pal,
                         text=text, poll_wait=poll_wait, env=env, clock=rtc)
    mem = machine.main

    def u24(address):
        return mem[address] | (mem[address + 1] << 8) | (mem[address + 2] << 16)

    clock = 1.015657 if pal else 1.020484
    errors = []
    assert mem[sym["std"]] == (1 if pal else 0), "frame rate not recognised"
    factor = u24(sym["hdfac"]) / 100
    if abs(factor - speed) > speed * 0.005 + 0.006:
        errors.append(f"factor {factor} at speed {speed}")
    headline = u24(sym["hdmhz"]) / 100
    want = speed * clock
    if not mem[sym["hdvalid"]] or abs(headline - want) > want * 0.005 + 0.006:
        errors.append(f"headline {headline} MHz, want {want:.2f}")
    # The independent spread loop estimates the wait of a $C019 read.
    wait = u24(sym["pollv"]) / 100
    want_wait = poll_wait / (speed * clock) if speed > 1 else 0.0
    if not mem[sym["pollvalid"]] or abs(wait - want_wait) > 0.5:
        errors.append(f"$C019 wait {wait} us, want {want_wait:.2f}")
    # the model's speed is exact, so the spread must be zero
    spread = u24(sym["jitv"]) / 1000
    if not mem[sym["jitvalid"]] or spread != 0:
        errors.append(f"spread {spread} %")
    # frames against the No-Slot Clock: the speed of the whole machine
    found = mem[sym["rtcok"]]
    whole = u24(sym["envv"]) / 100
    if not rtc:
        row = machine.text_screen().splitlines()[20][21:40] if text else ""
        if found or mem[sym["envvalid"]] or (text and row != "ENVIRONMENT X-.--  "):
            errors.append("a clock found where there is none")
    elif not found or not mem[sym["envvalid"]] or abs(whole - env) > env * 0.006:
        errors.append(f"environment {whole}, want {env}")
    rows, worst = 0, 0.0
    for index in range(NWL):
        entry = sym["wl_tab"] + index * WLSIZE
        name = bytes(mem[entry + 7:entry + 17]).decode().strip()
        visible = mem[sym["wl_slot"] + index] != 0xFF
        mode = mem[entry + 5] & 0x30
        if mode and visible != (mode == (0x10 if text else 0x20)):
            errors.append(f"{name} selected the wrong screen buffer")
        if not visible:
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
             f"{f' poll wait {poll_wait}' if poll_wait else ''}"
             f"{f' environment {env}' if env != 1 else ''}"
             f"{'' if rtc else ' no clock'}")
    print(f"{label}: headline {headline} MHz, factor {factor}, {rows} speed rows (worst {worst * 100:.2f} %), "
          f"$C019 wait {wait}, environment {whole if rtc else 'none'}, "
          f"{cells} cycle counts"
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


def environment():
    """The figure's six columns, and a clock that stops answering."""
    sym = symbols()
    machine, _ = sim.run(speed=1, seconds=12.0, text=True)
    mem, mpu = machine.main, machine.mpu
    ok = True

    def figure():
        return machine.text_screen().splitlines()[20][21:40]

    good = figure() == "ENVIRONMENT X1.00  "
    ok &= good
    print(f"environment row {figure()!r}{'' if good else ' FAIL'}")
    state = (mpu.pc, mpu.sp, mpu.a, mpu.x, mpu.y, mpu.p)
    for value, want in ((817, "8.17  "), (99999, "999.99"), (100000, "1000.0"),
                        (999994, "9999.9"), (1234567, "12345 "),
                        (12345678, "123456"), (None, "-.--  ")):
        mem[sym["envvalid"]] = 0 if value is None else 1
        for index in range(3):
            mem[sym["envv"] + index] = ((value or 0) >> (8 * index)) & 0xFF
        # call draw_envv and stop at its return, to $BF00
        mem[0x100 + mpu.sp] = 0xBE
        mem[0x100 + mpu.sp - 1] = 0xFF
        mpu.sp -= 2
        mpu.pc = sym["draw_envv"]
        machine.run(200000, stop_pc=0xBF00)
        got = figure()[13:]
        good = got == want
        ok &= good
        print(f"environment {value}: {got!r}{'' if good else ' FAIL'}")
    mpu.pc, mpu.sp, mpu.a, mpu.x, mpu.y, mpu.p = state
    # the clock stops answering: the figure goes at the next clock run,
    # and comes back when the clock does
    machine.clock = False
    machine.run(int(40 * 1020484))
    good = not mem[sym["rtcok"]] and figure()[13:] == "-.--  "
    ok &= good
    print(f"clock gone: {figure()!r}{'' if good else ' FAIL'}")
    machine.clock = True
    machine.run(int(40 * 1020484))
    good = bool(mem[sym["rtcok"]]) and figure() == "ENVIRONMENT X1.00  "
    ok &= good
    print(f"clock back: {figure()!r}{'' if good else ' FAIL'}")
    return ok


def main() -> int:
    ok = display()
    ok &= environment()
    ok &= check(1)
    ok &= check(1, text=True, pal=True, rtc=False)
    ok &= check(8, poll_wait=20, env=3.0)
    print("SPEED DASHBOARD SIM", "PASS" if ok else "FAIL")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
