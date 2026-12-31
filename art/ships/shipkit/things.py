"""Small things that several ships carry: boots, coats, wall gauges, racks and clamps. Metres, Z up.

Props stand on z = 0 and face -Y. Wall fittings have their back on y = 0. Models shared with stations come through borrow.py.
"""
import math
import numpy as np
from .mesh import Mesh, fine, seg
from . import prims as P
from .mats import BLACK, DARK, RED, STEEL, WHITE, pal
from .soft import CHROME, _grid

PAPER, INK = pal("#E3DDCB", .85), pal("#2A2927", .7)


def shade(mat, k, rough=None):
    """A painted colour made lighter or darker."""
    _, c, r, m = mat.split(":")
    c = [min(255, max(0, int(int(c[i:i+2], 16)*k))) for i in (1, 3, 5)]
    return pal("#%02X%02X%02X" % tuple(c), float(r) if rough is None else rough, float(m))


# ---------------------------------------------------------------- clothing
def _boot(mat, seed, laces=True):
    """One left boot, toe to -Y, open at the top."""
    n = seg(20, 10)
    sole, lining, cap = pal("#1F1D1B", .9), pal("#4A3F33", .95), shade(mat, .72, .5)
    rows = [(0, -.158, .110, .044, sole), (.004, -.166, .118, .050, sole), (.021, -.169, .120, .052, sole), (.025, -.166, .118, .050, sole),
            (.026, -.160, .113, .046, mat), (.046, -.163, .115, .0475, mat), (.064, -.152, .114, .046, mat), (.080, -.122, .112, .043, mat),
            (.097, -.080, .110, .0405, mat), (.120, -.045, .108, .041, mat), (.150, -.027, .105, .042, mat), (.190, -.021, .104, .044, mat),
            (.236, -.023, .106, .047, mat), (.246, -.028, .111, .051, cap), (.262, -.029, .112, .052, cap), (.271, -.025, .108, .049, cap),
            (.268, -.018, .101, .043, lining), (.170, -.012, .096, .037, lining), (.110, -.012, .095, .036, lining)]
    g = np.random.default_rng(seed)
    lean, sag = g.uniform(-.05, .05), g.uniform(-.06, .03)
    def ring(z, toe, heel, hw):
        out = []
        for i in range(n):
            t = 2*math.pi*i/n
            s, c = math.sin(t), math.cos(t)
            y = (toe+heel)/2+(heel-toe)/2*math.copysign(abs(s)**.82, s)
            low = max(0, 1-z/.10)
            u = (y-toe)/(heel-toe)
            w = hw*(1-low*(.16*max(0, u-.45)+.10*max(0, .25-u)*4*.5))
            x = w*math.copysign(abs(c)**.8, c)
            if x > 0:
                x -= low*.010*math.exp(-((u-.62)/.16)**2)           # the arch, on the inner side
            x -= low*.006*max(0, .4-u)*2
            up = max(0, z-.10)
            out.append((x+lean*up, y+sag*up, z+(.010*math.cos(t*1)*0)))
        return out
    grid = [ring(*r[:4]) for r in rows]
    m = Mesh()
    v = [p for r in grid for p in r]
    for j in range(len(rows)-1):
        for i in range(n):
            k = (i+1) % n
            f = (j*n+i, j*n+k, (j+1)*n+k, (j+1)*n+i)
            y = sum(v[q][1] for q in f)/4
            c = cap if rows[j][4] == mat and rows[j+1][4] == mat and (y < -.112 or (y > .085 and rows[j][0] < .11)) else rows[j+1][4] if j else sole
            m.f.append((f, c, True, None))
    m.v = v
    m.f.append((tuple(range(n))[::-1], sole, False, None))
    e = (len(rows)-1)*n
    m.f.append((tuple(range(e, e+n)), lining, False, None))
    if fine() and laces:
        up = lambda z: max(0, z-.10)
        front = lambda z: float(np.interp(z, [r[0] for r in rows[5:14]], [r[1] for r in rows[5:14]]))
        zs = np.linspace(.090, .235, 6)
        tongue = [[(x+lean*up(z), front(z)-.0015-.004*(1-abs(x)/.013)+sag*up(z), z+.0025) for x in (-.013, 0, .013)] for z in np.linspace(.086, .258, 7)]
        m.join(_grid(tongue, shade(mat, .85)))
        for z in zs:
            y = front(z)+sag*up(z)
            m.join(P.tube([(x+lean*up(z), y-.003-.0075*(1-(x/.018)**2), z+.003*(1-(x/.018)**2)) for x in (-.018, -.008, .008, .018)], .0026, pal("#B9A884", .9), 5))
        m.join(P.tube([(lean*.15, .110+sag*.15, .238), (lean*.17, .124+sag*.17, .268), (lean*.17, .110+sag*.17, .276)], .004, cap, 5, .012))
    return m


def _limb(pts, radii, mat, n=12, flat=1.0, seed=0, fold=.06):
    """Soft tube of changing width along a path, creased across like a sleeve. Open at the end."""
    g = np.random.default_rng(seed)
    p = np.asarray(pts, float)
    run = np.r_[0, np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=1))]
    at = np.linspace(0, run[-1], 10 if fine() else 5)
    c = np.stack([np.interp(at, run, p[:, i]) for i in range(3)], 1)
    c[1:-1] = (c[:-2]+2*c[1:-1]+c[2:])/4
    r = np.interp(at, run, radii)
    ph = g.uniform(0, 6.28, 2)
    rows = []
    n = seg(n, 6)
    for j in range(len(at)):
        d = c[min(j+1, len(c)-1)]-c[max(j-1, 0)]
        d /= np.linalg.norm(d)
        side = np.cross(d, (0, 1, 0))
        side /= np.linalg.norm(side)
        fore = np.cross(side, d)
        rows.append([tuple(c[j]+r[j]*(1+fold*math.sin(9*j/2+2.2*math.cos(t+ph[0])+ph[1])*(0 < j < len(at)-2))*(math.cos(t)*side+flat*math.sin(t)*fore)) for t in np.linspace(0, 2*math.pi, n, endpoint=False)])
    rows.append([tuple(c[-1]+(np.asarray(q)-c[-1])*.80+(c[-2]-c[-1])*.15) for q in rows[-1]])          # turned in at the cuff
    rows.append([tuple(c[-1]+(np.asarray(q)-c[-1])*.7+(c[-2]-c[-1])*.9) for q in rows[-1]])
    k = len(rows)
    m = Mesh()
    v = [q for w in rows for q in w]
    a, b = np.asarray(rows[0]), np.asarray(rows[1])
    out = np.cross(a[1]-a[0], b[0]-a[0]) @ (a[0]-a.mean(0)) > 0
    f = [(j*n+i, j*n+(i+1) % n, (j+1)*n+(i+1) % n, (j+1)*n+i) for j in range(k-1) for i in range(n)]
    mats = [shade(mat, .8) if j >= k-4 else mat for j in range(k-1) for _ in range(n)]
    m.v = v
    m.f = [(q if out else q[::-1], w, True, None) for q, w in zip(f, mats)]
    return m


def coat(mat, h=.9, seed=None):
    """Work coat on a peg: loop of the collar at z = 0, back towards y = 0, buttoned front to -Y."""
    seed = int(h*1000) if seed is None else seed
    g = np.random.default_rng(seed)
    ph = g.uniform(0, 6.28, 4)
    n = seg(32, 12)
    mat = shade(mat, 1, .95)
    lining, trim = shade(mat, .5), shade(mat, .78)
    # (z, half width, half depth, middle in y, how deep the folds are)
    rows = [(-.075, .060, .040, -.085, 0, lining), (-.030, .064, .042, -.080, 0, lining), (.004, .078, .052, -.082, 0, trim), (.006, .084, .057, -.083, 0, trim), (-.012, .092, .064, -.086, 0, trim),
            (-.048, .094, .062, -.088, 0, trim), (-.050, .088, .058, -.088, 0, mat), (-.066, .118, .060, -.090, 0, mat), (-.092, .160, .064, -.092, 0, mat), (-.150, .178, .070, -.094, .012, mat),
            (-.300, .172, .076, -.096, .05, mat), (-h*.55, .172, .080, -.097, .09, mat), (-h*.78, .182, .086, -.098, .13, mat), (-h*.97, .192, .090, -.098, .16, mat), (-h, .192, .090, -.098, .16, trim),
            (-h+.004, .184, .082, -.098, .16, lining), (-h*.75, .165, .068, -.098, .10, lining)]
    def ring(z, rx, ry, cy, k):
        out = []
        for i in range(n):
            t = 2*math.pi*i/n
            w = 1+k*(.62*math.sin(5*t+ph[0]+1.5*z)+.38*math.sin(9*t+ph[1]-2*z))*(.35+.65*abs(math.sin(t+.3)))
            x, y = rx*math.cos(t)*(1+.35*(w-1)), cy+ry*math.sin(t)*w*(1.15 if math.sin(t) < 0 else .9)
            out.append((x, min(y, -.004), z+(.02*math.sin(2*t+ph[2]) if z < -h*.9 else 0)))
        return out
    m = Mesh()
    m.v = [p for r in rows for p in ring(*r[:5])]
    for j in range(len(rows)-1):
        for i in range(n):
            m.f.append(((j*n+i, (j*n+(i+1) % n), ((j+1)*n+(i+1) % n), (j+1)*n+i)[::-1], rows[j+1][5], True, None))
    V = np.asarray(m.v)
    def front(x, z):                                                 # the surface a button sits on
        best = [V[j*n+int(n*.75+x/.19*n*.17+.5) % n] for j in range(6, 15)]
        return float(np.interp(z, [q[2] for q in best][::-1], [q[1] for q in best][::-1]))
    for s in (-1, 1):
        sw = g.uniform(-.015, .02)
        L = min(.62, h*.72)
        m.join(_limb([(s*.100, -.092, -.140), (s*.150, -.096, -.152), (s*.176, -.110, -.25), (s*(.182+sw*.6), -.142, -.42), (s*(.166+sw), -.178, -L)], (.040, .055, .053, .049, .045), mat, 12, .85, seed+s, .07))
    if fine():
        zs = np.linspace(-.075, -h*.97, 8)
        for x, w in ((.016, .0022), (-.018, .0022)):                 # stitched edge of the buttoned front
            m.join(P.tube([(x, front(x, z)-.0005, z) for z in zs], w, trim, 4))
        for z in np.linspace(-.13, -min(h*.75, .66), 5):
            m.join(P.lathe([(0, .004), (.0075, .0035), (.0085, .001), (.0085, 0)][::-1], pal("#3A3128", .4), 10).turned("x", 90).at(0, front(0, z)-.003, z))
        for s in (-1, 1):                                            # pockets with flaps
            zp = -h*.60
            y = front(s*.095, zp)
            for dz, a, b, d, c in ((-.075, .115, .125, .006, mat), (-.012, .122, .042, .011, trim)):
                m.join(P.box(a, d, b, c, .003).turned("z", s*22).at(s*.098, y+.002-d/2, zp+dz))
        m.join(P.tube([(-.012, -.026, .000), (-.004, -.012, .010), (.004, -.012, .010), (.012, -.026, .000)], .0025, trim, 5))
    return m


def boots(mat=INK, seed=1):
    """A pair of work boots, toes to -Y, put down by a person: not quite side by side."""
    g = np.random.default_rng(seed)
    m = _boot(mat, seed).turned("z", g.uniform(-3, 7)).at(.066, g.uniform(-.012, .012), 0)
    return m.join(_boot(mat, seed+9).mirrored().turned("z", g.uniform(-7, 3)).at(-.066, g.uniform(-.02, .02), 0))


def boot_tray(w=.62, d=.36, mat=DARK):
    """Rubber tray with a rim, for wet boots."""
    m = P.box(w-.01, d-.01, .008, mat, 0, (0, 0, .004))
    for a, b, x, y in ((w, .014, 0, d/2-.007), (w, .014, 0, -d/2+.007), (.014, d, w/2-.007, 0), (.014, d, -w/2+.007, 0)):
        m.join(P.box(a, b, .026, mat, .004, (x, y, .013)))
    for k in range(int(w/.06)-1):
        m.join(P.box(.012, d-.06, .008, mat, 0, (-w/2+.06*(k+1), 0, .010)))
    return m


def peg(mat=CHROME):
    """Coat hook screwed to the wall: long arm over a short one."""
    m = P.box(.028, .006, .085, mat, .002, (0, -.003, 0))
    m.join(P.tube([(0, -.004, .012), (0, -.045, .010), (0, -.062, .036)], .0055, mat, 6, .02))
    m.join(P.tube([(0, -.004, -.018), (0, -.026, -.024), (0, -.032, -.006)], .0045, mat, 6, .012))
    for p in ((0, -.062, .038), (0, -.032, -.005)):
        m.join(_ball(.0085, mat).at(*p))
    for z in (-.034, .034):
        m.join(P.cyl(.0035, .002, DARK, 8).turned("x", 90).at(0, -.006, z))
    return m


def _ball(r, mat, n=8):
    return P.lathe([(r*math.cos(t), r*math.sin(t)) for t in np.linspace(-math.pi/2, math.pi/2, 5)], mat, n)


# ---------------------------------------------------------------- wall fittings
def gauge(r=.05, red=.75, turn=35):
    """Pressure gauge: a cased dial with ticks, a red zone, a needle and a rim, on a short stem."""
    m = P.lathe([(0, 0), (r*.96, 0), (r, .004), (r, .028), (r*.97, .034), (r*.88, .034), (r*.86, .026)], DARK, 28).turned("x", 90)
    m.join(P.cyl(r*.88, .001, PAPER, 28).turned("x", 90).at(0, -.0245, 0))
    if fine():
        for k in range(11):
            t = math.radians(225-27*k)
            long = k % 5 == 0
            q = P.box(.0028 if long else .0018, .0008, r*(.20 if long else .12), RED if k/10 > red else INK, 0, (0, 0, r*(.72 if long else .76)))
            m.join(q.turned("y", 90-math.degrees(t)).at(0, -.026, 0))
        m.join(P.lathe([(r*.60, 0), (r*.66, 0)], RED, 10, arc=270*(1-red)).flipped().turned("z", -45).turned("x", 90).at(0, -.0263, 0))
    m.join(P.slab([(-.0016, -r*.18), (.0016, -r*.18), (.0006, r*.70), (-.0006, r*.70)], 0, .001, RED).turned("x", 90).turned("y", turn).at(0, -.0275, 0))
    m.join(P.cyl(r*.08, .004, DARK, 10).turned("x", 90).at(0, -.027, 0))
    if fine():
        m.join(P.lathe([(0, .0335), (r*.6, .033), (r*.87, .0315)][::-1], "glassclear", 20).turned("x", 90))
    return m


def lift_handle(h=.35, mat=None):
    """Upright grab handle, centred, screwed to a wall at y = 0."""
    from .soft import grab
    return grab(h, .06, .013, mat or P.YELLOW, plate=(.066, .036), bend=.045).turned("x", 90).turned("y", 90)


# ---------------------------------------------------------------- loose things
def toolbox(mat=RED):
    """Steel toolbox: ribbed body, lid with a rolled edge, two latches and a folding handle."""
    m = P.box(.42, .20, .125, mat, .012, (0, 0, .067))
    lid = [(-.105, 0), (.105, 0), (.105, .022), (.060, .056), (-.060, .056), (-.105, .022)]
    m.join(P.slab(lid, -.213, .213, mat).moved(np.array([[0, 0, 1, 0], [1, 0, 0, 0], [0, 1, 0, .130], [0, 0, 0, 1.0]])))
    if not fine():
        return m
    m.join(P.box(.431, .215, .005, DARK, 0, (0, 0, .1295)))
    for z in (.040, .085):
        m.join(P.box(.40, .206, .006, shade(mat, .85), .002, (0, 0, z)))
    for x in (-.13, .13):
        m.join(P.box(.032, .010, .052, STEEL, .002, (x, -.107, .128))).join(P.box(.022, .008, .014, CHROME, .002, (x, -.114, .108)))
        m.join(P.box(.030, .030, .010, STEEL, .002, (x*.78, 0, .188)))
        m.join(P.tube([(x*.78, 0, .188), (x*.76, .006, .222)], .0045, STEEL, 8))
    m.join(P.tube([(-.10, .006, .222), (.10, .006, .222)], .0085, BLACK, 10))
    for x in (-.17, .17):
        for y in (-.07, .07):
            m.join(P.cyl(.012, .006, BLACK, 8).at(x, y, -.001))
    return m.at(0, 0, .001)


def mug(mat, full=True):
    m = P.lathe([(.031, 0), (.036, .003), (.0385, .012), (.0395, .088), (.0400, .092), (.0385, .094), (.0365, .091), (.035, .074)], mat, 18, True)
    if full:
        m.join(P.cyl(.0353, .001, pal("#33201A", .25), 18).at(0, 0, .0735))
    else:
        m.join(P.lathe([(.035, .074), (.032, .008), (0, .007)], mat, 18))
    a = np.linspace(-1.45, 1.45, 8 if fine() else 4)
    return m.join(P.tube([(.037+.028*math.cos(t), 0, .050+.028*math.sin(t)) for t in a], .0052, mat, 6))


def pot(r=.1, h=.1):
    """Steel saucepan with a rolled rim, a riveted handle and a lid."""
    m = P.lathe([(0, .0), (r-.008, 0), (r-.001, .006), (r, h-.004), (r+.003, h-.001), (r+.001, h+.001), (r-.004, h-.002)], CHROME, 24)
    m.join(P.lathe([(r-.004, h-.003), (r-.002, h+.001), (r+.001, h+.004), (r*.8, h+.011), (r*.3, h+.017), (0, h+.018)], CHROME, 24, True))
    m.join(P.lathe([(.006, h+.016), (.006, h+.024), (.015, h+.028), (.015, h+.036), (.010, h+.040), (0, h+.040)], BLACK, 12))
    m.join(P.box(.05, .022, .006, STEEL, .002).turned("y", -12).at(r+.018, 0, h-.022))
    return m.join(P.tube([(r+.03, 0, h-.020), (r+.09, 0, h-.004), (r+.175, 0, h+.004)], .009, BLACK, 8))


def stool(h=.46, cushion=None):
    """Swivel stool bolted to the deck: trumpet foot, foot ring, and a padded seat with a piped seam."""
    c = cushion or pal("#5B6570", .85)
    m = P.lathe([(.168, 0), (.170, .008), (.150, .016), (.070, .030), (.036, .055), (.030, .09), (.030, h-.10), (.060, h-.085), (.120, h-.072), (.122, h-.064)], STEEL, 28, True)
    if fine():
        for k in range(6):
            t = math.pi*k/3
            m.join(P.cyl(.009, .006, DARK, 6).at(.148*math.cos(t), .148*math.sin(t), .013))
        m.join(P.tube([(.118*math.cos(t), .118*math.sin(t), h*.40) for t in np.linspace(0, 2*math.pi, 19)], .008, CHROME, 6))
        for k in range(3):
            t = 2*math.pi*k/3
            m.join(P.rod((.026*math.cos(t), .026*math.sin(t), h*.40), (.116*math.cos(t), .116*math.sin(t), h*.40), .006, CHROME, 6))
    m.join(P.lathe([(.120, h-.066), (.158, h-.060), (.171, h-.044), (.174, h-.030), (.170, h-.014), (.150, h-.002), (.110, h+.003), (.04, h+.001), (0, h)], c, 26, True))
    return m.join(P.lathe([(.1725, h-.036), (.1765, h-.032), (.1725, h-.028)], shade(c, .7), 28)) if fine() else m


def plant(r=.07, seed=3, leaves=16):
    """House plant in a clay pot on a saucer: arching leaves folded along the middle."""
    g = np.random.default_rng(seed)
    clay, dark = pal("#9A4A2C", .8), pal("#7E3B24", .85)
    m = P.lathe([(r*1.02, 0), (r*1.16, .012), (r*1.12, .012), (r*.9, .004), (r*.6, .004)], dark, 18, True)
    m.join(P.lathe([(r*.74, .004), (r*.96, .088), (r*1.08, .088), (r*1.10, .092), (r*1.10, .116), (r*1.06, .120), (r*.98, .118), (r*.94, .100), (0, .104)], [clay]*7+[pal("#3A2A1E", .95)], 18))
    greens = [pal(c, .6) for c in ("#4F6B3C", "#3C5630", "#5E7A45", "#466238")]
    for k in range(leaves):
        a, up = k*2.4+g.uniform(-.3, .3), g.uniform(.35, 1.0)+.45*(k < leaves*.35)
        L, w = g.uniform(.13, .20)*(r/.07)**.6, g.uniform(.014, .021)
        ca, sa = math.cos(a), math.sin(a)
        rows = []
        nn = 6 if fine() else 3
        for t in np.linspace(0, 1, nn):
            d, z = L*t*math.cos(up)*(1+.25*t), .100+L*t*math.sin(up)-L*.75*t*t*(1-.45*up)
            ww = w*max(.06, math.sin(math.pi*min(1, .12+.92*t))**.8)
            rows.append([(d*ca-s*ww*sa+.012*ca, d*sa+s*ww*ca+.012*sa, z+abs(s)*ww*.35) for s in (-1, 0, 1)])
        leaf = _grid(rows, greens[g.integers(4)])
        m.join(leaf).join(leaf.flipped().recolour(greens[3]))
    return m


def towel(w=.3, h=.42, mat=pal("#B8602C", .92), seed=0):
    """Towel folded over a bar. The bar is at z = 0 and stands .05 off the wall at y = 0, on two posts."""
    g = np.random.default_rng(seed)
    ph = g.uniform(0, 6.28, 3)
    y0, r = -.05, .0125
    path = [(-r-.004, -h*t, 0 if t < 1 else 1) for t in (1, .975, .90, .87, .84, .81, .6, .4, .2, .06)]
    path += [(-(r)*math.cos(t), r*math.sin(t), 0) for t in np.linspace(0, math.pi, 6)]
    path += [(r+.003, -h*.82*t, 0) for t in (.08, .4, .8, 1)]
    nx = 13 if w > .2 else 7
    def sheet(off):
        rows = []
        for y, z, _ in path:
            low = min(1, max(0, -z)/h)
            sg = 1 if y < 0 or z > 0 else -1
            rows.append([(x*w*(1-.05*low), y0+y+(-off if y < 0 else off)+(.008*low*math.sin(14*x+ph[0])+.004*low*math.sin(27*x+ph[1]))*(1 if y < 0 else .5), z+(off if z > 0 else 0)+(.006*math.sin(5*x+ph[2]) if low > .9 else 0)) for x in np.linspace(-.5, .5, nx)])
        return rows
    a, b = sheet(.0022), sheet(-.0010)
    run = np.r_[0, np.cumsum([math.dist(p[:2], q[:2]) for p, q in zip(path, path[1:])])]
    uv = [[(x*w/.4, t/.4) for x in np.linspace(-.5, .5, nx)] for t in run]
    m = _grid(a, mat, uv).join(_grid(b, mat, uv).flipped())
    m.join(_grid([b[0], a[0]], mat, [uv[0]]*2)).join(_grid([a[-1], b[-1]], mat, [uv[0]]*2))
    for e, f in ((0, False), (-1, True)):
        q = _grid([[t[e] for t in a], [t[e] for t in b]], mat, [[t[e] for t in uv]]*2)
        m.join(q.flipped() if f else q)
    if mat.startswith("pal:"):                                         # two woven stripes near the hem
        band = shade(mat, .6)
        m.f = [(f, band if len(f) == 4 and k < 2*(nx-1)*(len(path)-1) and (k % ((nx-1)*(len(path)-1)))//(nx-1) in (2, 4) else q, sm, u) for k, (f, q, sm, u) in enumerate(m.f)]
    if w > .2:
        m.join(P.tube([(-w*.60, y0, 0), (w*.60, y0, 0)], .008, CHROME, 10))
        for x in (-w*.60, w*.60):
            m.join(P.tube([(x, y0, 0), (x, 0, 0)], .007, CHROME, 8)).join(P.cyl(.016, .005, CHROME, 14).turned("x", 90).at(x, 0, 0))
    return m


def bottle(r=.09, h=.7, mat=P.GREEN):
    """Air bottle with a valve, a hand knob and an outlet. Thinner than .05 it is a medicine bottle with a label and a cap."""
    if r < .05:
        m = P.lathe([(r*.9, 0), (r, .003), (r, h*.66), (r*.92, h*.74), (r*.55, h*.82), (r*.55, h*.86)], mat, 18, True)
        m.join(P.lathe([(r+.0010, h*.14), (r+.0010, h*.58)], PAPER, 18))
        for k in range(3):
            m.join(P.lathe([(r+.0018, h*(.50-.10*k)), (r+.0018, h*(.53-.10*k))], (RED, INK, INK)[k], 5, arc=(110, 90, 70)[k]).turned("z", 215))
        return m.join(P.lathe([(r*.70, h*.84), (r*.72, h*.85), (r*.72, h*.98), (r*.66, h), (0, h)], WHITE if mat != WHITE else DARK, 16, True))
    brass = pal("#A98B4C", .35, .9)
    m = P.lathe([(r*.55, .006), (r*.82, 0), (r*.97, .014), (r, .035), (r, h-r*1.15), (r*.95, h-r*.82), (r*.80, h-r*.50), (r*.55, h-r*.26), (r*.33, h-r*.14), (r*.30, h)], mat, 24, True, True)
    m.join(P.lathe([(r+.0008, h-r*1.9), (r+.0008, h-r*1.45)], shade(mat, .7) if mat != WHITE else P.YELLOW, 24))
    m.join(P.lathe([(r*.34, h-.004), (r*.34, h+.010), (.013, h+.014), (.013, h+.048), (.008, h+.052)], brass, 14, True, True))
    m.join(P.cyl(.009, .032, brass, 10).turned("x", 90).at(0, -.006, h+.030)).join(P.cyl(.012, .008, brass, 6).turned("x", 90).at(0, -.026, h+.030))
    m.join(P.cyl(.004, .016, STEEL, 8).at(0, 0, h+.050))
    k = P.lathe([(.022, 0), (.026, .003), (.026, .009), (.022, .012)], BLACK, 12, True, True)
    return m.join(k.at(0, 0, h+.062))


def rack_rail(length, h=.075, stand=.09, mat=CHROME):
    """Guard rail in front of a row of jars: along X at y = -stand and z = h, on feet screwed to the shelf at z = 0."""
    m = P.tube([(-length/2, -stand, h), (length/2, -stand, h)], .005, mat, 10)
    for x in (-length/2, length/2):
        m.join(_ball(.0085, mat).turned("y", 90).at(x, -stand, h))
    for x in (-length/2+.03, length/2-.03):
        m.join(P.tube([(x, -stand, h), (x, -stand, .003)], .005, mat, 8))
        m.join(P.lathe([(.016, 0), (.016, .003), (.008, .006), (.005, .010)], mat, 14, True).at(x, -stand, 0))
        m.join(P.tube([(x, -stand, h*.72), (x, 0, h*.72)], .004, mat, 6)).join(P.cyl(.011, .004, mat, 10).turned("x", 90).at(x, 0, h*.72))
    return m


def bracket(r, reach, mat=STEEL):
    """Clamp that holds a pipe or bottle of radius r, axis upright, to a wall `reach` behind its middle."""
    m = P.lathe([(r, -.011), (r+.004, -.011), (r+.004, .011), (r, .011)], mat, 22)
    if reach > r:
        m.join(P.box(.030, reach-r+.004, .020, mat, .002, (0, (reach+r)/2, 0))).join(P.box(.060, .005, .036, mat, .002, (0, reach-.0025, 0)))
    return m.join(P.box(.020, .014, .022, mat, .002, (0, -r-.006, 0))).join(P.cyl(.004, .020, DARK, 8).turned("y", 90).at(-.010, -r-.008, 0))
