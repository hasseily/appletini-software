"""Check the released ProDOS disk, DA and optionally the firmware settings."""
import argparse
from pathlib import Path
import re
import struct

ROOT = Path(__file__).resolve().parents[1]
DISK = "AppletiniA2D.po"
BLEND = "video.iigs.640_blend"


def word(data, pos):
    return struct.unpack_from("<H", data, pos)[0]


def read_disk(image):
    if len(image) != 280 * 512:
        raise ValueError("Expected a 140 KiB ProDOS disk")
    header = image[1028:1067]
    if (header[:14] != b"\xfdAPPLETINI.A2D" or header[31:33] != bytes([39, 13])
            or word(header, 33) != 1 or word(header, 35) != 6 or word(header, 37) != 280):
        raise ValueError("Invalid volume header")
    entry = image[1067:1106]
    if (entry[:10] != b"\x29APPLETINI" or entry[16] != 0xF1
            or word(entry, 31) != 0x0642 or word(entry, 37) != 2):
        raise ValueError("Missing Appletini desk accessory or incorrect file metadata")
    size = int.from_bytes(entry[21:24], "little")
    key = word(entry, 17)
    index = image[key*512:(key+1)*512]
    blocks = [index[i] | index[i+256] << 8 for i in range((size + 511) // 512)]
    used = set(range(7)) | {key} | set(blocks)
    if len(used) != 8 + len(blocks) or word(entry, 19) != len(blocks) + 1:
        raise ValueError("Overlapping file blocks or bad block count")
    bitmap = image[6*512:7*512]
    allocated = {i for i in range(280) if not bitmap[i // 8] & (128 >> (i % 8))}
    if used != allocated:
        raise ValueError("Volume bitmap disagrees with the file")
    return b"".join(image[n*512:(n+1)*512] for n in blocks)[:size]


def wire_values(main, key):
    """Each Main row has a pointer to a list of length-prefixed wire values."""
    pos = main.index(bytes([len(key)]) + key.encode("ascii"))
    offset = word(main, pos - 2) - 0x0800
    values = []
    while 0 <= offset < len(main):
        size = main[offset]
        if not size:
            return values
        if size > 47 or offset + size >= len(main):
            break
        values.append(main[offset + 1:offset + size + 1].decode("ascii"))
        offset += 1 + size
    raise ValueError(f"Invalid value list for {key}")


def check_settings(main, menu):
    rows = (ROOT / "src/appletini.inc").read_text(encoding="utf-8")
    pages = rows.split("PANEL_PAGE ")[1:]
    if len(pages) != 13 or any(not 1 <= page.count("PANEL_ROW ") <= 7 for page in pages):
        raise ValueError("Unexpected page count or row count")
    items = re.findall(r'PANEL_ROW \w+, "[^"]+", "([^"]+)", \w+(, locked)?', rows)
    flags = {key: bool(locked) for key, locked in items}
    if len(items) != 73 or len(flags) != len(items):
        raise ValueError("Missing or duplicate keys")
    for key in flags:
        if len(key) > 47 or bytes([len(key)]) + key.encode("ascii") not in main:
            raise ValueError(f"Missing or invalid key {key}")
    for key, choices in {
        "vtw.speed": [*"012345678", "CUSTOM"],
        "vtw.iigs.speed": list("0123456789"),
        "vtw.iigs.local_ram": ["8", "14", "motherboard"],
        "vtw.iigs.video_mirror": ["OFF", "ON"],
        BLEND: ["OFF", "ON"],
    }.items():
        if flags[key] != (key == "vtw.iigs.local_ram") or wire_values(main, key) != choices:
            raise ValueError(f"Incorrect choices or permissions for {key}")
    print("PASS speed, RAM, mirror and blend values on disk")
    if menu:
        source = menu.read_text(encoding="utf-8")
        tables = re.findall(r"static const remote_setting_t remote_\w*\[\] = \{(.*?)\};",
                            source, re.S)
        actions = re.findall(r'"([\w.]+)",\s*(?:\.action = )?(REMOTE_\w+)', "\n".join(tables))
        expected = {key: action == "REMOTE_LOCKED" for key, action in actions}
        # F1.4.0 and early F1.4.1 builds predate the optional IIgs blend key.
        supported = flags.copy()
        if f'"{BLEND}' not in source:
            del supported[BLEND]
        if expected != supported:
            raise ValueError(f"Firmware mismatch: {expected.items() ^ supported.items()}")
        print(f"PASS {len(supported)} firmware keys and read-only flags")
    print(f"PASS {len(pages)} pages and {len(flags)} distinct settings across hosts")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("menu", type=Path, nargs="?", help="optional ARM config_menu.c")
    args = parser.parse_args()
    image = (ROOT / "dist" / DISK).read_bytes()
    panel = read_disk(image)
    if panel != (ROOT / "build/Appletini.da").read_bytes():
        raise ValueError("Signature or byte mismatch in the installed panel")
    if image != (ROOT / DISK).read_bytes():
        raise ValueError("Rebuilt disk differs from the release disk")
    aux, main_len = struct.unpack_from("<HH", panel)
    if not (0 < aux < 5120 and 0 < main_len < 5120 and len(panel) == 4 + aux + main_len):
        raise ValueError("Invalid segment sizes")
    print(f"PASS {DISK}, $F1/$0642, {aux} Aux bytes, {main_len} Main bytes")
    check_settings(panel[4+aux:], args.menu)


if __name__ == "__main__":
    main()
