"""Host GSLA v0 validator and small encoder for bank-local Apple video data."""

import re
from struct import pack, unpack_from

SHR4 = bytes.fromhex("d3 c8 d2 b4")
A2LI = bytes.fromhex("c1 b2 cc e9")
MODES = ("shr", "hgr", "dhgr", "mix", "gr", "dgr")


def check(condition, what):
    if not condition:
        raise ValueError(what)


def frames(data, size=32768):
    """Independent reference decoder. Yield INIT, then each delta including ring."""
    check(len(data) >= 20, "short header")
    magic, n, version, w, h, frame, count = unpack_from("<4sIHHHHI", data)
    check((magic, n, version & 32767, w, h, frame) ==
          (b"GSLA", len(data), 0, 160, 200, 32768), "bad GSLA v0 header")
    canvas = bytearray(size)
    offset = 20
    seen = []
    decoded = 0
    first = None
    while offset < n:
        check(offset + 8 <= n, "short chunk header")
        tag, length = unpack_from("<4sI", data, offset)
        end = offset + length
        check(length >= 8 and end <= n, "invalid chunk size")
        i, offset = offset + 8, end
        if tag not in (b"INIT", b"ANIM"):
            continue
        seen.append(tag)
        x = 0
        while True:
            check(i + 2 <= end, "missing terminator")
            op = unpack_from("<H", data, i)[0]
            i += 2
            if op == 0:
                i = ((i - 2) | 65535) + 1
                continue
            if op == 6:
                check(i == end, "early terminator")
                if tag == b"INIT":
                    first = bytes(canvas)
                    yield first
                    decoded += 1
                break
            if op == 2:
                check(tag == b"ANIM", "frame break in INIT")
                yield bytes(canvas)
                decoded += 1
                x = 0
                continue
            length = ((op >> 1) & 16383) + 1
            check(x + length <= size, "write or skip outside frame")
            if op < 32768:
                check(op & 1 and i + length <= end, "bad literal or control")
                canvas[x:x+length] = data[i:i+length]
                i += length
            elif not op & 1:
                check(i + 2 <= end, "missing dictionary address")
                src = unpack_from("<H", data, i)[0] - 0x2000
                i += 2
                check(0 <= src <= size-length, "bad dictionary address")
                # MVN reads its own output when a pattern overlaps.
                period = min(length, x-src) if x > src else length
                pattern = canvas[src:src+period]
                canvas[x:x+length] = (pattern * ((length+period-1)//period))[:length]
            x += length
    check(seen == [b"INIT", b"ANIM"] and decoded == count and decoded > 1,
          "missing or out-of-order chunks, or incorrect frame count")
    if version & 32768:
        check(canvas == first, "bad ring frame")


def encode(images, ticks=1):
    """Encode one field stream. Unused space past a legacy page is implicit."""
    images = list(images)
    size = len(images[0])
    check(1 <= size <= 32768 and all(len(f) == size for f in images), "field size")
    check(1 <= ticks <= 255, "ticks must be 1-255")
    out = bytearray(20)

    def emit(command):
        room = 65536 - (len(out) & 65535)
        if len(command) + 2 > room:
            out.extend(bytes(room))
        out.extend(command)

    def literal(a, b):
        for i in range(a, b, 16384):
            part = image[i:min(b, i+16384)]
            emit(pack("<H", 2*len(part)-1) + part)

    def delta(old):
        cursor = 0
        i = 0
        while i < size:
            if old and old[i] == image[i]:
                i += 1
                continue
            start = i
            same = 0
            while i < size and same < 7:
                same = same + 1 if old and old[i] == image[i] else 0
                i += 1
            end = i - same
            while cursor < start:
                skip = min(16384, start-cursor)
                emit(pack("<H", 0x8001 + 2*(skip-1)))
                cursor += skip
            cursor = end
            base = start
            for run in re.finditer(rb"(.)\1{9,}", image[start:end], re.S):
                a, b = base + run.start(), base + run.end()
                literal(start, a+1)
                for j in range(a+1, b, 16384):
                    emit(pack("<HH", 0x8000 + 2*(min(16384, b-j)-1), 0x2000+a))
                start = b
            literal(start, end)

    image = images[0]
    out.extend(b"INIT" + bytes(4))
    delta(None)
    out.extend(b"\6\0")
    out[24:28] = pack("<I", len(out)-20)
    base = len(out)
    out.extend(b"ANIM" + bytes(4))
    old = image
    for image in images[1:] + images[:1]:
        for _ in range(ticks-1):
            emit(b"\2\0")
        delta(old)
        emit(b"\2\0")
        old = image
    out.extend(b"\6\0")
    out[base+4:base+8] = pack("<I", len(out)-base)
    out[:20] = pack("<4sIHHHHI", b"GSLA", len(out), 32768, 160, 200, 32768,
                    len(images)*ticks+1)
    check(all(f == images[(i//ticks) % len(images)]
              for i, f in enumerate(frames(out, size))), "encoder round trip")
    return bytes(out)


def split_frame(raw, mode):
    """Convert Appletini gallery file order to independent AUX/MAIN dictionaries."""
    family = mode.rstrip("ip")
    paged = 1 if mode.endswith("i") else 2 if mode.endswith("p") else 0
    check(family in MODES, "unknown mode")
    if family == "shr":
        check(len(raw) == 32768*(1+bool(paged)), "expected 32K per SHR field")
        fields = [bytearray(raw[i:i+32768]) for i in range(0, len(raw), 32768)]
        for f in fields:
            check(f[0x7dfc:0x7e00] != b"\xb3\xb2\xb0\xb0", "external Brooks palette needed")
            if paged:
                f[0x7df8] = paged
                f[0x7dfc:0x7e00] = SHR4
            elif f[0x7dfc:0x7e00] == SHR4:
                check(f[0x7df8] not in (1, 2), "missing second SHR field")
        return tuple(map(bytes, fields))
    page = 1024 if family in ("gr", "dgr") else 8192
    banks = 2 if family in ("dhgr", "mix", "dgr") else 1
    check(len(raw) == page*banks*(1+bool(paged)), "legacy frame length")
    fields = [bytearray(raw[i*page:(i+1)*page]) for i in range(banks)]
    if paged:
        for i, f in enumerate(fields):
            f.extend(raw[(i+banks)*page:(i+banks+1)*page])
        fields[-1][page+0x78:page+0x7d] = A2LI + bytes([paged])
    return tuple(map(bytes, fields))
