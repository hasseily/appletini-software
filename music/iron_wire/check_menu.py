"""Boot the dual-edition disk and exercise both choices, Esc and relaunch."""
import argparse
from contextlib import closing

from check import BUILD, HERE, PLAY_PROFILES, cli, press, value
from disk import read_disk

DISK = HERE / 'Iron-Wire.hdv'
EDITIONS = {'1': '1MHz', '2': '33MHz'}


def symbols(name):
    result = {}
    for line in (BUILD / f'{name}.lbl').read_text().splitlines():
        _, addr, label = line.split()
        result[label[1:]] = int(addr, 16)
    return result


def verify_disk():
    volume, entries = read_disk(DISK)
    assert volume == 'IRON.WIRE'
    programs = [(e['name'], e['data']) for e in entries
                if e['type'] == 0xff and e['name'].endswith('.SYSTEM')]
    assert programs == [(filename, (BUILD / f'{stem}.system').read_bytes())
                        for filename, stem in [('WIRE.SYSTEM', 'menu'),
                                               ('WIRE1.SYSTEM', '1MHz'),
                                               ('WIRE33.SYSTEM', '33MHz')]]


def row(machine, n):
    data = machine.read('main', 0x400 + (n % 8)*128 + (n // 8)*40, 40)
    return ''.join(chr((c | 64) if c < 32 else (c & 127)) for c in data)


def check_recovery(machine, menu):
    # Change the stand-in's private copy only. Exercise both a short file
    # and a different player that happens to have the right length.
    code = (BUILD / '1MHz.system').read_bytes()
    for data in (code[:-1], bytes(len(code)), code):
        machine.check(machine.lib.ap_file(machine.handle, b'WIRE1.SYSTEM', 0xff,
                                          0x2000, data, len(data)))
        if data == code:
            return
        press(machine, '1')
        machine.run(steps=1)
        machine.run(frames=5, breakpoints=[menu['choose'], 0x2000])
        assert machine.get('pc') == menu['choose']
        assert 'DISK ERROR' in row(machine, 10)


def exercise(profile, rom):
    menu = symbols('menu')
    args = ['run', '--profile', profile, '--disk', str(DISK), '--banks', '1']
    args.extend(['--boot', '--rom', rom] if rom else ['--system', 'WIRE.SYSTEM'])
    with closing(cli.Machine(cli.parser().parse_args(args))) as machine:
        # The ROM boot loader briefly uses the same low memory as the menu.
        for _ in range(10):
            machine.run(frames=900, breakpoints=[menu['choose']], timeout=60)
            if machine.get('pc') == menu['choose'] and 'CHOOSE YOUR MIX' in row(machine, 10):
                break
            machine.run(steps=1)
        else:
            raise AssertionError(f'{profile} failed to load the selector')
        assert '1 MHZ' in row(machine, 13) and '33 MHZ / TURBO' in row(machine, 16)
        press(machine, 'X')
        machine.run(steps=1)
        machine.run(frames=1, breakpoints=[menu['choose']])
        assert 'CHOOSE YOUR MIX' in row(machine, 10)
        if profile == 'mhz1' and not rom:
            check_recovery(machine, menu)

        for key in ('121' if profile == 'mhz1' else '212'):
            player = symbols(EDITIONS[key])
            press(machine, key)
            machine.run(steps=1)
            machine.run(frames=900, breakpoints=[player['start'], menu['choose']], timeout=60)
            assert machine.get('pc') == player['start'], (profile, key, row(machine, 10))
            blocked = key == '2' and profile == 'mhz1'
            stop = player['stopped' if blocked else 'ready']
            machine.run(frames=30, breakpoints=[stop])
            assert machine.get('pc') == stop, row(machine, 10)
            assert 'ESC  MENU' in row(machine, 22)
            if blocked:
                assert 'SLOW SLOT 4' in row(machine, 10)
            else:
                before = machine.get('irqs')
                machine.run(frames=10)
                assert 14 <= value(machine, player, 'clock_tick', 2) <= 17
                assert not value(machine, player, 'late')
                assert (machine.get('irqs') > before) == (key == '2')

            press(machine, '\x1b')
            machine.run(frames=12, breakpoints=[menu['choose']])
            assert machine.get('pc') == menu['choose']
            assert 'CHOOSE YOUR MIX' in row(machine, 10)
            assert not any(machine.card_read('phasor-ay', 0, 64))

        press(machine, '\x1b')
        if rom:
            machine.run(frames=2, breakpoints=[0xbf00])
            assert machine.get('pc') == 0xbf00
        else:
            assert machine.run(frames=2)['reason'] == 'quit'
        print(profile, 'ROM boot' if rom else 'direct', 'menu, both options and Esc passed')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--rom', help='also boot ProDOS with this enhanced //e ROM')
    args = parser.parse_args()
    verify_disk()
    for speed in PLAY_PROFILES:
        exercise(speed, None)
        if args.rom:
            exercise(speed, args.rom)
