"""Verify the release disk and demo resources. Optionally compare the ARM key table."""
import argparse
from pathlib import Path
import re
import struct
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import build
from tools import gsfmt


def check_disk():
    data, fork, entry = build.Volume(ROOT / "dist/AppletiniCP.po").read(build.NAME)
    assert entry[0x10] == 0xC7 and not data and fork == (ROOT / "build/Appletini.rsrc").read_bytes()
    resources = {(t, n): blob for t, n, _, blob in gsfmt.read_resources(fork)}
    code = resources[gsfmt.R_CDEV_CODE, 1]
    assert b"ATNIMBOX" not in fork and b"\x20\x0d\xc7" in code
    demo = (ROOT / "build/Appletini.demo.rsrc").read_bytes()
    assert b"ATNIMBOX" in demo
    assert build.VERSION.encode() in resources[gsfmt.R_CDEV_FLAGS, 1]

    # Check the saved-speed popup and the separate live-speed message on disk.
    speed = next(i for i, item in enumerate(build.ITEMS) if item["key"] == "vtw.iigs.speed")
    assert build.ITEMS[speed]["values"][0] == "0"
    first = resources[gsfmt.R_MENU_ITEM, (build.FIRST_ID + speed) * 256 + 1]
    title = int.from_bytes(first[-4:], "little")
    assert resources[gsfmt.R_PSTRING, title] == gsfmt.pstring("TURBO")
    assert b"Running at TURBO." in code

    icon = resources[gsfmt.R_ICON, 1]
    assert icon == build.icon()
    kind, size, height, width = struct.unpack_from("<HHHH", icon)
    assert (kind, width, height) == (0x8000, 28, 20) and size * 2 == width * height
    image, mask = icon[8:8 + size], icon[8 + size:]
    assert len(mask) == size
    # Black on white. The masked white edge turns black on selection.
    normal = [(a >> b) & 15 for a in image for b in (4, 0)]
    active = [(a >> b) & 15 for a in mask for b in (4, 0)]
    assert set(active) == {0, 15} and set(normal) == {0, 15}
    for selected in (False, True):
        black = {i for i, (pix, m) in enumerate(zip(normal, active))
                 if m and (pix ^ (m if selected else 0)) == 0}
        assert len(black) > 100
        assert len({i // width for i in black}) >= 15
        assert len({i % width for i in black}) >= 24

    for item in build.ITEMS:
        assert item["key"].encode() + b"\0" in code
    print("PASS CDev, demo isolation and icon in both states")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-only", action="store_true", help="check the settings without a disk")
    parser.add_argument("menu", type=Path, nargs="?", help="path to the ARM config_menu.c")
    args = parser.parse_args()
    if not args.source_only:
        check_disk()
    keys = {item["key"] for item in build.ITEMS}
    pages = dict(build.settings.PAGES)
    assert all(0 < len(items) <= 7 for items in pages.values())
    assert len(pages) == len(build.settings.PAGES)
    assert not keys.intersection({"video.output", "video.mono.color", "video.color.mode",
                                  "video.video7.monochrome", "video.dhgr.col140m", "video.dot.bleed"})
    assert any(i["key"] == "mouse.sensitivity" and i["label"] == "USB mouse speed"
               for i in pages["Devices"])
    assert [i["key"] for i in pages["Gamepads"]] == [
        f"slot2.player{n}.device" for n in range(1, 5)]
    locked = build.settings.READ_ONLY
    assert len(keys) == len(build.ITEMS) and locked <= keys
    assert {"vtw.enabled", "vtw.iigs.local_ram"} <= locked
    assert {"vtw.iigs.speed", "vtw.iigs.video_mirror"} <= keys - locked
    assert [line.split("=", 1)[0] for line in build.demo_text()] == [
        item["key"] for item in build.ITEMS if item["key"] not in build.DEMO_MISSING]
    assert build.demo_text()[0].startswith("video.resolution=")
    for item in build.ITEMS:
        for value in item["values"]:
            assert len(item["key"]) <= 47 and len(value) <= 47
            assert value and "=" not in value and all(33 <= ord(ch) <= 126 for ch in value)
    if args.menu:
        source = args.menu.read_text()
        entries = dict(re.findall(r'\{\s*"([^"]+)",\s*(REMOTE_[A-Z_]+),', source))
        assert keys == entries.keys(), keys ^ entries.keys()
        assert locked == {k for k, act in entries.items() if act == "REMOTE_LOCKED"}
        print("PASS ARM key and access tables match")
    print(f"PASS {len(pages)} pages, {len(keys)} keys, {len(locked)} read-only")


if __name__ == "__main__":
    main()
