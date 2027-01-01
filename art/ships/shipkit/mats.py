"""Materials shared by every ship.

Three kinds of material name:
  "paint"                    the ship's own painted Atlas
  "pal:#RRGGBB:rough:metal"  a flat colour. All of these share one material, so a hundred
                             small coloured parts still cost one draw call
  a key of TILE / PLAIN      a tiling texture or a plain one

Add to TILE when a maker needs a surface that is not here; do not repeat one per ship.
"""
import os
import numpy as np
from PIL import Image
from .paint import periodic_noise, rgb

# colour, roughness, metal, size of one tile in metres, pattern
TILE = {
    "lining":   ("#D9D6CF", .55, 0, 1.2, "cloud"),     # painted wall panel
    "deck":     ("#6E6E6C", .60, .1, 1.2, "deck"),     # floor plates with seams
    "ribbed":   ("#CFCCC4", .55, 0, 0.6, "ribs"),      # pressed ribbed wall
    "grate":    ("#74746F", .58, .45, 0.4, "grate"),    # floor grating, opaque
    "tile":     ("#2B2927", .82, 0, 1.6, "tiles"),     # black heat tile
    "tilegrey": ("#57534E", .80, 0, 1.6, "tiles"),     # grey heat tile
    "bare":     ("#8A8884", .38, .95, 1.0, "brushed"), # bare metal
    "darkmetal":("#33322F", .50, .8, 1.0, "brushed"),
    "cloth":    ("#6C7078", .92, 0, 0.3, "weave"),
    "canvas":   ("#A39A84", .92, 0, 0.3, "weave"),
    "linen":    ("#D2CCBF", .90, 0, 0.4, "linen"),     # sheets and pillows
    "woolblue": ("#4E6078", .95, 0, 0.4, "wool"),      # blankets
    "woolsage": ("#6A806E", .95, 0, 0.4, "wool"),
    "woolrust": ("#9C5337", .95, 0, 0.4, "wool"),
    "leather":  ("#6B3B26", .55, 0, 0.5, "leather"),
    "wood":     ("#A27A4B", .48, 0, 1.0, "wood"),      # oiled oak in glued staves, grain along the longer side of each piece
    "rubber":   ("#1C1C1B", .85, 0, 0.5, "cloud"),
    "walnut":   ("#5B3322", .32, 0, 1.2, "grain"),    # polished panel
    "parquet":  ("#64392A", .38, 0, 1.2, "planks"),   # walnut floorboards
    "slats":    ("#50291B", .42, 0, 0.6, "ribs"),     # upright walnut battens
    "rug":      ("#38433F", .95, 0, 1.6, "rings"),    # dark carpet with thin copper rings
    "plate":    ("#9A8A5C", .60, .3, 1.5, "plates"),   # bolted plate for heavy makers
    "armour":     ("#8C8E90", .52, .25, 4.0, "plates"), # Ostrell: 2 m bolted armour, for ships too big to paint
    "armourdark": ("#6F7274", .55, .25, 4.0, "plates"),
    "armourbelly":("#2F3133", .70, .10, 4.0, "plates"),
    "panelgrey":  ("#A2A5A3", .58, .1, 1.4, "plates"),  # Ostrell: inside wall panel
    "sage":       ("#838D82", .55, .1, 1.0, "cloud"),   # Ostrell: grey-green lockers
    "deckdark":   ("#36393B", .62, .2, 1.6, "deck"),    # Ostrell: dark floor plates
    "bone":     ("#B4AF9C", .62, 0, 1.2, "cells"),     # grown ceramic: ribs, arches, frames
    "grown":    ("#56605E", .50, 0, 1.6, "cells"),     # darker grown wall between ribs
    "resin":    ("#5B6062", .32, 0, 2.4, "cells"),     # smooth grown floor
    "copperskin": ("#9C5C38", .42, .6, 1.6, "veins"),  # thin copper heat skin
    "composite":("#252424", .40, .1, 0.4, "twill"),    # bare woven black composite
    "foil":     ("#C79A45", .28, .95, 0.5, "crinkle"), # gold insulating foil
    "heatred":  ("#6E1212", .55, .2, 0.4, "ribs"),     # ribbed red heat panel
}
PLAIN = {
    # name: colour, roughness, metal, emission strength, alpha
    "glass":      ("#0B1012", .06, 0, 0, .55),          # from outside: dark, from inside: clear enough
    "glassclear": ("#C8D4D4", .05, 0, 0, .12),
    "glasscopper":("#4A2411", .05, 0, 0, .42),          # copper tint, Calloway & Finch
    "light":      ("#FFF4E0", .5, 0, 6, 1),             # white lamps
    "lightcool":  ("#DDF0F2", .5, 0, 4, 1),            # dim cool white, for lines that follow ribs
    "lightwarm":  ("#FFC98A", .5, 0, 5, 1),
    "lightred":   ("#FF3A26", .5, 0, 5, 1),
    "lightgreen": ("#54F08A", .5, 0, 4, 1),
    "lightamber": ("#FFA23A", .5, 0, 4, 1),
    "screen":     ("#0C1416", .25, 0, 0, 1),            # game code puts pictures here
    "throat":     ("#1A1716", .7, .3, 0, 1),            # inside of a nozzle; glows when lit
}


def _norm(h, px_mm):
    gy = (np.roll(h, -1, 0)-np.roll(h, 1, 0))/2/px_mm
    gx = (np.roll(h, -1, 1)-np.roll(h, 1, 1))/2/px_mm
    n = np.stack([-gx, gy, np.ones_like(h)], -1)
    return n/np.linalg.norm(n, axis=-1, keepdims=True)*.5+.5


def _cells(x, y, k, rng):
    """Tiling cell pattern: distance to the nearest border (0 at it, in cells) and a shade per cell."""
    pts, tone = rng.random((k, k, 2))*.8+.1, rng.random((k, k))
    cx, cy = np.floor(x*k).astype(int), np.floor(y*k).astype(int)
    d = []
    for i in (-1, 0, 1):
        for j in (-1, 0, 1):
            q = pts[(cy+j) % k, (cx+i) % k]
            d.append(np.hypot(cx+i+q[..., 0]-x*k, cy+j+q[..., 1]-y*k))
    d = np.stack(d)
    near = d.argmin(0)
    first, second = np.partition(d, 1, axis=0)[:2]
    return second-first, tone[(cy+near % 3-1) % k, (cx+near//3-1) % k]


def _streaks(n, along, across, rng):
    """Tiling noise drawn out along x: blotches `along` by `across` pixels, spread 1."""
    fy, fx = np.meshgrid(np.fft.fftfreq(n), np.fft.fftfreq(n), indexing="ij")
    a = np.fft.ifft2(np.fft.fft2(rng.standard_normal((n, n)))*np.exp(-2*((fx*along)**2+(fy*across)**2)*np.pi)).real
    return (a-a.mean())/a.std()


def _oak(n, rng, rough, base):
    """Oak staves glued edge to edge, grain along x. A tile is 1 m, so a pixel is about 1 mm."""
    mm = n/1000
    edges = np.array([0, 118, 251, 366, 502, 613, 748, 871, 1000])/1000        # stave edges
    y = (np.arange(n)+.5)/n
    row = np.searchsorted(edges, y, side="right")-1
    slow, wander = _streaks(n, 260*mm, 26*mm, rng), _streaks(n, 420*mm, 60*mm, rng)
    rings, fine_, pores, fleck = np.zeros((n, n)), _streaks(n, 90*mm, max(1, .8*mm), rng), _streaks(n, 16*mm, max(.6, .5*mm), rng), _streaks(n, 700*mm, 5*mm, rng)
    tone = np.zeros((n, 1))
    for k in range(len(edges)-1):                                              # every stave is cut from another board
        at = row == k
        mid = rng.uniform(-.3, 1.3)                                            # where the heart of the tree lies across it
        u = np.abs((y[at]-edges[k])/(edges[k+1]-edges[k])-mid)[:, None]
        shift = int(rng.integers(n))
        q = 5.5*u**.8*(1+.25*rng.random())+.38*np.roll(slow, shift, 1)[at]+.45*np.roll(wander, shift, 1)[at]
        rings[at] = ((q*2.2) % 1)**2.2                                         # slow growth darkens, then a sharp edge
        tone[at] = rng.uniform(-1, 1)
    d = np.min(np.abs(y[:, None]-edges[None]), 1)[:, None]*1000                # mm from a glue line
    glue = np.exp(-(d/.9)**2)*np.ones((1, n))
    dark = np.clip(pores-1.15, 0, 1.5)
    shade = (1+.085*tone)*(1-.15*(rings-.3))*(1+.045*fine_+.020*fleck)*(1-.20*dark)*(1-.38*glue)
    warm = (.35*tone+.8*(rings-.3))[..., None]*np.array([.010, -.004, -.022])  # late wood is redder
    return shade, .02*fine_-.10*dark-.05*rings-.35*glue, rough+.05*rings+.14*dark+.03*fine_, warm


def make_tile(name, folder, n=512):
    color, rough, metal, size, kind = TILE[name]
    if kind in ("wood", "grain") and n == 512:
        n = 1024                                               # fine grain needs a pixel per millimetre
    rng = np.random.default_rng(sum(map(ord, name)))
    y, x = np.mgrid[0:n, 0:n]/n
    cloud, grain = periodic_noise(n, n, n/2, rng), periodic_noise(n, n, 6, rng, .6)
    shade, h, r = 1+.07*cloud+.04*grain, .15*grain, np.full((n, n), rough)+.10*cloud+.05*grain
    met, tint = np.full((n, n), float(metal)), 0
    def gap(u, w):                                             # 1 on lines at whole numbers
        return (np.abs((u+.5) % 1-.5) < w).astype(float)
    if kind == "deck":
        g = np.maximum(gap(x*2, .008), gap(y*2, .008))
        shade, h, r = shade*(1-.45*g), h-3*g, r+.1*g
    elif kind == "ribs":
        w = np.clip(np.cos(2*np.pi*x*4)*3, -1, 1)
        shade, h = shade*(1+.03*w), h+5*w
    elif kind == "grate":
        bars = np.maximum(gap(x*16, .16), gap(y*5, .06))
        shade, h, met = shade*(.12+.88*bars), h+6*bars, met*bars
    elif kind == "tiles":
        k = 8
        row = np.floor(y*k)
        u = x*k+(row % 2)*.5
        g = np.maximum(gap(u, .03), gap(y*k, .03))
        tone = rng.random((k, k*2))[row.astype(int), (np.floor(u) % k).astype(int)]
        shade, h = shade*(1-.5*g)*(1+.22*(tone-.5)+(tone > .95)*.5), h-3*g
    elif kind == "brushed":
        b = periodic_noise(n, n, 40, rng, .5)
        b = (b+np.roll(b, 1, 1)+np.roll(b, 2, 1)+np.roll(b, 3, 1))/3
        shade, r = shade*(1+.08*b), r+.12*b
    elif kind == "weave":
        w = np.sin(2*np.pi*x*128)*np.sin(2*np.pi*y*128)        # threads of about 1.2 mm
        shade, h = shade*(1+.07*w), h+.10*w
    elif kind == "linen":                                      # fine threads, and the soft creases of washed cotton
        w = np.sin(2*np.pi*x*128)*np.sin(2*np.pi*y*128)
        c = periodic_noise(n, n, 90, rng, 1.6)
        shade, h = shade*(1+.02*w+.02*c), h+.03*w+2.2*c
    elif kind == "wool":                                       # felted twill, slightly mottled
        w = np.sin(2*np.pi*(x+y)*86)
        fuzz, c = periodic_noise(n, n, 3, rng, .3), periodic_noise(n, n, 70, rng, 1.4)
        shade, h = shade*(1+.05*w+.10*fuzz+.03*c), h+.10*w+.12*fuzz+1.6*c
    elif kind == "twill":
        k = 32
        cx, cy = np.floor(x*k), np.floor(y*k)
        over = ((cx+cy) % 4 < 2)                               # which thread is on top
        round_ = np.where(over, np.sin(np.pi*(y*k % 1)), np.sin(np.pi*(x*k % 1)))
        shade, h, r = shade*np.where(over, 1.14, .86)*(.8+.25*round_), h+.25*round_, r+np.where(over, -.05, .05)
    elif kind == "crinkle":
        c = sum(np.abs(periodic_noise(n, n, w, rng, 2))*a for w, a in ((120, 1), (40, .6)))
        shade, h, r = shade*(.85+.4*c), h+40*c, r+.1*c
    elif kind == "leather":
        c = periodic_noise(n, n, 18, rng, 1.0)
        shade, h, r = shade*(1+.22*c), h+1.2*c, r-.15*c
    elif kind == "wood":
        shade, h, r, tint = _oak(n, rng, rough, rgb(color))
    elif kind == "cells":
        edge, tone = _cells(x, y, 14, rng)
        g = np.clip(1-edge/.10, 0, 1)
        shade, h, r = shade*(1-.16*g)*(1+.07*(tone-.5)), h-1.6*g+.5*np.minimum(edge, .5), r+.1*g
    elif kind == "veins":
        g = np.zeros((n, n))
        for k, w, a in ((4, .05, 1), (11, .06, .45)):
            g = np.maximum(g, a*np.clip(1-_cells(x, y, k, rng)[0]/w, 0, 1))
        shade, h = shade*(1-.5*g)*(1+.10*cloud), h+2*g
    elif kind == "grain":                                      # fine upright figure, no obvious repeat
        mm = n/1000/size
        q = 7*x+.55*_streaks(n, 500*mm, 45*mm, rng).T+.10*_streaks(n, 160*mm, 14*mm, rng).T
        rings, fine_ = (q*2.4 % 1)**1.8, _streaks(n, 110*mm, max(1, 1.4*mm), rng).T
        dark = np.clip(_streaks(n, 14*mm, max(.6, .6*mm), rng).T-1.2, 0, 1.5)
        shade, h, r = (1-.22*(rings-.35))*(1+.07*fine_+.05*cloud)*(1-.22*dark), .01*fine_-.05*dark, r+.10*dark
    elif kind == "planks":                                     # boards along y, ends staggered
        row = np.floor(x*8)
        off = rng.random(8)[row.astype(int)]
        g = np.maximum(gap(x*8, .02), gap(y+off, .002))
        tone = rng.random((8, 2))[row.astype(int), (np.floor((y+off) % 1*2)).astype(int)]
        w = np.sin(2*np.pi*(x*40+1.5*periodic_noise(n, n, n, rng, 2)))
        shade, h = shade*(1-.6*g)*(1+.30*(tone-.5)+.05*w), h-3*g
    elif kind == "rings":
        d = np.hypot(x-.5, y-.5)
        g = np.zeros((n, n))
        for ring in (.13, .24, .36):
            g = np.maximum(g, np.abs(d-ring) < .005)
        tint = g[..., None]*(rgb("#9C5C38")-rgb(color))*.8
        shade = shade*(1+.05*np.sin(2*np.pi*x*64)*np.sin(2*np.pi*y*64))
    elif kind == "plates":
        g = np.maximum(gap(x*2, .006), gap(y*2, .006))
        bolt = (np.hypot((x*2 % 1*8 % 1)-.5, ((y*2 % 1)-.06)*8) < .09).astype(float)
        shade, h = shade*(1-.5*g), h-4*g+3*bolt
    col = (rgb(color)[None, None]+tint)*shade[..., None]
    orm = np.stack([np.ones_like(r), r, met], -1)
    out = {}
    for key, a in (("col", col), ("orm", orm), ("nrm", _norm(h, size*1000/n))):
        p = os.path.join(folder, f"t_{name}_{key}.jpg")
        Image.fromarray((np.clip(a, 0, 1)*255+.5).astype(np.uint8)).save(p, quality=88)
        out[key] = p
    return out


class Palette:
    """Flat colours packed in one 128 px picture, 16 x 16 swatches."""

    def __init__(self):
        self.keys = {}

    def uv(self, name):
        i = self.keys.setdefault(name, len(self.keys))
        if i > 255:
            raise ValueError("more than 256 flat colours in one ship")
        return ((i % 16+.5)/16, 1-(i//16+.5)/16)

    def save(self, folder):
        col, orm = np.zeros((128, 128, 3)), np.ones((128, 128, 3))
        for name, i in self.keys.items():
            p = name.split(":")
            s = (slice(i//16*8, i//16*8+8), slice(i % 16*8, i % 16*8+8))
            col[s] = rgb(p[1])
            orm[s] = (1, float(p[2]) if len(p) > 2 else .6, float(p[3]) if len(p) > 3 else 0)
        out = {}
        for key, a in (("col", col), ("orm", orm)):
            out[key] = os.path.join(folder, f"palette_{key}.png")
            Image.fromarray((np.clip(a, 0, 1)*255+.5).astype(np.uint8)).save(out[key])
        return out


def pal(color, rough=.6, metal=0):
    return f"pal:{color}:{rough}:{metal}"


YELLOW, RED, ORANGE = pal("#B8923A", .5), pal("#9A2F22", .5), pal("#C2622D", .55)
GREEN, WHITE, GREY = pal("#1F4A38", .5), pal("#E4DDD2", .5), pal("#8F8E88", .55)
BLACK, STEEL, BRASS = pal("#1B1A19", .6), pal("#A3A19C", .35, .9), pal("#B08A4A", .35, .9)
MIRROR = pal("#AEB6B8", .06, 1)                                # all metal: with less, it is grey paint and shows no room
COPPER, DARK = pal("#9C5C38", .4, .8), pal("#3B3A38", .6, .2)
