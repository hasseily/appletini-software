"""Apple IIgs file formats for the control panel: OMF load segment, resource
fork and the resources of a control panel file.

The layouts follow Apple's own control panels (System 6.0.x, CDevs folder)
and File Type Note $C7.
"""
import struct

R_ICON = 0x8001
R_CONTROL_LIST = 0x8003
R_CONTROL_TEMPLATE = 0x8004
R_PSTRING = 0x8006
R_MENU = 0x8009
R_MENU_ITEM = 0x800A
R_TEXT_BOX2 = 0x800B
R_CDEV_CODE = 0x8018
R_CDEV_FLAGS = 0x8019
R_VERSION = 0x8029
R_COMMENT = 0x802A

ATTR_CONVERTER = 0x0800

PROC_STAT_TEXT = 0x81000000
PROC_CHECK = 0x82000000
PROC_POPUP = 0x87000000


def pstring(text, size=None):
    data = bytes((len(text),)) + text.encode("ascii")
    if size is None:
        return data
    if len(data) > size:
        raise ValueError(f"'{text}' is longer than {size - 1} characters")
    return data.ljust(size, b"\0")


def omf_segment(code, relocations, reserved=0, name="Appletini"):
    """One static code segment. `relocations` holds (size, shift, offset,
    value). `reserved` adds zero bytes after the code (a DS record)."""
    segname = pstring(name)
    disp_name = 0x2C
    disp_data = disp_name + 10 + len(segname)
    body = b"\xF2" + struct.pack("<I", len(code)) + code
    if reserved:
        body += b"\xF1" + struct.pack("<I", reserved)
    for size, shift, offset, value in sorted(relocations, key=lambda r: r[2]):
        body += struct.pack("<BBbHH", 0xF5, size, shift, offset, value)
    body += b"\0"
    header = struct.pack(
        "<IIIBBBBIHHIIBBHIHH",
        disp_data + len(body),          # BYTECNT
        0,                              # RESSPC
        len(code) + reserved,           # LENGTH
        0, 0, 4, 2,                     # LABLEN 0, NUMLEN 4, OMF version 2
        0x10000,                        # BANKSIZE
        0x1000, 0,                      # KIND: code, no special memory
        0, 0,                           # ORG, ALIGN
        0, 0,                           # NUMSEX
        1,                              # SEGNUM
        0,                              # ENTRY
        disp_name, disp_data)
    assert len(header) == disp_name
    return header + bytes(10) + segname + body


def resource_fork(resources):
    """`resources` holds (type, id, attributes, data). Map first, as Apple does."""
    free_slots, spare = 10, 10
    to_index = 32 + 8 * free_slots + 4
    index_size = len(resources) + spare
    map_size = to_index + 20 * index_size + 2
    data_start = 140 + map_size
    seen = set()
    index, blob = b"", b""
    for kind, ident, attributes, data in resources:
        if (kind, ident) in seen:
            raise ValueError(f"duplicate resource {kind:04X} {ident:08X}")
        seen.add((kind, ident))
        index += struct.pack("<HIIHII", kind, ident, data_start + len(blob),
                             attributes, len(data), 0)
        blob += data
    end = data_start + len(blob)
    header = struct.pack("<III", 0, 140, map_size) + bytes(128)
    head = struct.pack("<IHIIHHHIIHH", 0, 0, 140, map_size, to_index, 0, 0,
                       index_size, len(resources), free_slots, 1)
    free = struct.pack("<II", end, 0xFFFFFFFF - end).ljust(8 * free_slots + 4, b"\0")
    table = head + free + index.ljust(20 * index_size + 2, b"\0")
    assert len(table) == map_size
    return header + table + blob


def read_resources(fork):
    """Parse a resource fork into (type, id, attributes, data)."""
    start = int.from_bytes(fork[4:8], "little")
    to_index = int.from_bytes(fork[start + 14:start + 16], "little")
    count = int.from_bytes(fork[start + 20:start + 24], "little")
    out = []
    for i in range(count):
        kind, ident, offset, attributes, size, _ = struct.unpack_from(
            "<HIIHII", fork, start + to_index + i * 20)
        if kind:
            out.append((kind, ident, attributes, fork[offset:offset + size]))
    return out


def cdev_flags(flags, rect, name, author, version, machine=1):
    top, left, bottom, right = rect
    return (struct.pack("<HBBBBHHHH", flags, 1, 1, machine, 0,
                        top, left, bottom, right)
            + pstring(name, 16) + pstring(author, 33) + pstring(version, 9))


def control_list(idents):
    return b"".join(struct.pack("<I", i) for i in (*idents, 0))


def _template(count, ident, rect, proc, flag, more):
    return struct.pack("<HIHHHHIHHI", count, ident, *rect, proc, flag, more, 0)


def popup_template(ident, rect, title_width, menu, value=1):
    # flag $0040: the menu pops up with the current item under the pointer.
    # moreFlags $1002: procRef is not a pointer; menuRef is a resource.
    return _template(9, ident, rect, PROC_POPUP, 0x0040, 0x1002) + struct.pack(
        "<HIH", title_width, menu, value)


def check_template(ident, rect, title):
    return _template(8, ident, rect, PROC_CHECK, 0, 0x1002) + struct.pack(
        "<IH", title, 0)


def text_template(ident, rect, text):
    return _template(7, ident, rect, PROC_STAT_TEXT, 0, 0x1002) + struct.pack(
        "<I", text)


def menu(ident, title, items):
    # menuFlag $A008: title and items are resources; the menu may be cached.
    return struct.pack("<HHHI", 0, ident, 0xA008, title) + control_list(items)


def menu_item(ident, title):
    return struct.pack("<HHBBHHI", 0, ident, 0, 0, 0, 0x8000, title)


def icon(rows, colors):
    """`rows`: equal-length strings. `colors` maps a character to a nibble;
    a space is transparent."""
    width, height = len(rows[0]), len(rows)
    if width % 2 or any(len(row) != width for row in rows):
        raise ValueError("icon rows must have one even width")

    def pack(nibbles):
        return bytes((nibbles[i] << 4) | nibbles[i + 1]
                     for i in range(0, len(nibbles), 2))
    image = b"".join(pack([colors.get(c, 0xF) for c in row]) for row in rows)
    mask = b"".join(pack([0 if c == " " else 0xF for c in row]) for row in rows)
    return struct.pack("<HHHH", 0x8000, len(image), height, width) + image + mask


def version(major, minor, stage, release, name, info):
    """`stage`: $20 development, $40 alpha, $60 beta, $A0 release."""
    return (bytes((release, stage, minor << 4, major)) + bytes(2)
            + pstring(name) + pstring(info))
