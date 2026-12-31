#!/usr/bin/env python3
"""Run SPEEDO's assembled CYCLES pass with periodic stalls on $C019.

    python tools/test_cycle_edge.py

Run a 65C02 at 2.78x and 16x with no accelerator ROM, speed switch or clock.
"""

from fractions import Fraction
import math

import sim
from test_sim import CYSIZE, NCY, ROOT, symbols

# Deviations of py65 from the 65C02 column, in cycles per instruction.
PY65_DELTA = {"ASL ABS,X": 1, "SED ADC CL": -1, "BRA": -1}


class PeriodicVideo(sim.Machine):
    """Make the I/O bus unavailable for 25 slots out of every 152."""

    def __init__(self, pal, inverted, phase, speed):
        super().__init__(sim.DEFAULT_ROM, speed, c074=False,
                         card=False, clock=False)
        self.frame_ticks = 20280 if pal else 17030
        self.frame_cycles = self.frame_ticks * self.speed
        self.inverted = inverted
        self.phase = phase
        self.blocked = 0
        self.stuck = None
        self.stuck_reads = 0

    def _io_read(self, address):
        if address != 0xC019:
            return super()._io_read(address)
        if self.stuck is not None:
            self.stuck_reads += 1
            return self.stuck
        # Wait until a free video tick, then sample the level at that tick.
        tick = math.ceil(self.cycles / self.speed)
        slot = (tick + self.phase) % 152
        if slot < 25:
            tick += 25 - slot
            self.blocked += 1
        self.mpu.processorCycles = math.ceil(tick * self.speed)
        active = tick % self.frame_ticks < 192 * 65
        return 0x80 if active != self.inverted else 0


def boot(pal, inverted, phase, speed=Fraction(139, 50)):
    sym = symbols()
    machine = PeriodicVideo(pal, inverted, phase, speed)
    mem, mpu = machine.main, machine.mpu
    machine.load(0x2000, (ROOT / "build" / sim.BIN).read_bytes())
    mem[0xBF98] = 0x83   # ProDOS machine ID for a 64K //e
    mpu.pc = 0x2000
    # Run the loader, CPU detection, slot setup and vbl_probe as on boot.
    if not machine.run(2_000_000, stop_pc=sym["do_headline"]):
        raise AssertionError("VBL probe failed")
    assert mem[sym["cpu"]] == 1
    assert mem[sym["std"]] == int(pal)
    assert mem[sym["cy_level"]] == (0 if inverted else 0x80)
    return machine, sym


def run_cycles(machine, sym):
    # Skip unrelated speed tests and catch the return from do_cycles.
    mpu = machine.mpu
    mpu.sp = 0xFF
    mpu.stPushWord(0xBEFF)
    mpu.pc = sym["do_cycles"]
    machine.blocked = 0
    if not machine.run(1200 * machine.frame_cycles, stop_pc=0xBF00):
        raise AssertionError("CYCLES hung")
    assert mpu.sp == 0xFF


def lost_signal():
    machine, sym = boot(pal=False, inverted=False, phase=0)
    machine.main[sym["tmolim"]] = 1  # one timeout interval of 65536 polls
    for level in (0, 0x80):
        machine.stuck = level
        machine.stuck_reads = 0
        run_cycles(machine, sym)
        assert 65_536 <= machine.stuck_reads <= 65_537
        start_state = sym["cy_state"]
        assert not any(machine.main[start_state:start_state + NCY])
    print("CYCLES timed out on both stuck levels without scoring a row")


def check_batch():
    # The empty loop needs multiple groups at 16x. Time a single row to
    # keep the regression short while exercising the shared calibration.
    machine, sym = boot(pal=False, inverted=False, phase=101, speed=16)
    mem = machine.main
    for i in range(1, NCY):
        mem[sym["cy_slot"] + i] = 0xFF
    run_cycles(machine, sym)
    assert mem[sym["cy_batch"]] > 1
    assert mem[sym["cy_state"]] == 1
    addr = sym["cy_res"]
    value = int.from_bytes(mem[addr:addr + 2], "little")
    assert abs(value - 200) <= 12
    print(f"16x grouped run measured LDA # at {value / 100:.2f} cycles")


def check(pal, inverted, phase, fault=False):
    machine, sym = boot(pal, inverted, phase)
    mem = machine.main
    if fault:
        # Replace eight LDA #$55 instructions with LDA $55 (+1 cycle each)
        # in RAM only. Keep the reference table and the loop intact.
        start = sym["t_ldaimm"]
        assert mem[start:start + 16] == bytes([0xA9, 0x55]) * 8
        mem[start:start + 16:2] = bytes([0xA5]) * 8

    run_cycles(machine, sym)
    assert machine.blocked > 0

    errors = []
    measured = matches = 0
    worst = 0
    for i in range(NCY):
        entry = sym["cy_tab"] + i * CYSIZE
        expected = mem[entry + 5]  # 65C02 column
        if not expected:
            continue
        name = mem[entry + 8:entry + CYSIZE].decode().strip()
        state = mem[sym["cy_state"] + i]
        addr = sym["cy_res"] + 2 * i
        value = int.from_bytes(mem[addr:addr + 2], "little")
        offset = 1 if fault and name == "LDA #" else PY65_DELTA.get(name, 0)
        actual = expected + offset
        error = abs(value - actual * 100)
        measured += 1
        matches += state == 1
        worst = max(worst, error)
        if state != (2 if offset else 1) or error > 12:
            errors.append(f"{name} expected {actual} cycles, got {value / 100:.2f}, "
                          f"state {state}")
    print(f"{50 if pal else 60} Hz {inverted=} {fault=} {machine.blocked} stalls, "
          f"{matches}/{measured} match, worst error {worst / 100:.2f} cycles")
    assert measured == 27
    assert not errors, "\n".join(errors)


if __name__ == "__main__":
    lost_signal()
    check_batch()
    check(pal=False, inverted=False, phase=0)
    check(pal=True, inverted=True, phase=73, fault=True)
