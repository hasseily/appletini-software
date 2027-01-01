"""Prepare the combo selector's addresses, file lengths and shared logo."""
from pathlib import Path
import sys


def read_player(path):
    code = path.read_bytes()
    if not 0 < len(code) < 0x9F00:
        raise ValueError(f"{path} cannot be loaded at $2000")
    symbols = {}
    for line in path.with_suffix('.lbl').read_text().splitlines():
        _, address, name = line.split()
        symbols[name[1:]] = int(address, 16)

    # Esc should leave the player through its regular sound shutdown.
    # Verify both in-RAM edits against the source binaries before assembly.
    quit_pc = symbols['quit']
    if code[quit_pc - 0x2000:quit_pc - 0x2000 + 4] != b'\x20\x00\xbf\x65':
        raise ValueError(f"{path} has no ProDOS QUIT at 'quit'")
    keys = symbols['stage_keys']
    word = bytes(ord(c) | 0x80 for c in 'QUIT')
    label = code.index(word, keys - 0x2000, keys - 0x2000 + 40) + 0x2000
    mark = symbols['stage_mark'] - 0x2000
    logo = code[mark:mark + 7*40]
    if len(logo) != 7*40 or set(logo) != {0x20, 0xA0}:
        raise ValueError(f"{path} has a different logo format")
    return (len(code), quit_pc, label), logo


def generate(first, second, output):
    slow, logo = read_player(first)
    fast, other = read_player(second)
    if other != logo:
        raise ValueError("Player logos differ")
    # Store seven pixels per byte to fit the entire menu in four pages.
    mark = [sum(((logo[40*y+x] >> 7) << (7-y)) for y in range(7))
            for x in range(40)]
    output.write_text(''.join(
        name + ': .word $%04x, $%04x\n' % (a, b)
        for name, a, b in zip(('sizes', 'exits', 'captions'), slow, fast)
    ) + 'mark: .byte ' + ','.join(map(str, mark)) + '\n')


if __name__ == '__main__':
    generate(*map(Path, sys.argv[1:]))
