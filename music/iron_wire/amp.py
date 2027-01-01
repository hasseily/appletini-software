"""Original periodic guitar, lead and bass pickups for the accelerated player."""
from math import cos, exp, pi, sin, sqrt, tanh


def cabinet(pickup, pitch, gain, brightness):
    """Overdrive a strummed chord at 8x table resolution, then mic the cab.

    A period contains two root cycles and three fifth cycles. Keep the DC
    component out of the mixer, and roll off before the sampler's Nyquist.
    """
    grid = [2*pi*i/2048 for i in range(2048)]
    power = [tanh(gain*pickup(a) + .18) for a in grid]
    result = [0.]*256
    for h in range(1, min(120, int(4450/pitch))):
        hz = h*pitch
        speaker = (1.14*exp(-((hz-135)/77)**2) + .72 +
                   1.7*exp(-((hz-1450)/600)**2) + 2.55*exp(-((hz-2410)/490)**2))
        speaker *= (hz**2/(hz**2+78**2)) / sqrt(1+(hz/brightness)**8)
        re = sum(v*cos(h*a) for a, v in zip(grid, power))/len(grid)
        im = sum(v*sin(h*a) for a, v in zip(grid, power))/len(grid)
        for i in range(256):
            a = 2*pi*i*h/256
            result[i] += speaker*(re*cos(a) + im*sin(a))
    return result


def level(wave, rms):
    factor = min(rms/sqrt(sum(x*x for x in wave)/len(wave)), rms*1.95/max(map(abs, wave)))
    return [round(v*factor) for v in wave]


def rhythm(side):
    # Each take has its own pickup position, pick direction and string offsets.
    offsets = [(0., .48, 1.12), (.21, -.86, -1.05)][side]
    def chord(a, muted=False):
        v = 0.
        for string, multiple in enumerate([2, 3, 4]):
            angle = a*multiple + offsets[string]
            weight = [1., .68, .49][string]
            if muted:
                weight *= [1., .39, .31][string]
            for h in range(1, 16):
                pick = sin(pi*h*(.16+.026*side))
                v += weight*pick*sin(h*angle+.081*h*h)/h**1.07
        return v
    ring = cabinet(chord, 46, 7.8, 3390-side*240)
    choke = cabinet(lambda a: chord(a, True), 46, 5.6, 2130)
    bite = cabinet(chord, 46, 10.1, 3960)
    return [[0]*256, level(choke, 8), level(choke, 22), level(choke, 38),
            level(ring, 20), level(ring, 32), level(ring, 43), level(bite, 46)]


def strings():
    lead = cabinet(lambda a: sin(a)+.53*sin(2*a+.25)+.19*sin(3*a-.2)
                   +.22*sin(5*a), 485, 3.8, 3030)
    bass = [tanh(1.6*(sin(a)+.57*sin(2*a)+.31*sin(3*a+.15)+.21*sin(4*a)
                      +.13*sin(6*a-.5)+.09*sin(8*a))) for a in
            [2*pi*i/256 for i in range(256)]]
    # The thumb catches the string after the pick, suppressing its
    # fundamental as the pinched harmonic breaks into feedback.
    harmonic = cabinet(lambda a: .36*sin(a)+.3*sin(2*a+.12)+sin(3*a)
                       +.23*sin(4*a), 520, 3.4, 2900)
    return {'right_take': rhythm(0), 'left_take': rhythm(1),
            'solo_take': [level(lead, v) for v in (0, 8, 14, 22, 29, 35)] +
                         [level(harmonic, v) for v in (11, 18, 24)],
            'bass_take': [level(bass, v) for v in (0, 9, 16, 22, 26)]}


def scrape(rate):
    """The pick skids over the windings, then the strings hit the frets."""
    from random import Random
    rng = Random(74)
    previous = 0
    for i in range(512):
        t = i/rate
        raw = rng.uniform(-1, 1)
        motion = sin(2*pi*(1250*t-9300*t*t))
        v = .48*(raw - previous) + .42*motion + .27*sin(2*pi*2450*t)
        previous = raw
        yield round(32*v*exp(-82*t)*min(1, i/6))
