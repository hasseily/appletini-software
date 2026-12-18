"""Compare guest RAM at GSLA frame boundaries with an independent decoder."""
import argparse
import re
import sys

from build import BUILD, DEFAULT, HERE, MASTER, ROOT, build, pack_raw, prodos
from gsla import MODES, SHR4, check, frames

sys.path.insert(0, str(ROOT / "tools/appletini"))
sys.path.insert(1, str(ROOT / "libtini/tools"))
import cli
import native_emulator

ROM = ROOT / "libtini/build-inputs/native-roms"
DISK = HERE / "GSLA.hdv"


class Player:
    def __init__(self, path, profile="ultrawarp", video="ntsc"):
        self.disk = path
        labels = (BUILD / "labels.txt").read_text()
        self.addr = {k: int(v, 16) for k, v in re.findall(r"(\w+)\s*=\s*\$([a-f0-9]+)", labels)}
        args = ["debug", "--disk", str(path), "--rom", str(ROM / "Apple2e_Enhanced.rom"),
                "--banks", "1", "--profile", profile, "--video", video]
        if path == DISK:
            args += ["--boot", "--slot7-rom", str(ROM / "smartport_a2retronet_style_c700.mem"),
                     "--slot7-c8-rom", str(ROM / "smartport_a2retronet_style_c800.mem")]
        else:
            args += ["--system", "GSLA.SYSTEM"]
        self.m = cli.Machine(cli.parser().parse_args(args))
        self.stop("menu_wait")

    def key(self, k):
        cli.command(self.m, {"cmd": "input", "kind": "key", "x": ord(k)})

    def stop(self, target):
        self.m.run(steps=1)
        names = {target, "error", "io_error", "invalid", "need_aux"}
        r = self.m.run(steps=10000000, breakpoints=[self.addr[x] for x in names])
        pc = self.m.get("pc")
        check(pc == self.addr[target], f"wanted {target}, got {pc:#06x}, {r['reason']}")

    def menu(self):
        self.key("\x1b")
        self.stop("menu_wait")
        sw = self.m.state()["switches"]
        check(self.m.get("newvideo") == 1 and sw["text"] and not sw["col80"],
              "did not restore 40-column text")

    def released(self, target, label):
        # The renderer samples the video write generation at line zero.
        # It needs two successive samples with no intervening display writes.
        period = self.m.get("frame_ticks")
        start = self.m.get("ticks")
        writes = self.m.get("video_writes")
        self.stop(target)
        check(self.m.get("video_writes") == writes, f"{label} wrote during display hold")
        end = self.m.get("ticks")
        edges = end//period - start//period
        check(edges >= 2 and end-start >= period,
              f"{label} released too early ({edges} line-zero markers)")

    def verify(self, index, program):
        title, mode, first, second = program
        self.key(str(index))
        self.stop("select_video")
        paged = mode.endswith(("i", "p"))
        if paged:
            self.released("begin_loop", title + " INIT")
        else:
            self.stop("begin_loop")
        kind = MODES.index(mode.rstrip("ip"))
        base, size = (1024, 2048) if kind >= 4 else (8192, 16384 if kind else 32768)
        banks = [("aux0" if second or not kind else "main", first)]
        if second:
            banks.append(("main", second))
        streams = [frames(prodos.read_file(self.disk, name), size) for _, name in banks]
        if kind:
            sw = self.m.state()["switches"]
            check(self.m.get("newvideo") == 1 and not sw["text"] and sw["hires"] == (kind < 4)
                  and sw["col80"] == bool(second) and not sw["page2"]
                  and bool(self.m.get("dhires")) == bool(second), title+" switches")
        else:
            check(self.m.get("newvideo") == 193, title+" SHR disabled")
        previous = None
        for j, expected in enumerate(zip(*streams, strict=True)):
            if j:
                self.stop("frame_ready")
            for (bank, name), raw in zip(banks, expected):
                actual = self.m.read(bank, base, size)
                if actual != raw:
                    off = next(k for k in range(size) if actual[k] != raw[k])
                    raise AssertionError(f"{name} frame {j} {bank} at {base+off:#06x} "
                                         f"got {actual[off]:02x}, wanted {raw[off]:02x}")
            if j and paged and expected != previous:
                self.released("next_frame", f"{title} frame {j}")
            previous = expected
        self.stop("begin_loop")
        self.stop("frame_ready")
        self.menu()
        print(f"{title}  {j+1} states and repeat OK", flush=True)

    def controls(self):
        self.key("O")
        self.stop("name_wait")
        for c in "WATER.GSLX\bA\r":
            self.key(c)
            self.m.run(steps=500)
        self.key("\r")
        self.stop("frame_ready")
        self.key(" ")
        one = self.m.read("aux0", 8192, 32768)
        self.m.run(frames=8)
        check(one == self.m.read("aux0", 8192, 32768), "pause")
        self.key("\x15")
        self.stop("frame_ready")
        check(one != self.m.read("aux0", 8192, 32768), "step")
        self.key(" ")
        self.stop("frame_ready")
        self.menu()


def exercise(profile, video, small):
    p = Player(DISK, profile, video)
    try:
        if small:
            # Exercise the 64K code path without claiming to emulate a II+ bus.
            p.m.write("main", p.addr["has_aux"], b"\0")
        for i, program in enumerate(DEFAULT, 1):
            if small and program[3]:
                p.key(str(i))
                p.stop("need_aux")
                p.stop("error")
                p.m.run(steps=2000)
                p.key("\r")
                p.stop("menu_wait")
            else:
                p.verify(i, program)
        p.controls()
    finally:
        p.m.close()


def fixtures():
    programs, files = [], {}
    for i, (mode, selector) in enumerate([("shr", 2), ("shri", 3), ("shrp", 1),
                                          ("hgrp", 0), ("dhgrp", 0), ("mixi", 0),
                                          ("gri", 0), ("dgrp", 0)]):
        banks = 1 if mode in ("shr", "hgrp", "gri") else 2
        size = 32768 if mode.startswith("shr") else (2048 if mode in ("gri", "dgrp") else 16384)
        raw = bytearray((i+3*j+j//37) & 255 for j in range(size*banks))
        if selector:
            for n in range(banks):
                p = n*size
                raw[p+32000:p+32256] = bytes(256)
                raw[p+0x7dfc:p+0x7e00] = SHR4
                raw[p+0x7e01:p+0x8000:2] = bytes([selector*16])*256
        other = raw.copy()
        for j in range(0, len(other), 317):
            other[j] ^= 0x0f
        streams = pack_raw(mode, [bytes(raw), bytes(other)], 1)
        names = [f"TEST{i}.{j}" for j in range(banks)]
        files.update(zip(names, streams, strict=True))
        programs.append((f"TEST {mode.upper()} {selector}", mode, names[0],
                         names[1] if banks == 2 else ""))
    return programs, files


def test_other_modes():
    # Test a separate catalog without changing the demo disk.
    save = {p: p.read_bytes() for p in (BUILD / "labels.txt", BUILD / "catalog.a65",
                                        BUILD / "GSLA.SYSTEM", BUILD / "volume.hdv")}
    try:
        programs, files = fixtures()
        path = BUILD / "test.hdv"
        build(programs, files, path)
        p = Player(path)
        try:
            for i, program in enumerate(programs, 1):
                p.verify(i, program)
        finally:
            p.m.close()
        # Invalid dictionary address and reserved command must both fail closed.
        for broken in (b"\x00\x80\xff\x1f", b"\x04\x00\x00\x20"):
            malformed = bytearray(files["TEST0.0"])
            malformed[28:32] = broken
            prodos.build_image(path, "GSLA", MASTER, [
                ("GSLA.SYSTEM", 255, 8192, (BUILD / "GSLA.SYSTEM").read_bytes()),
                ("TEST0.0", 194, 32773, bytes(malformed))])
            p = Player(path)
            try:
                p.key("1")
                p.stop("invalid")
            finally:
                p.m.close()
    finally:
        for path, data in save.items():
            path.write_bytes(data)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cc", help="GCC executable for native_emulator")
    args = parser.parse_args()
    if args.cc:
        library = native_emulator.build(args.cc)
        cli.build_library = lambda: library
    check(prodos.read_file(DISK, "GSLA.SYSTEM") == (BUILD / "GSLA.SYSTEM").read_bytes(),
          "rebuild the demo first")
    for profile, video, small in [("vtw33", "pal", False), ("vtw33", "ntsc", False),
                                  ("turbo-f122", "pal", False),
                                  ("mhz1", "ntsc", True)]:
        print(profile, video, "64K branch" if small else "128K", flush=True)
        exercise(profile, video, small)
    test_other_modes()
    print("GSLA checks passed")
