"""The Tern's painted picture: off-white panels, forest green band, dark belly tiles, honest wear."""
import functools
import numpy as np
from shipkit import Atlas
from .dims import *


def band_z(s):
    """Middle of the green band. It runs level, dips under the cab, then meets the nose collar."""
    return float(np.interp(s, [0, 27.5, 30, 32.5, 34.5, 37], [.95, .95, .80, .15, -.10, -.10]))


def belly_z(s):
    return float(np.interp(s, [0, 3, 30, 33, 36, 39, 40], [-1.95, -2.2, -2.2, -2.05, -1.8, -1.35, -.9]))


@functools.cache
def paint():
    at = Atlas(4096, 4096, OFFWHITE, rough=.5, seed=117)
    rng = at.rng
    hull = at.region(4080, 1900, a=(0, 40), b=(0, 1))
    wing = at.region(3000, 940, a=(2, 32), b=(2.2, 11.6))
    pod = at.region(1020, 785, a=(1, 11.2), b=(0, 1))
    fins = [at.region(760, 400, a=(0, 7.6), b=(1.8, 5.8)) for _ in range(3)]       # starboard outer, port outer, both inner
    roof = at.region(560, 500, a=(31, 36.6), b=(-2.5, 2.5))
    skirt = at.region(1100, 160, a=(0, 1), b=(0, 1))

    # ---- hull
    q = lambda s, z, port=False: Q(min(s, 39.4), z, port)
    ends = [1.3, 3.2, 5.1, 7.0, 9.0, 11.0, 12.9, 14.6, 16.5, 18.4, 20.3, 22.2, 24.1, 24.9, 27.1, 28.9, 30.6, 31.6, 32.7, 34.0, 35.2, 36.3, 36.9, 38.6, 40]
    rows = sorted([0, .06, .13] + [q(18, z) for z in (-1.35, -.45, .72, 1.18, 2.05, 2.75)])
    rows = rows+[.5]+[1-r for r in rows[::-1]]
    hull.panels(ends, rows, tone=.03, skip=.10)
    for s0, s1, port, c in ((17.0, 20.3, 0, PATCHGREY), (5.1, 7.0, 1, "#C9C2B4"), (14.6, 16.5, 1, PATCHGREY), (30.6, 32.7, 1, "#CFC8BB"), (9, 11, 1, "#D8D2C4")):
        z0, z1 = -1.0, .10                                                       # replaced side panels
        hull.rect(s0+.05, min(q(s0, z0, port), q(s0, z1, port)), s1-.05, max(q(s0, z0, port), q(s0, z1, port)), c, rough=.5)
    for a, b, c, d, col in ((8.2, 10.4, .43, .49, OLIVE), (11.2, 14.4, .435, .475, OLIVE), (15, 17, .52, .56, "#55524D"), (19, 21, .43, .46, "#55524D"),
                            (26.2, 27.8, .53, .57, "#55524D"), (4, 5.6, .53, .58, OLIVE), (28.6, 30.2, .44, .475, "#8F897E")):
        hull.rect(a, c, b, d, col, rough=.6)
        for e in ((a, c, b, c), (a, d, b, d), (a, c, a, d), (b, c, b, d)):
            hull.seam([e[:2], e[2:]])
    S = np.linspace(1.3, 36.9, 90)
    for port in (False, True):
        lo = [(s, q(s, band_z(s)-.23, port)) for s in S]
        hi = [(s, q(s, band_z(s)+.23, port)) for s in S]
        for a in range(len(S)-1):
            hull.poly([lo[a], lo[a+1], hi[a+1], hi[a]], DGREEN, rough=.45)
        hull.rect(24.9, min(lo[60][1], hi[60][1])-.006, 28.0, max(lo[60][1], hi[60][1])+.006, DGREEN, rough=.45) if not port else None
        s_name = 26.45 if not port else 21.0
        hull.text("DRAY & SONS", s_name, q(s_name, .95, port), 34, OFFWHITE, turn=port)
        hull.text("117", 18.6 if port else 15.6, q(18, -.05, port), 62, "#2A2927", turn=port)
        # dark belly
        e = [(s, q(s, belly_z(s), port)) for s in np.linspace(1.3, 39.4, 60)]
        base = 1.0 if port else 0.0
        hull.poly(e+[(40, e[-1][1]), (40, base), (1.3, base)], "#2B2927", rough=.8)
        for s in np.arange(1.3, 40, .3):                                          # tile courses on the belly
            hull.line([(s, base), (s, q(s, belly_z(s), port))], 1, "#121110", height=-3, alpha=.6)
        for k in range(1, 20):
            hull.line([(s, base+(q(s, belly_z(s), port)-base)*k/20) for s in np.linspace(1.3, 39.4, 40)], 1, "#121110", height=-3, alpha=.6)
        for k in range(10):                                                       # hottest along the keel
            strip = lambda j: [(s, base+(q(s, belly_z(s), port)-base)*j/10) for s in np.linspace(1.3, 40, 40)]
            hull.poly(strip(k)+strip(k+1)[::-1], heat=1-.65*(k/9)**1.5)
        for _ in range(110):
            s, t = rng.uniform(1.5, 38), rng.uniform(0, .95)
            b = base+(q(s, belly_z(s), port)-base)*t
            w = (q(s, belly_z(s), port)-base)/20
            hull.rect(s, min(b, b+w), s+.3, max(b, b+w), "#524E48" if rng.random() < .4 else "#1A1918", alpha=.6)
    hull.rect(36.3, 0, 36.9, 1, DGREEN, rough=.45, heat=0)                                # collar
    hull.text("117", 36.6, q(36.6, .1), 24, OFFWHITE); hull.text("117", 36.6, q(36.6, .1, True), 24, OFFWHITE, turn=True)
    hull.rect(38.75, 0, 40, 1, "#4A4743", rough=.75, heat=.75)                              # nose cap
    for b in np.linspace(0, 1, 13):
        hull.seam([(38.75, b), (40, b)])
    hull.seam([(38.75, 0), (38.75, 1)], 2)
    hull.seam([(39.5, 0), (39.5, 1)])
    for x, w in ((9.5, 1.5), (15.2, 1.6), (21.5, 1.5), (29.2, 1.4)):              # yellow step strips on the roof and side
        for b in (.405, .595):
            hull.rect(x, b-.0035, x+w, b+.0035, "#2A2927"); hull.rect(x+.05, b-.0018, x+w-.05, b+.0018, "#C09A3C")
    for s0, s1, z0, z1 in ((SIDE_DOOR[0], SIDE_DOOR[1], LOW, -.05),):
        a, b = q(32.2, z0), q(32.2, z1)
        for d in (.07, .10):
            hull.line([(s0-d, a), (s1+d, a), (s1+d, b+d/18), (s0-d, b+d/18), (s0-d, a)], 1.5, "#B8923A", alpha=.8)
    hull.text("EXIT", 32.2, q(32.2, .02), 9, "#9A2F22")
    c0, c1 = CARGO_DOOR[2], CARGO_DOOR[3]
    hull.text("CARGO 24", 26, q(26, -.45, True), 22, "#2A2927", turn=True)
    hull.text("KEEP CLEAR OF RAMP", 26, q(26, -1.7, True), 11, "#9A2F22", turn=True)
    for wins in (WINDOWS, WINDOWS_PORT):
        for a, b, c, d in wins:                                                   # darker surround
            hull.rect(a-.09, c-.005, b+.09, d+.005, "#8F8B83", rough=.5)
            hull.streaks(a, c-.002, b, c, 2, .012, "#6A6255", .25, "b")
    for _ in range(46):                                                           # service hatches and small print
        s, port = rng.uniform(2, 36), rng.random() < .5
        z = rng.choice([-1.2, -.8, .35, 1.55, 2.2])
        if 31 < s < 36.4 and z > 1 or 24 < s < 34 and z < .3:
            continue
        b, w, h = q(s, z, port), rng.uniform(.12, .3), rng.uniform(.004, .012)
        hull.rect(s, b, s+w, b+h, "#D2CBBE" if rng.random() < .7 else "#A7A095", alpha=.7)
        for e in ((s, b, s+w, b), (s, b+h, s+w, b+h), (s, b, s, b+h), (s+w, b, s+w, b+h)):
            hull.seam([e[:2], e[2:]], 1)
        if rng.random() < .5:
            hull.text(str(rng.choice(["VENT", "EARTH", "FILL", "NO STEP", "LIFT HERE", "TEST"])), s+w/2, b-.004 if not port else b+h+.004, 6, "#7A2A20", turn=port, alpha=.8)
    for port in (False, True):
        for z in (-1.35, 2.05):
            b = q(18, z, port)+(.0035 if not port else -.0035)
            hull.rivets((1.5, b), (31, b), 16)
    hull.streaks(1.5, .13, 36, .87, 420, 1.3, "#6A6255", .13)
    hull.streaks(1.5, .14, 36, .30, 160, .016, "#6A6255", .14, "b")
    for a, b, al in ((1.3, 2.2, .30), (2.2, 3.4, .16), (3.4, 5.5, .07)):          # soot by the engines
        hull.rect(a, 0, b, 1, "#3B3732", alpha=al)
    hull.chips(1.5, .14, 36, .86, 260)
    hull.chips(36.9, .1, 39, .9, 90)

    # ---- wing top (both sides share it, so no lettering)
    wing.panels([2, 3.7, 5.4, 7.2, 9, 11, 13, 15.2, 17.4, 19.8, 22.2, 24.6, 27, 29.4, 32], [2.2, 3.3, 4.4, 5.3, 6.6, 8.2, 9.4, 10.6, 11.6], tone=.035, skip=.2)
    wing.poly([(2, 9.7), (2, 10.7), (9.5, 10.7), (9.5, 9.7)], DGREEN, rough=.45)
    for e in ((4.2, 5.25, 10.6, 5.25), (4.2, 7.75, 10.6, 7.75), (4.2, 5.25, 4.2, 7.75), (10.6, 5.25, 10.6, 7.75)):
        wing.line([e[:2], e[2:]], 3, "#B5502C", alpha=.75)                         # heat panel surround
    wing.streaks(3, 2.4, 28, 11, 260, 1.0, "#6A6255", .16)
    wing.chips(2.2, 2.4, 24, 11, 160)
    wing.rivets((2.2, 8.1), (10, 8.1)); wing.rivets((2.2, 5.1), (18, 5.1))

    # ---- pods
    pod.panels([1, 2.2, 3.5, 4.8, 6.1, 7.4, 8.7, 9.9, 11.2], list(np.linspace(0, 1, 11)), rivet=True)
    pod.rect(8.75, 0, 8.95, 1, DGREEN); pod.rect(1.9, 0, 2.05, 1, DGREEN)
    pod.rect(3.6, .02, 4.7, .13, "#55524D")
    pod.rect(1, 0, 1.6, 1, "#3B3732", alpha=.25)
    pod.streaks(1, 0, 11, 1, 90, .8, "#6A6255", .16)
    pod.chips(1, 0, 11, 1, 60)

    # ---- fins
    for i, f in enumerate(fins):
        f.panels([0, 1.6, 2.9, 4.3, 7.6], [1.8, 2.7, 3.5, 4.5, 5.8], tone=.03)
        f.rect(0, 3.85, 7.6, 4.4, DGREEN, rough=.45)
        if i < 2:
            f.text("117", 2.55, 3.2, 46, "#2A2927", turn=False) if i == 0 else _flip_text(f, "117", 2.55, 3.2, 46, "#2A2927")
        f.streaks(0, 1.8, 7.6, 5.8, 40, .6, "#6A6255", .15)
        f.chips(0, 1.8, 7, 5.6, 25)

    roof.panels([31, 32.4, 33.8, 35.2, 36.6], [-2.5, -1.2, 0, 1.2, 2.5])
    roof.rect(31.9, -1.9, 34.6, -1.6, "#2A2927"); roof.rect(31.95, -1.8, 34.55, -1.7, "#C09A3C")
    roof.rect(33.2, .3, 34.6, 1.3, "#55524D")
    roof.streaks(31.5, -2.4, 36, 2.4, 30, .5)
    skirt.fill(DGREEN, rough=.45)
    skirt.chips(0, 0, 1, 1, 40)
    skirt.streaks(0, .3, 1, 1, 30, .25, "#0E2219", .3, "b")
    return dict(atlas=at, hull=hull, wing=wing, pod=pod, fins=fins, roof=roof, skirt=skirt)


def _flip_text(f, s, a, b, size, color):
    """Port fin is seen from the other side, so its picture is mirrored; mirror the lettering back."""
    mid, row = f.px(a, b)
    f.text(s, a, b, size, color)
    x0, y0, x1, y1 = f._clip()
    r = int(size*1.4*f.at.k)
    m = int(mid)
    y = int(row)
    box = (slice(max(y0, y-r), min(y1, y+r)), slice(m-r, m+r))
    for arr in (f.at.col, f.at.rough, f.at.height, f.at.metal):
        arr[box] = arr[box][:, ::-1].copy()
