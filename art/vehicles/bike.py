"""The Wisp, Halloran Volt's two-seat electric snow bike.   python art/vehicles/bike.py [--out folder]

Axes as in build.py: +X right, +Y nose, +Z up. Ground at z = 0, origin half way between the skis' hubs and the belt's rear axle.

How it moves. Each ski hangs on a wishbone that swings about a hinge beside the bulkhead; its coil is wound round that hinge. The
belt with its drum (the motor is inside), rails and small rollers is one unit that rises and sinks under the tunnel; two crossed
arms carry its rear axle. So whoever animates it lifts the node "belt" by the mean of the two rear wheels' heights."""
import json
import math
import os
import shutil
import sys
import tempfile
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import build as cob  # noqa: E402
from build import ROOT, bpy, P, K, pal, Mesh, T, Ship, set_lod, set_round, fine, detail, g, box, span, tube, rod, xcyl, ycyl, prism, text, patch  # noqa: E402
from shipkit import mats  # noqa: E402
from shipkit.loft import pchip  # noqa: E402

# ---------------------------------------------------------------- sizes
HX, HY, R = .47, .88, .17                      # skis' hubs; hub height is also "radius", so that the underside is at 0
SKI_W, STEER = .17, 28
BX, BELT_W, BELT_T = .13, .38, .030            # rear idlers, belt
TRAVEL_UP, TRAVEL_DOWN = .10, .08
PIVOT_F, PIVOT_B = (.14, .88, .24), (.275, -.60, .20)        # hinge beside each ski; the belt's arms reach across to the far idler
ROOF = .475                                    # underside of the tunnel
FLOOR = .345                                   # top of the running boards
HIPS = {"seat_driver": (0, .80), "seat_passenger": (-.62, .85)}    # y and z of the saddle's top under the sitter
BARS, TILT = (0, .50, .985), 22                # handlebars: pivot, lean of their axis
GRIP_END, GRIP_BEND = np.array((.395, -.070, .069)), np.array((.20, -.032, .078))      # right end of the bar in its own axes, and its last bend
NUMBER = "27"
CORNERS = dict(fl=(-1, 1), fr=(1, 1), bl=(-1, -1), br=(1, -1))

# ---------------------------------------------------------------- colours
WHITE, WHITE2, PATCH = pal("#F0EFEC", .38), pal("#DEDDD8", .5), pal("#CFCBBF", .55)
BLACK, RUBBER, DARK = pal("#1B1A1A", .5), pal("#232221", .9), pal("#34332F", .55, .3)
RED, DEEP, YELLOW, ORANGE = pal("#A81E1A", .42), pal("#6E1212", .5), pal("#D9B52F", .45), pal("#C2622D", .5)
STEEL, ALU, FIN = pal("#A3A19C", .35, .9), pal("#8C8D8C", .42, .8), pal("#4A4A4A", .42, .75)
COPPER, BRONZE, VIOLET = pal("#9C5C38", .38, .85), pal("#8A6A3C", .36, .85), pal("#5A4A66", .36, .8)      # heat tints
CHIP, SALT = pal("#77756F", .7), pal("#B9BBBA", .85)
WEAVE, SADDLE, BELT = "composite", "saddle", "belt"
mats.TILE[SADDLE] = ("#36373A", .86, 0, .3, "weave")
mats.TILE[BELT] = ("#1C1C1B", .88, 0, 1.0, "belt")
TREAD = .70                                    # share of the belt picture's width that is tread; then come plain stripes
STRIPS = dict(rubber=.76, dark=.84, steel=.92, red=.98)       # middle of each plain stripe: same all along v, so it may scroll unseen
CLEATS = 5                                     # per picture

_tile = mats.make_tile


def belt_picture(folder, n):
    """Colour, roughness and bumps of the belt: u across it, v along it, one picture every LOOP/TILES metres."""
    from PIL import Image
    k = 1024
    long = LOOP/TILES
    v, u = (np.mgrid[0:k, 0:k]+.5)/k
    x = (u/TREAD-.5)*BELT_W
    mm = np.array([long, BELT_W/TREAD])*1000/k                                   # of one pixel, along and across
    row = np.floor(v*CLEATS)
    along = np.abs(v*CLEATS-row-.5)*long/CLEATS                                  # from the middle of this cleat, metres
    odd = row % 2
    def ramp(d, w):
        return np.clip(.5-d/w, 0, 1)
    bow = .010*np.cos(x/BELT_W*2*np.pi*1.5)                                      # cleats are cupped, to hold snow
    lug = ramp(np.abs(along*np.sign(v*CLEATS-row-.5)+bow)-.0125, .008)
    gaps = np.where(odd > 0, np.abs(np.abs(x)-.062), np.minimum(np.abs(x), np.abs(np.abs(x)-.125)))
    lug = lug*(1-ramp(gaps-.008, .007))*ramp(np.abs(x)-.182, .006)
    rng = np.random.default_rng(7)
    noise, cloud = mats.periodic_noise(k, k, 5, rng, .6), mats.periodic_noise(k, k, 160, rng)
    ribs = (np.cos(v*CLEATS*2*np.pi*6) > .2)*(1-np.clip(lug*3, 0, 1))
    clip = ((np.abs(np.abs(x)-.0935) < .011) & (np.abs(along-long/CLEATS/2) < .010)).astype(float)     # steel clips of the drive windows
    h = 17*lug+.8*ribs+2*clip+.25*noise
    plain = u > TREAD+.01
    h[plain] = 0
    from numpy.fft import fft2, ifft2, fftfreq
    fy, fx = np.meshgrid(fftfreq(k), fftfreq(k), indexing="ij")
    low = ifft2(fft2(h)*np.exp(-2*(np.pi*14)**2*(fx**2+fy**2))).real             # hollows are dark, edges light
    shade = np.clip((h-low)/17, -1, 1)
    grey = .050+.125*lug+.14*np.clip(shade, 0, 1)*lug+.05*np.clip(shade, -1, 0)+.014*cloud*(.4+lug)+.006*noise
    col = np.repeat(np.clip(grey, .018, 1)[..., None], 3, 2)*np.array([1.02, 1.0, .97])*1.15
    dust = np.clip(cloud-.5, 0, 1)*(1-lug)*.10                                   # frost left between the cleats
    col += dust[..., None]
    col = col*(1-clip[..., None])+clip[..., None]*np.array([.44, .43, .41])
    rough, metal = .86-.16*lug+.03*cloud, clip*.85
    for name, c, r, m in (("rubber", "#1E1D1C", .9, 0), ("dark", "#45464A", .45, .7), ("steel", "#A3A19C", .36, .9), ("red", "#A81E1A", .45, 0)):
        at = np.abs(u-STRIPS[name]) < .04
        col[at], rough[at], metal[at] = mats.rgb(c), r, m
    gy, gx = (np.roll(h, -1, 0)-np.roll(h, 1, 0))/2/mm[0], (np.roll(h, -1, 1)-np.roll(h, 1, 1))/2/mm[1]
    nrm = np.stack([-gx, gy, np.ones_like(h)], -1)
    nrm = nrm/np.linalg.norm(nrm, axis=-1, keepdims=True)*.5+.5
    nrm[plain] = (.5, .5, 1)
    out = {}
    for key, a in (("col", col), ("orm", np.stack([np.ones_like(rough), rough, metal], -1)), ("nrm", nrm)):
        out[key] = os.path.join(folder, f"t_belt_{key}.jpg")
        Image.fromarray((np.clip(a, 0, 1)*255+.5).astype(np.uint8)).resize((n, n), Image.LANCZOS).save(out[key], quality=90)
    return out


mats.make_tile = lambda name, folder, n=512: belt_picture(folder, n) if name == BELT else _tile(name, folder, n)


# ---------------------------------------------------------------- shells
class Skin:
    """A capsule along Y from stations (y, half width, bottom, top, squareness), middle at x0."""

    def __init__(self, stations, x0=0.0):
        st = sorted(stations)
        ys = [s[0] for s in st]
        self.ys, self.x0 = ys, x0
        self.f = [pchip(ys, [s[i] for s in st]) for i in (1, 2, 3, 4)]

    def at(self, y):
        return [float(f(y)) for f in self.f]

    def side(self, y, z):
        """Half width at a height."""
        hw, lo, hi, p = self.at(y)
        return hw*max(0, 1-min(1, abs((2*z-lo-hi)/(hi-lo)))**p)**(1/p)

    def top(self, y, x=0.0):
        hw, lo, hi, p = self.at(y)
        return (lo+hi)/2+(hi-lo)/2*max(0, 1-min(1, abs(x-self.x0)/hw)**p)**(1/p)

    def ring(self, y, n, out=0.0, arc=(0, 360)):
        hw, lo, hi, p = self.at(y)
        hw, lo, hi = hw+out, lo-out, hi+out
        closed = arc[1]-arc[0] >= 360
        r = []
        for t in np.linspace(*np.radians(arc), n, endpoint=not closed):
            c, s = math.cos(t), math.sin(t)
            r.append((self.x0+hw*math.copysign(abs(c)**(2/p), c), y, (lo+hi)/2+(hi-lo)/2*math.copysign(abs(s)**(2/p), s)))
        return r

    def mesh(self, mat, n=28, step=.05, y0=None, y1=None, out=0.0, caps=(None, None), lines=()):
        """mat: a name, or f(y, degrees from +X towards the top)."""
        d = detail()
        n = n if d == 0 else 10 if d == 1 else 8
        a, b = self.ys[0] if y0 is None else y0, self.ys[-1] if y1 is None else y1
        count = max(1, math.ceil((b-a)/(step*(1, 2.2, 5)[d])))
        ys = set(np.round(np.linspace(a, b, count+1), 5)) | {q for q in lines if a < q < b}
        if d < 2:
            ys |= {q for q in self.ys if a < q < b}
        ys = sorted(ys)
        ys = [q for i, q in enumerate(ys) if i == 0 or q-ys[i-1] > 1e-4]
        rings = [self.ring(y, n, out) for y in ys]
        name = mat if callable(mat) else lambda *_: mat
        m = Mesh()
        m.v = [tuple(map(float, q)) for r in rings for q in r]
        for i in range(len(ys)-1):
            for k in range(n):
                j = (k+1) % n
                m.f.append(((i*n+k, (i+1)*n+k, (i+1)*n+j, i*n+j), name((ys[i]+ys[i+1])/2, 360*(k+.5)/n), True, None))
        for cap, i in ((caps[0], 0), (caps[1], len(ys)-1)):
            if cap:
                ids = tuple(range(i*n, i*n+n))
                m.f.append((ids if i == 0 else ids[::-1], cap, False, None))
        return m

    def hoop(self, y, wide, out, mat, n=28):
        """A raised ring round it."""
        if detail():
            n = 10
        rings = [self.ring(a, n, o) for a, o in ((y-wide/2, -.004), (y-wide/2, out), (y+wide/2, out), (y+wide/2, -.004))]
        m = Mesh()
        m.v = [tuple(map(float, q)) for r in rings for q in r]
        m.f = [((i*n+k, (i+1)*n+k, (i+1)*n+(k+1) % n, i*n+(k+1) % n), mat, True, None) for i in range(3) for k in range(n)]
        return m

    def strip(self, y0, y1, a0, a1, mat, out=.0015, step=.05, n=None):
        """A painted area between two angles, on both or one side as the angles say."""
        ny, na = max(1, round((y1-y0)/step)), n or max(1, round(abs(a1-a0)/12))
        rows = [self.ring(y, na+1, out, (a0, a1)) for y in np.linspace(y0, y1, ny+1)]
        m = Mesh()
        f = [(i*(na+1)+k, (i+1)*(na+1)+k, (i+1)*(na+1)+k+1, i*(na+1)+k+1) for i in range(ny) for k in range(na)]
        return m.add([q for r in rows for q in r], f, mat, smooth=True)

    def print(self, flat, side, y, z, out=.0012, most=.032):
        """Lays flat lettering (its middle at 0, 0) on the right (side 1) or left (-1) flank, upright and readable."""
        tris = [[np.array(flat.v[i][:2]) for i in (f[0][0], f[0][k], f[0][k+1])]+[f[1]] for f in flat.f for k in range(1, len(f[0])-1)]
        m = Mesh()
        while tris:
            *t, mat = tris.pop()
            e = [np.linalg.norm(t[(i+1) % 3]-t[i]) for i in range(3)]
            i = int(np.argmax(e))
            if e[i] > most:
                a, b, c = t[i], t[(i+1) % 3], t[(i+2) % 3]
                q = (a+b)/2
                tris += [[a, q, c, mat], [q, b, c, mat]]
                continue
            pts = [(y+side*p[0], z+p[1]) for p in t]
            m.add([(self.x0+side*(self.side(*p)+out), *p) for p in pts], [(0, 1, 2)], mat)
        return m


NOSE = Skin([(.49, .165, .45, .885, 2.7), (.54, .185, .43, .915, 2.7), (.64, .195, .415, .925, 2.6), (.80, .198, .405, .895, 2.5), (1.00, .188, .41, .83, 2.4),
             (1.16, .165, .435, .760, 2.3), (1.28, .130, .470, .695, 2.2), (1.36, .092, .505, .645, 2.1), (1.395, .060, .530, .620, 2), (1.41, .034, .551, .600, 2)])
POD_X = .312
POD = [(.49, .070, .405, .640, 3.0), (.515, .090, .385, .665, 3.1), (.62, .100, .372, .680, 3.2), (.78, .100, .375, .675, 3.1), (.92, .090, .395, .645, 2.7),
       (1.00, .076, .425, .600, 2.3), (1.035, .068, .440, .580, 2)]
PODS = {s: Skin(POD, s*POD_X) for s in (-1, 1)}
LAMP_Z = .51
SPINE = Skin([(.52, .135, .48, .82, 3), (.38, .122, .48, .785, 3), (.10, .124, .48, .715, 3), (-.20, .128, .48, .715, 3), (-.60, .138, .48, .76, 3),
              (-.95, .140, .49, .785, 2.9), (-1.12, .125, .535, .775, 2.7), (-1.26, .098, .59, .750, 2.5), (-1.32, .082, .612, .738, 2.4)])
CUSHION = Skin([(.375, .070, .765, .822, 2.4), (.36, .088, .742, .842, 2.5), (.30, .112, .712, .848, 2.7), (.18, .132, .695, .818, 2.9), (.05, .148, .69, .801, 3.1),
                (-.05, .153, .69, .800, 3.2), (-.20, .156, .695, .806, 3.2), (-.34, .152, .705, .838, 2.7), (-.46, .152, .72, .851, 2.6), (-.62, .160, .735, .850, 2.7),
                (-.80, .164, .75, .858, 3.2), (-.95, .152, .762, .884, 2.9), (-1.02, .128, .775, .886, 2.6), (-1.05, .098, .795, .868, 2.4)])


# ---------------------------------------------------------------- the belt
def belt_line(shrink=0.0):
    """Side view of the loop [(y, z)], anticlockwise seen from +X: round the rear idlers, the foot of the rise and the drum."""
    n = (40, 20, 10)[detail()]
    pts = []
    for y, z, r in ((-HY, R, R), (-.10, R, R), (.10, .237, .125)):
        pts += [(y+(r-shrink)*math.cos(a), z+(r-shrink)*math.sin(a)) for a in np.linspace(0, 2*math.pi, n, endpoint=False)+math.pi/2]
    pts = sorted({(round(a, 6), round(b, 6)) for a, b in pts})
    def half(seq):
        h = []
        for p in seq:
            while len(h) > 1 and (h[-1][0]-h[-2][0])*(p[1]-h[-2][1])-(h[-1][1]-h[-2][1])*(p[0]-h[-2][0]) <= 1e-9:
                h.pop()
            h.append(p)
        return h[:-1]
    return np.array(half(pts)+half(pts[::-1]))


LOOP, TILES = 0.0, 8
_line = belt_line()
LOOP = float(np.linalg.norm(np.roll(_line, -1, 0)-_line, axis=1).sum())


def plain(m, strip):
    """Puts a part of the belt's unit on a plain stripe of the belt's picture."""
    u, out = STRIPS[strip], Mesh()
    out.v = m.v
    for idx, _, smooth, _uv in m.f:
        n = len(idx)
        out.f.append((idx, BELT, smooth, [(u+.008*math.cos(2*math.pi*k/n), .5+.03*math.sin(2*math.pi*k/n)) for k in range(n)]))
    return out


def belt():
    """World axes. Along the ground the picture's v (as the game counts it) grows towards the tail: see info()."""
    d = detail()
    m = Mesh()
    a = belt_line()
    n = len(a)
    nxt = np.roll(a, -1, 0)
    way = np.r_[0, np.cumsum(np.linalg.norm(nxt-a, axis=1))]
    way = way/way[-1]*TILES
    # inner face: each corner moved in along the mean normal
    e = (nxt-a)/np.linalg.norm(nxt-a, axis=1)[:, None]
    nor = np.c_[e[:, 1], -e[:, 0]]
    mid = nor+np.roll(nor, 1, 0)
    inner = a-mid/np.linalg.norm(mid, axis=1)[:, None]*BELT_T
    h = BELT_W/2
    for i in range(n):
        j = (i+1) % n
        va, vb = way[i], way[i+1]
        def q(x, p): return (x, p[0], p[1])
        m.add([q(-h, a[i]), q(h, a[i]), q(h, a[j]), q(-h, a[j])], [(3, 2, 1, 0)], BELT, [[(0, vb), (TREAD, vb), (TREAD, va), (0, va)]], True)
        if d < 2:
            r = STRIPS["rubber"]
            m.add([q(-h, inner[i]), q(h, inner[i]), q(h, inner[j]), q(-h, inner[j])], [(0, 1, 2, 3)], BELT, [[(r-.02, va), (r+.02, va), (r+.02, vb), (r-.02, vb)]], True)
        for s in (-1, 1):
            r = STRIPS["rubber"]
            uv = [(r-.02, va), (r-.02, vb), (r+.02, vb), (r+.02, va)]
            m.add([q(s*h, a[i]), q(s*h, a[j]), q(s*h, inner[j]), q(s*h, inner[i])], [(0, 1, 2, 3)[::s]], BELT, [uv[::s]])
    # the drum with the motor in it
    dy, dz = .10, .237
    m.join(plain(xcyl(-.165, .165, dy, dz, .0935, DARK, 28, .006), "dark"))
    for s in (-1, 1):
        x = s*.165
        m.join(plain(xcyl(x, x+s*.012, dy, dz, .070, STEEL, 24, .004), "steel"))
        if d == 2:
            continue
        m.join(plain(xcyl(x+s*.011, x+s*.020, dy, dz, .030, STEEL, 16, .004), "red"))
        # rail, its rise to the drum, rollers
        X = sorted((s*.060, s*.080))
        m.join(plain(prism([(-.765, .034), (-.10, .034), (-.06, .060), (-.10, .082), (-.74, .082)], *X, DARK), "steel"))
        X = sorted((s*.168, s*.180))
        m.join(plain(prism([(-.16, .045), (-.10, .034), (.135, .215), (.12, .262), (.085, .262), (-.16, .085)], *X, DARK), "dark"))
        m.join(plain(rod((s*.07, -.13, .062), (s*.175, -.13, .062), .012, STEEL, 10), "steel"))
        for y, z, r in ((-.27, .077, .045), (-.43, .077, .045), (-.33, .286, .030)):
            m.join(plain(xcyl(s*.105, s*.150, y, z, r, DARK, 20, .006), "rubber"))
            m.join(plain(xcyl(s*.148, s*.156, y, z, r*.5, DARK, 14, .002), "red"))
        m.join(plain(span(*sorted((s*.082, s*.100)), -.345, -.315, .060, .300, DARK, .004), "dark"))
    if d < 2:
        for y, z in ((-.27, .077), (-.43, .077), (-.33, .286)):
            m.join(plain(rod((-.11, y, z), (.11, y, z), .009, STEEL, 8), "steel"))
    return m


def idler():
    """Rear belt wheel, hub at 0, axle along X: open spokes, so that it can be seen to roll."""
    d = detail()
    r = R-BELT_T-.001
    if d == 2:
        return xcyl(-.03, .03, 0, 0, r, RUBBER, 24)
    m = Mesh()
    rim = [(r-.022, -.028), (r-.003, -.030), (r, -.026), (r, .026), (r-.003, .030), (r-.022, .028), (r-.026, 0), (r-.022, -.028)]
    m.join(P.lathe(rim, [RUBBER]*5+[ALU]*2, 32))
    for k in range(5):
        m.join(box(.040, r-.046, .026, ALU, (0, (r-.010)/2, 0), .006).turned("z", 72*k))
    m.join(P.cyl(.030, .060, STEEL, 18, bevel=.005).at(z=-.030))
    m.join(P.cyl(.016, .070, RED, 12, bevel=.003).at(z=-.035))
    return m.turned("y", 90)


# ---------------------------------------------------------------- suspension
def coil(r, wire, y0, y1, turns, mat):
    """A spring round the Y axis."""
    if not fine():
        return ycyl(y0, y1, 0, 0, r, mat, 8)
    k = 10
    n = int(turns*k)
    pts = [(r*math.cos(2*math.pi*i/k), y0+(y1-y0)*i/n, r*math.sin(2*math.pi*i/k)) for i in range(n+1)]
    return P.tube(pts, wire, mat, 5)


def arm_front(s):
    """Wishbone for the ski on side s, about its hinge. World axes."""
    px, py, pz = s*PIVOT_F[0], PIVOT_F[1], PIVOT_F[2]
    hx = s*HX
    m = Mesh()
    d = detail()
    knee = (s*(HX-.115), py, R+.014)
    if d == 2:
        for k in (-1, 1):
            m.join(rod((px, py+k*.13, pz), (hx, py, R), .016, DARK))
        return m.join(P.cyl(.042, .14, BLACK, 24).at(hx, py, R-.055))
    for k in (-1, 1):
        m.join(tube([(px, py+k*.135, pz), (s*.27, py+k*.072, pz-.030), (knee[0], py+k*.010, knee[2])], .0145, WHITE2, 10, .05))
        m.join(ycyl(py+k*.135-.018, py+k*.135+.018, px, pz, .023, DARK, 14))
    m.join(rod((s*.262, py-.075, pz-.028), (s*.262, py+.075, pz-.028), .010, WHITE2, 8))
    m.join(rod((knee[0]-s*.02, py, knee[2]+.002), (hx, py, R+.004), .020, WHITE2, 12))                         # neck
    m.join(ycyl(py-.115, py+.115, px, pz, .014, STEEL, 12))
    m.join(coil(.027, .0062, -.105, .105, 9, RED).at(px, py, pz))
    # steering motor: a drum on the axis that the ski turns about
    m.join(P.cyl(.041, .125, BLACK, 22, bevel=.008).at(hx, py, R-.050))
    m.join(P.cyl(.044, .014, ALU, 22, bevel=.003).at(hx, py, R+.048))
    m.join(P.cyl(.026, .012, YELLOW, 16, bevel=.003).at(hx, py, R+.074))
    if fine():
        m.join(tube([(px, py-.02, pz+.034), (s*.22, py-.02, pz+.030), (s*.34, py-.012, R+.060), (hx-s*.036, py-.006, R+.055)], .0065, RED, 8, .05))
        m.join(box(.020, .030, .022, BLACK, (hx-s*.046, py-.006, R+.055), .003))
        for k in range(6):
            a = math.radians(60*k+30)
            m.join(P.cyl(.004, .004, STEEL, 6).at(hx+.035*math.cos(a), py+.035*math.sin(a), R+.073))
    return m


def arm_back(s):
    """Carries the idler on side s from a hinge on the other side of the tunnel. World axes."""
    px, py, pz = -s*PIVOT_B[0], PIVOT_B[1], PIVOT_B[2]
    bow = .024*s                                                                 # one passes over the other
    d = detail()
    line = [(px, py, pz), (px*.55, -.68, pz-.006+bow*.9), (0, -.745, .185+bow), (s*.062, -.83, R+bow*.6), (s*.066, -HY, R)]
    if d == 2:
        return rod(line[0], line[-1], .018, DARK)
    m = tube(line, .016, WHITE2, 10, .06)
    m.join(xcyl(s*.040, s*.172, -HY, R, .0135, STEEL, 12, .003))
    m.join(xcyl(s*.040, s*.092, -HY, R, .026, DARK, 16, .004))
    m.join(ycyl(py-.085, py+.085, px, pz, .013, STEEL, 12))
    m.join(ycyl(py-.022, py+.022, px, pz, .024, DARK, 14))
    for a, b in ((-.080, -.024), (.024, .080)):
        m.join(coil(.025, .006, a, b, 3, RED).at(px, py, pz))
    return m


def sections(rings, mats_, caps):
    """Joins rings of (x, z) at each y into a skin. mats_: one name per side of the ring."""
    n = len(rings[0][1])
    m = Mesh()
    for y, r in rings:
        m.v += [(float(x), float(y), float(z)) for x, z in r]
    for i in range(len(rings)-1):
        for k in range(n):
            j = (k+1) % n
            m.f.append(((i*n+k, (i+1)*n+k, (i+1)*n+j, i*n+j), mats_[k], True, None))
    e = (len(rings)-1)*n
    m.f += [(tuple(range(n)), caps, False, None), (tuple(range(e, e+n))[::-1], caps, False, None)]
    return m


def ski(s):
    """Right or left ski about its hub. It turns about the upright line through the hub."""
    d = detail()
    m = Mesh()
    st = [(-.430, .012, .050), (-.415, .006, .072), (-.37, 0, .082), (-.20, 0, .085), (.10, 0, .085), (.25, 0, .085), (.33, .012, .084), (.375, .029, .082), (.415, .052, .077),
          (.450, .083, .068), (.475, .118, .055), (.488, .150, .036)]
    if d == 2:
        st = [st[i] for i in (0, 3, 5, 9, 11)]
    rings = []
    for y, z, w in st:
        t = min(1, w/.07)
        rings.append((y, [(w, z-R+.003), (w, z-R+.016), (w-.010*t, z-R+.026), (w-.022*t, z-R+.016), (.022*t, z-R+.016), (.014*t, z-R+.027),
                          (-.014*t, z-R+.027), (-.022*t, z-R+.016), (-w+.022*t, z-R+.016), (-w+.010*t, z-R+.026), (-w, z-R+.016), (-w, z-R+.003), (-w*.3, z-R), (w*.3, z-R)]))
    if d == 2:
        rings = [(y, [r[0], r[2], r[9], r[11]]) for y, r in rings]
        m.join(sections(rings, [WHITE]*3+[BLACK], WHITE))
        return m.join(box(.07, .11, .12, DARK, (0, 0, -.09)))
    top = [RED]+[WHITE]*9+[RED]+[BLACK]*3
    m.join(sections(rings, top, WHITE))
    for a, b in ((-.20, .22),):                                                       # steel runner let into the underside
        m.join(span(-.006, .006, a, b, -R+.0002, -R+.004, STEEL, 0))
    # foot: base plate, two cheeks before and behind the steering drum, the pin through them
    m.join(box(.105, .230, .008, ALU, (0, 0, -R+.030), .002))
    for k in (-1, 1):
        y = k*.062
        cheek = [(-.046, -R+.032), (.046, -R+.032), (.024, .010), (.013, .022), (-.013, .022), (-.024, .010)]
        m.join(P.slab(cheek, -y-.005, -y+.005, ALU).moved(np.array([[1, 0, 0, 0], [0, 0, -1, 0], [0, 1, 0, 0], [0, 0, 0, 1.0]])))
        m.join(ycyl(y+k*.004, y+k*.014, 0, 0, .014, STEEL, 6, 0))
        m.join(span(-.030, .030, *sorted((y+k*.006, y+k*.050)), -R+.033, -R+.056, RUBBER, .008))     # rubber block
        for x in (-.040, .040):
            m.join(P.cyl(.007, .006, STEEL, 6).at(x, k*.098, -R+.034))
    m.join(ycyl(-.060, .060, 0, 0, .010, STEEL, 10))
    # loop to pull it out of the snow by
    m.join(tube([(-.045, .438, .072-R+.022), (-.040, .455, .190-R), (.040, .455, .190-R), (.045, .438, .072-R+.022)], .0065, ORANGE, 8, .025))
    if fine():
        for k in (-1, 1):                                                             # where boots and ice have worn it
            m.join(box(.012, .075, .0006, CHIP, (k*.048, -.335+.04*k, -R+.0166), 0))
            m.join(box(.016, .030, .0006, SALT, (k*.052, .20-.03*k, -R+.0166), 0))
        m.join(text("VOLT", .030, BLACK, (0, 0, 0), "-y").turned("x", -90).turned("z", 90*s).at(.039*s, -.19, -R+.0168))
    return m


# ---------------------------------------------------------------- the body
def gusset(y):
    """Triangle from the tunnel's right side to the underside of the running board."""
    v = [(x, y+a, z) for a in (-.005, .005) for x, z in ((.234, .323), (.234, .272), (.440, .323))]
    return Mesh().add(v, [(0, 1, 2), (5, 4, 3), (1, 4, 5, 2), (2, 5, 3, 0), (0, 3, 4, 1)], ALU)


def frame():
    """Tunnel, running boards, bulkhead, bumpers."""
    m = Mesh()
    d = detail()
    bv = .004
    m.join(span(-.222, .222, -1.20, .27, ROOF, ROOF+.014, WEAVE, 0))
    for s in (-1, 1):
        X = lambda a, b: sorted((s*a, s*b))
        m.join(prism([(-1.20, .375), (-1.02, .322), (.27, .322), (.27, ROOF+.014), (-1.20, ROOF+.014)], *X(.222, .235), WEAVE))
        # running board
        if d == 2:
            m.join(span(*X(.235, .455), -1.05, .48, .318, FLOOR, DARK, 0))
            continue
        m.join(span(*X(.235, .445), -1.03, .40, .322, .336, WEAVE, 0))
        m.join(tube([(s*.235, -1.05, .330), (s*.435, -1.05, .330), (s*.452, -.98, .330), (s*.452, .38, .330), (s*.440, .47, .395), (s*.405, .500, .430)], .011, ALU, 8, .05))
        m.join(prism([(.39, .322), (.52, .425), (.512, .437), (.385, .336)], *X(.245, .440), WEAVE))                 # toe ramp
        for y0, y1 in ((-.04, .36), (-.66, -.24)):                                                       # where the feet stand
            m.join(span(*X(.255, .435), y0, y1, .335, .340, RUBBER, 0))
            for y in np.arange(y0+.02, y1-.01, .045 if d == 0 else .2):
                m.join(span(*X(.265, .425), y-.006, y+.006, .339, FLOOR, ALU if int(round((y-y0)/.045)) % 3 == 0 else RUBBER, 0))
        for y in (-.98, -.80, -.14, .33):                                                                # gussets to the tunnel
            m.join(gusset(y) if s > 0 else gusset(y).mirrored())
        for y in (PIVOT_B[1]-.100, PIVOT_B[1]+.100):                                                     # ears for the belt arms' hinges
            m.join(span(*X(.240, .303), y-.006, y+.006, PIVOT_B[2]+.012, .330, ALU, .002))
            m.join(ycyl(y-.006, y+.006, s*PIVOT_B[0], PIVOT_B[2], .028, ALU, 16, .002))
            m.join(ycyl(*sorted((y+.005*np.sign(y-PIVOT_B[1]), y+.013*np.sign(y-PIVOT_B[1]))), s*PIVOT_B[0], PIVOT_B[2], .012, STEEL, 6, 0))
        # passenger's heel stop
        m.join(tube([(s*.25, -1.02, .335), (s*.25, -1.00, .410), (s*.435, -1.00, .410), (s*.435, -1.02, .335)], .009, ALU, 8, .03))
    # tunnel's front wall, belly, and the bulkhead that the skis hang on
    m.join(prism([(.255, .322), (.27, .322), (.30, .30), (.70, .215), (.70, .50), (.255, .489)], -.150, .150, WEAVE))
    m.join(span(-.222, .222, .255, .272, .325, .480, WEAVE, 0))
    m.join(prism([(.70, .205), (1.045, .205), (1.10, .26), (1.16, .47), (.70, .50)], -.112, .112, DARK))
    if d == 2:
        m.join(span(-.19, .19, -1.24, -1.20, .15, .48, RUBBER))
        return m
    for s in (-1, 1):
        for k in (-1, 1):
            y = PIVOT_F[1]+k*.163
            m.join(span(*sorted((s*.108, s*PIVOT_F[0]+s*.020)), y-.007, y+.007, PIVOT_F[2]-.022, PIVOT_F[2]+.060, ALU, .003))
            m.join(ycyl(*sorted((y+k*.006, y+k*.014)), s*PIVOT_F[0], PIVOT_F[2], .012, STEEL, 6, 0))
    m.join(span(-.085, .085, .76, 1.00, .198, .206, ALU, .002))                                             # skid plate
    # front bumper
    m.join(tube([(-.095, 1.10, .395), (-.120, 1.30, .400), (-.085, 1.425, .425), (.085, 1.425, .425), (.120, 1.30, .400), (.095, 1.10, .395)], .0135, ALU, 10, .06))
    for s in (-1, 1):
        m.join(rod((s*.085, 1.425, .425), (s*.060, 1.335, .520), .010, ALU, 8))
    m.join(span(-.050, .050, 1.409, 1.441, .408, .442, RED, .006))                                          # tow strap round it
    # rear bumper, flap
    m.join(tube([(-.205, -1.10, .455), (-.205, -1.30, .462), (-.150, -1.385, .470), (.150, -1.385, .470), (.205, -1.30, .462), (.205, -1.10, .455)], .0135, ALU, 10, .06))
    for s in (-1, 1):
        m.join(rod((s*.07, -1.385, .470), (s*.060, -1.285, .615), .010, ALU, 8))
    m.join(prism([(-1.212, .485), (-1.275, .150), (-1.267, .148), (-1.200, .485)], -.192, .192, RUBBER))
    m.join(span(-.200, .200, -1.222, -1.196, .440, .490, ALU, .004))
    if fine():
        for x in (-.16, -.055, .055, .16):
            m.join(ycyl(-1.228, -1.220, x, .465, .008, DARK, 6, 0))
        m.join(text(NUMBER, .085, WHITE2, (0, 0, 0), "-y").turned("x", -10.6).at(0, -1.2510, .285))
        for s in (-1, 1):
            for y in np.arange(-1.10, .26, .15):
                if abs(y+.6) > .14:
                    m.join(P.cyl(.006, .004, STEEL, 6).turned("y", 90*s).at(s*.234, y, .462))
    return m


FINS = (.765, 1.015)


def nose():
    m = Mesh()
    d = detail()
    def skin(y, a):
        if FINS[0] < y < FINS[1]:
            return DARK
        return BLACK if y > 1.335 else YELLOW if 1.300 < y < 1.335 else WHITE
    m.join(NOSE.mesh(skin, 32, .045, caps=(BLACK, BLACK), lines=(*FINS, 1.300, 1.335)))
    n = (11, 5, 0)[d]
    for i in range(n):                                                          # fins round the battery; the hottest are tinted
        y = np.linspace(FINS[0]+.016, FINS[1]-.016, n)[i]
        m.join(NOSE.hoop(y, .007 if d == 0 else .02, .011, (VIOLET, BRONZE, COPPER)[i] if i < 3 and d == 0 else FIN, 32))
    if d == 2:
        for s in (-1, 1):
            m.join(span(*sorted((s*.16, s*.25)), .62, .90, .50, .56, BLACK, 0))
            m.join(PODS[s].mesh(WHITE, caps=(BLACK, BLACK)))
        return m
    for y in (*FINS,):
        m.join(NOSE.hoop(y, .012, .006, BLACK, 32))
    for s in (-1, 1):
        # pylon, pod with its inverter, foot guard at its back
        m.join(prism([(.56, .475), (.97, .495), (.88, .565), (.60, .575)], *sorted((s*.165, s*.235)), WEAVE))
        pod = PODS[s]
        m.join(pod.mesh(lambda y, a: BLACK if y < .515 else WHITE, 28, .05, caps=(RUBBER, BLACK), lines=(.515,)))
        m.join(pod.hoop(1.028, .020, .004, BLACK, 24))
        m.join(ycyl(1.030, 1.043, s*POD_X, LAMP_Z, .066, BLACK, 24, .003))
        m.join(P.lathe([(.049, 0), (.060, 0), (.058, .010), (.052, .010), (.049, 0)], ALU, 26).turned("x", -90).at(s*POD_X, 1.042, LAMP_Z))
        far = .0012 if fine() else .004
        m.join(pod.print(K.letters(NUMBER, .125, BLACK), s, .610, .525, far, .032 if fine() else .08))
        m.join(pod.strip(.716, .914, *((-22, -14) if s > 0 else (194, 202)), RED, far, .04 if fine() else .1, 1))
        if fine():
            m.join(pod.hoop(.700, .0025, .0009, DARK, 28)).join(pod.hoop(.930, .0025, .0009, DARK, 28))         # seams
            # lid of another bike on the left, and the number on both
            a = (30, 150)
            m.join(pod.strip(.712, .918, *a, PATCH if s < 0 else WHITE2, .0025, .04))
            for y in (.730, .900):
                for q in (52, 128):
                    x, _, z = pod.ring(y, 2, .002, (q, q+1))[0]
                    m.join(P.cyl(.006, .004, STEEL, 6).at(x, y, z))
            m.join(pod.print(K.letters("HALLORAN", .021, BLACK), s, .812, .585)).join(pod.print(K.letters("VOLT", .034, RED), s, .812, .535))
            for y, z, w in ((.956, .60, .004), (.985, .565, .006), (.972, .47, .003), (.950, .48, .002), (.990, .535, .003)):       # chips where ice flies up
                m.join(pod.print(chip(w, y*900), s, y, z, .0012))
            m.join(NOSE.print(K.letters("WISP", .040, BLACK), s, 1.155, .625))
            m.join(NOSE.print(K.letters("HALLORAN VOLT", .020, BLACK), s, .638, .855))
            m.join(NOSE.strip(.560, FINS[0]-.012, *((20, 24) if s > 0 else (156, 160)), RED, .0015, .04, 1))
            for y, z, w in ((1.245, .645, .004), (1.265, .56, .006), (1.215, .50, .004), (1.28, .60, .003), (1.10, .48, .003), (1.255, .535, .002), (1.235, .665, .002)):
                m.join(NOSE.print(chip(w, y*700+s), s, y, z, .0012))
            for q in (40, 140):
                for y in (1.045, 1.270):
                    x, _, z = NOSE.ring(y, 2, .0, (q, q+1))[0]
                    m.join(P.lathe([(.0075, -.002), (.006, .003), (0, .0035)], STEEL, 8).turned("y", q-90 and (90-q)).at(x, y, z))
    if fine():
        # number on top, read from in front; the charge flap at the back on the left
        top = K.letters(NUMBER, .100, BLACK)
        q = Mesh()
        q.f = top.f
        q.v = [(-x, 1.145-y, NOSE.top(1.145-y, -x)+.003) for x, y, _ in top.v]
        m.join(q)
        m.join(NOSE.strip(.580, .665, 98, 126, WHITE2, .003, .04)).join(NOSE.strip(.587, .595, 101, 123, RED, .0042, .04))
    return m


def chip(w, seed):
    """A flake of lost paint."""
    r = np.random.default_rng(int(abs(seed)))
    n = 6
    a = np.linspace(0, 2*math.pi, n, endpoint=False)
    k = w*r.uniform(.45, 1, n)
    return Mesh().add([(.7*q*math.cos(t)*1.9, .7*q*math.sin(t), 0) for q, t in zip(k, a)], [tuple(range(n))], CHIP)


def scratch(long, wide):
    return Mesh().add([(-long/2, 0, 0), (-long*.1, -wide/2, 0), (long/2, 0, 0), (-long*.2, wide/2, 0)], [(0, 1, 2, 3)], CHIP)


def spine():
    """What one sits on, the tail, cables, grab rails."""
    m = Mesh()
    d = detail()
    m.join(SPINE.mesh(lambda y, a: WEAVE if a > 190 and a < 350 else WHITE, 28, .07, caps=(BLACK, BLACK)))
    m.join(CUSHION.mesh(SADDLE, 24, .05, caps=(SADDLE, SADDLE)))
    for s in (-1, 1):                                                           # the second rider's rails
        if d == 2:
            m.join(rod((s*.110, -.72, .700), (s*.215, -1.08, .900), .014, ORANGE))      # let into the flank
            continue
        m.join(tube([(s*.120, -.735, .700), (s*.205, -.745, .745), (s*.218, -.770, .868), (s*.218, -1.060, .905), (s*.150, -1.150, .900), (0, -1.158, .900)], .0125, ORANGE, 10, .05))
        m.join(tube([(s*.150, -1.150, .900), (s*.110, -1.165, .850), (s*.075, -1.160, .755)], .0105, ORANGE, 8, .03))
        m.join(rod((s*.218, -.835, .8763), (s*.218, -.985, .8955), .0158, RUBBER, 12))
        m.join(box(.016, .050, .050, ALU, (s*.137, -.737, .705), .004))
    if d == 2:
        return m
    m.join(span(-.065, .065, -1.14, -.96, ROOF+.010, .565, BLACK, .006))              # the tail's foot on the tunnel
    # tail: black face with the lamp's surround
    m.join(span(-.072, .072, -1.332, -1.318, .640, .712, BLACK, .004))
    for s in (-1, 1):
        q = lambda a, b: (a, b) if s > 0 else (180-b, 180-a)
        m.join(SPINE.strip(-.96, .36, *q(-7, -3), RED, .0015 if fine() else .005, .06 if fine() else .15, 1))
        m.join(SPINE.print(K.letters(NUMBER, .095, BLACK), s, -1.070, .668, .0012 if fine() else .005, .032 if fine() else .08))
        if d:
            continue
        m.join(SPINE.print(K.letters("HALLORAN VOLT", .026, BLACK), s, .170, .650))
        # cushion: piping and quilting
        m.join(CUSHION.strip(-1.00, .34, *q(27, 32), DEEP, .0015, .05, 1))
        # boot scuffs on the flank
        for y, z, long, lean in ((-.12, .640, .07, 20), (-.17, .655, .05, 35), (-.09, .665, .035, 8), (-.57, .665, .08, 15), (-.60, .690, .05, 28), (-.50, .68, .03, 5)):
            m.join(SPINE.print(scratch(long, .0022).turned("z", lean*s), s, y, z, .0010))
        # the red cable: battery to the motor, along both flanks
        m.join(tube([(s*.158, .560, .520), (s*.158, .420, .516), (s*.150, .260, .505), (s*.150, -.020, .505), (s*.170, -.090, .506), (s*.190, -.110, .480)], .0125, RED, 10, .06))
        for y in (.36, .20, .05):
            m.join(box(.036, .016, .008, ALU, (s*.150, y, ROOF+.017), 0)).join(P.lathe([(.0127, -.007), (.0155, -.007), (.0155, .007), (.0127, .007)], ALU, 12).turned("x", 90)
                   .at(s*(.150+(.0045 if y > .3 else 0)), y, .505+(.007 if y > .3 else 0)))
        m.join(P.cyl(.022, .016, BLACK, 16, bevel=.003).at(s*.190, -.110, ROOF+.012))
        m.join(ycyl(.545, .575, s*.158, .520, .020, BLACK, 14))
    if d:
        return m
    for y in (.20, .06, -.10, -.26, -.58, -.74, -.90):
        m.join(CUSHION.strip(y-.0025, y+.0025, 32, 148, BLACK, .0012, .01, 10))
    m.join(CUSHION.strip(-.425, -.395, 8, 172, RUBBER, .003, .03, 14))            # strap to hold between the two
    m.join(box(.040, .036, .006, ALU, (0, -.41, CUSHION.top(-.41)+.005), .002))
    # kill cord's socket and the key, ahead of the saddle
    z = SPINE.top(.44)
    m.join(P.cyl(.020, .010, BLACK, 16, bevel=.002).at(.045, .44, z-.006)).join(P.cyl(.012, .018, RED, 12, bevel=.002).at(.045, .44, z-.002))
    m.join(P.cyl(.018, .008, ALU, 16, bevel=.002).at(-.045, .44, z-.006)).join(box(.005, .022, .020, YELLOW, (-.045, .44, z+.008), 0))
    return m


SCREEN_C, SCREEN_LEAN, SCREEN_W, SCREEN_H = (0, .655, 1.100), 32, .150, .094
SHIELD = ((.845, .865), (.690, 1.255))                                            # foot and head of the wind screen, (y, z)


def shield_point(t, x):
    (y0, z0), (y1, z1) = SHIELD
    return np.array((x, y0+(y1-y0)*t-1.6*x*x, z0+(z1-z0)*t-.25*x*x*(1-t)))


def cowl():
    """Wind screen and its frame, the bar lamp's housing, the steering head, the dash screen's housing."""
    m = Mesh()
    d = detail()
    w = lambda t: .165-.015*t
    cols, rows = ((8, 5), (4, 2), (2, 1))[d]
    grid = [shield_point(t, x*w(t)) for t in np.linspace(.02, .97, rows+1) for x in np.linspace(-1, 1, cols+1)]
    f = [(i*(cols+1)+k, i*(cols+1)+k+1, (i+1)*(cols+1)+k+1, (i+1)*(cols+1)+k) for i in range(rows) for k in range(cols)]
    m.add(grid, f, "glassclear", smooth=True)
    for s in (-1, 1):
        line = [shield_point(t, s*w(t)) for t in ((-.06, .5, .99) if d == 2 else np.linspace(-.06, .99, 6))]
        m.join(tube(line, .009, BLACK, 8))
    top = [shield_point(.99, x*w(1)) for x in ((-1, 0, 1) if d else np.linspace(-1, 1, 7))]
    m.join(tube(top, .009, BLACK, 8))
    c = shield_point(1, 0)
    m.join(span(-.105, .105, c[1]-.030, c[1]+.014, c[2]+.006, c[2]+.056, BLACK, .008))            # bar lamp
    if d == 2:
        return m
    for s in (-1, 1):
        m.join(rod((s*.07, c[1]-.006, c[2]-.006), (s*.07, c[1]-.006, c[2]+.012), .010, ALU, 8))
        p = shield_point(.05, s*w(0))
        m.join(box(.022, .050, .022, ALU, (p[0], p[1]-.004, NOSE.top(p[1]-.004, p[0])), .004))
    m.join(tube([tuple(shield_point(.012, x*w(0))+(0, 0, -.004)) for x in np.linspace(-1, 1, 7)], .007, RUBBER, 6))
    # steering head
    a = np.array((0, -math.sin(math.radians(TILT)), math.cos(math.radians(TILT))))
    p = np.array(BARS)
    m.join(rod(p-a*.20, p-a*.030, .026, DARK, 16))
    m.join(rod(p-a*.055, p-a*.022, .034, ALU, 18))
    # dash screen on a stalk
    cz, up, n = screen_frame()
    fr = np.eye(4)
    fr[:3, 0], fr[:3, 1], fr[:3, 2], fr[:3, 3] = (1, 0, 0), -n, up, cz-n*.0135
    m.join(box(SCREEN_W+.026, .025, SCREEN_H+.026, BLACK, (0, 0, 0), .006), fr)
    m.join(tube([tuple(cz-n*.02), (0, .712, 1.03), (0, .715, .88)], .014, DARK, 10, .04))
    if fine():
        m.join(box(.150, .030, .008, BLACK, (0, -.016, SCREEN_H/2+.016), .002), fr)                 # shade over it
        for x in (-.03, 0, .03):
            m.join(P.cyl(.005, .004, YELLOW if x else RED, 10).turned("x", 90).at(x, -.0125, -SCREEN_H/2-.0068), fr)
        # wires of the bar lamp down the frame
        m.join(tube([tuple(shield_point(t, .150)+(-.004, -.012, 0)) for t in (.99, .6, .3, .02)], .004, RED, 6))
        m.join(tube([tuple(p-a*.05+(0.03, .01, 0)), (.060, .60, .96), (.055, .66, .90)], .006, RED, 8, .04))
        m.join(tube([tuple(p-a*.05+(-.03, .01, 0)), (-.060, .60, .96), (-.055, .66, .90)], .006, BLACK, 8, .04))
    return m


# ---------------------------------------------------------------- separate parts
def handlebars():
    """Own axes: turns about Z, tipped back after export."""
    m = Mesh()
    d = detail()
    (ex, ey, ez), (qx, qy, qz) = GRIP_END, GRIP_BEND
    if d == 2:
        for s in (-1, 1):
            m.join(rod((0, 0, .03), (s*ex, ey, ez), .016, BLACK))
        return m
    m.join(tube([(-ex, ey, ez), (-qx, qy, qz), (-.075, .006, .034), (.075, .006, .034), (qx, qy, qz), (ex, ey, ez)],
                .0112, ALU, 10, .06))
    m.join(P.cyl(.021, .060, DARK, 16, bevel=.003).at(z=-.040))
    m.join(box(.090, .046, .030, ALU, (0, .006, .030), .006))
    if fine():
        for x in (-.032, .032):
            for y in (-.010, .022):
                m.join(P.cyl(.0045, .005, DARK, 6).at(x, y, .045))
        m.join(box(.120, .040, .034, RED, (0, .002, .062), .012))       # pad over the clamp
        m.join(text("VOLT", .014, WHITE, (0, 0, 0), "-y").turned("x", -90).at(0, .002, .0794))
    for s in (-1, 1):
        e = np.array((s*ex, ey, ez))
        q = np.array((s*qx, qy, qz))
        u = (q-e)/np.linalg.norm(q-e)                                                # inwards
        m.join(rod(e-u*.002, e+u*.128, .0165, RUBBER, 16))
        for k in (0, .128):
            m.join(rod(e+u*(k-.004), e+u*(k+.004), .0205, BLACK, 16))
        m.join(rod(e-u*.010, e-u*.001, .014, RED if s < 0 else ALU, 12))
        pod = e+u*.158
        m.join(box(.042, .040, .036, BLACK, tuple(pod), .006))                       # switches
        m.join(rod(pod+(0, .020, .002), pod+(0, .034, .002), .011, DARK, 10))
        m.join(tube([tuple(pod+(0, .032, .002)), tuple(pod+(s*.030, .056, -.002)), tuple(e+u*.03+(0, .050, -.006))], .0055, ALU, 8, .025))      # brake lever
        if fine():
            m.join(P.cyl(.006, .006, RED if s > 0 else YELLOW, 12).at(pod[0], pod[1]-.006, pod[2]+.017))
            m.join(box(.016, .008, .005, WHITE2, (pod[0]+.0, pod[1]+.010, pod[2]+.019), 0))
            m.join(tube([tuple(pod+(-s*.018, .010, 0)), (s*.10, .035, .030), (s*.040, .030, .000), (s*.016, .012, -.030)], .004, BLACK, 6, .04))
            if s > 0:
                m.join(box(.014, .030, .010, RED, tuple(e+u*.136+(0, -.014, -.008)), .003))             # thumb lever: go
    return m


def screen_frame():
    a = math.radians(SCREEN_LEAN)
    return np.array(SCREEN_C, float), np.array((0, math.sin(a), math.cos(a))), np.array((0, -math.cos(a), math.sin(a)))


def screen():
    c, up, _ = screen_frame()
    right = np.array((1.0, 0, 0))
    return Mesh().add([c+right*a*SCREEN_W/2+up*b*SCREEN_H/2 for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1))], [(0, 1, 2, 3)], "screen")


def lamp_head():
    m = Mesh()
    for s in (-1, 1):
        m.join(P.lathe([(.050, 0), (.040, .005), (0, .009)], "light", (24, 12, 6)[detail()]).turned("x", -90).at(s*POD_X, 1.044, LAMP_Z))
    return m


def lamp_bar():
    c = shield_point(1, 0)
    m = Mesh()
    for x in (-.066, 0, .066):
        m.join(span(x-.029, x+.029, c[1]+.014, c[1]+.019, c[2]+.014, c[2]+.048, "light", 0))
    return m


def lamp_tail():
    return span(-.060, .060, -1.338, -1.331, .655, .697, "lightred", .002)


# ---------------------------------------------------------------- assembly and export
def pivot(k):
    sx, sy = CORNERS[k]
    return (sx*PIVOT_F[0], *PIVOT_F[1:]) if sy > 0 else (-sx*PIVOT_B[0], *PIVOT_B[1:])


def hub(k):
    sx, sy = CORNERS[k]
    return (sx*(HX if sy > 0 else BX), sy*HY, R)


def turn(k, rise):
    """How far the arm turns about the game's +Z, radians, to lift its wheel by `rise`."""
    (px, _, pz), (hx, _, hz) = pivot(k), hub(k)
    dx, dz = hx-px, hz-pz
    lo, hi = -1.0, 1.0
    f = lambda a: math.copysign(1, dx)*(dx*math.sin(a)+dz*(math.cos(a)-1)-rise)
    for _ in range(60):
        mid = (lo+hi)/2
        lo, hi = (mid, hi) if f(mid) < 0 else (lo, mid)
    return round(lo, 4)


def parts():
    body = Mesh()
    for f in (frame, nose, spine, cowl):
        body.join(f())
    out = [("body", (0, 0, 0), body)]
    for k, (sx, sy) in CORNERS.items():
        out.append(("wheel_"+k, hub(k), ski(sx) if sy > 0 else idler()))
    for k, (sx, sy) in CORNERS.items():
        out.append(("arm_"+k, pivot(k), (arm_front if sy > 0 else arm_back)(sx).at(*np.negative(pivot(k)))))
    out.append(("belt", (0, -HY, R), belt().at(0, HY, -R)))
    out.append(("steering_wheel", BARS, handlebars()))
    for name, f in (("lamp_head", lamp_head), ("lamp_bar", lamp_bar), ("lamp_tail", lamp_tail), ("screen", screen)):
        mesh = f()
        a, b = mesh.bounds()
        c = tuple(np.round((a+b)/2, 4))
        out.append((name, c, mesh.at(*np.negative(c))))
    return out


def info():
    a = math.radians(TILT)
    ax = np.array((0, -math.sin(a), math.cos(a)))
    def grip(s):
        x, y, z = GRIP_END+(GRIP_BEND-GRIP_END)/np.linalg.norm(GRIP_BEND-GRIP_END)*.064
        x *= s
        return g(np.array(BARS)+(x, y*math.cos(a)-z*math.sin(a), y*math.sin(a)+z*math.cos(a)))
    c = shield_point(1, 0)
    def solid(x0, x1, y0, y1, z0, z1):
        return {"pos": g(((x0+x1)/2, (y0+y1)/2, (z0+z1)/2)), "half": [round((x1-x0)/2, 3), round((z1-z0)/2, 3), round((y1-y0)/2, 3)]}
    knees = lambda y: round(max(CUSHION.at(q)[0] for q in np.linspace(y, y+.40, 9) if q < .375), 3)
    return {
        "name": "Wisp", "maker": "Halloran Volt",
        "seats": [{"name": n, "pos": g((0, y, z)), "faces": [0, 0, -1], "floor": FLOOR, "astride": True, "knees": knees(y)} for n, (y, z) in HIPS.items()],
        "wheels": [{"name": "wheel_"+k, "hub": g(hub(k)), "radius": R, "width": SKI_W if sy > 0 else .10, "steers": sy > 0, "rolls": sy < 0}
                   for k, (sx, sy) in CORNERS.items()],
        "belt": {"node": "belt", "v_per_metre": round(-TILES/LOOP, 4)},
        "steering": {"kind": "bars", "pos": g(BARS), "axis": g(ax), "node": "steering_wheel", "local_axis": [0, 1, 0]},
        "hands": [grip(-1), grip(1)],
        "lamps": [{"name": "head_"+k, "pos": g((s*POD_X, 1.055, LAMP_Z)), "dir": [0, 0, -1], "kind": "head"} for k, s in (("l", -1), ("r", 1))]
        + [{"name": "bar", "pos": g((0, c[1]+.022, c[2]+.031)), "dir": g(np.array((0, 1, -.12))/math.hypot(1, .12)), "kind": "bar"},
           {"name": "tail", "pos": g((0, -1.340, .676)), "dir": [0, 0, 1], "kind": "tail"}],
        "crates": [],
        "solids": [
            solid(-.235, .235, -1.24, .50, .32, .50),                           # tunnel
            solid(-.455, .455, -1.06, .50, .318, .346),                         # running boards
            solid(-.165, .165, -1.33, .50, .50, .88),                           # saddle and tail
            solid(-.195, .195, .49, 1.42, .32, .92),                            # nose
            solid(-.412, .412, .49, 1.05, .375, .68),                           # pods
            solid(-.185, .185, .60, .86, .88, 1.31),                            # wind screen
            solid(-.40, .40, .36, .53, .98, 1.06),                              # handlebars
            solid(-.215, .215, -1.16, -.74, .84, .915),                         # grab rails
        ],
        "steer_max_deg": STEER,
        "suspension": {"up": TRAVEL_UP, "down": TRAVEL_DOWN,
                       "arms": [{"name": "arm_"+k, "pivot": g(pivot(k)), "wheel": "wheel_"+k, "turn_up": turn(k, TRAVEL_UP), "turn_down": turn(k, -TRAVEL_DOWN)}
                                for k in CORNERS]},
    }


def export(out):
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    half = math.radians(TILT)/2
    lo, hi = np.full(3, 1e9), np.full(3, -1e9)
    for lod in (0, 1, 2):
        set_lod(lod)
        set_round(.8)
        ship = Ship("wisp", "Halloran Volt", length=2.8, ground=0)
        made = []
        for name, at, mesh in parts():
            p = ship.part(name, at)
            p.join(mesh)
            made.append(p)
            if lod == 0:
                a, b = (mesh.turned("x", TILT) if name == "steering_wheel" else mesh).bounds()
                lo, hi = np.minimum(lo, a+at), np.maximum(hi, b+at)
        bpy.ops.wm.read_factory_settings(use_empty=True)
        tmp = tempfile.mkdtemp()
        path = out / f"wisp_lod{lod}.glb"
        ship._write(bpy, made, str(path), tmp, False, lod)
        patch(path, {"steering_wheel": [round(math.sin(half), 6), 0, 0, round(math.cos(half), 6)]})
        shutil.rmtree(tmp, ignore_errors=True)
        print(f"lod{lod}: {sum(p.tris() for p in made)} triangles, {path.stat().st_size//1024} kB", {p.name: p.tris() for p in made})
    set_lod(0)
    data = info()
    a, b = g(lo), g(hi)
    data["bounds"] = {"min": [min(x, y) for x, y in zip(a, b)], "max": [max(x, y) for x, y in zip(a, b)]}
    rows = []
    for k, v in data.items():
        if isinstance(v, list) and v and isinstance(v[0], dict):
            rows.append(f' {json.dumps(k)}: [\n  '+",\n  ".join(json.dumps(i) for i in v)+"\n ]")
        else:
            rows.append(f" {json.dumps(k)}: {json.dumps(v)}")
    (out / "wisp.json").write_text("{\n"+",\n".join(rows)+"\n}\n")
    print("bounds", data["bounds"])


if __name__ == "__main__":
    i = sys.argv.index("--out")+1 if "--out" in sys.argv else 0
    export(sys.argv[i] if i else ROOT / "client/assets/vehicles/wisp")
