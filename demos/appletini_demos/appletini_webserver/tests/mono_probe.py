#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Boot the compiled browser, check the HTTP probe and follow a home link."""
import argparse
from pathlib import Path

from mono_github import body_text
from mono_verify import ROOT, Runner, identity_rom


URL = "https://appletini.org/"


def follow(out, rom, case, expected="HTTPS OK"):
    run = Runner(out, URL, 97)
    mem = run.memory
    mem.rom = rom
    mem.capabilities = 0x7F
    mem.fixtures[URL] = ("text/html", b"<h1>Link worked</h1>")
    run.input = list(b"\rq")
    run.capture_at = {}
    status = []
    submit = mem.submit

    def card(packet):
        if packet[0] == 0 and packet[5] == 0x82:
            if case == "busy" or (case == "busy at startup" and not status):
                mem.response, mem.at = [0x2F], 0
                return
            if case == "bad descriptor":
                mem.answer(bytes(64))
                return
        submit(packet)

    def inspect(target):
        if target.cpu.pc == target.symbols["_cgetc"]:
            status.append(body_text(target, 47, 48).strip())
            assert mem.intcxrom and not mem.selected, case
            if len(status) == 2 and expected == "HTTPS OK":
                assert "LINK WORKED" in body_text(target), case
        return False

    mem.submit = card
    run.ui_hook = inspect
    run.run(25_000_000)
    online = expected == "HTTPS OK"
    initial = "HTTPS OK" if online and case != "busy at startup" else "DEMO | NO HTTP"
    assert status == [initial, expected], (case, status)
    assert mem.requests == ([URL] if online else []), (case, mem.requests)
    assert mem.flags == ([18] if online else []), (case, mem.flags)
    assert not run.opened and not mem.incoming
    if case in ("boot menu", "other SmartPort"):
        assert not mem.response, "private FIFO used on an unidentified card"
    print("PASS", case, status, mem.requests, flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--build", type=Path, default=ROOT / "build" / "tinibrowser")
    parser.add_argument("--slot7-rom", type=Path, help="also test this firmware C700 .mem")
    args = parser.parse_args()
    out = args.build.resolve()
    rom = bytearray(identity_rom())
    follow(out, rom, "original ROM")
    # Firmware supplies the model separately from the ROM and may change
    # driver code or advertise extended SmartPort at $C7FB.
    if args.slot7_rom:
        rom = bytearray(identity_rom(args.slot7_rom))
    else:
        rom[0xB9] = 0xA2
        rom[0xFB] = 0x80
    for model, name in ((0x10, "ONE"), (0x11, "ONE+"), (0xFF, "unknown model")):
        rom[0xB8] = model
        follow(out, rom, name)
    follow(out, rom, "busy at startup")
    follow(out, rom, "busy", "HTTP SERVICE BUSY")
    follow(out, rom, "bad descriptor", "HTTP SERVICE UNAVAILABLE")
    rom[7] = 0x3C
    follow(out, rom, "boot menu", "HTTP SERVICE UNAVAILABLE")
    rom[7] = 0
    rom[0xB0:0xB6] = bytes(6)
    follow(out, rom, "other SmartPort", "HTTP SERVICE UNAVAILABLE")


if __name__ == "__main__":
    main()
