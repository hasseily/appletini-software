"""Run the disk's 6502 code with scripted DeskTop keys and SmartPort replies."""
from pathlib import Path
import struct
import sys

from py65.devices.mpu6502 import MPU

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
from check_build import DISK, read_disk

PANEL = read_disk((ROOT / "dist" / DISK).read_bytes())
AUX_SIZE, MAIN_SIZE = struct.unpack_from("<HH", PANEL)
GS_SPEED = "vtw.iigs.speed"
MIRROR = "vtw.iigs.video_mirror"
BLEND = "video.iigs.640_blend"
SPEED_ROW = "]]]]\n\n"  # Speed, then two Down keys


class MainMemory(bytearray):
    """The DA publishes its reply using RAMWRT while reading from Main."""
    write_aux = False

    def __setitem__(self, addr, value):
        if addr == 0xC005 or addr == 0xC004:
            self.write_aux = addr == 0xC005
        elif self.write_aux:
            self.aux[addr] = value
        else:
            super().__setitem__(addr, value)


class Panel:
    def __init__(self, version, settings, live=255):
        self.version = version.encode("ascii")
        self.settings = settings
        self.live = live
        self.edits = []
        self.request = 0
        self.screen = []
        self.main = MainMemory(65536)
        self.aux = bytearray(65536)
        self.main.aux = self.aux
        self.main[0x800:0x800 + MAIN_SIZE] = PANEL[4 + AUX_SIZE:]
        self.aux[0x800:0x800 + AUX_SIZE] = PANEL[4:4 + AUX_SIZE]
        self.main[0xC701], self.main[0xC705], self.main[0xC7FF] = 0x20, 3, 10
        self.cpu = MPU(memory=self.main, pc=0x800)
        self.keys("")

    def smartport(self, command, params):
        mem = self.main
        buf, selector = struct.unpack_from("<HB", mem, params + 2)
        assert mem[params:params + 2] == b"\x03\x00"
        if command == 0 and selector == 3:
            data = bytes(8) + b"\x0cAppletini SP" + bytes(8)
        elif command == 4:
            length, proto, op, req = struct.unpack_from("<HBBH", mem, buf)
            assert selector == 0x89 and proto == 2 and req and req != self.request
            assert op in (1, 2)
            self.request = req
            if op == 2:
                key, value = mem[buf + 6:buf + 2 + length].decode("ascii").split("=")
                assert key in self.settings, key
                self.edits.append((key, value))
                self.settings[key] = value
            data = b""
        else:
            assert command == 0 and selector == 0x89
            text = "".join(f"{k}={v}\n" for k, v in self.settings.items()).encode("ascii")
            if not self.request:
                text = b""
            assert len(text) <= 384
            data = bytearray(128) + text
            struct.pack_into("<4sBBHHHHBB16s", data, 0, b"ACFG", 2, 0, 126, len(text),
                             0, len(text), 0, 2 if self.request else 0, self.version)
            struct.pack_into("<HBBB", data, 96, self.request, self.live, 0, int(GS_SPEED in self.settings))
        mem[buf:buf + len(data)] = data
        self.cpu.x, self.cpu.y = len(data) & 255, len(data) >> 8
        self.cpu.p &= ~MPU.CARRY

    def keys(self, keys):
        """Stop just before the next GetEvent. Capture the last page drawn."""
        cpu = self.cpu
        events = iter(keys.encode("ascii"))
        for _ in range(1_000_000):
            pc, mem = cpu.pc, cpu.memory
            if pc == 0xD00F:  # Return from a Main call.
                assert not self.main.write_aux
                self.aux[:0x200] = self.main[:0x200]
                cpu.memory = self.aux
                cpu.pc = cpu.stPopWord() + 1
                continue
            if mem[pc] != 0x20:  # JSR
                cpu.step()
                continue
            target = cpu.WordAt(pc + 1)
            if target == 0xD000:  # DeskTop's Main to Aux trampoline
                cpu.memory = self.aux
                cpu.pc = cpu.a + 256 * cpu.x
            elif target == 0xD00F:
                address = cpu.a + 256 * cpu.x
                if address == 0x4009:  # SystemTask
                    cpu.pc += 3
                    continue
                cpu.stPushWord(pc + 2)
                self.main[:0x200] = self.aux[:0x200]  # DeskTop keeps ALTZP on.
                cpu.memory = self.main
                cpu.stPushWord(0xD00E)
                cpu.pc = address
            elif target in (0x4000, 0x4003, 0xC70D):
                method, arg = struct.unpack_from("<BH", mem, pc + 3)
                if target == 0xC70D:
                    self.smartport(method, arg)
                elif target == 0x4000:
                    if method == 0x2A:  # GetEvent
                        key = next(events, None)
                        if key is None:
                            return self.screen
                        mem[arg:arg + 3] = bytes((3, key, 0))
                    elif method == 0x3C:  # GetWinPort
                        cpu.p |= MPU.ZERO
                    elif method in (0x5D, 0x62):  # DrawString / DrawStringCentered
                        text = mem[arg + 1:arg + 1 + mem[arg]].decode("ascii")
                        if text == "Display":
                            self.screen.clear()
                        self.screen.append(text)
                cpu.pc += 6
            else:
                cpu.step()
        raise AssertionError(f"DeskTop event timeout at {cpu.pc:04X}")


def gs(version, saved="1", live=1, ram="8", blend=None):
    settings = {"vtw.enabled": "ON", "vtw.iigs.local_ram": ram,
                GS_SPEED: saved, MIRROR: "OFF", "video.blur": "OFF", "video.glow": "LIGHT"}
    if blend is not None:
        settings[BLEND] = blend
    return Panel(version, settings, live)


def check_order(panel, key, order):
    panel.keys(SPEED_ROW)
    for step in (1, -1):
        for i in range(1, len(order) + 1):
            panel.keys("+" if step == 1 else "-")
            expected = (key, order[(i * step) % len(order)])
            assert panel.edits and panel.edits[-1] == expected, (panel.version, expected, panel.edits)
    assert len(panel.edits) == 2 * len(order)


def main():
    for version in ("F1.4.0", "F1.4.1dev6", "F1.4.1dev7", "F1.4.1dev10", "F1.4.1"):
        new = version not in ("F1.4.0", "F1.4.1dev6")
        check_order(gs(version), GS_SPEED, "1923456780" if new else "12345670")
        for cpu in ("65C02", "65816"):
            for turbo in ("OFF", "ON"):
                panel = Panel(version, {"vtw.enabled": "ON", "vtw.cpu": cpu,
                                        "vtw.speed": "0", "vtw.turbo.enabled": turbo})
                order = "0123456" + ("8" if new and cpu == "65816" else "")
                check_order(panel, "vtw.speed", order + ("7" if turbo == "ON" else ""))
        print(f"PASS {version} IIgs and //e presets in both directions, TURBO off/on")

    for version, next_id in (("F1.4.0dev79", "2"), ("F1.4.1dev", "2"), ("unknown", "2"),
                             ("F1.4.10", "9"), ("F1.10.0dev1", "9")):
        panel = gs(version)
        panel.keys(SPEED_ROW + "+")
        assert panel.edits == [(GS_SPEED, next_id)], (version, panel.edits)
    for version, previous in (("F1.4.0", "6"), ("F1.4.1dev10", "8")):
        panel = Panel(version, {"vtw.cpu": "65816", "vtw.speed": "CUSTOM", "vtw.turbo.enabled": "OFF"})
        assert "Custom" in panel.keys(SPEED_ROW)
        panel.keys("-+")
        assert panel.edits == [("vtw.speed", previous), ("vtw.speed", "0")]
    print("PASS version fallback and custom divider")

    panel = gs("F1.4.0")
    assert "640 Blend" not in panel.keys("]]]")
    panel.keys("]\n\n\n+")
    assert panel.edits == [(MIRROR, "ON")]
    for saved, live, expected in (("8", 9, "2.6 MHz (Stock)"), ("9", 8, "66.67 MHz"),
                                  ("99", 255, "--")):
        panel = gs("F1.4.1dev10", saved, live, "motherboard", "OFF")
        panel.keys("\n" * 5 + "+")  # Glow must still be locked with Blur off.
        assert not panel.edits
        screen = panel.keys("]")
        assert "IIgs" in screen and screen[screen.index("Running speed") + 1] == expected, screen
        assert "640 Blend" in panel.keys("]]")
        panel.keys("\n\n\n\n+")
        screen = panel.keys("]\n\n\n+")
        assert "Motherboard" in screen and screen[screen.index("Mirror next boot") + 1] == "On", screen
        assert panel.edits == [(BLEND, "ON")] and panel.settings[MIRROR] == "OFF"
    panel = gs("F1.4.1dev10", blend="ON")
    panel.settings["video.gamma"] = "100"
    panel.keys("]]]\n\n\n\n")
    del panel.settings[BLEND]
    assert "640 Blend" not in panel.keys("R")
    panel.keys("+")
    assert panel.edits == [("video.gamma", "105")]  # Selection moved to the last visible row.
    print("PASS IIgs host detection, live overrides, optional blend and forced mirror")


if __name__ == "__main__":
    main()
