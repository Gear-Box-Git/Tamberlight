"""The canyon city around the port: ground stand-in, terraces of buildings, bridges, tram, pipes."""
import json
import math
import os

import numpy as np

from ..kit.mesh import I3, Mesh, align_y, catenary, ry, smooth_path
from ..kit.place import OUT
from ..kits.canyon import BAY, CAB, CABLE, CAR, KIT, TAXI_GATE, TAXI_PANEL, TAXI_POST, TAXI_ROW, TRACK, craft
from .bays import taken
from .port import SIDE_X, flood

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
# The line is written to vantry_tram.json. client/places/tram.gd draws the cars from it and crates/tl-sim/src/tram.rs
# makes them solid, all by the sum in car_at. `samples` in the file holds all three to the same answer.
UNDER_TRAM = {(1, 198): "cy_block_low_a", (-1, 422): "cy_block_low_b", (-1, 513): "cy_block_low_a"}  # low houses where the cars pass over a terrace
STOPS = [("Port", (31, 6, 78)), ("Old Town", None), ("East Wall", None), ("The Towers", None)]
# Masts hold the cable clear of the canyon wall: after which stop, how far along to the next, how high, and how deep the foot.
MASTS = [(0, 0.15, 42.0, 14.0), (0, 0.84, 95.0, 62.0)]
LEVEL = 12.0  # past the platform's end the cable may climb
CLIMB = [6.5, 0, 5.0, 0]  # by this much at each stop, before it bends
STRAIGHT = 24.5  # the cable keeps along a platform this far from its middle, and bends after that
BEND = 12.5  # the bend begins this far before and ends as far beyond, so that a car always hangs along its way
WHEEL = 20.0  # how far past the middle of the last platform the cable turns back: beyond the stair at the port
EASE = 0.12
TURNS = [0.22, 0.78]  # the part of the wait at an end in which a car goes round


def tram(p):
    at = [np.array(STOPS[0][1], float), spot(1, 262, 352) + (0, 26, 0), spot(-1, 440, 352) + (0, 30, 0), spot(-1, 830, 278) + (0, 34, 0)]
    flat = [(b - a) * (1, 0, 1) for a, b in zip(at, at[1:])]
    flat = [d / np.linalg.norm(d) for d in flat]
    stops, legs, wires = [], [], Mesh()
    for i, (name, _) in enumerate(STOPS):  # platforms turn to the mean direction of the line through them
        d = sum(flat[max(0, i - 1):i + 1])
        d /= np.linalg.norm(d)
        stops.append({"name": name, "at": at[i], "way": d, "yaw": math.degrees(math.atan2(-d[2], d[0]))})
        p.put("cy_tram_stop", at[i], yaw=stops[-1]["yaw"])
        for piece in ("cy_tram_rails", "cy_tram_end" if i in (1, 2) else None if i else "cy_tram_stair"):
            if piece:
                p.put(piece, at[i], yaw=stops[-1]["yaw"])
        side = ry(stops[-1]["yaw"]) @ np.array([0.0, 0.0, 1.35 if i < 3 else -1.35])  # where the next car on comes in
        if not i:  # one light mast of the pad beside it would stand where the cars turn: that light hangs on this roof
            turn = ry(stops[-1]["yaw"])
            assert (turn @ np.array([0, 0, 1.0]))[0] < 0  # the lamp of cy_tram_stair looks at the pad
            flood(p, at[i] + turn @ np.array([0, 8.85, 5.15]), (SIDE_X, 0, at[i][2]))
        p.spawn(f"tram_{i + 1}", at[i] + side, yaw=stops[-1]["yaw"] + (180 if i < 3 else 0))
    order = [0, 1, 2, 3, 2, 1]
    for k, i in enumerate(order):
        j = order[(k + 1) % len(order)]
        out = 1 if j > i else -1
        ends = []
        for n, off in ((i, out), (j, -out)):
            s, way = stops[n], stops[n]["way"] * out
            on = s["at"] + (0, CABLE, 0) + np.cross(way, (0, 1, 0)) * TRACK
            ends.append((on, on + s["way"] * off * LEVEL, on + s["way"] * off * STRAIGHT + (0, CLIMB[n], 0)))
        (a, a1, a2), (b, b1, b2) = ends
        held = [a2]
        for stop, along, high, _ in MASTS if out > 0 else MASTS[::-1]:
            if stop == min(i, j):
                on = a2 + (b2 - a2) * (along if out > 0 else 1 - along)
                held.append(np.array([on[0], high, on[2]]))
        held.append(b2)
        hung = [catenary(u, v, np.linalg.norm(v - u) / 300, 24) for u, v in zip(held, held[1:])]  # taut, to clear the roofs
        line = np.vstack([a, a1, hung[0]] + [h[1:] for h in hung[1:]] + [b1, b])
        for bend in (a2, b2):
            line = rounded(line, bend, BEND)
        legs.append(evenly(line, 2.0))
        wires.tube("steel_dark", np.vstack([legs[-1][:-1:2], b]), 0.06, seg=5, caps=False)
    mast = Mesh()
    for stop, along, high, foot in MASTS:
        i, d = stop, flat[stop]
        a, b = (stops[n]["at"] + stops[n]["way"] * off * STRAIGHT for n, off in ((i, 1), (i + 1, -1)))
        on, across = a + (b - a) * along, np.cross(d, (0, 1, 0))
        top, yaw = np.array([on[0], high, on[2]]), ry(math.degrees(math.atan2(-d[2], d[0])))
        mast.beam("rust", (on[0], foot, on[2]), top + (0, 1.6, 0), 0.9)
        mast.beam("rust", top + across * (TRACK + 0.5) + (0, 1.3, 0), top - across * (TRACK + 0.5) + (0, 1.3, 0), 0.4)
        for s in (-1, 1):
            mast.beam("rust", top + across * s * TRACK + (0, 1.3, 0), top + across * s * TRACK, 0.18)
            mast.beam("rust", top - (0, 1.2, 0), top + across * s * 2.2 + (0, 1.2, 0), 0.22)
            mast.box("rust", (2.4, 0.3, 0.3), top + across * s * TRACK + (0, 0.25, 0), yaw, bevel=0.03)
        mast.box("rust", (2.4, 2.0, 2.4), (on[0], foot + 0.6, on[2]), yaw, bevel=0.06)
        mast.collide((0.9, high + 1.6 - foot, 0.9), (on[0], (foot + high + 1.6) / 2, on[2]))
    p.own_mesh("tram_masts", mast)
    turns = {}
    for k, i in ((5, 0), (2, 3)):  # round the wheel at each end, onto the leg that begins there
        a, b = legs[k][-1], legs[(k + 1) % 6][0]
        way, mid, side = stops[i]["way"] * (1 if i else -1), (a + b) / 2, (a - b) / 2
        yaw = _heading(a, a + way)
        arc = [(mid + side * math.cos(q) + way * (WHEEL + TRACK * math.sin(q)), yaw + math.degrees(q)) for q in np.linspace(0, math.pi, 41)]
        run = [((a + way * d), yaw) for d in np.linspace(0, WHEEL, 20, endpoint=False)]
        back = [((b + way * d), yaw + 180) for d in np.linspace(WHEEL, 0, 21)[1:]]
        # evenly in time: twice as slow round the wheel as along the cable
        turns[(k + 1) % 6] = np.round([[*p_, y] for p_, y in run + arc + back], 4).tolist()
        wires.tube("steel_dark", [p_ for p_, _ in run[::19] + arc[::2] + back[-1:]], 0.06, seg=5, caps=False)
        hub = mid + way * WHEEL
        wires.cyl("rust", TRACK - 0.1, 0.3, hub + (0, 0.1, 0), seg=24)
        wires.beam("rust", hub, mid + way * 9, 0.5)
    p.own_mesh("tram_cables", wires, solid=False)
    speed, count = 9.0, 6
    doc = {"lap_seconds": 0, "ease": EASE, "stops": [{"name": s["name"], "at": np.round(s["at"], 4).tolist(), "yaw": round(s["yaw"], 4)} for s in stops],
           "order": order, "turns": TURNS, "car": CAR, "legs": [], "cars": []}
    clock = 0.0
    for k, path in enumerate(legs):
        wait = 36.0 if k in turns else 20.0
        ln = float(np.linalg.norm(np.diff(path, axis=0), axis=1).sum())
        doc["legs"].append({"path": np.round(path, 3).tolist(), "wait": wait, "start": round(clock + wait, 3), "seconds": round(ln / speed + 8, 3)})
        if k in turns:
            doc["legs"][-1]["turn"] = turns[k]
        clock += wait + ln / speed + 8
    doc["lap_seconds"] = round(clock, 3)
    for i in range(count):  # client/places/tram.gd draws them, from the kit
        doc["cars"].append({"node": f"tram_car_{i + 1}", "offset": round(clock * i / count, 3)})
    doc["samples"] = [[t] + np.round(np.append(*car_at(doc, t)), 4).tolist() for t in np.round(np.linspace(0, clock, 97), 2).tolist()]
    os.makedirs(OUT, exist_ok=True)
    with open(f"{OUT}/vantry_tram.json", "w") as f:
        json.dump(doc, f, separators=(",", ":"))
    taxis(p, stops)


# ---------------------------------------------------------------- taxis
# A stand on one end of each tram platform, and a way through the air from each to each, in vantry_taxi.json.
# crates/tl-sim/src/taxi.rs flies the cabs along them and client/places/taxis.gd draws them.
HIGH = 146.0  # over the bridges and under the highest lane of the traffic; each pair of stands has its own height
APART = 2.2
LANE = 7.0  # there and back keep this far to the right
UP = 15.0  # straight up from a bay, clear of the cables beside it
CRUISE, PUSH, LEAN = 34.0, 3.2, 4.5  # metres a second, and a second squared along the way and across it
TICKS = 0.5  # seconds between two points of a way


def taxis(p, stops):
    doc = {"size": CAB, "step": TICKS, "home": [0, 1, 3], "panel": list(TAXI_PANEL), "row": TAXI_ROW, "bays": [], "ways": []}
    for i, s in enumerate(stops):
        yaw = s["yaw"] + (180 if i == 3 else 0)  # the last platform has the wheel of the cable past its +X end
        if i == 3:
            p.put("cy_tram_end", s["at"], yaw=yaw)
        r = lambda x, y, z: s["at"] + ry(yaw) @ np.array([x, y, z], float)
        p.put("cy_taxi_stand", s["at"], yaw=yaw)
        p.point(f"taxi_call_{i + 1}", "terminal", r(TAXI_POST[0] - 0.1, 1.3, TAXI_POST[1]), 1.9, yaw=yaw + 90)
        p.spawn(f"taxi_{i + 1}", r(BAY[0], 0, -1.2), yaw=yaw + 180)
        doc["bays"].append({"name": s["name"], "at": np.round(r(BAY[0], 0, BAY[1]), 4).tolist(), "yaw": round(yaw, 4),
                            "gate": np.round(r(TAXI_GATE[0], 0, TAXI_GATE[1]), 4).tolist(), "stand": np.round(r(BAY[0], 0, -1.2), 4).tolist()})
    pairs = [(a, b) for a in range(4) for b in range(a + 1, 4)]
    for a in range(4):
        for b in range(4):
            if a != b:
                way = fly(*(np.array([*doc["bays"][n]["at"], doc["bays"][n]["yaw"]]) for n in (a, b)), HIGH + APART * pairs.index((min(a, b), max(a, b))))
                far = np.linalg.norm(np.subtract(doc["bays"][a]["at"], doc["bays"][b]["at"])[[0, 2]])
                doc["ways"].append({"from": a, "to": b, "fare": int(20 + 5 * round(far / 100)), "path": np.round(way, 3).tolist()})
    with open(f"{OUT}/vantry_taxi.json", "w") as f:
        json.dump(doc, f, separators=(",", ":"))


def fly(a, b, high):
    """A way from bay to bay: straight up, over everything and straight down. Points evenly in time: x, y, z, degrees."""
    a0, b0 = a[:3], b[:3]
    way = (b0 - a0) * (1, 0, 1)
    far = np.linalg.norm(way)
    way = way / far
    right = np.cross(way, (0, 1, 0)) * LANE
    level = lambda q, s: (q + way * s * min(0.4 * far, (high - q[1] - UP) * 1.15) + right) * (1, 0, 1) + (0, high, 0)
    pts = [a0, a0 + (0, UP, 0), level(a0, 1), level(b0, -1), b0 + (0, UP, 0), b0]
    line = [pts[0]]
    for k in range(1, 5):  # round each corner; the straight parts at the ends stay straight to UP - 6
        before, here, after = pts[k - 1:k + 2]
        u, v = here - before, after - here
        lu, lv = np.linalg.norm(u), np.linalg.norm(v)
        cut = min(40.0, 0.45 * lu, 0.45 * lv)
        cu, cv = (6.0, min(30.0, 0.45 * lv)) if k == 1 else (min(30.0, 0.45 * lu), 6.0) if k == 4 else (cut, cut)
        p0, p2 = here - u / lu * cu, here + v / lv * cv
        for t in np.linspace(0, 1, 40):
            line.append(p0 * (1 - t) ** 2 + 2 * here * t * (1 - t) + p2 * t * t)
    line = evenly(np.vstack([line, b0]), 0.25)
    d = np.linalg.norm(np.diff(line, axis=0), axis=1)
    t = np.diff(line, axis=0) / d[:, None]
    bend = np.r_[0, np.linalg.norm(np.diff(t, axis=0), axis=1) / d[1:], 0]
    bend = np.convolve(np.pad(bend, 12, "edge"), np.ones(25) / 25, "valid")
    v = np.minimum(CRUISE, np.sqrt(LEAN / np.maximum(bend, 1e-6)))
    v[0] = v[-1] = 0.0
    for k in range(1, len(v)):
        v[k] = min(v[k], math.sqrt(v[k - 1] ** 2 + 2 * PUSH * d[k - 1]))
    for k in range(len(v) - 2, -1, -1):
        v[k] = min(v[k], math.sqrt(v[k + 1] ** 2 + 2 * PUSH * 0.7 * d[k]))
    clock = np.r_[0, np.cumsum(2 * d / (v[1:] + v[:-1]))]
    n = math.ceil(clock[-1] / TICKS) + 1
    at = np.linspace(0, clock[-1], n)
    pos = np.stack([np.interp(at, clock, line[:, k]) for k in range(3)], axis=1)
    # it turns on the spot over its bay and then looks where it goes
    flat = np.gradient(pos, axis=0)[:, [0, 2]] / TICKS
    speed = np.linalg.norm(flat, axis=1)
    aim = np.where(speed > 2, np.degrees(np.arctan2(-flat[:, 1], flat[:, 0])), np.nan)
    soft = np.hanning(13)[1:-1]  # 5 seconds
    half = len(soft) // 2
    first, last = (np.flatnonzero((pos[:, 1] > q[1] + 7.6) & (speed > 2))[k] for q, k in ((a, 0), (b, -1)))  # over the cables before it turns
    first, last = first + half, last - half
    aim[:first], aim[last + 1:] = a[3], b[3]
    aim = np.degrees(np.unwrap(np.radians(aim)))
    aim = np.convolve(np.pad(aim, half, "edge"), soft / soft.sum(), "valid")
    return np.column_stack([pos, aim])


def rounded(line, corner, reach):
    """The same line with an arc in place of the corner, seen from above. Heights along it stay."""
    line = evenly(line, 0.5)
    k = int(np.argmin(np.linalg.norm(line - corner, axis=1)))
    n = round(reach / 0.5)
    a, b = line[k - n], line[k + n]
    u, v = (w[[0, 2]] / np.linalg.norm(w[[0, 2]]) for w in (line[k] - a, b - line[k]))
    bend = math.atan2(u[0] * v[1] - u[1] * v[0], u @ v)
    if abs(bend) < 0.01:
        return line
    t = np.linspace(0, 1, 2 * n + 1)
    # directions turn evenly from u to v; summed up they end where b is, as both arms are as long
    q = bend * (t[:-1] + t[1:]) / 2
    steps = np.stack([u[0] * np.cos(q) - u[1] * np.sin(q), u[0] * np.sin(q) + u[1] * np.cos(q)], axis=1)
    path = np.vstack([[0, 0], np.cumsum(steps, axis=0)])
    end = b[[0, 2]] - a[[0, 2]]
    path *= np.linalg.norm(end) / np.linalg.norm(path[-1])
    out = line.copy()
    out[k - n:k + n + 1, [0, 2]] = a[[0, 2]] + path + np.outer(t, end - path[-1])
    return out


def evenly(line, step):
    """Points along a line with the same distance between them."""
    d = np.append(0, np.cumsum(np.linalg.norm(np.diff(line, axis=0), axis=1)))
    q = np.linspace(0, d[-1], int(d[-1] / step) + 1)
    return np.stack([np.interp(q, d, line[:, k]) for k in range(3)], axis=1)


def _on(path, x):
    x = min(max(x, 0), len(path) - 1)
    k = min(int(x), len(path) - 2)
    return path[k] + (path[k + 1] - path[k]) * (x - k)


def car_at(doc, t):
    """Position and yaw at t seconds into a lap. Same sum as crates/tl-sim/src/tram.rs."""
    t %= doc["lap_seconds"]
    legs = doc["legs"]
    i = max([k for k, g in enumerate(legs) if g["start"] - g["wait"] <= t], default=0)
    g = legs[i]
    pth = np.array(g["path"])
    n = len(pth) - 1
    u = min(max((t - g["start"]) / g["seconds"], 0), 1)
    if t < g["start"] and "turn" in g:  # at an end of the line: stand, go round the wheel, and stand on the other side
        w = min(max(((t - g["start"]) / g["wait"] + 1 - TURNS[0]) / (TURNS[1] - TURNS[0]), 0), 1)
        at = _on(np.array(g["turn"]), w * w * (3 - 2 * w) * (len(g["turn"]) - 1))
        return at[:3], at[3]
    # steady run with a gentle start and stop
    e = doc["ease"]
    s = (u * u / (2 * e) if u < e else 1 - e - (1 - u) ** 2 / (2 * e) if u > 1 - e else u - e / 2) / (1 - e)
    return _on(pth, s * n), _heading(_on(pth, s * n - 2), _on(pth, s * n + 2))


def _heading(a, b):
    return math.degrees(math.atan2(a[2] - b[2], b[0] - a[0]))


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
                        for zz, nm, tall in ((-118, "cy_block_short", 1), (112, "cy_block_under", 1), (160, "cy_block_b", 0.9)):  # the tram passes over the last two
                            _block(p, nm + "_near", side, zz, d0 + 9, y, tall)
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
                        under = UNDER_TRAM.get((side, round(z + half))) if t == 3 else None
                        _block(p, under or name, side, z + half, d0 + (9 if t == 2 else 2.5), y, min(tall, 0.95) if under else tall)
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
                if not (t == 2 and taken(side, z, 14)) and (side, round(z)) != (-1, 598):  # the tram passes there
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
        for i in range(count):  # client/places/tram.gd draws them, from the kit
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
