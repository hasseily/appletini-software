"""Build a bootable ProDOS 8 GSLA volume and verify every file."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys

from gsla import SHR4, MODES, check, encode, frames, split_frame

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
BUILD = HERE / "build"
MASTER = ROOT / "demos/fatdog_magic/assets/ProDOS_2_4_3.po"
sys.path.insert(0, str(ROOT / "demos/bilestoad/tools"))
import prodos

DEFAULT = [
    ("WATER", "shr", "WATER.GSLA", "", ""),
    ("GOT THIS", "shr", "GOTTHIS.GSLA", "", ""),
    ("RING", "shri", "RING.0", "RING.1", "RING.0"),
    ("VORTEX", "shri", "VORTEX.0", "VORTEX.1", "VORTEX.GS"),
    ("ORBIT", "hgri", "ORBIT.GSLA", "", ""),
    ("TIDE", "dhgri", "TIDE.AUX", "TIDE.MAIN", "TIDE.GS"),
]


def gs_vortex(a, b):
    """Make a native 320x200 grayscale version of the 640x400 RGGB clip."""
    from struct import pack
    palette = b"".join(pack("<H", i*0x111) for i in range(16))
    # One Bayer tile per output pixel. Weight green twice as heavily.
    luma = [((v >> 6)*3 + ((v >> 4)&3)*3, ((v >> 2)&3)*3 + (v&3)*3)
            for v in range(256)]
    lower = [(((v >> 6)*3 + ((v >> 4)&3)), ((v >> 2)&3)*3 + (v&3))
             for v in range(256)]
    for a_frame, b_frame in zip(frames(a), frames(b)):
        out = bytearray(32768)
        for i in range(32000):
            x, y = luma[a_frame[i]]
            u, v = lower[b_frame[i]]
            out[i] = ((x+u+1)//2 << 4) | (y+v+1)//2
        out[0x7e00:0x7e20] = palette
        yield bytes(out)


def pack_raw(mode, images, ticks):
    banks = list(zip(*(split_frame(raw, mode) for raw in images), strict=True))
    return [encode(bank, ticks) for bank in banks]


def examples(odds):
    from samples import extract, SAMPLES
    from scenes import orbit, tide
    cache = HERE / "animations"
    if odds:
        cache.mkdir(exist_ok=True)
        for name, data in extract(odds):
            (cache / name).write_bytes(data)
    data = {name: (cache / name).read_bytes() for name in SAMPLES}
    # A grayscale Bayer reduction avoids displaying the raw mosaic on a GS.
    data["VORTEX.GS"] = encode(list(gs_vortex(data["VORTEX.0"], data["VORTEX.1"]))[:-1])
    data["ORBIT.GSLA"], = pack_raw("hgri", orbit(), 3)
    data["TIDE.AUX"], data["TIDE.MAIN"] = pack_raw("dhgri", tide(), 4)
    data["TIDE.GS"] = encode(tide(shr=True), 4)
    return DEFAULT, data


def custom(path):
    programs, data = [], {}
    for i, item in enumerate(json.loads(path.read_text()), 1):
        mode = item["mode"].lower().replace("shr4", "shr")
        if "frames" in item:
            banks = pack_raw(mode, ((path.parent / p).read_bytes() for p in item["frames"]),
                             item.get("ticks", 1))
        else:
            banks = [(path.parent / p).read_bytes() for p in item["streams"]]
        if mode in ("shri", "shrp") and len(banks) == 2:
            # Some older pairs carry no mode marker. Add it to a new
            # copy and re-encode, so dictionary references stay valid.
            for j, stream in enumerate(banks):
                initial = next(frames(stream))
                if initial[0x7dfc:0x7e00] != SHR4:
                    check(stream[9] & 128, "unmarked fields need a ring frame")
                    bank = [split_frame(f + f, mode)[0] for f in frames(stream)]
                    banks[j] = encode(bank[:-1])
        names = [f"CLIP{i}.{n}" for n in range(len(banks))]
        data.update(zip(names, banks))
        if "native" in item:
            native = f"CLIP{i}.GS"
            data[native] = (path.parent / item["native"]).read_bytes()
        else:
            native = ""
        check(len(names) in (1, 2), "supply one stream per bank")
        programs.append((item["title"].upper(), mode, names[0],
                         names[1] if len(names) == 2 else "", native))
    return programs, data


def catalog(programs, data):
    check(1 <= len(programs) <= 9, "expected 1 to 9 clips")
    lines = [f"catalog: !byte {len(programs)}",
             "!word " + ",".join(f"rec{i}" for i in range(len(programs)))]
    menu = []

    def line(row, text, inverse=False):
        check(len(text) <= 40, text)
        addr = 1024+(row%8)*128+(row//8)*40+(40-len(text))//2
        codes = [(ord(c)&63) if inverse else (ord(c)|128) for c in text]
        check(0 not in codes, "unsupported inverse character")
        menu.append(f"!word {addr}\n!byte " + ",".join(map(str, codes+[0])))

    line(1, "     APPLETINI    /    GSLA PLAY     ", True)
    line(3, "CHOOSE AN ANIMATION")
    for i, (title, mode, first, second, native) in enumerate(programs):
        family = mode.rstrip("ip")
        index = MODES.index(family)
        check(mode in (family, family+"i", family+"p"), mode)
        check(bool(second) == (family in ("dhgr", "mix", "dgr") or
              (family == "shr" and mode != "shr")), "wrong stream count for "+mode)
        size = [32768, 16384, 16384, 16384, 2048, 2048][index]
        counts = []
        if mode in ("shri", "shrp"):
            for name in (first, second):
                init = next(frames(data[name]))
                check(init[0x7dfc:0x7e00] == SHR4 and
                      init[0x7df8] == (1 if mode == "shri" else 2),
                      "wrong paged SHR4 marker in "+name)
        lines.append(f"rec{i}: !byte {index}")
        for j, name in enumerate((first, second, native)):
            check(len(name) <= 15, "ProDOS filename")
            lines.append(f'!byte {len(name)}\n!text "{name}"\n!fill {15-len(name)},0')
            if name:
                counts.append(sum(1 for _ in frames(data[name], 32768 if j == 2 else size)))
        check(len(set(counts)) == 1, "frame counts differ for "+title)
        label = {"shri": "SHR4 I", "shrp": "SHR4 P"}.get(mode, mode.upper())
        if mode == "shr" and next(frames(data[first]))[0x7dfc:0x7e00] == SHR4:
            label = "SHR4"
        line(6+i, f"{i+1}    {title:<17} {label:>7}")
    line(16, "RETURN  PLAY FIRST    O  OPEN SHR")
    line(18, "SPACE  PAUSE      RIGHT  STEP")
    line(19, "ANY OTHER KEY  BACK TO MENU")
    line(20, "ESC AT MENU  QUIT TO PRODOS")
    line(22, " GSLA BY JASON ANDERSEN ", True)
    lines.extend(["menu_data:", *menu, "!word 0"])
    return "\n".join(lines) + "\n"


def build(programs, data, output):
    BUILD.mkdir(exist_ok=True)
    (BUILD / "catalog.a65").write_text(catalog(programs, data), encoding="ascii")
    subprocess.run([os.environ.get("ACME_EXE", "acme"), "-f", "plain", "-o",
                    "build/GSLA.SYSTEM", "-l", "build/labels.txt", "player.a65"],
                   cwd=HERE, check=True)
    files = [("PRODOS", 255, 0, prodos.read_file(MASTER, "PRODOS")),
             ("GSLA.SYSTEM", 255, 0x2000, (BUILD / "GSLA.SYSTEM").read_bytes()),
             ("LICENSE", 4, 0, (HERE / "LICENSE").read_text().replace("\n", "\r").encode())]
    for name, content in data.items():
        check(re.fullmatch(r"[A-Z][A-Z0-9.]{0,14}", name), name)
        files.append((name, 0xc2, 0x8005, content))
    total = sum(len(d) for _, _, _, d in files)
    blocks = max(4096, (total + total//50 + 131072 + 511)//512)
    check(blocks <= 65535, "files exceed ProDOS volume size")
    image = BUILD / "volume.hdv"
    used = prodos.build_image(image, "GSLA", MASTER, files, total_blocks=blocks)
    for name, _, _, content in files:
        check(prodos.read_file(image, name) == content, "readback error "+name)
    binary = image.read_bytes()
    output.write_bytes(binary)
    print(f"{output}  {used}/{blocks} blocks  SHA256 {hashlib.sha256(binary).hexdigest()}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    sources = parser.add_mutually_exclusive_group()
    sources.add_argument("--odds", type=Path, help="import the sample streams once")
    sources.add_argument("--catalog", type=Path, help="build a custom disk from JSON")
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    clips = custom(args.catalog) if args.catalog else examples(args.odds)
    build(*clips, args.output or (BUILD / "custom.hdv" if args.catalog else HERE / "GSLA.hdv"))
