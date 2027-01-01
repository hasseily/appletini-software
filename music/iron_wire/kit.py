"""Original drum one-shots for the 33 MHz interrupt mixer.

The pitch of a struck head falls with the tension. Different modes of the
head, shell and beater decay independently. The two cymbals use inharmonic
plate modes over a band of stick noise. Bake the room into each hit so that
the player can cut or re-pitch it along with the rest of the instrument.
"""

from math import cos, exp, pi, sin, tanh
from random import Random


def _band(x, rate, hz, q):
    """Band-pass a stick or wire impulse with a two-pole resonator."""
    w = 2 * pi * hz / rate
    alpha = sin(w) / (2*q)
    b = alpha / (1 + alpha)
    a1, a2 = 2 * cos(w) / (1 + alpha), (alpha - 1) / (1 + alpha)
    y = [0.] * len(x)
    for i, sample in enumerate(x):
        old = x[i-2] if i >= 2 else 0.
        y[i] = b * (sample - old) + a1*y[i-1] + a2*y[i-2]
    return y


def _finish(track, rate, drive, room):
    # Scattered, damped room reflections, then soft console saturation.
    wet = list(track)
    rng = Random(1974)
    for n in range(48):
        ms = 5 + (n + rng.random()) * 1.55
        delay = round(rate * ms / 1000)
        level = room * rng.choice((-1, 1)) * exp(-ms/37)
        for i in range(delay, len(wet)):
            j = i - delay
            wet[i] += level * (.77*track[j] + .23*track[max(0, j-1)])
    # Land exactly on zero at each end. Preserve transients on short hits.
    fade = min(len(wet) // 4, round(.035 * rate))
    samples = [tanh(drive * v) * min(1., i/3, (len(wet)-1-i)/fade)
               for i, v in enumerate(wet)]
    scale = 127 / max(map(abs, samples))
    return [round(v * scale) for v in samples]


def _drum(rate, name, size, rng):
    raw = [rng.uniform(-1, 1) for _ in range(size)]
    click = _band(raw, rate, 3150, .85)
    knock = _band(raw, rate, 1040, 1.3)
    if name == 'snare':
        wire = _band(raw, rate, 2590, .56)
    dry = []
    for i in range(size):
        t = i / rate
        if name == 'kick':
            # Felt beater hitting the patch, then a short ported bass drum.
            p = 2*pi*(51*t + 1.42*(1-exp(-56*t)) + .36*(1-exp(-520*t)))
            body = (.90*sin(p)*exp(-15*t) + .30*sin(1.94*p+.51)*exp(-27*t)
                    + .22*sin(2.87*p)*exp(-31*t))
            stick = ((1.38*click[i] + .80*knock[i])*exp(-184*t)
                     + .24*sin(15.7*p)*exp(-120*t))
            dry.append(body + stick)
        elif name == 'snare':
            p = 2*pi*(185*t + .53*(1-exp(-104*t)))
            body = (.85*sin(p)*exp(-27*t) + .39*sin(1.71*p+.45)*exp(-29*t)
                    + .18*sin(2.32*p)*exp(-16*t) + .125*sin(3.82*p)*exp(-15*t))
            # The wires start chattering just behind the rimshot.
            chatter = (1-exp(-1100*t))*(1+.18*sin(71*t)+.1*sin(142*t))
            buzz = (.72*wire[i]+.14*raw[i])*chatter*exp(-13*t)
            dry.append(body + buzz + (.73*click[i]+.84*knock[i])*exp(-270*t))
        else:
            p = 2*pi*(148*t + .79*(1-exp(-72*t)))
            body = (.81*sin(p)*exp(-12*t) + .40*sin(1.61*p+.18)*exp(-18*t)
                    + .30*sin(2.08*p)*exp(-15*t) + .21*sin(3.92*p)*exp(-29*t)
                    + .125*sin(7.18*p)*exp(-43*t))
            dry.append(body + (1.24*click[i] + 1.03*knock[i])*exp(-132*t)
                       + .085*raw[i]*exp(-24*t))
    drive, room = {'kick': (1.6, .033), 'snare': (1.57, .137), 'tom': (1.46, .102)}[name]
    return _finish(dry, rate, drive, room)


def _metal(rate, closed, size, rng):
    noise = [rng.uniform(-1, 1) for _ in range(size)]
    shimmer = _band(noise, rate, min(4080 if closed else 3670, rate*.4), .86)
    dry = [0.] * size
    for _ in range(88):
        hz = rng.uniform(2550 if closed else 975, min(4930, rate*.47))
        w = 2*pi*hz / rate
        phase = rng.uniform(0, 2*pi)
        damping = rng.uniform(33, 92) if closed else rng.uniform(4, 11)
        gain = .082 if closed else .054 * min(1, hz/2150)
        for i in range(size):
            dry[i] += gain*sin(w*i + phase)*exp(-damping*i/rate)
    for i in range(size):
        t = i/rate
        ring = 1-exp(-t*(980 if closed else 140))
        strike = .97*exp(-t*(49 if closed else 9)) + .63*exp(-t*365)
        dry[i] = ring*dry[i] + shimmer[i]*strike
    return _finish(dry, rate, 1.4, .027 if closed else .048)


def kit(rate):
    """Return signed, peak-normalized 8-bit hits, in 256-byte units."""
    rng = Random(310)
    return {
        'kick': _drum(rate, 'kick', 9*256, rng),
        'snare': _drum(rate, 'snare', 11*256, rng),
        'hat': _metal(rate, True, 3*256, rng),
        'crash': _metal(rate, False, 16*256, rng),
        'tom': _drum(rate, 'tom', 8*256, rng),
    }
