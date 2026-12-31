#!/usr/bin/env python3
"""Paints client/ships/grain_*.png: fine scuffs and orange peel laid over every ship's paint at arm's length."""
import os
import numpy as np
from PIL import Image, ImageDraw
from shipkit.paint import periodic_noise

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "client", "ships")
N, SIZE = 1024, 1.2                              # pixels, metres


def scratches(rng, n, longest, width):
    """White hairlines on black, whole across the tile's edges."""
    im = Image.new("L", (N*2, N*2))
    d = ImageDraw.Draw(im)
    for _ in range(n):
        x, y, a, ln = rng.uniform(0, 2*N), rng.uniform(0, 2*N), rng.normal(0, .5), longest*rng.uniform(.15, 1)
        for ox in (-2*N, 0, 2*N):
            for oy in (-2*N, 0, 2*N):
                d.line([(x+ox, y+oy), (x+ox+ln*np.cos(a), y+oy+ln*np.sin(a))], fill=int(rng.uniform(60, 255)), width=width)
    return np.asarray(im.resize((N, N), Image.BOX), np.float32)/255


def main():
    rng = np.random.default_rng(40)
    cloud, mottle, fine = (periodic_noise(N, N, s, rng, p) for s, p in ((400, 1.6), (60, 1.4), (5, .5)))
    scuff = scratches(rng, 260, 150, 1)*np.clip(.5+1.2*cloud, 0, 1)
    speck = (periodic_noise(N, N, 9, rng, 1.2) > .72).astype(np.float32)
    shade = .965+.03*cloud+.025*mottle+.02*fine-.10*scuff-.16*speck
    warm = np.stack([shade, shade-.004-.01*np.clip(mottle, 0, 1), shade-.010-.02*np.clip(mottle, 0, 1)], -1)
    h = .035*periodic_noise(N, N, 14, rng, 1.0)-.05*scuff-.06*speck+.12*mottle       # millimetres
    px = SIZE*1000/N
    gx, gy = ((np.roll(h, -1, k)-np.roll(h, 1, k))/2/px for k in (1, 0))
    n = np.stack([-gx, gy, np.ones_like(h)], -1)
    n = n/np.linalg.norm(n, axis=-1, keepdims=True)*.5+.5
    for name, a in (("col", warm), ("nrm", n)):
        Image.fromarray((np.clip(a, 0, 1)*255+.5).astype(np.uint8)).save(os.path.join(OUT, f"grain_{name}.png"), optimize=True)


if __name__ == "__main__":
    main()
