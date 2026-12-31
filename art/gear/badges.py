"""Embroidered patches and the emblems on the backs of jackets: `python art/gear/badges.py`.

Writes client/assets/gear/looks/{patch_*,back_*}.png. Everything is drawn here; the letters are Barlow Condensed (SIL
OFL, in fonts/). The threads are shaded into the picture, so a patch needs no normal map.
"""
from math import cos, pi, radians, sin
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

HERE = Path(__file__).parent
OUT = HERE.parents[1] / "client/assets/gear/looks"
FONT = str(HERE / "fonts/BarlowCondensed-SemiBold.ttf")
N = 2048                                         # drawn large and made smaller
C = N / 2


def rgb(h):
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


class Badge:
    """Shapes in thread. Units: the badge reaches from -1 to 1, y up. Each shape has its own stitch direction."""

    def __init__(self):
        self.col = np.zeros((N, N, 3), np.float32)
        self.a = np.zeros((N, N), np.float32)
        self.way = np.zeros((N, N), np.float32)
        self.edge = np.zeros((N, N), np.float32)

    def lay(self, mask, colour, way=0., raised=True):
        m = np.asarray(mask, np.float32) / 255
        self.col = self.col * (1 - m[..., None]) + np.array(rgb(colour), np.float32) * m[..., None]
        self.way = np.where(m > .5, radians(way), self.way)
        self.a = np.maximum(self.a, m)
        if raised:
            from PIL import ImageFilter
            soft = np.asarray(Image.fromarray((m * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(9)), np.float32) / 255
            self.edge = np.where(m > .5, np.clip((soft - .5) * 2, 0, 1), self.edge * (1 - soft * .6))

    def sheet(self):
        im = Image.new("L", (N, N), 0)
        return im, ImageDraw.Draw(im)

    def disc(self, r, colour, x=0., y=0., inner=0., **kw):
        im, d = self.sheet()
        for q, v in ((r, 255), (inner, 0)):
            if q > 0:
                d.ellipse([C + (x - q) * C, C - (y + q) * C, C + (x + q) * C, C - (y - q) * C], fill=v)
        self.lay(im, colour, **kw)

    def poly(self, pts, colour, inside=None, **kw):
        im, d = self.sheet()
        d.polygon([(C + x * C, C - y * C) for x, y in pts], fill=255)
        if inside:
            clip, e = self.sheet()
            e.ellipse([C - inside * C, C - inside * C, C + inside * C, C + inside * C], fill=255)
            im = Image.fromarray(np.minimum(np.asarray(im), np.asarray(clip)))
        self.lay(im, colour, **kw)

    def arc_text(self, text, r, size, colour, top=True, spread=1.06):
        """Letters round the rim, upright at the top or readable along the bottom."""
        fo = ImageFont.truetype(FONT, int(size * C * 1.4))
        wide = [fo.getlength(c) * spread / C for c in text]
        at = -sum(wide) / 2
        im = Image.new("L", (N, N), 0)
        for c, w in zip(text, wide):
            a = (at + w / 2) / r
            at += w
            g = Image.new("L", (N, N), 0)
            x, y = C + C * r * sin(a), (C - C * r * cos(a)) if top else (C + C * r * cos(a))
            ImageDraw.Draw(g).text((x, y), c, 255, fo, anchor="mm")
            g = g.rotate(-a * 180 / pi if top else a * 180 / pi, Image.BICUBIC, center=(x, y))
            im = Image.fromarray(np.maximum(np.asarray(im), np.asarray(g)))
        self.lay(im, colour, 90)

    def save(self, name, size, thread=170):
        y, x = np.mgrid[0:N, 0:N] / N
        along = x * np.cos(self.way) + y * np.sin(self.way)
        across = -x * np.sin(self.way) + y * np.cos(self.way)
        row = across * thread
        # Satin stitch: rounded threads side by side, each a little lighter or darker, with broken ends.
        n = np.floor(row)
        rnd = np.modf(np.abs(np.sin(n * 127.1) * 43758.5))[0]
        stitch = np.modf(along * thread / 9 + rnd)[0]
        shade = .80 + .28 * np.sin((row - n) * pi) ** .6 - .10 * (stitch < .06) + .08 * (rnd - .5)
        shade *= .72 + .28 * self.edge
        im = np.clip(self.col * shade[..., None], 0, 255)
        # Colour goes on past the rim, so that small copies have no dark line round them.
        out = Image.fromarray(np.dstack([im, self.a * 255]).astype(np.uint8), "RGBA")
        out = out.resize((size, size), Image.LANCZOS)
        px = np.array(out)
        rim = px[px[..., 3] > 200][:, :3].mean(0) if (px[..., 3] > 200).any() else 0
        px[px[..., 3] < 8, :3] = rim
        Image.fromarray(px).save(OUT / f"{name}.png", optimize=True)


def dart(x, y, s, turn=0.):
    """A small ship from above: a swept dart with a notched tail."""
    a = radians(turn)
    pts = [(0, 1.), (.16, .35), (.75, -.45), (.70, -.62), (.22, -.45), (.15, -.72), (-.15, -.72), (-.22, -.45), (-.70, -.62), (-.75, -.45), (-.16, .35)]
    return [(x + s * (px * cos(a) - py * sin(a)), y + s * (px * sin(a) + py * cos(a))) for px, py in pts]


def star(x, y, r, points=4, inner=.32, turn=0.):
    return [(x + r * (1 if i % 2 == 0 else inner) * sin(pi * i / points + turn), y + r * (1 if i % 2 == 0 else inner) * cos(pi * i / points + turn))
            for i in range(points * 2)]


def wing(side, y0=-.02, feathers=5):
    """Feathers of one wing, longest at the top."""
    out = []
    for i in range(feathers):
        y, long, h = y0 + .19 - i * .085, .80 - i * .115, .066
        out.append([(side * .20, y), (side * (long - .06), y + .05 - i * .012), (side * long, y + .015 - i * .012), (side * (long - .09), y - h + .02), (side * .20, y - h)])
    return out


def first_lesson():
    """Two ships, the small one close behind the large: a student and a mentor."""
    b = Badge()
    b.disc(1., "d9a441", way=35)
    b.disc(.90, "17414a", way=8, raised=False)
    b.poly([(-1, -.52), (1, -.10), (1, -1), (-1, -1)], "c8643a", .90, way=-14)
    b.poly([(-1, -.60), (1, -.18), (1, -.27), (-1, -.69)], "ecd9b4", .90, way=-14)
    b.poly(dart(.16, .16, .50, -38), "ece4d2", way=52)
    b.poly(dart(-.42, -.30, .27, -38), "d9a441", way=52)
    for x, y, r in ((-.45, .45, .13), (-.12, .68, .07), (.58, -.18, .07)):
        b.poly(star(x, y, r), "ece4d2", way=90)
    b.save("patch_first_lesson", 256, 110)


def still_flying():
    """A ship over a rising sun, inside a ring of thirty marks, one for each day the student stayed."""
    b = Badge()
    b.disc(1., "ece4d2", way=-35)
    b.disc(.90, "4d2433", way=5, raised=False)
    for i in range(30):
        a = 2 * pi * i / 30
        s, c = sin(a), cos(a)
        w = .018
        b.poly([(r * s + q * c, r * c - q * s) for r, q in ((.74, -w), (.83, -w), (.83, w), (.74, w))], "d9a441", raised=False)
    b.disc(.66, "26304a", raised=False)
    b.poly([(.66 * cos(t), -.12 + .52 * sin(t)) for t in np.linspace(0, pi, 40)], "e08a3c", .66, way=0)
    b.poly([(.42 * cos(t), -.12 + .34 * sin(t)) for t in np.linspace(0, pi, 40)], "f2c665", .66, way=0)
    b.poly([(-.7, -.12), (.7, -.12), (.7, -.7), (-.7, -.7)], "17414a", .66, way=0)
    for y, w in ((-.25, .42), (-.36, .30), (-.47, .18)):
        b.poly([(-w, y), (w, y), (w, y - .04), (-w, y - .04)], "e08a3c", .66)
    b.poly(dart(0, .16, .40), "ece4d2", way=90)
    b.save("patch_still_flying", 256, 110)


def instructor():
    """Wings on a star, for the back of the instructor's jacket."""
    b = Badge()
    for side in (-1, 1):
        for i, f in enumerate(wing(side)):
            b.poly(f, "ece4d2" if i % 2 == 0 else "d8cbb0", way=side * -8)
    b.poly(star(0, .06, .42, 4, .36), "d9a441", way=45)
    b.poly(star(0, .06, .24, 4, .36), "8c3b22", way=-45)
    b.arc_text("INSTRUCTOR", .80, .21, "ece4d2", spread=1.16)
    b.arc_text("COME HOME TOGETHER", .78, .105, "d9a441", top=False, spread=1.12)
    b.save("back_instructor", 1024, 260)


def flight_school():
    """A round school crest: three ships climbing through a ring."""
    b = Badge()
    b.disc(.98, "ece4d2", way=30)
    b.disc(.93, "7d2a2c", way=0, raised=False)
    b.disc(.60, "ece4d2", way=30)
    b.disc(.56, "1d3a4f", way=4, raised=False)
    b.poly([(-.6, -.34), (.6, -.06), (.6, -.6), (-.6, -.6)], "c98f3a", .56, way=-12)
    for x, y, s, c in ((0, .10, .34, "ece4d2"), (-.30, -.16, .22, "e6b45a"), (.30, -.16, .22, "e6b45a")):
        b.poly(dart(x, y, s), c, way=90)
    b.arc_text("FLIGHT SCHOOL", .745, .20, "ece4d2", spread=1.12)
    b.arc_text("FIFTEEN STILL FLYING", .745, .12, "e6b45a", top=False, spread=1.12)
    for x in (-.755, .755):
        b.poly(star(x, -.06, .07), "e6b45a")
    b.save("back_flight_school", 1024, 260)


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    first_lesson(), still_flying(), instructor(), flight_school()
