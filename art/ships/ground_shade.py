"""The soft dark patch on the ground under a landed ship: how much of the sky she hides from each spot.

    python3 art/ships/ground_shade.py            # every ship, or name some

Writes client/assets/ships/<ship>/ground_shade.png, and where each belongs in client/assets/ships/ground_shades.json.
Run it again when a hull's outline or the height she stands at changes. Needs numpy and Pillow.
"""
import json
import sys
from pathlib import Path

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT/"tools/inspect"))
from measure import load  # noqa: E402

SHIPS = ROOT/"client/assets/ships"
LONG = 192                                      # dots along the ship


def under(path, ground, cell, lo, shape):
    """Height over the ground of the lowest part of the hull above each dot, inf where there is none."""
    P, *_, names, _, _, area = load(path)
    keep = np.array(["gear" not in str(n) for n in names])
    P, area = P[keep], area[keep]
    rng = np.random.default_rng(1)
    n = np.ceil(area/(cell*cell)*6).astype(int).clip(1, 200000)
    i = np.repeat(np.arange(len(P)), n)
    a, b = rng.random(len(i)), rng.random(len(i))
    over = a+b > 1
    a[over], b[over] = 1-a[over], 1-b[over]
    at = P[i, 0]+(P[i, 1]-P[i, 0])*a[:, None]+(P[i, 2]-P[i, 0])*b[:, None]
    h = np.full(shape, np.inf)
    x, z = ((at[:, 0]-lo[0])/cell).astype(int), ((at[:, 2]-lo[1])/cell).astype(int)
    np.minimum.at(h, (z.clip(0, shape[0]-1), x.clip(0, shape[1]-1)), at[:, 1]-ground)
    return h


def shade(h, cell):
    """Each dot of hull at height h hides h^2 / (pi (r^2+h^2)^2) of the light a flat floor gets from the sky."""
    big = [2*n for n in h.shape]
    z, x = (np.fft.fftfreq(n, 1/n)*cell for n in big)
    r2 = z[:, None]**2+x[None, :]**2
    out = np.zeros(h.shape)
    near = h.clip(cell*.6, None)
    steps = np.geomspace(cell*.6, max(near[np.isfinite(h)].max(), cell)*1.01, 15)
    for a, b in zip(steps, steps[1:]):
        m = np.isfinite(h) & (near >= a) & (near < b)
        if m.any():
            k = (a*b)/(np.pi*(r2+a*b)**2)*cell*cell
            full = np.zeros(big)
            full[:h.shape[0], :h.shape[1]] = m
            out += np.fft.irfft2(np.fft.rfft2(full)*np.fft.rfft2(k), big)[:h.shape[0], :h.shape[1]]
    return out.clip(0, 1)


def main():
    where = SHIPS/"ground_shades.json"
    all_ = json.loads(where.read_text()) if where.exists() else {}
    for ship in sys.argv[1:] or sorted(p.name for p in SHIPS.iterdir() if (p/f"{p.name}.json").exists()):
        d = json.loads((SHIPS/ship/f"{ship}.json").read_text())
        file = sorted((SHIPS/ship).glob(f"{ship}_out_lod*.glb"))[-1]
        P = load(file)[0].reshape(-1, 3)
        belly = max(np.percentile(P[:, 1]-d["ground"], 20), 1.0)
        lo, hi = P.min(0)[[0, 2]]-belly*2.5, P.max(0)[[0, 2]]+belly*2.5
        cell = (hi[1]-lo[1])/LONG
        shape = (LONG, int(np.ceil((hi[0]-lo[0])/cell/4)*4))
        lo[0] = (lo[0]+hi[0]-shape[1]*cell)/2
        s = shade(under(file, d["ground"], cell, lo, shape), cell)
        edge = np.minimum.reduce([np.minimum(i, n-1-i)/(n*.06) for i, n in zip(np.indices(shape), shape)]).clip(0, 1)
        s *= edge                                # nothing at the rim, or its square would show
        img = np.zeros((*shape, 4), "u1")
        img[..., 3] = np.round(s*255)
        Image.fromarray(img).save(SHIPS/ship/"ground_shade.png", optimize=True)
        all_[ship] = [round(float(v), 2) for v in (lo[0]+shape[1]*cell/2, lo[1]+LONG*cell/2, shape[1]*cell, LONG*cell)]
        print(f"{ship:14} {shape}  darkest {s.max():.2f}  {all_[ship]}")
    where.write_text(json.dumps(all_, indent=1, sort_keys=True)+"\n")


main()
