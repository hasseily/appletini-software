"""Iron Wire. All pitches are MIDI note numbers. One row is a sixteenth."""

from dataclasses import dataclass, field
from math import cos, pi

# Band commands. A zero lets the previous note ring. CUT damps it immediately.
CUT, OPEN = 1, 128
KICK, SNARE, HAT, OPEN_HAT, CRASH, HIGH, MID, LOW, GHOST = 1, 2, 4, 8, 16, 32, 64, 96, 128
D, F, G, A, Bb, C = 38, 41, 43, 45, 34, 36


@dataclass
class Bar:
    section: str
    guitar: dict = field(default_factory=dict)
    bass: dict = field(default_factory=dict)
    lead: dict = field(default_factory=dict)
    organ: dict = field(default_factory=dict)
    drums: list = field(default_factory=lambda: [0] * 16)
    lyrics: list = field(default_factory=lambda: ['', ''])
    voices: list = field(default_factory=lambda: [{}, {}])
    duck: int = 0
    mouths_only: bool = False
    cross: bool = False

    def hit(self, sound, *steps):
        for t in steps:
            self.drums[t] |= sound

    def rows(self):
        parts = self.guitar, self.bass, self.lead, self.organ
        assert all(0 <= i < 16 for part in parts for i in part)
        flags = self.duck | (self.cross << 6) | (self.mouths_only << 7)
        return bytes(n for i in range(16) for n in
                     (*[p.get(i, 0) for p in parts], self.drums[i], flags))


# Diphthongs are spelled out and the stressed nucleus carries the note.
# Prefix, sustained vowel, suffix. List short vowels in the suffix for glides.
WORDS = {
    "shift": "SCH/I/F T", "bell": "B/EH/LF", "half": "HVC/AE/F",
    "past": "P/AE/S T", "three": "TH R/E/", "one": "W/UH1/N",
    "last": "L/AE/S T", "train": "T R/A/Y N", "and": "/AE/N D",
    "you": "Y/OO/", "me": "M/E/", "cold": "K/O/L D", "rail": "R/A/Y L",
    "bare": "B/EH/R", "feet": "F/E/T", "steel": "S T/E/L", "drum": "D R/UH/M",
    "un": "/UH/N", "der": "D/ER/", "the": "THV/UH/", "street": "S T R/E/T",
    "i": "/AH/Y", "ron": "R/UH/N", "wire": "W/AH/Y ER", "sing": "S/I/NG",
    "it": "/I/T", "high": "HV/AH/Y", "light": "L/AH/Y T", "sky": "S K/AH/Y",
}


def phone_time(p):
    if p in ('B', 'D', 'T', 'P', 'K'):
        return 4
    if p in ('ER', 'Y', 'U', 'NG', 'S', 'SCH', 'F'):
        return 9
    return 6


def sing(bar, side, caption, phrase, amp, release):
    """Entries (onset, word, pitch) use sixteenths, optionally fractional."""
    bar.lyrics[side] = caption
    bar.duck = 1
    events = bar.voices[side]
    for i, (on, word, note) in enumerate(phrase):
        start = round(10 * on)
        end = round(10 * phrase[i+1][0]) if i+1 < len(phrase) else release
        pre, vowel, post = WORDS[word].split('/')
        phones = pre.split() + [vowel] + post.split()
        sizes = [phone_time(p) for p in phones]
        nucleus = len(pre.split())
        sizes[nucleus] = 0
        if sum(sizes) > (end-start) * .64:
            sizes = [round(s * (end-start) * .64 / sum(sizes)) for s in sizes]
        sizes[nucleus] = end-start-sum(sizes)
        pos = start
        for k, (p, length) in enumerate(zip(phones, sizes)):
            core = k == nucleus
            # DR, RATE, ART, amplitude and FF. Darker low voice on the left.
            rate = 12 if length > 18 else 14
            art = 6 if length > 26 else 7
            ff = (228 if not side else 232) + (0 if core else 1)
            events[pos] = (p, note, 2 if length > 32 else 3,
                           rate, art, amp-2 if core else 14, ff)
            pos += length
    events[release] = ('PA', 50, 3, 14, 7, 0, 230)


def line(b, side, caption, words, notes, starts, amp=14, release=156):
    assert len(words.split()) == len(starts) == len(notes), caption
    sing(b, side, caption, list(zip(starts, words.split(), notes)), amp, release)


def formant_solo(b, shift):
    """One glissando per mouth. Cross in pitch while moving FF the other way."""
    b.cross = True
    for side in range(2):
        b.lyrics[side] = ('AH  >  EE  >  OH', 'OH  >  EE  >  AH')[side]
        for n in range(32):
            x = (31 - n if side else n) / 31
            p = ('AH', 'E', 'O')[(0 if x < .33 else 1 if x < .66 else 2)]
            # None is a legato control change. Don't restart a running phone.
            if n and p == previous:
                change = None
            else:
                change = p
            previous = p
            note = 50 + shift + round(6 - 6 * cos(x*pi))
            b.voices[side][5*n] = (change, note, 3, 12, 6, 13, round(236 - 13*x))
        b.voices[side][157] = ('PA', 50, 3, 14, 7, 0, 230)


def kit(b, kicks, *, crash=False, fill=0, half=False, ride=False):
    b.hit(KICK, *kicks)
    b.hit(SNARE, *([8] if half else [4, 12]))
    if crash:
        b.hit(CRASH, 0)
    b.hit(HAT, *range(0, 16, 4 if half else 2))
    if ride:
        b.hit(OPEN_HAT, 2, 6, 10, 14)
    else:
        b.hit(OPEN_HAT, 14)
        b.hit(GHOST, 11)
    if fill:
        b.drums[12:] = ([SNARE, HIGH, MID, LOW] if fill == 1 else
                        [SNARE | KICK, SNARE, KICK | LOW, SNARE])
        if fill == 2:
            b.hit(HIGH, 9)
            b.hit(MID, 10)


def riff(i):
    # Answer the 3+3+2 punches with a displaced descending turnaround.
    b = Bar("LIVE RAIL")
    turn = [
        {8: D, 10: D, 11: G+OPEN, 14: F+OPEN},
        {8: D, 9: D, 11: C+OPEN, 13: F+OPEN, 15: 40},
        {8: D, 10: D, 11: 46+OPEN, 14: A+OPEN},
        {8: G+OPEN, 10: F+OPEN, 12: 40+OPEN, 14: CUT},
    ][i]
    b.guitar = {0: D+OPEN, 2: D, 3: D+OPEN, 5: D, 6: F+OPEN, **turn}
    b.bass = {k: (v & 127)-12 if v != CUT else CUT for k, v in b.guitar.items()}
    b.bass[0] |= OPEN
    kit(b, [0, 3, 6, 8, 11, 14] if i != 3 else [0, 3, 6, 8, 10],
        crash=i % 2 == 0, fill=int(i == 3))
    b.lead = [{0: 69+OPEN, 6: 65, 8: 62, 11: 67+OPEN, 14: 65},
              {0: 62, 4: CUT, 11: 60, 13: 65, 15: 64},
              {0: 69, 3: 74+OPEN, 7: 72, 10: 69, 11: 70, 14: 69},
              {0: 67, 3: 65, 6: 62, 8: 55, 10: 53, 12: 52, 14: CUT}][i]
    b.organ = {0: 50+OPEN, 3: CUT, 6: 53, 8: CUT}
    return b


def verse(second):
    # Two lines, two bars of guitar. Swap the singers for the second verse.
    parts = {
        0: ("SHIFT BELL", "shift bell", [50, 53], [0, 4]),
        1: ("HALF PAST THREE", "half past three", [57, 55, 53], [2, 6, 9]),
        4: ("ONE LAST TRAIN", "one last train", [50, 50, 53], [0, 3, 6]),
        5: ("AND YOU AND ME", "and you and me", [52, 55, 53, 52], [1, 4, 7, 10]),
    } if not second else {
        0: ("COLD RAIL", "cold rail", [50, 57], [0, 4]),
        1: ("BARE FEET", "bare feet", [55, 53], [2, 6]),
        4: ("STEEL DRUM", "steel drum", [50, 53], [0, 4]),
        5: ("UNDER THE STREET", "un der the street", [52, 55, 53, 52], [0, 3, 6, 9]),
    }
    answers = {
        2: {0: 67+OPEN, 5: 65, 6: 62, 10: 58, 13: 62},
        3: {0: 60, 4: 64, 6: 67, 10: CUT, 14: 60, 15: 62},
        6: {0: 62, 3: 65, 6: 67+OPEN, 11: 65, 14: 62},
        7: {0: 61, 3: 64, 6: 69+OPEN, 10: CUT},
    }
    for i, root in enumerate([D, D, G, C, Bb, C, G, A]):
        b = Bar("UNDER THE STREET" if second else "THE LAST TRAIN")
        if i in parts:
            line(b, (i % 2) ^ second, *parts[i], release=134)
        else:
            b.lead = answers[i]
        b.guitar = {0: root, 3: root, 6: root, 10: root+OPEN, 13: CUT, 15: root}
        b.bass = {0: root-12, 3: root-12, 6: root-5, 8: root-12,
                  10: root, 12: root-12, 14: root-5}
        kit(b, [0, 3, 8, 10] if i % 2 else [0, 6, 10], fill=2 if i == 7 else 0)
        if second:
            b.organ = {2: root+24, 5: CUT, 10: root+19, 13: CUT}
            b.hit(HAT, 7, 15)
        yield b


def rise():
    for i, root in enumerate([Bb, C, G, A]):
        b = Bar("STRIKE A MATCH")
        b.guitar = {0: root+OPEN, 6: root+OPEN, 10: root+OPEN}
        b.bass = {k: root-12 if k < 12 else root-5 for k in range(0, 16, 2)}
        kit(b, [0, 6, 10], crash=i == 0, fill=int(i == 3))
        if i == 3:
            b.guitar.update({12: CUT})
            b.bass[12] = CUT
            b.drums[12:] = [0, 0, 0, SNARE]
        # The former vocal pickup becomes a rising instrumental figure.
        b.lead = [
            {0: 62, 4: 65, 10: CUT},
            {0: 64, 4: 67, 10: CUT},
            {0: 62, 3: 65, 6: 67, 9: 70},
            {0: 69, 4: 67, 6: 69+OPEN, 12: CUT},
        ][i]
        yield b


def chorus(final=False):
    # Harmonize only the title. Each reply is a solo, then the guitar
    # carries the second half of the chorus without any speech events.
    answers = [
        {0: 65, 2: 65, 4: 70+OPEN, 8: 69, 10: 65},
        {0: 67, 3: 69, 6: 72+OPEN, 12: CUT},
        {0: 70, 3: 69, 6: 67, 11: 62, 14: 65},
        {0: 65, 3: 64, 5: 61, 8: 62, 14: CUT},
    ]
    for i, root in enumerate([D, Bb, F, C, Bb, C, G, A]):
        b = Bar("IRON WIRE" if i < 4 else "GUITAR RESPONSE")
        if i in (0, 2):
            line(b, 0, "IRON WIRE", "i ron wire", [50, 45, 53], [0, 3, 6], 15, release=106)
            line(b, 1, "IRON WIRE", "i ron wire", [57, 53, 62], [.2, 3.2, 6.2], 15, release=114)
        elif i == 1:
            line(b, 1, "SING IT HIGH", "sing it high", [60, 57, 58], [0, 4, 6], 15, release=126)
        elif i == 3:
            line(b, 0, "LIGHT THE SKY", "light the sky", [52, 50, 48], [0, 4, 6], 15, release=126)
        else:
            b.lead = answers[i-4]
        b.guitar = {0: root+OPEN, 5: root, 6: root+OPEN, 10: root+OPEN, 14: root}
        b.bass = {k: root-12 if k < 10 else root-5 for k in (0, 2, 4, 6, 8, 10, 14)}
        b.organ = {0: root+24, 6: root+19, 10: root+24}
        if i == 7:
            b.guitar = {0: A+OPEN, 4: A, 6: CUT, 8: D+OPEN, 14: CUT}
            b.bass = {0: A-12, 4: A-12, 6: CUT, 8: D-12}
            b.organ = {0: A+24, 6: CUT, 8: 62}
        if final:
            if i < 4:
                b.lead = {0: root+24, 3: root+31, 6: root+36, 10: root+31, 14: CUT}
            else:
                b.organ = {0: root+24, 3: root+31, 6: root+36, 10: root+31, 14: CUT}
                if i == 7:
                    b.organ = {0: 69, 4: 64, 8: 62, 14: CUT}
        kit(b, [0, 2, 6, 8, 10, 14], crash=i in (0, 2, 4), ride=True,
            fill=2 if i == 7 else int(i == 3))
        yield b


def circuit_break():
    # First two bars are entirely SSI rhythm. The two mouths make kick, snare,
    # tick and open hat sounds in interlocking positions, then stretch to vowels.
    for i in range(4):
        b = Bar("MOUTHS ONLY" if i < 2 else "CROSSING WIRES")
        if i < 2:
            b.mouths_only = True
            b.guitar[0] = b.bass[0] = b.lead[0] = b.organ[0] = CUT
            b.lyrics = ["BOOM   BA-BOOM", "TSS   KA   TSS   KA"]
            for t in [0, 30, 60, 80, 110, 140]:
                v = b.voices[i]
                v[t] = ('B', 52, 3, 14, 7, 15, 227)
                v[t+3] = ('U', 45, 3, 14, 7, 15, 224)
                v[t+7] = (None, 33, 3, 14, 7, 14, 222)
                v[t+13] = ('PA', 33, 3, 14, 7, 0, 222)
            for t in range(0, 160, 20):
                v = b.voices[1-i]
                v[t] = ('SCH' if t % 80 == 40 else 'S', 60, 3, 15, 7, 15, 235)
                if t % 80 == 40:
                    v[t+5] = ('AE', 50, 3, 14, 7, 13, 231)
                v[t+12] = ('PA', 50, 3, 14, 7, 0, 230)
            if i:
                b.lyrics.reverse()
        else:
            formant_solo(b, 0 if i == 2 else -5)
            b.bass = {0: 26+OPEN, 6: 26, 8: 26+OPEN, 14: 33}
            kit(b, [0, 6, 10], half=True, fill=2 if i == 3 else 0)
        yield b


def solo():
    # Held bends alternate with runs and displaced triplet accents. The
    # instrument on AY2 answers the lead 3 sixteenths late in the other ear.
    solos = [
        {0: 74+OPEN, 6: 72, 8: 69, 11: 65, 12: 67, 14: 69},
        {0: 70+OPEN, 5: 69, 6: 67, 8: 62, 10: 65, 11: 67, 12: 70, 14: 74},
        {0: 76+OPEN, 3: 72, 6: 67, 9: 64, 12: 60, 14: 64},
        {0: 65, 2: 69, 3: 72, 4: 77+OPEN, 10: 76, 11: 72, 13: 69, 15: 65},
        dict(enumerate([62, 65, 69, 74, 65, 69, 74, 77, 69, 74, 77, 81, 77, 74, 69, 65])),
        dict(enumerate([67, 70, 74, 79, 74, 70, 67, 62, 65, 69, 72, 77, 72, 69, 65, 60])),
        {0: 70+OPEN, 4: 67, 6: 65, 8: 64+OPEN, 11: 60, 14: 58},
        {0: 57, 2: 61, 4: 64, 6: 67, 8: 69+OPEN, 12: CUT},
    ]
    for i, root in enumerate([D, Bb, C, F, D, G, Bb, A]):
        b = Bar("ARC WELDER")
        b.lead = solos[i]
        b.guitar = {0: root+OPEN, 3: root, 6: root+OPEN, 8: root, 11: root, 14: root}
        b.bass = {k: root-12 for k in range(0, 16, 2)}
        b.organ = {0: root+24+OPEN, 4: CUT, 8: root+19, 12: CUT}
        kit(b, [0, 3, 6, 8, 10, 11, 14], ride=i >= 4, crash=i in (0, 4),
            fill=2 if i in (3, 7) else 0)
        # Trade the wah part between sockets, one bar at a time.
        if i >= 4:
            side = i % 2
            b.lyrics[side] = "WAH   OH   WAH"
            for k, n in enumerate([12, 19, 24, 19]):
                note = root+n+side*7
                b.voices[side][40*k] = ('W', note, 3, 13, 7, 10, 225)
                b.voices[side][40*k+6] = ('AH', note, 3, 13, 6, 10, 232)
                b.voices[side][40*k+27] = ('O', note, 3, 13, 7, 9, 227)
            b.voices[side][156] = ('PA', 50, 3, 14, 7, 0, 230)
        yield b


def song():
    bars = []
    for i in range(4):
        b = Bar("CONTACT")
        if i == 0:
            b.hit(KICK, 0, 3, 6)
            b.hit(HAT, 2, 10)
            b.guitar = {0: D+OPEN, 2: CUT, 3: D, 6: F+OPEN, 9: CUT}
            b.lead = {6: 65+OPEN, 11: 62, 14: CUT}
        else:
            b.bass = {0: 26+OPEN, 3: 26, 6: 29, 8: 26, 11: 31, 14: 29}
            if i >= 2:
                b.guitar = {0: D+OPEN, 3: CUT, 8: D, 11: G, 14: F}
            if i == 3:
                b.lead = {0: 57, 3: 62, 6: 65, 8: 67+OPEN, 12: CUT}
            kit(b, [0, 3, 6, 8, 11, 14], half=True, fill=int(i == 3))
        bars.append(b)
    for second in (False, True):
        bars.extend(riff(i) for i in range(4))
        bars.extend(verse(second))
        bars.extend(rise())
        bars.extend(chorus())
    bars.extend(circuit_break())
    bars.extend(solo())
    bars.extend(chorus(final=True))
    bars.extend(riff(i) for i in range(4))
    b = Bar("CUT THE POWER")
    for side in range(2):
        line(b, side, "IRON WIRE", "i ron wire", [50, 45, 38] if not side else [57, 53, 50],
             [0, 3, 6], 15, release=110)
    b.guitar = {0: D, 3: D, 6: D+OPEN}
    b.bass = {0: 26, 3: 26, 6: 26+OPEN}
    b.lead = {6: 74+OPEN}
    b.organ = {6: 62+OPEN}
    b.hit(KICK, 0, 3, 6)
    b.hit(CRASH | SNARE, 6)
    bars.extend([b, Bar("AFTERGLOW")])
    return bars


def live_take():
    """Second arrangement. Keep the original vocal timing and inflections."""
    bars = song()
    # A muted pickup against the bare bass. Stagger the two guitar answers
    # before the floor tom kicks the full riff into gear.
    bars[0].guitar.update({4: D, 13: D, 15: C})
    bars[1].guitar = {6: F+OPEN, 8: CUT, 11: G, 12: G, 14: F+OPEN}
    bars[1].hit(MID, 9)
    bars[1].hit(LOW, 11)
    bars[2].hit(KICK, 7, 10)
    bars[2].hit(OPEN_HAT, 6, 14)
    bars[3].drums[10:] = [HIGH, KICK, SNARE, MID, KICK | LOW, LOW]
    for downbeat in (4, 28, 72):
        # Double pedal picks up the short strokes of the second guitar.
        for offset in (0, 2):
            b = bars[downbeat+offset]
            b.hit(KICK, 2, 10)
            b.hit(CRASH, 6)
            b.hit(SNARE, 15)
        b = bars[downbeat+1]
        b.hit(KICK, 9, 13, 15)
        b.hit(MID, 10)
        b.hit(LOW, 14)
        bars[downbeat+3].drums[11:] = [KICK, SNARE, HIGH | KICK, MID, LOW | KICK]
    for verse_start in (8, 32):
        for i in (2, 3, 6, 7):
            b = bars[verse_start+i]
            b.guitar[7] = b.guitar[6]
            b.hit(KICK, 7, 15)
            if i in (2, 6):
                b.hit(CRASH, 0)
                b.hit(HIGH, 13)
                b.hit(LOW, 14)
        for i in (0, 1, 2):
            b = bars[verse_start+8+i]
            b.hit(KICK, 2, 7, 14)
            b.hit(OPEN_HAT, 6, 10)
            if i == 2:
                b.drums[11:] = [HIGH, SNARE | KICK, MID, LOW | KICK, LOW]
    for downbeat in (20, 44, 64):
        for i in range(8):
            b = bars[downbeat+i]
            if i in (1, 5):
                b.hit(CRASH, 10)
            if i in (0, 2, 4, 6):
                b.hit(KICK, 5, 15)
            if i in (4, 6):
                root = b.guitar[0] & 127
                b.guitar.update({2: root, 3: root+OPEN, 11: root, 12: root+OPEN})
                b.hit(KICK, 3, 11)
            if i == 3:
                b.drums[11:] = [SNARE, HIGH | KICK, MID, LOW | KICK, SNARE]
    # Two bars of continuous double kick under the tapped run, then
    # punctuate the last bend with a stop before the final chorus.
    for i in (60, 61):
        bars[i].hit(KICK, *range(16))
    bars[63].drums[12:] = [0, 0, 0, SNARE | CRASH]
    bars[63].guitar[12] = bars[63].bass[12] = CUT
    bars[75].drums[11:] = [KICK, HIGH, MID, LOW, SNARE]
    return bars
