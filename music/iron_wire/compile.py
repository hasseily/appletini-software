"""Assemble pattern pools and synthesis tables. No external sounds or MIDI files."""
from __future__ import annotations

from math import cos, exp, pi, sin
from pathlib import Path
import sys

from amp import scrape, strings
from kit import kit
from score import live_take, song

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "song_to_phasor"))
from phasor.hardware import NTSC_CPU_HZ, SSI_PHONEMES, ay_period

SAMPLE_TICKS = 96
SAMPLES = 110
assert SAMPLE_TICKS*SAMPLES == 10560
RATE = NTSC_CPU_HZ / SAMPLE_TICKS


def frequency(note):
    return 440 * 2**((note-69)/12)


def speech(events):
    data = bytearray()
    for tick, (phone, note, dr, rate, art, amp, ff) in sorted(events.items()):
        dur = 255 if phone is None else (dr << 6) | SSI_PHONEMES[phone]
        assert 0 <= tick < 160 and 0 < note < 96
        data.extend([tick, dur, note, rate << 4, (art << 4) | amp, ff])
    data.append(255)
    assert len(data) <= 256
    return bytes(data)


class Source:
    def __init__(self):
        self.lines = []
        self.pool = {}

    def table(self, name, values):
        values = bytes(x & 255 for x in values)
        self.lines.append(name + ':')
        for i in range(0, len(values), 16):
            self.lines.append('    .byte ' + ','.join(map(str, values[i:i+16])))

    def index(self, name, blocks):
        self.lines.append(name + ':')
        for data in blocks:
            label = self.pool.setdefault(data, f'phrase{len(self.pool)}')
            self.lines.append('    .word ' + label)

    def score(self, bars):
        assert 0 < len(bars) <= 99
        self.lines += [f'BARS = {len(bars)}', f'SAMPLE_TICKS = {SAMPLE_TICKS}',
                       f'SAMPLES = {SAMPLES}', '.segment "RODATA"']
        self.index('band', [b.rows() for b in bars])
        for side, name in enumerate(['left', 'right']):
            self.index(name + '_voice', [speech(b.voices[side]) for b in bars])
        for name, texts in [('section', [b.section for b in bars]),
                            ('left', [b.lyrics[0] for b in bars]),
                            ('right', [b.lyrics[1] for b in bars])]:
            assert all(len(text) <= 26 and text.upper() == text for text in texts)
            self.index(name + '_text', [s.encode('ascii') + b'\0' for s in texts])
        for data, label in self.pool.items():
            self.table(label, data)

    def words(self, name, values):
        self.table(name + '_lo', values)
        self.table(name + '_hi', (v >> 8 for v in values))

    def instruments(self):
        # One period table for PSG oscillators and both vocal pitch engines.
        notes = range(96)
        periods = [ay_period(frequency(n), 2*NTSC_CPU_HZ)[0] for n in notes]
        self.words('period', periods)
        self.table('detune', [round(p*.004) for p in periods])
        self.table('saw', [min(255, round(p/16)) for p in periods])
        self.table('tremolo', [round(7*sin(i*pi/9)) for i in range(18)])
        self.table('scoop', [28, 22, 16, 11, 7, 4, 2, 0])
        self.lines.append('.if !FAST')
        self.table('bend', [round(256*(2**((2 - 2*min(1,i/9))/12)-1)) for i in range(12)])
        self.table('vib', [round(2*sin(i*pi/8)) for i in range(16)])
        self.table('snare_noise', [3, 5, 8, 11, 13, 14, 13, 10, 7, 5, 4, 3, 3, 3, 3, 3])
        self.table('kick_amp', [14,15,15,15,14,14,13,13,12,12,11,10,9,8,7,6,5,4,3,2,0])
        self.words('kick', [round(NTSC_CPU_HZ/(8*(48+149*exp(-i/1.9)))) for i in range(21)])
        self.words('shell', [round(NTSC_CPU_HZ/(8*(164+103*exp(-i/1.6)))) for i in range(16)])
        self.table('shell_amp', [14,14,13,12,11,10,10,9,9,8,7,6,5,4,3,0])
        # A terminal 0 is held indefinitely, including over pattern boundaries.
        for name, points in {
            'chug': [(0,13), (2,11), (6,8), (9,0)],
            'chord': [(0,13), (4,11), (18,10), (48,9), (96,8), (155,0)],
            'bottom': [(0,14), (5,13), (18,12), (36,11), (85,9), (146,0)],
            'pick': [(0,14), (3,12), (11,11), (29,10), (55,9), (110,7), (158,0)],
            'glass': [(0,7), (4,9), (12,8), (27,7), (68,5), (92,0)],
            'cymbal': [(0,12), (1,10), (8,8), (19,7), (40,5), (68,0)],
            'tom': [(0,14), (1,13), (6,11), (17,8), (23,0)],
            'wire': [(0,14), (2,12), (7,10), (16,8), (38,6), (62,0)],
        }.items():
            values = []
            for (a, x), (b, y) in zip(points, points[1:]):
                values += [round(x+(y-x)*i/(b-a)) for i in range(b-a)]
            self.table(name + '_env', values + [0]*(160-len(values)))
        self.lines.append('.else')
        self.dsp(notes)
        self.lines.append('.endif')

    def dsp(self, notes):
        # Catch the last A of the guitar solo and drop the bar through
        # two octaves before the stop. Store increments, never audio.
        self.words('dive', [round(65536*440*2**(-2.1*(i/23)**1.55)/RATE)
                            for i in range(24)])
        self.table('pcm_scrape', scrape(RATE))
        self.lines.append('end_scrape:')
        self.table('vib', [round(3*sin(i*pi/16)) for i in range(32)])
        for tag, ratio in [('down', .4967), ('up', .5035), ('pick', 1.0)]:
            self.words(tag, [round(65536*ratio*frequency(n)/RATE) for n in notes])
        self.table('bend_step', [round(65536*frequency(n)*(1-2**(-2/12))/8/RATE)
                                 for n in notes])
        for name, bank in strings().items():
            self.table(name, [v for wave in bank for v in wave])
        # Left and right are separate performances. The second take bites a
        # tick later. Muted notes close completely before the next sixteenth.
        self.table('mute_pick', [7,3,3,3,2,2,1,1,0,0])
        self.table('open_pick', [7,7]+[6]*9+[5]*21+[4]*48+[1]*12+[0])
        self.table('low_pick', [4]*4+[3]*11+[2]*18+[1]*32+[0])
        self.table('high_pick', [5]*5+[4]*19+[3]*22+[2]*19+[1]*16+[0])
        # Both SSI pitch words address the ring modulator.
        self.words('carrier', [round(65536*SAMPLE_TICKS/(8*max(p, 32))) for p in range(1280)])
        self.table('cosine', [round(22*cos(2*pi*x/256)) for x in range(256)])
        # A and C on each VIA form a pair of nonlinear DAC codes. Latch the
        # larger code first. Limit changes in the other code to reduce glitches.
        levels = [0,3,4,6,10,15,21,34,40,65,91,114,144,181,215,255]
        def pair(v):
            def error(xy):
                a, b = (levels[i] for i in xy)
                return (a+b-2*v)**2 + .001*(a-b)**2
            return min(((a, b) for a in range(16) for b in range(a+1)), key=error)
        pairs = [pair(v) for v in range(256)]
        self.table('dac_a', [a for a, b in pairs])
        self.table('dac_c', [b for a, b in pairs])
        for name, data in kit(RATE).items():
            assert max(map(abs, data)) <= 127
            peak = dict(kick=77, snare=70, hat=29, crash=40, tom=72)[name]
            self.table('pcm_'+name, [round(peak*v/127) for v in data])
            self.lines.append('end_'+name+':')

    def save(self, path):
        path.write_text('\n'.join(self.lines) + '\n', encoding='ascii')


if __name__ == '__main__':
    bars = song()
    source = Source()
    source.lines.append('.if FAST')
    source.score(live_take())
    source.lines.append('.else')
    source.pool.clear()
    source.score(bars)
    source.lines.append('.endif')
    source.instruments()
    source.save(Path(sys.argv[1]))
    print(f'{len(bars)} bars, {len(bars)*160*SAMPLES/RATE:.2f}s, '
          f'{RATE*1.5/SAMPLES:.2f} BPM, {len(source.pool)} unique patterns and cues')
