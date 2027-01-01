"""Check the demonstration panel while it is open in GSSquared.

    python tools/check_demo.py [PAGES.png]

The demonstration panel uses the real transport code with a stand-in for
the firmware service. This script changes settings through the test
mailbox, then compares the settings text of the service and of the panel
with the text that it expects. It also checks a refused change and a
change that the card accepts with a message. With a file name it saves a
picture of each page.
"""
import re
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tools"))

import build  # noqa: E402
import gs2_drive as g  # noqa: E402

FAILS = []


def check(name, good, detail=""):
    print(("ok    " if good else "FAIL  ") + name + (f": {detail}" if detail and not good else ""))
    if not good:
        FAILS.append(name)


class Panel:
    def __init__(self):
        self.client, _ = g.connect()
        self.code, self.data, segment = {}, {}, "CODE"
        for line in (ROOT / "build/demo/cdev.lst").read_text().splitlines():
            if ".segment" in line:
                segment = "BSS" if '"BSS"' in line else "CODE" if '"CODE"' in line else segment
            match = re.match(r"([0-9A-F]{6})r \d  (?:[0-9A-Fx]{2} )* *(\w+):", line)
            if match:
                (self.code if segment == "CODE" else self.data)[match.group(2)] = int(match.group(1), 16)
        length = int(re.search(r"^CODE\s+\w+\s+\w+\s+(\w+)",
                               (ROOT / "build/demo/cdev0.map").read_text(), re.M).group(1), 16)
        hits = []
        for bank in range(2, 0x40):
            hits = self.client.find_mem(g.T.MEM_MAIN, bank << 16, 0x10000, b"ATNIMBOX")
            if hits:
                break
        if not hits:
            raise SystemExit("the demonstration panel is not open")
        self.base = hits[0] + 8 - self.code["mailbox_id"]
        self.bss = self.base + length

    def read(self, name, length):
        return self.client.read_mem(g.T.MEM_MAIN, self.bss + self.data[name], length)

    def text(self, name):
        return self.read(name, 4096).split(b"\0")[0].decode("ascii", "replace")

    def status(self):
        return self.read("statusbuf", 62).decode("ascii", "replace").rstrip()


def main():
    panel = Panel()
    lines = build.demo_text()
    order = [line.split("=", 1)[0] for line in lines]
    expected = dict(line.split("=", 1) for line in lines)
    items = {item["key"]: (100 + i, item) for i, item in enumerate(build.ITEMS)}
    page_of = {item["key"]: page for page, (_, entries) in
               enumerate(build.settings.PAGES, 1) for item in entries}

    def change(key, index):
        ident, item = items[key]
        g.hit(panel.client, 1, page_of[key])
        g.hit(panel.client, ident, index if item["kind"] == "check" else index + 1)
        return item["values"][index]

    def texts(name):
        want = "".join(f"{key}={expected[key]}\n" for key in order)
        check(f"{name}: text of the service", panel.text("svc_text") == want)
        # The panel adds a line end and a zero after the text it reads.
        check(f"{name}: text in the panel", panel.text("cfgbuf") == want + "\n")

    def snapshot():
        data = "".join(f"{k}={expected[k]}\n" for k in order).encode("ascii")
        panel.client.write_mem(g.T.MEM_MAIN, panel.bss + panel.data["svc_text"], data + b"\0")
        panel.client.write_mem(g.T.MEM_MAIN, panel.bss + panel.data["svc_len"],
                               len(data).to_bytes(2, "little"))

    def shown(key):
        offset = (items[key][0] - build.FIRST_ID) * 2
        return int.from_bytes(panel.read("shown", offset + 2)[offset:], "little")

    check("open", panel.status() == "Appletini firmware F1.4.1dev10", panel.status())
    texts("open")
    for key, index in (("vtw.iigs.speed", 3), ("video.pixel_mask", 4),
                       ("phasor.eq.treble", 0), ("mouse.sensitivity", 10)):
        expected[key] = change(key, index)
        check(f"set {key}={expected[key]}", panel.status() == "Setting changed.",
              panel.status())
    texts("after changes")

    def locked(key, index, reason):
        g.hit(panel.client, 1, page_of[key])
        before = panel.read("transaction", 2)
        g.hit(panel.client, items[key][0], index + 1)
        check(reason, panel.read("transaction", 2) == before)

    speed = "vtw.iigs.speed"
    ram = "vtw.iigs.local_ram"
    mirror = "vtw.iigs.video_mirror"
    blend = "video.iigs.640_blend"

    def speed_page():
        g.hit(panel.client, 1, page_of[blend])
        g.hit(panel.client, 1, page_of[speed])

    # Exercise the real parser and pop-up resources using the version field
    # cached when the panel opened. Config version 126 covers both menus.
    for version, extended in (("F1.4.0", False), ("F1.4.1dev6", False),
                              ("F1.4.1dev7", True), ("F1.4.1", True),
                              ("F1.10.0dev1", True), ("unknown", False),
                              ("F1.4.1dev10", True)):
        panel.client.write_mem(g.T.MEM_MAIN, panel.base + panel.code["msg_version"],
                               version.encode().ljust(16, b"\0"))
        speed_page()
        check(f"speed menu for {version}", panel.read("extended_speeds", 2)
              == int(extended).to_bytes(2, "little"))
        order_ids = build.settings.GS_SPEED_ORDER if extended else build.settings.LEGACY_SPEED_ORDER
        check(f"saved speed mapped on {version}", shown(speed) == order_ids.index(int(expected[speed])) + 1)
        if version == "F1.4.0":
            g.hit(panel.client, items[speed][0], 8)
            expected[speed] = "0"
            texts("legacy TURBO")
    for preset in (8, 9):
        index = build.settings.GS_SPEED_ORDER.index(preset)
        expected[speed] = change(speed, index)
        speed_page()
        check(f"saved and running ID {preset}", shown(speed) == index + 1 and
              panel.status().startswith(f"Running at {build.settings.GS_SPEEDS[preset]}."), panel.status())
        texts(f"preset {preset}")
    for live in (8, 255):
        panel.client.write_mem(g.T.MEM_MAIN, panel.bss + panel.data["svc_speed"],
                               live.to_bytes(2, "little"))
        speed_page()
        check(f"live override {live} keeps saved Stock", shown(speed) == 2 and
              panel.status().startswith("Running at 66.67 MHz." if live == 8 else "Running speed unavailable."),
              panel.status())
    expected[speed] = change(speed, 9)
    texts("extended TURBO")
    expected[mirror] = change(mirror, 0)
    expected[ram] = "motherboard"
    snapshot()
    speed_page()
    check("Motherboard shows forced mirroring", shown(ram) == 3 and shown(mirror) == 1
          and "IIgs RAM" in panel.status(), panel.status())
    locked(mirror, 0, "Motherboard locks the mirror control")
    texts("saved mirror preference survives motherboard RAM")
    expected[ram] = "14"
    snapshot()
    speed_page()
    check("Card RAM restores mirror preference", shown(ram) == 2 and shown(mirror) == 0)
    expected[mirror] = change(mirror, 1)
    expected[blend] = change(blend, 1)
    texts("640 blending on")
    expected[blend] = change(blend, 0)
    texts("640 blending off")
    blend_pos = order.index(blend)
    order.remove(blend)
    snapshot()
    g.hit(panel.client, 1, page_of["video.blur"])
    locked(blend, 0, "Older firmware omits blending and the panel ignores clicks")
    check("missing blend is dim", shown(blend) == 0xFFFF)
    texts("no blend control on older firmware")
    order.insert(blend_pos, blend)
    snapshot()

    locked("video.glow", 3, "Glow ignores clicks with Blur off")
    expected["video.blur"] = change("video.blur", 1)
    expected["video.glow"] = change("video.glow", 3)
    texts("Strong Glow with Light Blur")
    expected["video.blur"] = change("video.blur", 0)
    check("explain Glow lock", "Blur" in panel.status(), panel.status())
    locked("video.glow", 0, "Glow locks on the same page when Blur turns off")
    texts("saved Glow survives Blur off")
    expected["video.blur"] = change("video.blur", 2)
    check("Glow enabled again", panel.read("glow_locked", 2) == bytes(2))
    expected["video.glow"] = change("video.glow", 1)
    texts("Glow changes after re-enabling Blur")

    for key, index in (("vtw.enabled", 0), ("vtw.iigs.local_ram", 0),
                       ("slot5.processor", 1), ("smartport.ram32.enabled", 1),
                       ("slot2.player1.device", 2)):
        g.hit(panel.client, 1, page_of[key])
        before = panel.read("transaction", 2)
        g.hit(panel.client, items[key][0], index if items[key][1]["kind"] == "check" else index+1)
        check(f"{key} read only", panel.read("transaction", 2) == before)
    texts("after read-only controls")
    check("no gamepads with a slot 2 mouse", panel.read("pad_count", 2) == bytes(2))
    # Slot selection stays read-only in GS/OS. Change only the demo service's
    # snapshot and visit another page so the panel reads the new card type.
    def slot2(card, count):
        expected["slot2.card"] = card
        snapshot()
        g.hit(panel.client, 1, page_of["slot2.card"])
        g.hit(panel.client, 1, page_of["slot2.player1.device"])
        check(f"{count} players on {card}", panel.read("pad_count", 2) == count.to_bytes(2, "little"))

    slot2("FOUR_PLAY", 4)
    locked("mouse.sensitivity", 0, "4Play has no mouse speed control")
    expected["slot2.player4.device"] = change("slot2.player4.device", 3)
    texts("4Play player 4")
    slot2("SNES_MAX", 2)
    before = panel.read("transaction", 2)
    g.hit(panel.client, items["slot2.player3.device"][0], 3)
    check("SNES MAX player 3 locked", panel.read("transaction", 2) == before)
    expected["slot2.player2.device"] = change("slot2.player2.device", 1)
    texts("SNES MAX player 2")
    slot2("MOUSE", 0)

    def mouse_slot(mask, valid):
        for field, word in (("svc_slots", mask << 8), ("svc_valid", valid)):
            panel.client.write_mem(g.T.MEM_MAIN, panel.bss + panel.data[field],
                                   word.to_bytes(2, "little"))
        g.hit(panel.client, 1, page_of["slot2.card"])

    mouse_slot(0xD2, 1)
    locked("mouse.sensitivity", 0, "internal slot 2 locks USB mouse speed")
    mouse_slot(0xD6, 0)
    locked("mouse.sensitivity", 0, "unknown slot map locks USB mouse speed")
    mouse_slot(0xD6, 1)
    g.hit(panel.client, 1, page_of["mouse.sensitivity"])
    check("Devices distinguishes USB and ADB", "ADB" in panel.status(), panel.status())
    expected["mouse.sensitivity"] = change("mouse.sensitivity", 7)
    texts("external MouseCard accepts USB mouse speed")

    g.hit(panel.client, 1, page_of["video.debug.overlay"])
    check("border fill explains overlay lock", "Bezel" in panel.status(), panel.status())
    before = panel.read("transaction", 2)
    g.hit(panel.client, items["video.debug.overlay"][0], 1)
    check("border fill locks debug", panel.read("transaction", 2) == before)
    for key, index in (("video.border.enabled", 0), ("video.bezel.visible", 1),
                       ("video.debug.overlay", 1)):
        expected[key] = change(key, index)
    check("no overlay lock without a border", panel.read("flood_active", 2) == bytes(2))
    texts("visible overlays with border off")
    for key, index in (("video.border.outside", 1), ("video.border.enabled", 1),
                       ("video.debug.overlay", 0), ("video.bezel.visible", 0)):
        expected[key] = change(key, index)
    texts("overlay changes with bezel background")

    change("boot.device", 1)
    check("refusal from STATUS", panel.status() == "Disk II is unavailable.", panel.status())
    texts("after refused change")
    expected["vtw.iigs.video_mirror"] = change("vtw.iigs.video_mirror", 0)
    check("mirror change waits for boot",
          panel.status() == "Video mirror applies at the next accelerated boot.", panel.status())
    texts("after mirror")
    change("video.resolution", 0)
    check("preview starts", panel.read("preview", 2) != bytes(2))
    check("preview and saved resolution",
          panel.text("cfgbuf").startswith("video.resolution=1024x768\n")
          and panel.read("svc_saved", 32).split(b"\0")[0] == b"video.resolution=1920x1080")
    g.hit(panel.client, 3, 1)
    expected["video.resolution"] = "1024x768"
    check("preview confirmed", panel.read("preview", 2) == bytes(2))
    texts("after confirmation")
    change("video.resolution", 2)
    time.sleep(1)
    # Shorten the demo countdown. The service test covers the full 15 seconds.
    panel.client.write_mem(g.T.MEM_MAIN, panel.bss + panel.data["svc_age"], bytes([1, 0]))
    for _ in range(30):
        # The panel clears the ticket before it reads and repaints the page.
        if panel.read("preview", 2) == bytes(2) and panel.status() == "Resolution reverted.":
            break
        time.sleep(0.25)
    check("preview reverted", panel.status() == "Resolution reverted.", panel.status())
    texts("after timeout")

    if len(sys.argv) > 1:
        left, top, right, bottom = 170, 40, 470, 384
        count = len(build.settings.PAGES)
        for half, pages in enumerate((range(1, count // 2 + 1), range(count // 2 + 1, count + 1))):
            strips = []
            for page in pages:
                g.hit(panel.client, 1, page)
                time.sleep(0.3)
                rows = g.screen(panel.client)[top:bottom]
                strips.append([row[left * 3:right * 3] for row in rows])
            name = Path(sys.argv[1]).with_suffix(f".{half + 1}.png")
            g.png(name, (right - left) * len(strips), bottom - top,
                  [b"".join(strip[y] for strip in strips) for y in range(bottom - top)])
            print("saved", name)
    panel.client.close()
    print("FAILED: " + ", ".join(FAILS) if FAILS else "all checks passed")
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
