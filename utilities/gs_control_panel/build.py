"""Build the Appletini control panel for GS/OS.

    python build.py                     build the panel and dist/AppletiniCP.po
    python build.py --install IMAGE     also put the panel in SYSTEM/CDEVS of
                                        a GS/OS disk image (ProDOS or 2IMG)
    python build.py --demo ...          build the demonstration form, which
                                        needs no card (the emulator test)

The build needs ca65 and ld65 (cc65). Set CC65_BIN to their folder if they
are not on the path.
"""
import argparse
from datetime import datetime
import os
from pathlib import Path
import re
import shutil
import struct
import subprocess
import sys

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "tools"))

import gsfmt  # noqa: E402
from prodos import Volume  # noqa: E402
import settings  # noqa: E402

BUILD = ROOT / "build"
DIST = ROOT / "dist"

NAME = "Appletini"
AUTHOR = "appletini.org"
REVISION = 6
VERSION = f"v1.0d{REVISION}"
# Keep the distribution disk's ProDOS wall time on every rebuild.
# Direct installs into a System disk still use the installation time.
DISK_TIME = datetime(2027, 1, 1, 11, 34).timestamp()

# Control and resource numbers (src/cdev.s uses the same numbers).
PAGE_ID = 1
STATUS_ID = 2
FIRST_ID = 100
PAGE_LIST = 10
LEGACY_SPEED_LIST = 40
LEGACY_SPEED_MENU = 200
HELP_ID = 0x1000

# Layout, in pixels of the control panel window.
WIDTH, HEIGHT = 296, 158
LEFT, RIGHT = 8, 288
PAGE_RECT = (4, LEFT, 16, 200)
PAGE_TITLE = 44
ROW_TOP, ROW_STEP, ROW_HEIGHT = 24, 15, 12
TITLE_WIDTH = 124
STATUS_RECT = (133, LEFT, 155, RIGHT)
HELP_RECT = (39, 8, 138, 284)

WANT_INIT, WANT_CLOSE, WANT_HIT, WANT_RUN = 0x0008, 0x0010, 0x0200, 0x0400

ITEMS = [item for _, items in settings.PAGES for item in items]

# Settings text of the demonstration form. Other keys take their first value.
DEMO_VALUES = {
    "video.resolution": "1920x1080", "video.size_multiplier": "max",
    "video.border.enabled": "ON",
    "video.border.color": "6", "video.scanlines": "LIGHT",
    "video.brightness": "0", "video.black_level": "0",
    "video.contrast": "100", "video.gamma": "225",
    "vtw.enabled": "ON", "vtw.iigs.speed": "0", "vtw.iigs.local_ram": "14",
    "vtw.iigs.video_mirror": "ON", "slot2.card": "MOUSE",
    "phasor.slot4.enabled": "ON", "disk2.slot6.enabled": "OFF",
    "clock.enabled": "ON", "disk2.sound.volume": "5", "phasor.volume": "0",
    "phasor.eq.bass": "2", "phasor.eq.mid": "0", "phasor.eq.treble": "-3",
    "phasor.ssi.volume_db": "0",
    "phasor.ssi.pan.0": "4", "phasor.ssi.pan.1": "11",
    **{f"phasor.pan.{n}": value for n, value in
       enumerate("5 11 5 11 5 11 5 11 5 11 5 11".split(), 1)},
    "slot2.player2.device": "2",
    "boot.menu.seconds": "5", "mouse.sensitivity": "100",
}
# The demonstration leaves this key out, as an older firmware could.
DEMO_MISSING = {"ethernet.address.mode"}

LINK = """
MEMORY {
    MAIN: start = $%04X, size = $E000, file = %%O;
    REL:  start = 0, size = $1000, file = "%%O.rel";
}
SEGMENTS {
    CODE:    load = MAIN, type = ro;
    BSS:     load = MAIN, type = bss;
    BANKREL: load = REL, type = ro, optional = yes;
}
"""
BASES = (0x0000, 0x1203)


def tool(name):
    folder = os.environ.get("CC65_BIN")
    path = shutil.which(name, path=folder) if folder else shutil.which(name)
    if not path:
        raise SystemExit(f"{name} not found. Set CC65_BIN to the cc65 bin folder.")
    return path


def run(*args):
    result = subprocess.run([str(a) for a in args], capture_output=True, text=True)
    if result.returncode:
        raise SystemExit(f"{Path(args[0]).name} failed:\n{result.stdout}{result.stderr}")


def asciiz(text):
    if not text.isascii() or '"' in text:
        raise ValueError(f"cannot assemble the text {text!r}")
    return f'        .asciiz "{text}"'


def demo_text():
    lines = []
    for item in ITEMS:
        if item["key"] not in DEMO_MISSING:
            value = DEMO_VALUES.get(item["key"], item["values"][0])
            lines.append(f"{item['key']}={value}")
    return lines


def generate(demo):
    """Tables of pages, keys and values for src/cdev.s."""
    out = ["; Made by build.py from settings.py. Do not edit.", ""]
    out += [f"NITEMS = {len(ITEMS)}", f"NPAGES = {len(settings.PAGES)}"]
    out += [f"STATUS_{side} = {value}" for side, value in
            zip(("TOP", "LEFT", "BOTTOM", "RIGHT"), STATUS_RECT)]
    out += [f"PAGE_TOP = {ROW_TOP - 2}", f"PAGE_BOTTOM = {STATUS_RECT[0] - 1}",
            f"PAGE_RIGHT = {WIDTH}"]
    counts = [len(items) for _, items in settings.PAGES]
    firsts = [sum(counts[:i]) for i in range(len(counts))]

    def words(label, values):
        out.append(f"{label}:")
        values = [str(v) for v in values]
        for i in range(0, len(values), 8):
            out.append("        .word " + ", ".join(values[i:i + 8]))

    words("page_list", [PAGE_LIST + i for i in range(len(counts))])
    words("page_first", firsts)
    words("page_count", counts)
    words("item_kind", [0 if item["kind"] == "check" else 1 for item in ITEMS])
    words("item_ro", [int(item["key"] in settings.READ_ONLY) for item in ITEMS])
    out += [f"LEGACY_SPEED_LIST = {LEGACY_SPEED_LIST}",
            f"SPEED_COUNT = {len(settings.GS_SPEEDS)}"]
    out += ["legacy_speed_values:", f"        .word {len(settings.LEGACY_SPEED_ORDER)}"]
    out += [asciiz(str(i)) for i in settings.LEGACY_SPEED_ORDER]
    words("speed_text", [f"speed{i}" for i in range(len(settings.GS_SPEEDS))])
    words("board_speed_text", [f"board_speed{i}" for i in range(len(settings.GS_SPEEDS))])
    for i, name in enumerate(settings.GS_SPEEDS):
        for prefix, note in (("", "RAM and enable are boot only."),
                             ("board_", "Video always goes to IIgs RAM.")):
            message = f"Running at {name}. {note}"
            assert len(message) <= 62
            out += [f"{prefix}speed{i}:", asciiz(message)]
    for i, (name, _) in enumerate(settings.PAGES):
        out.append(f"PAGE_{name.upper().replace(' ', '_')} = {i}")
    indices = {item["key"]: i for i, item in enumerate(ITEMS)}
    for label, key in (("FIRST_PAD", "slot2.player1.device"),
                       ("BLUR_ITEM", "video.blur"), ("GLOW_ITEM", "video.glow"),
                       ("MOUSE_ITEM", "mouse.sensitivity"),
                       ("MIRROR_ITEM", "vtw.iigs.video_mirror"),
                       ("SPEED_ITEM", "vtw.iigs.speed"),
                       ("BEZEL_ITEM", "video.bezel.visible"), ("DEBUG_ITEM", "video.debug.overlay")):
        out.append(f"{label} = {indices[key]}")
    words("item_key", [f"key{i}" for i in range(len(ITEMS))])

    value_tables, number_tables = {}, {}
    for item in ITEMS:
        value_tables.setdefault(tuple(item["values"]), f"vals{len(value_tables)}")
        if item.get("numeric"):
            number_tables.setdefault(tuple(item["values"]), f"nums{len(number_tables)}")
    words("item_vals", [value_tables[tuple(item["values"])] for item in ITEMS])
    words("item_nums", [number_tables[tuple(item["values"])] if item.get("numeric")
                        else 0 for item in ITEMS])
    for i, item in enumerate(ITEMS):
        out += [f"key{i}:", asciiz(item["key"])]
    for values, label in value_tables.items():
        out += [f"{label}:", f"        .word {len(values)}"]
        out += [asciiz(value) for value in values]
    for values, label in number_tables.items():
        words(label, [f"${int(value) & 0xFFFF:04X}" for value in values])
    if demo:
        out.append("mock_text:")
        out += [f'        .byte "{line}", $0A' for line in demo_text()]
        out.append("        .byte 0")
    return "\n".join(out) + "\n"


def assemble(demo):
    """Return the code resource: an OMF load segment with relocation records.

    ld65 cannot write relocation data for a 65816 segment. The build links
    the code at two addresses. A 16-bit field that changes between the links
    is an address in the segment. The PushAddr macro lists each bank word."""
    folder = BUILD / ("demo" if demo else "card")
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "gen.inc").write_text(generate(demo))
    run(tool("ca65"), "--cpu", "65816", "-D", f"DEMO={int(demo)}", "-I", folder,
        ROOT / "src" / "cdev.s", "-o", folder / "cdev.o", "-l", folder / "cdev.lst")
    images = []
    for number, base in enumerate(BASES):
        config = folder / f"link{number}.cfg"
        config.write_text(LINK % base)
        image = folder / f"cdev{number}.bin"
        run(tool("ld65"), "-C", config, folder / "cdev.o", "-o", image,
            "-m", folder / f"cdev{number}.map")
        images.append(image.read_bytes())
    low, high = images
    if len(low) != len(high):
        raise SystemExit("the two links have different lengths")
    relocations = []
    offset = 0
    while offset < len(low):
        if low[offset] == high[offset]:
            offset += 1
            continue
        first, second = (int.from_bytes(image[offset:offset + 2], "little")
                         for image in images)
        if (second - first) & 0xFFFF != BASES[1] - BASES[0]:
            raise SystemExit(f"cannot relocate the byte at ${offset:04X}")
        relocations.append((2, 0, offset, first))
        offset += 2
    bank_words = (folder / "cdev0.bin.rel").read_bytes()
    for i in range(0, len(bank_words), 4):
        offset, value = struct.unpack_from("<HH", bank_words, i)
        if low[offset:offset + 2] != b"\0\0":
            raise SystemExit(f"bad bank word record at ${offset:04X}")
        relocations.append((2, -16, offset, value))
    match = re.search(r"^BSS\s+[0-9A-F]+\s+[0-9A-F]+\s+([0-9A-F]+)",
                      (folder / "cdev0.map").read_text(), re.M)
    reserved = int(match.group(1), 16)
    print(f"{'demo' if demo else 'card'}: code {len(low)} bytes, "
          f"data {reserved} bytes, {len(relocations)} relocations")
    return gsfmt.omf_segment(low, relocations, reserved, NAME)


def icon():
    """A ONE+ expansion card. An opaque case keeps the traces legible in reverse."""
    rows = [
        "  ########################  ",
        " ##......................## ",
        " #.##..#.#.#.#.#...####...# ",
        " #....###########..#..#...# ",
        " #.####.........#..#..#.### ",
        " #....#.###..#..####..#.#.# ",
        " #.####.#.#.###.#..####.#.# ",
        " #....#.###..#..####....#.# ",
        " #.####.#.#.....#...###.### ",
        " #....###########.#.#.#...# ",
        " #.##..#.#.#.#.#..#.#.#...# ",
        " #....##.#.#.###..#.###...# ",
        " #.##....#.#...####....##.# ",
        " ##.####################.## ",
        "  ###..................###  ",
        "    #.#.#.#.#..#.#.#.#.#    ",
        "    #.#.#.#.#..#.#.#.#.#    ",
        "    #########  #########    ",
        "                            ",
        "                            ",
    ]
    # The control panel list inverts only the masked pixels. Keep a one-dot
    # light keyline inside that mask, so the board keeps a dark edge on white.
    rows = [rows[-1], *rows[:-1]]
    framed = []
    for y, row in enumerate(rows):
        def edge(x):
            return any("#" in r[max(0, x - 1):x + 2] for r in rows[max(0, y - 1):y + 2])
        framed.append("".join("." if ch == " " and edge(x) else ch
                              for x, ch in enumerate(row)))
    return gsfmt.icon(framed, {"#": 0x0, ".": 0xF})


def resources(code, demo):
    out = []
    strings = {}

    def add(kind, ident, data, attributes=0):
        out.append((kind, ident, attributes, data))

    def text(value):
        if value not in strings:
            strings[value] = len(strings) + 1
            add(gsfmt.R_PSTRING, strings[value], gsfmt.pstring(value))
        return strings[value]

    def menu(ident, title, items):
        refs = []
        for number, item in enumerate(items, 1):
            refs.append(ident * 256 + number)
            add(gsfmt.R_MENU_ITEM, refs[-1], gsfmt.menu_item(number, text(item)))
        add(gsfmt.R_MENU, ident, gsfmt.menu(ident, text(title), refs))

    add(gsfmt.R_CDEV_CODE, 1, code, gsfmt.ATTR_CONVERTER)
    flags = WANT_INIT | WANT_CLOSE | WANT_HIT | WANT_RUN
    add(gsfmt.R_CDEV_FLAGS, 1, gsfmt.cdev_flags(
        flags, (0, 0, HEIGHT, WIDTH), NAME, AUTHOR, VERSION))
    add(gsfmt.R_ICON, 1, icon())
    add(gsfmt.R_VERSION, 1, gsfmt.version(
        1, 0, 0x20, REVISION, NAME, "Settings of the Appletini ONE+ card"))

    # The Control Panels desk accessory makes the controls of list 1.
    menu(PAGE_ID, " Page: ", [name for name, _ in settings.PAGES])
    add(gsfmt.R_CONTROL_TEMPLATE, PAGE_ID,
        gsfmt.popup_template(PAGE_ID, PAGE_RECT, PAGE_TITLE, PAGE_ID))
    add(gsfmt.R_CONTROL_TEMPLATE, 3,
        gsfmt.check_template(3, (4, 212, 16, RIGHT), text("Keep")))
    add(gsfmt.R_CONTROL_LIST, 1, gsfmt.control_list([PAGE_ID, 3]))

    # List 2 is the Help window.
    add(gsfmt.R_TEXT_BOX2, 1, settings.HELP.encode("ascii"))
    add(gsfmt.R_CONTROL_TEMPLATE, HELP_ID,
        gsfmt.text_template(HELP_ID, HELP_RECT, 1))
    add(gsfmt.R_CONTROL_LIST, 2, gsfmt.control_list([HELP_ID]))

    ident = FIRST_ID
    for page, (_, items) in enumerate(settings.PAGES):
        if len(items) > 7:
            raise SystemExit(f"page {page + 1} has more than seven settings")
        idents = []
        speed_id = None
        for row, item in enumerate(items):
            top = ROW_TOP + row * ROW_STEP
            rect = (top, LEFT, top + ROW_HEIGHT, RIGHT)
            if item["kind"] == "check":
                template = gsfmt.check_template(ident, rect, text(item["label"]))
            else:
                menu(ident, f" {item['label']}: ", item["texts"])
                template = gsfmt.popup_template(ident, rect, TITLE_WIDTH, ident)
                if item["key"] == "vtw.iigs.speed":
                    # Both templates give the control the same ID. Only the
                    # menu resource and its table of values differ.
                    speed_id = ident
                    menu(LEGACY_SPEED_MENU, f" {item['label']}: ",
                         [settings.GS_SPEEDS[i] for i in settings.LEGACY_SPEED_ORDER])
                    add(gsfmt.R_CONTROL_TEMPLATE, LEGACY_SPEED_MENU,
                        gsfmt.popup_template(ident, rect, TITLE_WIDTH, LEGACY_SPEED_MENU))
            add(gsfmt.R_CONTROL_TEMPLATE, ident, template)
            idents.append(ident)
            ident += 1
        add(gsfmt.R_CONTROL_LIST, PAGE_LIST + page, gsfmt.control_list(idents))
        if speed_id is not None:
            idents[idents.index(speed_id)] = LEGACY_SPEED_MENU
            add(gsfmt.R_CONTROL_LIST, LEGACY_SPEED_LIST, gsfmt.control_list(idents))
    return sorted(out, key=lambda r: (r[0], r[1]))


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--demo", action="store_true",
                        help="build the demonstration form, which needs no card")
    parser.add_argument("--install", metavar="IMAGE",
                        help="put the panel in SYSTEM/CDEVS of this disk image")
    args = parser.parse_args()

    fork = gsfmt.resource_fork(resources(assemble(args.demo), args.demo))
    BUILD.mkdir(exist_ok=True)
    (BUILD / ("Appletini.demo.rsrc" if args.demo else "Appletini.rsrc")).write_bytes(fork)
    print(f"resource fork: {len(fork)} bytes")

    if not args.demo:
        DIST.mkdir(exist_ok=True)
        disk = DIST / "AppletiniCP.po"
        volume = Volume.create(disk, "APPLETINI.CP", when=DISK_TIME)
        volume.write(NAME, b"", fork, file_type=0xC7, when=DISK_TIME)
        volume.save()
        print("release disk:", disk)
    if args.install:
        volume = Volume(args.install)
        volume.write(f"SYSTEM/CDEVS/{NAME}", b"", fork, file_type=0xC7)
        volume.save()
        print("installed in", args.install)


if __name__ == "__main__":
    main()
