"""The canyon city around the port: ground stand-in, terraces of buildings, bridges, tram, pipes."""
import json
import math
import os

import numpy as np

from ..kit.mesh import I3, Mesh, align_y, catenary, ry, smooth_path
from ..kit.place import OUT
from ..kits.canyon import KIT, craft, tram_car
from .bays import taken

PROFILE = np.array([(0, -262), (80, -258), (140, -205), (150, -160), (195, -154), (207, -92), (250, -86), (262, -3), (330, 0),
                    (345, 62), (385, 68), (400, 130), (430, 135), (450, 172), (600, 185), (1500, 235)], float)
END = 1500.0
FACES = [(195, 207, 62), (250, 262, 83), (330, 345, 62), (385, 400, 62), (430, 450, 37)]  # steep faces: (foot d, top d, height)
GULLIES = [(-1, 150), (-1, -290), (-1, 790), (-1, -530)]  # (side, z) where the wall is left open, 40 m each way, for the ground's own gullies
PADS = [(-1, 60, 1), (-1, 250, 2), (-1, 420, 0), (1, 300, 2), (1, 470, 1), (-1, 700, 2), (1, -260, 2), (-1, -200, 1), (-1, -430, 2), (1, -520, 1)]  # small pads: (side, z, terrace)
# terrace: (front d, back d, height at the front)
TERRACES = [(150, 195, -160), (207, 250, -92), (262, 330, -3), (345, 385, 62), (400, 430, 130)]


def centre(z):
    return -236 + 110 * (1 - np.cos(np.asarray(z, float) / 800))


def ground(d):
    return np.interp(d, PROFILE[:, 0], PROFILE[:, 1])


def spot(side, z, d):
    """Place position at distance d from the centreline, on side +1 (the pad's wall) or -1."""
    return np.array([float(centre(z)) + side * d, float(ground(d)), z])


def facing(side, z):
    """Yaw that turns +Z towards the middle of the canyon."""
    m = 110 / 800 * math.sin(z / 800)
    return math.degrees(math.atan2(-side, side * m))


# ---------------------------------------------------------------- noise
_G = np.random.default_rng(4).random((64, 64, 64))


def noise(x, y, z):
    i = [np.floor(a).astype(int) for a in (x, y, z)]
    f = [a - b for a, b in zip((x, y, z), i)]
    f = [t * t * (3 - 2 * t) for t in f]
    out = 0.0
    for a in (0, 1):
        for b in (0, 1):
            for c in (0, 1):
                w = (f[0] if a else 1 - f[0]) * (f[1] if b else 1 - f[1]) * (f[2] if c else 1 - f[2])
                out = out + w * _G[(i[0] + a) % 64, (i[1] + b) % 64, (i[2] + c) % 64]
    return out * 2 - 1


def terrain(p):
    zs = np.concatenate([np.arange(-2500, -600, 76), np.arange(-600, 600, 24), np.arange(600, 2501, 76)])
    ds = [0, 40, 80, 100, 120, 140]
    for a, b in zip(PROFILE[3:-1], PROFILE[4:]):
        steep = b[1] - a[1] > 20
        n = 9 if steep else max(3, int((b[0] - a[0]) / 12))
        ds += list(np.linspace(a[0], b[0], n + 1)[1:] if len(ds) > 6 else np.linspace(a[0], b[0], n + 1))
    # the 10 m step up to the lowest terrace is steep as well
    ds = np.array(sorted(set(ds) | set(np.linspace(140, 150, 9))))
    D, Z = np.meshgrid(ds, zs)
    Y = ground(D)
    slope = np.abs(np.gradient(Y, axis=1) / np.maximum(np.gradient(D, axis=1), 1e-3))
    steep = np.clip((slope - 0.6) / 1.5, 0, 1)
    calm = (np.abs(Z) < 130) & (D > 250) & (D < 336)
    for side in (-1, 1):
        o = 500 * side
        strata = noise(Z / 160 + o, Y / 7.0, D * 0 + 3.3) + 0.6 * noise(Z / 45 + o, Y / 3.1, D * 0 + 9.1)
        bulge = noise(Z / 55 + o, Y / 60, D * 0 + 1.7) + 0.5 * noise(Z / 18 + o, Y / 22, D * 0 + 5.0)
        off = steep * (3.0 * strata + 5.0 * bulge)
        rough = (1 - steep) * 0.35 * noise(D / 14, Z / 14 + o, D * 0)
        wild = np.clip((D - 440) / 60, 0, 1) * (14 * noise(D / 130, Z / 150 + o, D * 0) + 5 * noise(D / 38, Z / 40, D * 0 + 2))
        low = np.clip((140 - D) / 60, 0, 1) * 5 * noise(D / 35, Z / 35 + o, D * 0 + 8) * np.clip(D / 40, 0, 1)
        off, up = np.where(calm, 0, off), np.where(calm, -0.05, rough + wild + low)
        P = np.stack([centre(Z) + side * (D + off), Y + up, Z], 2)
        du, dv = np.gradient(P, axis=0), np.gradient(P, axis=1)
        N = np.cross(du, dv)
        N /= np.linalg.norm(N, axis=2, keepdims=True)
        N *= -1 if np.median(N[..., 1]) < 0 else 1
        run = np.concatenate([np.zeros((len(zs), 1)), np.cumsum(np.linalg.norm(np.diff(P, axis=1), axis=2), 1)], 1)
        band = 0.86 + 0.14 * noise(Y / 9 + 20, Z / 400, D * 0 + 4) + 0.1 * noise(Y / 2.4, Z / 120, D * 0)
        band = np.where(steep > 0.3, band * 0.92, 0.95 + 0.08 * noise(D / 30, Z / 30, D * 0))
        C = np.clip(np.stack([band, band * 0.97, band * 0.92], 2), 0, 1)
        r, c = P.shape[:2]
        for lo, hi in ((0, r // 3), (r // 3, 2 * r // 3), (2 * r // 3, r - 1)):  # three lengths, so unseen ones are skipped
            i, j = np.meshgrid(np.arange(hi - lo), np.arange(c - 1), indexing="ij")
            k = (i * c + j).ravel()
            s = slice(lo, hi + 1)
            m = Mesh()
            m.add("cliff", P[s], N[s], np.stack([Z[s], -run[s]], 2), np.vstack([np.column_stack([k, k + 1, k + c + 1]), np.column_stack([k, k + c + 1, k + c])]), C[s].reshape(-1, 3))
            p.own_mesh(f"ground_{'e' if side < 0 else 'w'}_{lo}", m, group="standin_terrain", solid=False)


# ---------------------------------------------------------------- crossings
# (z, side-to-side height, d where it lands, piece, vertical scale)
BRIDGES = [(330, 132, 402, "cy_bridge_lattice"), (560, -2, 264, "cy_bridge_houses"), (880, 64, 347, "cy_bridge_lattice"),
           (-380, 64, 347, "cy_bridge_lattice"), (-640, -2, 264, "cy_bridge_houses")]
ARCH_Z, ARCH_Y, ARCH_D = 235, -90, 209


def bridges(p):
    for z, y, d, name in BRIDGES:
        c, n = float(centre(z)), math.ceil(2 * d / 46)
        for i in range(n):
            p.put(name, (c - d + 2 * d * (i + 0.5) / n, y, z), scale=(2 * d / n / 46, 1, 1))
        if name == "cy_bridge_lattice":
            m = Mesh()
            for s in (-1, 1):  # raking legs into the wall
                for q in (-3, 3):
                    m.beam("rust", (c + s * (d - 60), y - 7, z + q), (c + s * (d - 5), y - 48, z + q), 1.4)
            p.own_mesh(f"bridge_legs_{z}", m, solid=False)
    m, c = Mesh(), float(centre(ARCH_Z))
    rise, n = 62.0, 28
    arc = lambda t, dy=0: ARCH_Y - 6 - rise * (2 * t - 1) ** 2 - dy * (0.4 + 0.6 * (2 * t - 1) ** 2)
    X = lambda t: c - ARCH_D + 8 + (2 * ARCH_D - 16) * t
    for q in (-5, 5):
        for i in range(n):
            a, b = i / n, (i + 1) / n
            m.beam("rust", (X(a), arc(a), ARCH_Z + q), (X(b), arc(b), ARCH_Z + q), 1.3)
            m.beam("rust", (X(a), arc(a, 10), ARCH_Z + q), (X(b), arc(b, 10), ARCH_Z + q), 1.3)
            m.beam("rust", (X(a), arc(a, 10), ARCH_Z + q), (X(b), arc(b), ARCH_Z + q), 0.5)
            m.beam("rust", (X(a), arc(a), ARCH_Z + q), (X(a), ARCH_Y - 1, ARCH_Z + q), 0.55)
    for i in range(n + 1):
        m.beam("rust", (X(i / n), arc(i / n), ARCH_Z - 5), (X(i / n), arc(i / n), ARCH_Z + 5), 0.5)
    m.slab("concrete", c - ARCH_D, c + ARCH_D, ARCH_Y - 1.6, ARCH_Y, ARCH_Z - 6.5, ARCH_Z + 6.5, solid=True, color=0.8)
    for q in (-6.3, 6.3):
        m.beam("steel_dark", (c - ARCH_D, ARCH_Y + 1.1, ARCH_Z + q), (c + ARCH_D, ARCH_Y + 1.1, ARCH_Z + q), 0.2)
    p.own_mesh("arch_bridge", m)
    for i in range(14):
        p.put("cy_lamp", (c - ARCH_D + 2 * ARCH_D * (i + 0.5) / 14, ARCH_Y, ARCH_Z + 6 * (-1) ** i), solid=False)


# ---------------------------------------------------------------- tram
STOPS = [("Port", (31, 6, 78)), ("Old Town", None), ("East Wall", None), ("The Towers", None)]
CABLE = 7.2  # height of the cable over a platform
TRACK = 3.0  # each way runs this far to its own side


def tram(p):
    at = [np.array(STOPS[0][1], float), spot(1, 262, 352) + (0, 26, 0), spot(-1, 440, 352) + (0, 26, 0), spot(-1, 830, 278) + (0, 34, 0)]
    legs = []
    wires = Mesh()
    for a, b in zip(at, at[1:]):
        L = np.linalg.norm(b - a)
        legs.append((a + (0, CABLE, 0), b + (0, CABLE, 0), L / 70))
    dirs = [legs[0], legs[1], legs[2]]
    # platforms turn to the mean direction of the line through them
    for i, s in enumerate(at):
        ds = [b - a for a, b, _ in dirs[max(0, i - 1):i + 1]]
        d = sum(v / np.linalg.norm(v) for v in ds)
        p.put("cy_tram_stop", s, yaw=math.degrees(math.atan2(-d[2], d[0])), solid=abs(s[2]) < 600)
    # one lap: out on the right-hand cable, back on the other
    lap = []
    for (a, b, sag), back in [(leg, False) for leg in dirs] + [(leg, True) for leg in dirs[::-1]]:
        if back:
            a, b = b, a
        flat = np.array([b[0] - a[0], 0, b[2] - a[2]])
        side = np.cross(flat / np.linalg.norm(flat), (0, 1, 0)) * TRACK
        path = catenary(a + side, b + side, sag, 24)
        lap.append(path)
        wires.tube("steel_dark", path, 0.06, seg=5, caps=False)
    for a, b in ((lap[-1], lap[0]), (lap[2], lap[3])):  # round the wheel at each end
        yaw = math.radians(_heading(a))
        way = np.array([math.cos(yaw), 0, -math.sin(yaw)])
        wires.tube("steel_dark", [(a[-1] + b[0]) / 2 + (a[-1] - b[0]) / 2 * math.cos(q) + way * WHEEL * math.sin(q)
                                  for q in np.linspace(0, math.pi, 17)], 0.06, seg=5, caps=False)
        mid = (a[-1] + b[0]) / 2 + way * (WHEEL - 3)
        wires.cyl("rust", 2.8, 0.3, mid + (0, 0.1, 0), seg=20)
        wires.beam("rust", mid, mid - way * (WHEEL - 9), 0.5)
    p.own_mesh("tram_cables", wires, solid=False)
    speed, dwell, count = 9.0, 20.0, 6
    legs_out, clock = [], 0.0
    for path in lap:
        ln = float(np.linalg.norm(np.diff(path, axis=0), axis=1).sum())
        legs_out.append({"path": np.round(path, 3).tolist(), "start": round(clock + dwell, 3), "seconds": round(ln / speed + 8, 3)})
        clock += dwell + ln / speed + 8
    doc = {"lap_seconds": round(clock, 3), "dwell": dwell, "stops": [n for n, _ in STOPS],
           "order": [0, 1, 2, 3, 2, 1], "wheel": WHEEL, "legs": legs_out, "cars": []}
    for i in range(count):  # cars are drawn where they stand at clock 0
        pos, yaw = car_at(doc, clock * i / count)
        m = Mesh().merge(tram_car(Mesh(), i + 1), pos, ry(yaw), col=False)
        p.own_mesh(f"tram_car_{i + 1}", m, solid=False)
        doc["cars"].append({"node": f"tram_car_{i + 1}", "offset": round(clock * i / count, 3), "at": np.round(pos, 4).tolist(), "yaw": round(yaw, 4)})
    os.makedirs(OUT, exist_ok=True)
    with open(f"{OUT}/vantry_tram.json", "w") as f:
        json.dump(doc, f, separators=(",", ":"))


WHEEL = 14.0  # how far past the last platform the cable turns back


def car_at(doc, t):
    """Position and yaw at t seconds into a lap. Same sum as client/places/tram.gd."""
    t %= doc["lap_seconds"]
    legs = doc["legs"]
    i = max([k for k, g in enumerate(legs) if g["start"] - doc["dwell"] <= t], default=0)
    g = legs[i]
    pth = np.array(g["path"])
    yaw = _heading(pth)
    if t < g["start"]:  # at a stop: change cable, or go round the wheel at the ends of the line
        old = np.array(legs[i - 1]["path"])
        w = min(max(((t - g["start"]) / doc["dwell"] + 1 - 0.25) / 0.5, 0), 1)
        w = w * w * (3 - 2 * w)
        yaw0 = _heading(old)
        if doc["order"][i] in (0, len(doc["stops"]) - 1):
            way = np.array([math.cos(math.radians(yaw0)), 0, -math.sin(math.radians(yaw0))])
            q = (1 - math.cos(math.pi * w)) / 2
            return old[-1] * (1 - q) + pth[0] * q + way * WHEEL * math.sin(math.pi * w), yaw0 + 180 * w
        return old[-1] * (1 - w) + pth[0] * w, yaw0 + ((yaw - yaw0 + 180) % 360 - 180) * w
    u = min(max((t - g["start"]) / g["seconds"], 0), 1)
    # steady run with a gentle start and stop
    e = 0.12
    s = (u * u / (2 * e) if u < e else 1 - e - (1 - u) ** 2 / (2 * e) if u > 1 - e else u - e / 2) / (1 - e)
    x = s * (len(pth) - 1)
    k = min(int(x), len(pth) - 2)
    return pth[k] + (pth[k + 1] - pth[k]) * (x - k), yaw


def _heading(path):
    d = path[-1] - path[0]
    return math.degrees(math.atan2(-d[2], d[0]))


# ---------------------------------------------------------------- city
def in_gully(side, z, half):
    """Whether something reaching `half` metres each way along the canyon would stand in a gully."""
    return any(s == side and abs(z - q) < 40 + half for s, q in GULLIES)


def city(p):
    g = np.random.default_rng(12)
    keep_out = [(1, 78, 60, 2)] + [(s, b[0], 12, None) for s in (-1, 1) for b in BRIDGES]
    deep = ["cy_block_" + c for c in "abcde"]
    low = ["cy_block_low_a", "cy_block_low_b"]
    for side in (-1, 1):
        for t, (d0, d1, y) in enumerate(TERRACES):
            z = -1400 + 60 * g.random()
            while z < 1400:
                near = min(abs(z - b[0]) for b in BRIDGES)
                gap = 1.0 if near < 220 else 1.0 + 40 * max(0, g.random() - 0.45)
                name, half = (low if d1 - d0 < 35 else deep)[g.integers(2 if d1 - d0 < 35 else 5)], 45
                if side > 0 and t == 2:
                    if -200 < z < 0:  # stop short of the ship hall, then start again beyond the street
                        for zz, nm in ((-118, "cy_block_short"), (112, "cy_block_short"), (160, "cy_block_b")):
                            _block(p, nm + "_near", side, zz, d0 + 9, y)
                        z = 190 + 20
                        continue
                if in_gully(side, z + half, half):
                    if d1 - d0 >= 35 and not in_gully(side, z + 18, 18):  # room for a short one before the gully
                        tall = 0.95 + 0.25 * g.random()
                        if not (t == 2 and taken(side, z + 18, 18)):
                            _block(p, "cy_block_short", side, z + 18, d0 + (9 if t == 2 else 2.5), y, tall)
                        z += 26
                    z += 10
                    continue
                if g.random() < (0.97 if near < 300 or abs(z) < 350 or in_gully(side, z + half, 200) else 0.85):
                    tall = 0.92 + 0.2 * g.random()
                    if not (t == 2 and taken(side, z + half, half)):
                        _block(p, name, side, z + half, d0 + (9 if t == 2 else 2.5), y, tall)
                z += 2 * half + gap
        for t, (d0, d1, h) in enumerate(FACES):
            rows_ = [(float(z), 1.0) for z in np.arange(-1430, 1431, 130) + (0 if t % 2 else 65)]
            for s, q in GULLIES:  # the panels that reach into a gully are moved up to its two sides instead
                if s == side:
                    rows_ = [(z, k) for z, k in rows_ if abs(z - q) > 40 + 75]
                    lo, hi = max(z for z, _ in rows_ if z < q) + 65, min(z for z, _ in rows_ if z > q) - 65
                    rows_ += [((a + b) / 2, (b - a + 12) / 150) for a, b in ((lo, q - 46), (q + 46, hi)) if b - a > 12]
            for z, wide in rows_:  # rock faces in front of the plain ground
                if side > 0 and t == 2 and abs(z) < 125:
                    continue
                p.put("cy_cliff_" + "abc"[g.integers(3)], (float(centre(z)) + side * d0, float(ground(d0)), z), yaw=facing(side, z),
                      scale=(wide, (h - 9 if side > 0 and t == 1 and abs(z) < 175 else h) / 62, (d1 - d0) / 15), tint=(0.86 + 0.14 * g.random(),) * 3, solid=False)
        perches(p, side)
        z = -1380.0
        while z < 1400:  # the rim is worn into blocks, so that it does not end in one straight line
            d = 462 + 26 * g.random()
            at, turn, tall, name = (float(centre(z)) + side * d, float(ground(d)), z), 30 * (g.random() - 0.5), 0.6 + 0.8 * g.random(), "cy_butte_" + "abc"[g.integers(3)]
            if not in_gully(side, z, 45):
                p.put(name, at, yaw=facing(side, z) + turn, scale=(1, tall, 1), solid=False)
            z += 45 + 120 * g.random() ** 2
        for i in range(14):
            z = -1000 + 150 * i + 20 * g.random()
            t = int(g.integers(0, 4))
            d1, y1 = TERRACES[t][1], ground(TERRACES[t][1])
            if side > 0 and t == 2 and abs(z) < 70 or in_gully(side, z, 8) or t == 2 and taken(side, z, 8):
                continue
            p.put("cy_cliff_stair", (float(centre(z)) + side * (d1 - 5), y1, z), yaw=facing(side, z), solid=False)
    for side, z, t in PADS:
        d = TERRACES[t][0] - 12
        x = float(centre(z)) + side * d
        p.put("cy_bracket_pad", (x, TERRACES[t][2] + 2.5, z), yaw=facing(side, z))
        if (z // 10) % 4:  # somebody is in
            p.put("cy_craft_" + "abc"[(z // 10) % 3], (x, TERRACES[t][2] + 2.5, z), yaw=facing(side, z) + 40 + z % 70, solid=False)


def perches(p, side):
    """Houses that climb the rock between the terraces, thickest beside the bridges and on both sides of a gully."""
    g = np.random.default_rng(40 + side)
    climb(p, side)
    for t, (d0, d1, h) in enumerate(FACES[:4]):
        z = -1250 + 60 * g.random()
        while z < 1250:
            near = min(abs(z - b[0]) for b in BRIDGES)
            clear = near > 24 and all(abs(z - q) > 50 for s, q, u in PADS if s == side and u in (t, t + 1))
            if side > 0 and (t == 1 and abs(z) < 190 or t == 2 and abs(z) < 140):
                clear = False  # the port and its struts
            if clear and not in_gully(side, z, 18):
                f = 0.2 + (0.6 if t == 1 else 0.5) * g.random()
                y = float(ground(d0)) + h * f
                name = "cy_perch_" + "abc"[g.integers(3)]
                if not (t == 2 and taken(side, z, 14)):
                    p.put(name, (float(centre(z)) + side * (d0 + (d1 - d0) * f - 15), y, z), yaw=facing(side, z))
            z += (12 + 45 * g.random() ** 2 if t == 1 else (26 if near < 200 or g.random() < 0.35 else 60) + 50 * g.random())  # 83 m of bare rock needs most


def climb(p, side):
    """Clusters on the shoulders of each gully: rows of houses and towers, one above the other, that lean away from it."""
    g = np.random.default_rng(60 + side)
    for s, q in GULLIES:
        for way in (-1, 1) if s == side else ():
            for t, (d0, d1, h) in enumerate(FACES[:4]):
                rows = 4 if h > 70 else 3
                for r in range(rows):
                    f = 0.12 + 0.68 * (r + 0.3 * g.random()) / rows
                    for k in range(int(g.integers(2, 5)) - (r == rows - 1)):
                        z = q + way * (58 + 26 * k + 9 * r + 8 * g.random())
                        if any(abs(z - b[0]) < 24 for b in BRIDGES) or any(a == side and u in (t, t + 1) and abs(z - c) < 34 for a, c, u in PADS):
                            continue
                        y = float(ground(d0)) + h * f
                        name = "cy_perch_" + ("de"[g.integers(2)] if r < rows - 1 and g.random() < 0.5 else "abc"[g.integers(3)])
                        if t == 2 and taken(side, z, 14):
                            continue
                        p.put(name, (float(centre(z)) + side * (d0 + (d1 - d0) * f - 15), y, z), yaw=facing(side, z))


def _block(p, name, side, z, d, y, tall=1.0):
    # follow the ground: d is where the front edge stands
    p.put(name, (float(centre(z)) + side * d, float(ground(d)), z), yaw=facing(side, z), scale=(1, tall, 1))


def pipes(p):
    m = Mesh()
    runs = [(1, 180, 620, 205, 0.7), (1, -600, -120, 205, 0.7), (-1, -300, 330, 148, 0.9), (-1, 350, 1000, 259, 0.8), (1, 260, 900, 343, 0.7)]
    for side, z0, z1, d, r in runs:
        pts = []
        for i, z in enumerate(np.linspace(z0, z1, 13)):
            dd = d - 7
            y = float(ground(d + 4)) - 5 - 9 * ((i // 3) % 2)  # level runs, with a drop between them
            pts.append((float(centre(z)) + side * dd, y, z))
        path = smooth_path(pts, 5)
        m.tube("plaster", path, r, seg=8, color="#A07F63")
        m.tube("plaster", [np.add(q, (0, r * 0.8, 0)) for q in path], r * 0.4, seg=5, color="#CDB596", caps=False)  # dust lies along the top
        for q in path[2::4]:
            m.beam("rust", q, q + (side * 7, -4, 0), 0.4)
    p.own_mesh("pipes", m, solid=False, shadow=False)


# ---------------------------------------------------------------- traffic
# loops up one side of the canyon and down the other: (height, half the width, ends in z, turning way, metres a second, craft)
# The heights keep clear of the bridges (-2, 64 and 132) and of the tram's cable, which crosses at about 90.
LANES = [(30, 62, -820, 700, 1, 17, 6), (112, 78, -900, 980, -1, 24, 5), (170, 50, -500, 760, 1, 30, 3)]


def traffic(p):
    doc = {"craft": []}
    for k, (y, half, z0, z1, way, speed, count) in enumerate(LANES):
        n = 48
        t = 2 * np.pi * np.arange(n + 1) / n * way
        z = (z0 + z1) / 2 + (z1 - z0) / 2 * np.sin(t)
        wide = half * np.sign(np.cos(t)) * np.abs(np.cos(t)) ** 0.5
        path = np.column_stack([centre(z) + wide, y + 7 * np.sin(2 * t + k) * (k != 1), z])
        s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(path, axis=0), axis=1))]
        even = np.linspace(0, s[-1], 65)  # equal steps, so that they keep one speed
        path = np.column_stack([np.interp(even, s, path[:, a]) for a in range(3)])
        for i in range(count):
            name = f"craft_{k}_{i}"
            u = (i + 0.37 * ((i * 7 + k) % 3)) / count
            at, yaw = craft_at(path, u)
            p.own_mesh(name, Mesh().merge(craft(Mesh(), (i + k) % 3), at, ry(yaw), col=False), solid=False, shadow=False)
            doc["craft"].append({"node": name, "lap": round(s[-1] / speed, 3), "offset": round(u, 5), "path": k, "at": np.round(at, 4).tolist(), "yaw": round(yaw, 4)})
        doc.setdefault("paths", []).append(np.round(path, 3).tolist())
    with open(f"{OUT}/vantry_traffic.json", "w") as f:
        json.dump(doc, f, separators=(",", ":"))


def craft_at(path, u):
    """Place and heading `u` of the way round a closed path. Same sum as client/places/traffic.gd."""
    n = len(path) - 1
    x = (u % 1.0) * n
    i = int(x) % n
    f = x - int(x)
    a, b, c = path[i], path[i + 1], path[(i + 1) % n + 1]
    h0, h1 = (math.degrees(math.atan2(-(e[2] - d[2]), e[0] - d[0])) for d, e in ((a, b), (b, c)))
    return a + (b - a) * f, h0 + ((h1 - h0 + 180) % 360 - 180) * f


def add(p):
    if KIT not in p.kits:
        p.kits.append(KIT)
    terrain(p)
    bridges(p)
    tram(p)
    city(p)
    pipes(p)
    traffic(p)
    p.view("city", (-52, 104, -350), (-215, -8, 260), 66)
    p.view("approach", (-420, 130, 800), (0, 0, 0), 60)
