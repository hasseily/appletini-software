"""Drive GSSquared through its debug socket: start, keys, memory, SHR capture.

    gs2_drive.py start IMAGE           start an Apple IIgs with an Appletini
                                       card and this disk image in slot 7
    gs2_drive.py shot OUT.png          save the Super Hi-Res screen
    gs2_drive.py keys SPEC...          press keys (see key_spec)
    gs2_drive.py type TEXT             type text
    gs2_drive.py peek ADDR LEN [DOM]   read memory as hex (DOM: main, raw, mega)
    gs2_drive.py poke ADDR HEX [DOM]   write memory
    gs2_drive.py hit ID VALUE          demo panel: set control ID to VALUE
    gs2_drive.py regs                  show the CPU registers
    gs2_drive.py trace [N [AGO]]       show N executed instructions
    gs2_drive.py find TEXT|hex:BYTES   search banks $02-$3F of memory
    gs2_drive.py stop                  stop the emulator

GS2_EXE names GSSquared.exe. GS2_CLIENT names the folder that holds the
gs2debug package. The session file build/gs2_session.json keeps the socket
path and the process id between calls.
"""
import json
import os
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
import time
import zlib

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
SESSION = ROOT / "build" / "gs2_session.json"
REPOS = ROOT.parents[2]
GS2_EXE = Path(os.environ.get(
    "GS2_EXE", REPOS / "gssquared" / "build-ucrt64" / "GSSquared.exe"))
GS2_CLIENT = Path(os.environ.get(
    "GS2_CLIENT", REPOS / "gssquared" / "clients" / "python" / "src"))
sys.path.insert(0, str(GS2_CLIENT))

from gs2debug.client import Client  # noqa: E402
from gs2debug import keys as K  # noqa: E402
from gs2debug import types as T  # noqa: E402

DOMAINS = {"main": T.MEM_MAIN, "raw": T.MEM_MAIN_RAW, "mega": T.MEM_MEGAII_RAW}
MOD = {"shift": 0x0001, "ctrl": 0x0040, "alt": 0x0100, "gui": 0x0400}
NAMED = {
    "return": 40, "esc": 41, "backspace": 42, "tab": 43, "space": 44,
    "right": 79, "left": 80, "down": 81, "up": 82, "delete": 76,
    "lctrl": 224, "lshift": 225, "lalt": 226, "lgui": 227, "f12": 69,
}


def connect():
    session = json.loads(SESSION.read_text())
    client = Client()
    client.connect(session["socket"])
    client.hello()
    return client, session


MACHINE = """gs2_version = 1
id = "0b5f3f0e-6a53-4d0c-9a39-5d5f2a7e1c01"
name = "Appletini control panel test"
description = "Apple IIgs; Appletini in slot 7; GS/OS test system"
platform = "apple2gs"
clock = "ntsc"
scanner = "apple2gs"

[[cards]]
slot = 7
card = "appletini"

[[storage]]
slot = 7
drive = 1
image = "%s"
"""


def start(image):
    """Start an Apple IIgs with an Appletini card in slot 7 and `image` as
    its first SmartPort disk. The machine file goes next to the image."""
    image = Path(image).resolve()
    machine = image.with_suffix(".gs2")
    machine.write_text(MACHINE % image.name)
    socket_path = Path(tempfile.gettempdir()) / f"gs2-cdev-{os.getpid()}.sock"
    if socket_path.exists():
        socket_path.unlink()
    process = subprocess.Popen(
        [str(GS2_EXE), "--debug", str(socket_path), "--no-quit-confirm",
         str(machine)],
        cwd=str(GS2_EXE.parent), stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        creationflags=getattr(subprocess, "DETACHED_PROCESS", 0)
        | getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0))
    SESSION.parent.mkdir(exist_ok=True)
    SESSION.write_text(json.dumps({"socket": str(socket_path), "pid": process.pid}))
    for _ in range(100):
        time.sleep(0.2)
        if process.poll() is not None:
            raise SystemExit(f"emulator ended with code {process.returncode}")
        try:
            client, _ = connect()
        except OSError:
            continue
        print("started, pid", process.pid, client.get_status())
        client.close()
        return
    raise SystemExit("debug socket not ready")


def png(path, width, height, rows):
    def chunk(tag, data):
        body = tag + data
        return struct.pack(">I", len(data)) + body + struct.pack(">I", zlib.crc32(body))
    raw = b"".join(b"\0" + row for row in rows)
    Path(path).write_bytes(
        b"\x89PNG\r\n\x1a\n"
        + chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0))
        + chunk(b"IDAT", zlib.compress(raw, 6)) + chunk(b"IEND", b""))


def screen(client, scale_y=2):
    """Render $E1/2000-9FFF. 640 mode lines use the dithered 4-colour sets."""
    mem = client.read_mem(T.MEM_MAIN, 0xE12000, 0x8000)
    rows = []
    for line in range(200):
        scb = mem[0x7D00 + line]
        palette = []
        base = 0x7E00 + (scb & 15) * 32
        for i in range(16):
            lo, hi = mem[base + i * 2], mem[base + i * 2 + 1]
            palette.append(bytes(((hi & 15) * 17, (lo >> 4) * 17, (lo & 15) * 17)))
        data = mem[line * 160:(line + 1) * 160]
        row = bytearray()
        if scb & 0x80:
            for byte in data:
                for p in range(4):
                    pixel = (byte >> (6 - p * 2)) & 3
                    row += palette[(8, 12, 0, 4)[p] + pixel]
        else:
            for byte in data:
                row += palette[byte >> 4] * 2 + palette[byte & 15] * 2
        rows.extend([bytes(row)] * scale_y)
    return rows


def shot(path):
    client, _ = connect()
    rows = screen(client)
    client.close()
    png(path, 640, len(rows), rows)
    print("saved", path)


def hit(client, ident, value, wait=15.0):
    """Demonstration panel only: act as if the user set control `ident` to
    `value`. Returns when the panel has done the work."""
    hits = []
    for bank in range(2, 0x40):     # a read of bank 0 or 1 touches the I/O page
        hits = client.find_mem(T.MEM_MAIN, bank << 16, 0x10000, b"ATNIMBOX")
        if hits:
            break
    if not hits:
        raise SystemExit("the demonstration panel is not open")
    box = hits[0] + 8
    client.write_mem(T.MEM_MAIN, box + 2, struct.pack("<H", value))
    client.write_mem(T.MEM_MAIN, box, struct.pack("<H", ident))
    end = time.time() + wait
    while time.time() < end:
        time.sleep(0.2)
        if client.read_mem(T.MEM_MAIN, box, 2) == b"\0\0":
            return
    raise SystemExit(f"the panel did not take the change of control {ident}")


def key_spec(client, spec):
    """NAME, a single character, or MOD+...+NAME. 'wait:1.5' sleeps."""
    if spec.startswith("wait:"):
        time.sleep(float(spec[5:]))
        return
    *mods, name = spec.split("+")
    mod = 0
    held = []
    for m in mods:
        mod |= MOD[m]
        held.append({"shift": 225, "ctrl": 224, "alt": 226, "gui": 227}[m])
    if name in NAMED:
        code = NAMED[name]
    elif len(name) == 1 and name.isalpha():
        code = 4 + ord(name.lower()) - ord("a")
    elif len(name) == 1 and name.isdigit():
        code = 39 if name == "0" else 29 + int(name)
    elif name == ".":
        code = 55
    else:
        raise SystemExit(f"unknown key {spec}")
    for h in held:
        client.key_down(h, mod)
        time.sleep(0.03)
    client.tap_key(code, mod, hold_s=0.06)
    for h in reversed(held):
        time.sleep(0.03)
        client.key_up(h, 0)
    time.sleep(0.15)


def main():
    command, args = sys.argv[1], sys.argv[2:]
    if command == "start":
        return start(args[0])
    if command == "shot":
        return shot(args[0])
    client, session = connect()
    try:
        if command == "keys":
            for spec in args:
                key_spec(client, spec)
        elif command == "type":
            client.type_text(args[0], delay_s=0.08, hold_s=0.04)
        elif command == "peek":
            domain = DOMAINS[args[2]] if len(args) > 2 else T.MEM_MAIN
            data = client.read_mem(domain, int(args[0], 0), int(args[1], 0))
            for i in range(0, len(data), 16):
                print(f"{int(args[0], 0) + i:06X}: {data[i:i + 16].hex(' ')}")
        elif command == "poke":
            domain = DOMAINS[args[2]] if len(args) > 2 else T.MEM_MAIN
            client.write_mem(domain, int(args[0], 0), bytes.fromhex(args[1]))
        elif command == "trace":
            window = client.get_trace(int(args[1]) if len(args) > 1 else 0,
                                      int(args[0]) if args else 40)
            for entry in window.entries:
                (_, operand, opcode, flags, db, pb, pc, a, x, y, sp, d, data,
                 _, eaddr, _, _) = struct.unpack("<QIBBBBHHHHHHHHIHH", entry)
                print(f"{pb:02X}/{pc:04X} {opcode:02X} {operand:06X}  A={a:04X} "
                      f"X={x:04X} Y={y:04X} S={sp:04X} D={d:04X} B={db:02X} "
                      f"P={flags:02X} ea={eaddr:06X} data={data:04X}")
        elif command == "find":
            pattern = (bytes.fromhex(args[0][4:]) if args[0].startswith("hex:")
                       else args[0].encode("ascii"))
            # Banks 0 and 1 are left out: a read there touches the I/O page.
            for bank in range(2, int(args[1], 0) if len(args) > 1 else 0x40):
                for found in client.find_mem(T.MEM_MAIN, bank << 16, 0x10000, pattern):
                    print(f"{found:06X}")
        elif command == "hit":
            hit(client, int(args[0]), int(args[1]))
        elif command == "regs":
            print(client.get_regs().hex(" "))
        elif command == "status":
            print(client.get_status())
        elif command == "stop":
            try:
                client.quit()
            except Exception as error:  # the socket closes during QUIT
                print("quit:", error)
        else:
            raise SystemExit(__doc__)
    finally:
        client.close()


if __name__ == "__main__":
    main()
