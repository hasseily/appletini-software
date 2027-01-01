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
    disk = ROOT / "dist/AppletiniCP.po"
    assert disk.read_bytes() == (ROOT / disk.name).read_bytes(), "Rebuilt disk differs from distribution"
    data, fork, entry = build.Volume(disk).read(build.NAME)
    assert entry[0x10] == 0xC7 and not data and fork == (ROOT / "build/Appletini.rsrc").read_bytes()
    resources = {(t, n): blob for t, n, _, blob in gsfmt.read_resources(fork)}
    code = resources[gsfmt.R_CDEV_CODE, 1]
    assert b"ATNIMBOX" not in fork and b"\x20\x0d\xc7" in code
    demo = (ROOT / "build/Appletini.demo.rsrc").read_bytes()
    assert b"ATNIMBOX" in demo
    assert build.VERSION.encode() in resources[gsfmt.R_CDEV_FLAGS, 1]
    assert resources[gsfmt.R_VERSION, 1][:4] == bytes((build.REVISION, 0x20, 0, 1))

    # Check the two pop-ups, their shared control ID and the separate live
    # labels. A split between displayed order and wire IDs must survive linking.
    speed = next(i for i, item in enumerate(build.ITEMS) if item["key"] == "vtw.iigs.speed")
    speed_id = build.FIRST_ID + speed
    speed_page = list(dict(build.settings.PAGES)).index("Speed")
    for page, menu, order in (
            (build.PAGE_LIST + speed_page, speed_id, build.settings.GS_SPEED_ORDER),
            (build.LEGACY_SPEED_LIST, build.LEGACY_SPEED_MENU, build.settings.LEGACY_SPEED_ORDER)):
        assert struct.pack("<I", menu) in resources[gsfmt.R_CONTROL_LIST, page]
        template = resources[gsfmt.R_CONTROL_TEMPLATE, menu]
        assert struct.unpack_from("<I", template, 2)[0] == speed_id
        assert struct.unpack_from("<I", template, len(template) - 6)[0] == menu
        assert resources[gsfmt.R_MENU, menu][10:] == gsfmt.control_list(
            [menu * 256 + i for i in range(1, len(order) + 1)])
        for i, preset in enumerate(order, 1):
            item = resources[gsfmt.R_MENU_ITEM, menu * 256 + i]
            title = int.from_bytes(item[-4:], "little")
            name = build.settings.GS_SPEEDS[preset]
            assert resources[gsfmt.R_PSTRING, title] == gsfmt.pstring(name)
            assert f"Running at {name}.".encode() in code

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
    by_key = {item["key"]: item for item in build.ITEMS}
    assert build.settings.GS_SPEEDS == [
        "TURBO", "1 MHz", "2.8 MHz", "7 MHz", "14 MHz", "28 MHz", "33 MHz",
        "44.4 MHz", "66.67 MHz", "2.6 MHz (Stock)"]
    assert by_key["vtw.iigs.speed"]["values"] == list("1923456780")
    assert build.settings.LEGACY_SPEED_ORDER == [1, 2, 3, 4, 5, 6, 7, 0]
    assert by_key["vtw.iigs.local_ram"]["values"] == ["8", "14", "motherboard"]
    assert by_key["video.iigs.640_blend"] in pages["Levels"]
    assert by_key["video.iigs.640_blend"]["values"] == ["OFF", "ON"]
    assert "video.iigs.640_blend" not in locked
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
        # F1.4.0 and early F1.4.1 builds omit the IIgs blend key.
        assert entries.keys() in (keys, keys - {"video.iigs.640_blend"}), keys ^ entries.keys()
        assert locked == {k for k, act in entries.items() if act == "REMOTE_LOCKED"}
        print(f"PASS {len(entries)} ARM keys and access permissions")
    print(f"PASS {len(pages)} pages, {len(keys)} keys, {len(locked)} read-only")


if __name__ == "__main__":
    main()
