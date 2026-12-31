#!/usr/bin/env python3
"""Check SPEEDO's assembled MHz measurements under periodic $C019 stalls.

    python tools/test_speed_edge.py
"""

from test_cycle_edge import boot
from test_sim import NWL, WLSIZE


def read_value(mem, address):
    return int.from_bytes(mem[address:address + 3], "little") / 100


def check(pal, inverted, phase):
    machine, sym = boot(pal, inverted, phase)
    mem = machine.main
    machine.blocked = 0
    pages = range(sym["BIG"], sym["BIG"] + 4096, 256)
    before = [mem[p:p + 256] for p in pages]
    # Run the normal path from do_headline through the last speed row.
    if not machine.run(1200 * machine.frame_cycles, stop_pc=sym["do_cycles"]):
        raise AssertionError("Speed tests never completed")
    assert machine.blocked > 0
    assert mem[sym["hdvalid"]] == 1, "Missing headline"

    speed = float(machine.speed)
    want = speed * (1.015657 if pal else 1.020484)
    headline = read_value(mem, sym["hdmhz"])
    factor = read_value(mem, sym["hdfac"])
    errors = []
    if abs(factor - speed) > 0.005 * speed + 0.006:
        errors.append(f"Headline factor {factor:.2f}, expected {speed:.2f}")
    if abs(headline - want) > 0.005 * want + 0.006:
        errors.append(f"Headline {headline:.2f} MHz, expected {want:.3f}")

    rows = []
    for i in range(NWL):
        entry = sym["wl_tab"] + i * WLSIZE
        if mem[sym["wl_slot"] + i] == 0xFF or mem[entry + 5] & 0x80:
            continue  # hidden row or $C000 read time in microseconds
        name = mem[entry + 7:entry + WLSIZE].decode().strip()
        if mem[sym["wl_state"] + i] != 1:
            errors.append(f"{name} not measured")
            continue
        value = read_value(mem, sym["wl_val"] + i * 3)
        rows.append(value)
        if abs(value - want) > 0.005 * want + 0.006:
            errors.append(f"{name} {value:.2f} MHz, expected {want:.3f}")
    assert len(rows) == 9, errors
    worst = max(abs(value / want - 1) for value in rows)
    print(f"{50 if pal else 60} Hz {inverted=} {machine.blocked} stalls, "
          f"headline {headline:.2f} MHz ({factor:.2f}x), "
          f"{len(rows)} rows {min(rows):.2f} to {max(rows):.2f} MHz, "
          f"worst error {worst:.2%}")
    # A bad starting index can leave WRITE 4K looping on one page even
    # though the emulated instruction rate is exactly right.
    changed = sum(mem[p:p + 256] != old for p, old in zip(pages, before))
    assert changed == 16, f"WRITE 4K only touched {changed} pages"
    assert not errors, "\n".join(errors)


def host_multiplier():
    """Check both video standards with the same 65816 on two hosts."""
    machine, sym = boot(pal=False, inverted=False, phase=0)
    mem, mpu = machine.main, machine.mpu

    def call(label):
        mpu.sp = 0xFF
        mpu.stPushWord(0xBEFF)
        mpu.pc = sym[label]
        if not machine.run(200_000, stop_pc=0xBF00):
            raise AssertionError(f"{label} did not return")
        assert mpu.sp == 0xFF

    mem[sym["cpu"]] = 2
    mem[sym["frreq"]] = 4
    for std, clocks in enumerate((17030, 20280)):
        mem[sym["std"]] = std
        addr = sym["cyc6"]
        mem[addr:addr + 6] = (4 * clocks * 3).to_bytes(6, "little")
        mem[sym["machine"]] = 3  # enhanced //e with a 65816
        call("compute_factor")
        assert read_value(mem, sym["acc"]) == 3.00

        mem[sym["machine"]] = 5  # IIgs, fixed physical 60 Hz baseline
        for mhz, expected in ((102, 40), (258, 100), (260, 101),
                              (284, 110), (14665, 5684), (65536, 25402)):
            addr = sym["hdmhz"]
            mem[addr:addr + 3] = mhz.to_bytes(3, "little")
            call("compute_factor")
            assert read_value(mem, sym["acc"]) == expected / 100
            assert read_value(mem, addr) == mhz / 100
            if mhz == 14665:
                dest = sym["hdfac"]
                mem[dest:dest + 3] = mem[sym["acc"]:sym["acc"] + 3]
                call("draw_head")
                assert "X56.84" in machine.text_screen().splitlines()[4]
    print("IIgs 2.58 MHz baseline and //e 65816 factors passed at 50 and 60 Hz")


def rollover_math():
    """Check TAIL's low-byte wrap, including counts that end on a wrap."""
    machine, sym = boot(pal=False, inverted=False, phase=0)
    mem, mpu = machine.main, machine.mpu
    for first, last, batch, cost, frames in (
        (255, 1024, 1, 58, 2),
        (256, 1025, 1, 77, 2),
        (257, 1025, 2, 138, 2),
        (3584, 23135, 8, 77, 4),
    ):
        for name, value in (("first", first), ("last", last), ("itc", cost)):
            addr = sym[name]
            mem[addr:addr + 2] = value.to_bytes(2, "little")
        mem[sym["frreq"]] = frames
        mem[sym["cy_batch"]] = batch
        mpu.sp = 0xFF
        mpu.stPushWord(0xBEFF)
        mpu.pc = sym["compute_mhz"]
        if not machine.run(50_000, stop_pc=0xBF00):
            raise AssertionError("MHz arithmetic did not return")
        # Each completed nonfinal group of 256 takes the longer path.
        wraps = len(range(256, last, 256)) - len(range(256, first, 256))
        cycles = ((last - first) * cost + 8 * wraps) * batch
        addr = sym["cyc6"]
        assert int.from_bytes(mem[addr:addr + 6], "little") == cycles
        want = (cycles * 5992 + frames * 500_000) // (frames * 1_000_000)
        assert read_value(mem, sym["acc"]) == want / 100
    print("Pass counts on both sides of 256 and grouped MHz math passed")


def grouped_headline():
    # At 24x the first count crosses the grouping threshold.
    machine, sym = boot(pal=False, inverted=False, phase=0, speed=24)
    mem = machine.main
    if not machine.run(150 * machine.frame_cycles, stop_pc=sym["do_jitter"]):
        raise AssertionError("Grouped headline never completed")
    assert mem[sym["cy_batch"]] > 1 and mem[sym["hdvalid"]]
    headline = read_value(mem, sym["hdmhz"])
    factor = read_value(mem, sym["hdfac"])
    want = 24 * 1.020484
    assert abs(headline - want) <= 0.005 * want + 0.006
    assert abs(factor - 24) <= 0.005 * 24 + 0.006
    print(f"Grouped headline measured {headline:.2f} MHz ({factor:.2f}x)")


def rate_change():
    # Start the second edge search at the original rate, then accelerate
    # the CPU mid-trial. Its initial timing estimate can no longer be used.
    machine, sym = boot(pal=False, inverted=False, phase=0)
    mem, mpu = machine.main, machine.mpu
    mpu.sp = 0xFF
    mpu.stPushWord(0xBEFF)
    for _ in range(2):
        if not machine.run(3_000_000, stop_pc=sym["cy_bisect"]):
            raise AssertionError("Did not start both edge searches")
    # Keep the video phase continuous in the simulator's CPU-cycle units.
    mpu.processorCycles = round(machine.cycles * 4 / machine.speed)
    machine.speed = 4
    machine.frame_cycles = machine.frame_ticks * machine.speed
    if not machine.run(10_000_000, stop_pc=0xBF00):
        raise AssertionError("Headline hung after a speed change")
    assert mpu.sp == 0xFF and not mem[sym["hdvalid"]]
    assert mpu.p & mpu.CARRY
    print("Mid-measurement speed change produced no headline")


def lost_signal():
    # Lose the signal after vbl_probe. Neither a partial headline nor a
    # partial workload should produce a valid speed.
    for routine, level in (("do_headline", 0), ("do_workloads", 0x80)):
        machine, sym = boot(pal=False, inverted=False, phase=0)
        mem, mpu = machine.main, machine.mpu
        mem[sym["tmolim"]] = 1  # one 65536-poll timeout interval
        machine.stuck = level
        mpu.sp = 0xFF
        mpu.stPushWord(0xBEFF)
        mpu.pc = sym[routine]
        if not machine.run(5_000_000, stop_pc=0xBF00):
            raise AssertionError(f"{routine} hung after loss of $C019")
        assert machine.stuck_reads > 0 and mpu.sp == 0xFF
        assert not mem[sym["hdvalid"]]
        assert not any(mem[sym["wl_state"]:sym["wl_state"] + NWL])
    print("Lost frame signal produced no headline or workload results")


if __name__ == "__main__":
    lost_signal()
    rate_change()
    host_multiplier()
    rollover_math()
    grouped_headline()
    check(pal=False, inverted=False, phase=0)
    check(pal=True, inverted=True, phase=73)
