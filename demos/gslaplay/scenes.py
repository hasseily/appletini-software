"""Two original 384-line animations for the Appletini interlace modes."""
from math import cos, pi, sin, tau
from random import Random

from PIL import Image, ImageDraw


def address(y):
    row = y // 2
    return (y % 2)*8192 + (row % 8)*1024 + (row//8 % 8)*128 + row//64*40


def orbit():
    """Rotating pentagonal antiprism, with hidden edges drawn as dots."""
    background = Image.new("L", (280, 384))
    draw = ImageDraw.Draw(background)
    rng = Random(750)
    for _ in range(150):
        x, y = rng.randrange(280), rng.randrange(384)
        draw.line((x, y, x+1, y), 1)
    for x, y in [(23, 36), (229, 69), (56, 305), (244, 283), (39, 123)]:
        draw.line((x-4, y, x+5, y), 1)
        draw.line((x, y-7, x, y+7), 1, 2)
    for r in (122, 126):
        draw.ellipse((140-r, 192-1.37*r, 140+r, 192+1.37*r), outline=1, width=2)
    for i in range(48):
        t = tau*i/48
        screen = background.copy()
        draw = ImageDraw.Draw(screen)
        points = []
        for k in range(10):
            angle = t + pi*k/5
            x, z = 78*cos(angle), 78*sin(angle)
            y = 57 if k%2 else -57
            tilt = 0.5*sin(2*t)+0.34
            y, z = y*cos(tilt)-z*sin(tilt), z*cos(tilt)+y*sin(tilt)
            scale = 370/(370-z)
            points.append((round(140+scale*x), round(192+1.37*scale*y), z))
        for j, (x, y, z) in enumerate(points):
            for step in (1, 2):
                a, b, c = points[(j+step)%10]
                if z+c < -45:
                    for k in range(0, 32, 2):
                        draw.line((x+(a-x)*k/32, y+(b-y)*k/32,
                                   x+(a-x)*(k+1)/32, y+(b-y)*(k+1)/32), 1, 2)
                else:
                    draw.line((x, y, a, b), 1, 3)
            draw.ellipse((x-3, y-4, x+3, y+4), 1)
        pixels = screen.tobytes()
        raw = bytearray(16384)
        for y in range(384):
            base = address(y)
            for x in range(280):
                if pixels[280*y+x]:
                    raw[base+x//7] |= 1 << (x%7)
        yield bytes(raw)


def tide(shr=False):
    """Double-hires sunset. Pack seven 4-bit colors into four 7-bit bytes."""
    background = Image.new("L", (140, 384))
    draw = ImageDraw.Draw(background)
    for y, c in [(0, 2), (48, 3), (91, 11), (144, 9), (195, 1), (215, 2)]:
        draw.rectangle((0, y, 139, 383), c)
    draw.ellipse((69, 67, 111, 195), 13)
    for y in range(133, 193, 11):
        draw.rectangle((63, y, 117, y+3), 9 if y > 144 else 11)
    draw.polygon([(0, 105), (16, 137), (29, 172), (41, 153), (74, 208),
                  (97, 199), (115, 164), (122, 177), (139, 130),
                  (139, 230), (0, 230)], 3)
    draw.polygon([(0, 159), (35, 211), (47, 192), (72, 228),
                  (108, 214), (139, 174), (139, 232), (0, 232)], 0)
    rng = Random(707)
    glints = [(rng.randrange(140), rng.randrange(235, 384), rng.random()*tau)
              for _ in range(100)]
    for i in range(32):
        t = tau*i/32
        screen = background.copy()
        draw = ImageDraw.Draw(screen)
        for x, y, phase in glints:
            x += round(3*sin(t+phase))
            width = 1+round((1+cos(2*t+phase))*(y-210)/48)
            draw.line((x, y, x+width, y), 6 if y%2 else 7, 2)
        for j in range(23):
            y = 234+j*6
            x = 88+round((3+j/4)*sin(t+2*j))
            w = round(14+4*cos(2*t+j)-j/3)
            draw.line((x-w, y, x+w, y), 9 if j%3 else 13, 3)
        x, y = 51+round(8*sin(t)), 283+round(4*cos(2*t))
        draw.polygon([(x-13, y), (x+13, y), (x+9, y+12), (x-9, y+12)], 0)
        draw.line((x, y, x, y-83), 0)
        draw.polygon([(x-1, y-79), (x-12, y-5), (x-1, y-5)], 15)
        draw.polygon([(x+2, y-62), (x+2, y-6), (x+11, y-6)], 11)
        raw = bytearray(32768)
        pixels = screen.tobytes()
        if shr:
            # Standard SHR for the GS and the 64K path. Keep the same timing.
            from struct import pack
            palette = (0x000, 0x917, 0x23d, 0xb3f, 0x070, 0x888, 0x0ae, 0x9af,
                       0x640, 0xf52, 0x888, 0xf8e, 0x4c0, 0xdc1, 0x5f8, 0xfff)
            for y in range(200):
                src = (y*384//200)*140
                for x, c in enumerate(pixels[src:src+140]):
                    raw[160*y+10+x] = c*17
            raw[0x7e00:0x7e20] = pack("<16H", *palette)
            yield bytes(raw)
            continue
        for y in range(384):
            base = address(y) + (y%2)*8192
            for col in range(20):
                bits = 0
                first = y*140 + col*7
                for k, v in enumerate(pixels[first:first+7]):
                    bits |= ((v >> 1) | (v & 1) << 3) << (4*k)
                for k in range(4):
                    raw[base+2*col+k//2+(k%2)*8192] = (bits >> (7*k)) & 127
        yield bytes(raw)
