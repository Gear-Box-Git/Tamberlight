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


WING_ENDS = [2, 3.7, 5.4, 7.2, 9, 11, 13, 15.2, 17.4, 19.8, 22.2, 24.6, 27, 29.4, 32]
WING_ROWS = [2.2, 3.3, 4.4, 5.3, 6.6, 8.2, 9.4, 10.6, 11.6]
POD_ENDS = [1, 2.2, 3.5, 4.8, 6.1, 7.4, 8.7, 9.9, 11.2]
FIN_ENDS, FIN_ROWS = [0, 1.6, 2.9, 4.3, 7.6], [1.8, 2.7, 3.5, 4.5, 5.8]
CAP_S = 39.25          # the nose cap starts here
STEPS = ((9.5, 1.5), (15.2, 1.6), (21.5, 1.5), (29.2, 1.4))
REPLACED = ((16.5, 20.3, 0, PATCHGREY), (5.1, 7.0, 1, "#C9C2B4"), (14.6, 16.5, 1, PATCHGREY), (9, 11, 1, "#D8D2C4"))     # side panels from other ships
PATCHES = [(8.2, 10.4, .43, .49, OLIVE), (11.2, 14.4, .435, .475, OLIVE), (15, 17, .52, .56, "#55524D"),
           (26.2, 27.8, .53, .57, "#55524D"), (4.2, 5.6, .53, .58, OLIVE), (28.6, 30.2, .44, .475, "#8F897E")]


def colour_hull(hull):
    """Colour areas with clean edges, cut into the hull's mesh. The picture under them holds only panels and dirt."""
    s_at = lambda s0: lambda s, z: s-s0
    dark = "pal:#24221F:.8:0"
    # One smooth cap at the very tip: tiles laid round it would shrink to long wedges.
    hull.colour_area("pal:#4E4A45:.62:0", s_at(CAP_S))
    hull.colour_area(dark, s_at(CAP_S-.018))
    hull.colour_area("tilegrey", s_at(38.75))
    hull.colour_area("paint:"+DGREEN, s_at(36.3), lambda s, z: 36.903-s)
    hull.colour_area("tile", lambda s, z: belly_z(s)-z)
    hull.colour_area(dark, lambda s, z: belly_z(s)+.022-z)                                 # sealant along the tiles
    for a, b, port, c in REPLACED:
        hull.colour_area("paint:"+c, s_at(a), lambda s, z, b=b: b-s, lambda s, z: z+1.35, lambda s, z: -.45-z, side=-1 if port else 1)
    hull.colour_area("paint:"+DGREEN, lambda s, z: z-band_z(s)+.23, lambda s, z: band_z(s)+.23-z, lambda s, z: 36.903-s)


@functools.cache
def panel_lines():
    """Where the hull's panels meet: s of the rings, q of the long seams."""
    ends = [1.3, 3.2, 5.1, 7.0, 9.0, 11.0, 12.9, 14.6, 16.5, 18.4, 20.3, 22.2, 24.1, 24.9, 27.1, 28.9, 30.6, 31.6, 32.7, 34.0, 35.2, 36.3, 36.9, 38.6, 40]
    rows = sorted([0, .06, .13]+[Q(18, z) for z in (-1.35, -.45, .72, 1.18, 2.05, 2.75)])
    return ends, rows+[.5]+[1-r for r in rows[::-1]]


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
    ends, rows = panel_lines()
    hull.panels(ends, rows, tone=.03, skip=0, wide_px=2.5, dark=.22)         # soft grime; the gaps themselves are cut in outside.py
    for wins in (WINDOWS, WINDOWS_PORT):
        for a, b, c, d in wins:                                                   # rain marks below
            hull.streaks(a, c-.002, b, c, 2, .012, "#6A6255", .25, "b")
    hull.streaks(1.5, .13, 36, .87, 420, 1.3, "#6A6255", .13)
    hull.streaks(1.5, .14, 36, .30, 160, .016, "#6A6255", .14, "b")
    for a, b, al in ((1.3, 2.2, .30), (2.2, 3.4, .16), (3.4, 5.5, .07)):          # soot by the engines
        hull.rect(a, 0, b, 1, "#3B3732", alpha=al)

    # ---- wing top (both sides share it, so no lettering)
    wing.panels(WING_ENDS, WING_ROWS, tone=.035, skip=0, wide_px=2.5, dark=.22)
    wing.streaks(3, 2.4, 28, 11, 260, 1.0, "#6A6255", .16)

    # ---- pods
    pod.panels(POD_ENDS, list(np.linspace(0, 1, 11)), skip=0, wide_px=2.5, dark=.22)
    pod.rect(1, 0, 1.6, 1, "#3B3732", alpha=.25)
    pod.streaks(1, 0, 11, 1, 90, .8, "#6A6255", .16)

    # ---- fins
    for f in fins:
        f.panels(FIN_ENDS, FIN_ROWS, tone=.03, skip=0, wide_px=2.5, dark=.22)
        f.streaks(0, 1.8, 7.6, 5.8, 40, .6, "#6A6255", .15)

    roof.panels([31, 32.4, 33.8, 35.2, 36.6], [-2.5, -1.2, 0, 1.2, 2.5])
    roof.rect(31.9, -1.9, 34.6, -1.6, "#2A2927"); roof.rect(31.95, -1.8, 34.55, -1.7, "#C09A3C")
    roof.rect(33.2, .3, 34.6, 1.3, "#55524D")
    roof.streaks(31.5, -2.4, 36, 2.4, 30, .5)
    skirt.fill(DGREEN, rough=.45)
    skirt.chips(0, 0, 1, 1, 40)
    skirt.streaks(0, .3, 1, 1, 30, .25, "#0E2219", .3, "b")
    return dict(atlas=at, hull=hull, wing=wing, pod=pod, fins=fins, roof=roof, skirt=skirt)
