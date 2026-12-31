"""Sizes shared by the outside and the inside of the Commons. Metres, build axes, origin at the centre of mass."""
from collections import namedtuple
from shipkit import Hull

LENGTH, GROUND = 160.0, -21.0
EDGE = 22.0                                 # the raft's half width; crane tracks and fenders reach 24
BOW = 66.0                                  # flat front of the keel, where the ramp lives
STERN = -64.0
HOLD_Z, HOLD_TOP = -12.2, -4.0
RAMP_W, RAMP_H, RAMP_LEN, RAMP_ANGLE = 7.0, 5.6, 13.0, 19.8   # two leaves of 13 m, 19.8 degrees when down
STREET = (-46.0, 56.8, 5.2)                 # aft end, front end, ceiling; 8 m wide
STAIR = (27.0, 45.0, -3.0)                  # y at the top, y at the foot, x
WELL = (-3.86, -2.14, 27.0, 37.2)           # hole in the street for it: x0, x1, y0, y1
TOWER = (56.96, 63.0, 12.0)                 # stair tower y0, y1, ceiling
BRIDGE_Z = 9.0
BRIDGE = (5.0, 63.16, 72.0, 11.7)           # half width, y0, y1, ceiling
ENGINE = (8.0, -62.0, -46.16, 6.0)          # half width, y0, y1, ceiling

KEEL = Hull([(0, 8.6, -12.6, -3.0, -6, 7, 5), (8, 9.8, -13.8, -3.0, -6, 7, 5), (60, 10.5, -14.0, -3.0, -6, 7, 5),
             (112, 10.4, -14.0, -3.0, -6, 7, 6), (124, 10.0, -13.8, -3.0, -6, 7, 6.5), (BOW-STERN, 9.2, -13.4, -3.0, -6, 7, 7)], -STERN)

LIFT = [(sx*13.7, y, -10.2) for y in (-57.6, -28.8, 28.8, 57.6) for sx in (1, -1)]
FEET = [(sx*16.0, y, GROUND) for y in (-48.0, 0.0, 48.0) for sx in (1, -1)]
# x, z, bell radius, bell length
MAIN = [(0, -3.6, 3.5, 9.0), (7.4, -6.4, 2.3, 6.4), (-7.4, -6.4, 2.3, 6.4), (5.2, 5.2, 2.0, 6.0), (-5.2, 5.2, 2.0, 6.0)]

# One line per shed. side: 1 starboard, -1 port. depth: how far out the room goes. h: ceiling.
Shed = namedtuple("Shed", "name label side y0 y1 depth h roof donor front wall floor ceil style door dw dh sign awning")
SHEDS = [
    Shed("workshop", "Workshop", 1, 39.0, 55.0, 13.6, 5.0, "saw", "yellow", "yellow", "plate", "deck", "ribbed", "harrow", 47.0, 2.4, 2.9, "WORKSHOP", "#B8923A"),
    Shed("mess", "Kitchen and mess", 1, 22.0, 36.5, 12.4, 3.4, "gable", "orange", "cream", "lining", "tilegrey", "canvas", "patch", 25.0, 1.3, 2.1, "KITCHEN", "#B5693A"),
    Shed("clinic", "Clinic", 1, 9.5, 19.5, 11.0, 2.9, "stack", "cream", "cream", "lining", "lining", "lining", "dray", 14.5, 1.5, 2.15, "CLINIC", "#4F6F66"),
    Shed("school", "School", 1, -6.0, 7.5, 11.6, 3.5, "vault", "blue", "blue", "lining", "pal:#5C7078:0.7:0", "lining", "blue", 4.5, 1.0, 2.05, "SCHOOL", "#4C6478"),
    Shed("shop", "Swap shop", 1, -21.5, -8.0, 11.0, 3.2, "gable_x", "green", "green", "ribbed", "wood", "canvas", "calloway", -12.0, 1.1, 2.2, "SWAP SHOP", "#6F7F5C"),
    Shed("wash", "Wash house", 1, -32.0, -23.5, 10.0, 2.7, "stack", "bone", "bone", "lining", "tilegrey", "lining", "reef", -27.0, .9, 2.0, "WASH", "#9C5C38"),
    Shed("foundry", "Foundry", -1, 38.5, 55.0, 13.6, 6.0, "gable", "soot", "slate", "plate", "deck", "plate", "ostrell", 46.0, 2.2, 2.6, "FOUNDRY", "#8A4630"),
    Shed("stores", "Stores", -1, 23.5, 36.0, 12.0, 4.2, "stack", "grey", "grey", "ribbed", "grate", "ribbed", "volt", 25.0, 1.2, 2.2, "STORES", "#A6A29A"),
    Shed("garden", "Greenhouse", -1, 2.5, 21.5, 12.6, 3.6, "glass", "green", "green", "lining", "deck", "lining", "calloway", 12.0, 1.4, 2.3, "GARDEN", "#6F7F5C"),
    Shed("bunks", "Bunkhouse", -1, -15.5, .5, 11.6, 3.1, "fuselage", "slate", "orange", "ribbed", "pal:#7A5140:0.75:0", "lining", "dray", -7.5, 1.0, 2.1, "BUNKS", "#B5693A"),
    Shed("suits", "Suit room", -1, -29.0, -17.5, 10.4, 3.0, "gable_x", "yellow", "slate", "plate", "grate", "ribbed", "ostrell", -23.0, 1.1, 2.05, "SUITS", "#6F7274"),
]


def windows(r):
    """Middles of the windows in a shed's outer wall, and their size."""
    if r.roof == "glass":
        n, w, h, z = 6, 2.6, 1.9, 1.0
    else:
        n, w, h, z = max(2, int((r.y1-r.y0)/3.2)), 1.2, 1.0, 1.15
    L = r.y1-r.y0
    return [(r.y0+L*(k+.5)/n, w, z, h) for k in range(n)]


def fronts(r):
    """Shop windows on to the street, clear of the door and the stairwell."""
    out = []
    slide = 1 if r.door < (r.y0+r.y1)/2 else -1              # the open leaf stands beside the door on this side
    for k in (-1, 1):
        c = r.door+k*(r.dw/2+(r.dw+1.16 if k == slide else 1.7))
        if r.y0+1.2 < c < r.y1-1.2:
            out.append((c, 1.8, .95, 1.2))
    return out
