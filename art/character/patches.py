"""The patches that the outfitters sell: `python art/character/patches.py`.

Writes client/assets/character/wear/patch_*_N.png, one for each colour that data/clothes/clothes.ron gives the patch.
The stitching is that of art/gear/badges.py. Everything is drawn here.
"""
import re
import sys
from math import cos, pi, sin
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "art/gear"))
import badges  # noqa: E402
from badges import Badge, star  # noqa: E402

badges.OUT = ROOT / "client/assets/character/wear"
IN = .88                                         # inside the rim


def box(x0, y0, x1, y1):
    return [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]


def bar(a, r0, r1, w):
    s, c = sin(a), cos(a)
    return [(r * s + q * c, r * c - q * s) for r, q in ((r0, -w), (r1, -w), (r1, w), (r0, w))]


def ring(rx, ry, tilt, t0, t1, wide):
    """Part of a ring seen from the side, in radians from its right end."""
    t = np.linspace(t0, t1, 60)
    both = [(k * rx * np.cos(t), k * ry * np.sin(t)) for k in (1, wide)]
    x, y = np.r_[both[0][0], both[1][0][::-1]], np.r_[both[0][1], both[1][1][::-1]]
    return list(zip(x * cos(tilt) - y * sin(tilt), x * sin(tilt) + y * cos(tilt)))


def start(ground, rim):
    b = Badge()
    b.disc(1., rim, way=35)
    b.disc(IN, ground, way=8, raised=False)
    return b


def corrin_ring(ground, line, lit):
    """The wheel, its spokes and a small light for home."""
    b = start(ground, line)
    for i in range(6):
        b.poly(bar(pi * i / 3 + .26, .12, .56, .035), line, way=90 - i * 60)
    b.disc(.64, line, inner=.50, way=20)
    for i in range(18):
        b.poly(bar(2 * pi * i / 18, .54, .60, .022), ground, raised=False)
    b.disc(.17, line, way=90)
    b.poly(star(.44, .44, .25, 4, .30), lit, way=90)
    return b


def vantry_tram(ground, line, lit):
    """The canyon tram, going uphill for once."""
    b = start(ground, line)
    b.poly([(-1, -1), (-1, .28), (-.62, .20), (-.50, -.30), (-.22, -.62), (.3, -.72), (.3, -1)], lit, IN, way=70)
    up = .30
    turn = lambda pts: [(x * cos(up) - y * sin(up), x * sin(up) + y * cos(up)) for x, y in pts]
    b.poly(turn(box(-1, .44, 1, .49)), line, IN, way=17)
    b.poly(turn(box(-.03, .26, .03, .46)), line, way=90)
    b.poly(turn([(-.50, -.18), (-.50, .18), (-.40, .28), (.40, .28), (.52, .14), (.52, -.18)]), line, way=17)
    for x in (-.40, -.13, .14):
        b.poly(turn(box(x, .00, x + .20, .18)), ground, way=90, raised=False)
    b.poly(turn(box(-.56, -.26, .58, -.17)), line, way=17)
    b.poly(turn(box(-1, -.40, 1, -.35)), line, IN, way=17)
    for i in range(9):
        b.poly(turn(box(-.86 + i * .21, -.46, -.80 + i * .21, -.35)), line, IN, way=90)
    return b


def dust_season(ground, line, lit):
    """A low sun over dunes, and the wind."""
    b = start(ground, line)
    b.disc(.27, lit, .12, .22, way=0)
    for y, x0, x1 in ((.60, -.35, .30), (.46, -.62, -.18), (.34, .46, .76), (.14, -.74, -.24), (.02, .34, .78)):
        b.poly(box(x0, y, x1, y + .05), line, IN)
    x = np.linspace(-1, 1, 60)
    b.poly([(-1, -1)] + list(zip(x, -.20 + .16 * np.sin(x * 3.1 + .5))) + [(1, -1)], line, IN, way=12)
    b.poly([(-1, -1)] + list(zip(x, -.42 + .13 * np.sin(x * 3.6 - 1.5))) + [(1, -1)], lit, IN, way=-15)
    b.poly([(-1, -1)] + list(zip(x, -.66 + .08 * np.sin(x * 4.2 + .8))) + [(1, -1)], ground, IN, way=8)
    return b


def ondra(ground, line, lit):
    """The rings and the storm."""
    b = start(ground, line)
    tilt = .38
    b.poly(ring(.80, .20, tilt, 0, pi, .78), line, way=22)
    b.disc(.46, lit, way=22)
    for y, h in ((.20, .07), (-.02, .05), (-.26, .07)):
        w = (.45 ** 2 - (abs(y) + h) ** 2) ** .5
        pts = [(-w, y), (w, y), (w, y + h), (-w, y + h)]
        b.poly([(x * cos(tilt) - q * sin(tilt), x * sin(tilt) + q * cos(tilt)) for x, q in pts], line, .46, way=22, raised=False)
    b.disc(.085, ground, .20, -.06, way=90)
    b.poly(ring(.80, .20, tilt, pi, 2 * pi, .78), line, way=22)
    for x, y, r in ((-.50, .56, .12), (.16, .70, .07), (.52, -.46, .08)):
        b.poly(star(x, y, r), line, way=90)
    return b


def corrin_yards(ground, line, lit):
    """A hull on the slip, half plated, under the big crane."""
    b = start(ground, line)
    b.poly(box(-1, -.62, 1, -.52), line, IN, way=0)
    for x in (-.62, .54):
        b.poly(box(x, -.52, x + .08, .44), line, IN, way=90)
    b.poly(box(-.74, .42, .74, .54), line, IN, way=0)
    b.poly(box(.14, .10, .18, .42), line, way=90)
    b.poly(box(.06, .28, .26, .42), lit, way=0)
    b.poly([(-.44, -.34), (-.30, -.44), (.36, -.44), (.46, -.26), (.40, .00), (.06, .08), (-.34, .00)], lit, way=0)
    for x in (-.30, -.17, -.04):                 # the frames where plates are still to come
        b.poly(box(x, -.36, x + .07, -.06), ground, way=90, raised=False)
    for x in (-.28, .24):
        b.poly(box(x, -.53, x + .10, -.43), line, way=90)
    b.poly(star(-.16, .70, .10), lit, way=90)
    return b


# Threads for a dark ground, and for a light one.
THREADS = {"corrin_ring": (("d8d2c4", "e0a94a"), ("2f3a49", "b5622f")), "vantry_tram": (("e6d9be", "c08a4a"), ("5a3428", "a8683c")),
           "dust_season": (("ead9b6", "d99a4c"), ("5b3a26", "a8562c")), "ondra": (("e2d8c2", "c98a52"), ("43405a", "a9683f")),
           "corrin_yards": (("e0d6c0", "d9953f"), ("3a3f45", "a85a2c"))}


if __name__ == "__main__":
    text = (ROOT / "data/clothes/clothes.ron").read_text()
    for name, threads in THREADS.items():
        colours = re.findall(r'"#(\w{6})"', text.split(f'(id: "patch_{name}"')[1].split("shops:")[0])
        for i, ground in enumerate(colours):
            light = np.dot(badges.rgb(ground), (.3, .59, .11)) > 140
            globals()[name](ground, *threads[int(light)]).save(f"patch_{name}_{i}", 192, 84)
