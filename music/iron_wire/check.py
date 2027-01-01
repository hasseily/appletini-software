"""Execute the actual SYS from each disk using the repository's Appletini runner."""
import argparse
from contextlib import closing
from pathlib import Path
import sys

from compile import RATE, SAMPLES, SAMPLE_TICKS
from score import song, live_take

HERE = Path(__file__).resolve().parent
BUILD = HERE / 'build'
sys.path.insert(0, str(HERE.parents[1] / 'tools/appletini'))
import cli

# Older runners only expose turbo-f122, whose default write slowdown
# deliberately trips the Live DSP guard. Exercise that separately.
PLAY_PROFILES = ('mhz1', 'vtw33')
if 'turbo' in cli.PROFILES:
    PLAY_PROFILES += ('turbo',)


def launch(name, profile, *extra):
    labels = {}
    for line in (BUILD / f'{name}.lbl').read_text().splitlines():
        _, addr, label = line.split()
        labels[label[1:]] = int(addr, 16)
    args = ['run', '--profile', profile, '--disk', str(HERE / f'Iron-Wire-{name}.hdv'),
            '--banks', '1', *extra]
    if '--boot' not in extra:
        args.extend(['--system', 'WIRE.SYSTEM'])
    return cli.Machine(cli.parser().parse_args(args)), labels


def press(machine, key):
    cli.command(machine, {'cmd': 'input', 'kind': 'key', 'x': ord(key)})


def value(machine, labels, name, n=1):
    return int.from_bytes(machine.read('main', labels[name], n), 'little')


def startup(name, profile, *extra, slow=False):
    machine, labels = launch(name, profile, *extra)
    with closing(machine):
        stop = labels['stopped' if slow else 'ready']
        if '--boot' in extra:
            # ProDOS itself uses $2000 while loading. Wait for our whole SYS.
            program = (BUILD / f'{name}.system').read_bytes()
            for _ in range(10):
                machine.run(frames=900, breakpoints=[labels['start']], timeout=60)
                if machine.read('main', 0x2000, len(program)) == program:
                    break
                machine.run(steps=1)
            else:
                raise AssertionError('SYS was never loaded')
        result = machine.run(frames=30, breakpoints=[stop, labels['missing']], timeout=60)
        assert machine.get('pc') == stop, (profile, result)
        if slow:
            assert machine.get('irqs') == 0
            press(machine, '\x1b')
            assert machine.run(frames=2)['reason'] == 'quit'
            print(profile, 'slow slot detected before enabling IRQ')
            return
        heard_band = False
        for _ in range(5):
            machine.run(frames=3)
            assert not value(machine, labels, 'vo_note', 2)
            assert not value(machine, labels, 'vo_ctl', 2)
            if name == '33MHz':
                assert not value(machine, labels, 'carriers', 4)
            ay = machine.card_read('phasor-ay', 0, 64)
            # Exclude the A/C DAC bias. Check stereo articulation separately.
            heard_band |= any(ay[16*i+v] for i in range(4) for v in (8, 9, 10)
                              if not (name == '33MHz' and v in (8, 10)))
        assert heard_band
        assert 22 <= value(machine, labels, 'clock_tick', 2) <= 25
        assert not value(machine, labels, 'late')
        if name == '33MHz':
            assert abs(machine.get('irqs') - result['state']['irqs'] -
                       15 * 65 * 262 / SAMPLE_TICKS) <= 2
        if '--boot' in extra:
            print(profile, 'ROM boot and instrumental intro passed')
            return
        for mode in (1, 2, 0):
            press(machine, 'M')
            machine.run(frames=3)
            assert value(machine, labels, 'mode') == mode
            if mode == 1:
                ay = machine.card_read('phasor-ay', 0, 64)
                registers = (9,) if name == '33MHz' else (8, 9, 10)
                assert all(ay[16*i+v] == 0 for i in range(4) for v in registers)
                if name == '33MHz':
                    # Both sides stay exactly at their idle bias in VOX.
                    for r in (8, 10):
                        assert len(set(ay[r::16])) == 1
        press(machine, 'R')
        assert machine.run(frames=30, breakpoints=[labels['cleanup']])['reason'] == 'breakpoint'
        machine.run(steps=1)
        assert machine.run(frames=30, breakpoints=[labels['ready']])['reason'] == 'breakpoint'
        assert not value(machine, labels, 'clock_tick', 2)
        press(machine, '\x1b')
        assert machine.run(frames=6)['reason'] == 'quit'
        assert not any(machine.card_read('phasor-ay', 0, 64))
        assert machine.read('lc', 0xfffe, 2) == b'\0\0'
        print(profile, 'instrumental intro, monitor, replay, quit and reset passed')


def full(name, profile, wav=False, window=None):
    extra = ['--wav', str(BUILD / f'Iron-Wire-{name}.wav')] if wav else []
    if window is not None:
        extra += ['--phasor-slowdown', str(window)]
    machine, labels = launch(name, profile, *extra)
    bars = live_take() if name == '33MHz' else song()
    assert [(b.voices, b.lyrics) for b in bars] == [(b.voices, b.lyrics) for b in song()]
    assert all(not any(b.voices) and not any(b.lyrics) and not b.cross for b in bars[:8])
    ticks = len(bars)*160
    with closing(machine):
        assert machine.run(frames=20, breakpoints=[labels['ready']])['reason'] == 'breakpoint'
        start = machine.get('ticks')
        before = machine.get('irqs')
        divisor = 2 if name == '33MHz' and value(machine, labels, 'decimate') else 1
        if profile in ('vtw33', 'turbo'):
            assert divisor == 1
        if profile == 'turbo-f122' and window in (16, 32):
            assert divisor == 2
        used, envelopes, noise = set(), set(), set()
        stereo_pairs = set()
        duet = crossed = False
        for _ in range(2800):
            result = machine.run(frames=3, breakpoints=[labels['finished']])
            if result['reason'] == 'breakpoint':
                break
            assert result['reason'] == 'cycles', result
            bar = value(machine, labels, 'bar')
            assert not value(machine, labels, 'late'), bar
            left, right = machine.read('main', labels['vo_note'], 2)
            if bar < 8:
                assert left == right == 0
                if name == '33MHz':
                    assert not value(machine, labels, 'carriers', 4)
            elif bar < len(bars) and left and right and left != right:
                if bars[bar].section == 'IRON WIRE':
                    duet = True
                if name == '33MHz' and bars[bar].section == 'CROSSING WIRES':
                    pair = machine.read('main', labels['carriers'], 4)
                    crossed |= any(pair[:2]) and any(pair[2:]) and pair[:2] != pair[2:]
            ay = machine.card_read('phasor-ay', 0, 64)
            if name == '33MHz':
                # On each VIA both AYs receive the same two amplitude codes.
                # Require independent stereo signals and active modulation.
                for reg in (8, 10):
                    assert ay[reg] == ay[16+reg] and ay[32+reg] == ay[48+reg]
                pair = ((ay[8], ay[10]), (ay[40], ay[42]))
                if pair[0] != pair[1]:
                    stereo_pairs.add(pair)
            for chip in range(4):
                regs = ay[16*chip:16*chip+16]
                for c in range(3):
                    if regs[8+c]:
                        used.add(3*chip+c)
                        if regs[8+c] & 16:
                            envelopes.add(chip)
                        if not regs[7] & (8 << c):
                            noise.add(chip)
        assert machine.get('pc') == labels['finished']
        assert not value(machine, labels, 'late')
        assert value(machine, labels, 'clock_tick', 2) == ticks
        assert value(machine, labels, 'bar') == len(bars)
        assert duet and (name != '33MHz' or crossed), (duet, crossed)
        assert len(used) == 12 and len(envelopes) == len(noise) == 4, (used, envelopes, noise)
        if name == '33MHz':
            assert len(stereo_pairs) > 200, len(stereo_pairs)
        assert not any(machine.card_read('phasor-ay', 0, 64))
        assert machine.read('lc', 0xfffe, 2) == bytes(2)
        elapsed = (machine.get('ticks') - start) / machine.get('clock_hz')
        irqs = machine.get('irqs') - before
        assert abs(elapsed - ticks*SAMPLES/RATE) < .02, elapsed
        assert irqs == (ticks*SAMPLES//divisor if name == '33MHz' else 0), irqs
        if wav:
            audio = machine.audio.state()
            assert 0 < audio['peak'] < 32767 and not audio['overflow']
        print(profile, window, f'{elapsed:.4f}s, {irqs} IRQ, {ticks} ticks, all 12 channels, '
              '4 envelopes, 4 noise sources, no overrun')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--rom', help='also boot both disks through a supplied enhanced //e ROM')
    full_profiles = PLAY_PROFILES + (('turbo-f122',) if 'turbo' in cli.PROFILES else ())
    parser.add_argument('--full', choices=full_profiles)
    parser.add_argument('--wav', action='store_true')
    parser.add_argument('--window', type=int)
    args = parser.parse_args()
    if args.full:
        full('1MHz' if args.full == 'mhz1' else '33MHz', args.full, args.wav, args.window)
    else:
        for speed in PLAY_PROFILES:
            player = '1MHz' if speed == 'mhz1' else '33MHz'
            startup(player, speed)
            if args.rom and speed != 'turbo':
                startup(player, speed, '--boot', '--rom', args.rom)
        startup('33MHz', 'mhz1', slow=True)
        startup('33MHz', 'turbo-f122', slow=True)
