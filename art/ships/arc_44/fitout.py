"""What stands inside the Volt ships: walls, doors, machines, seats, suits, beds and the small things people pick up.

Most things are drawn in a wall frame: x along the wall, y up, z out into the room. panel_frame() puts them in place.
"""
import collections
import itertools
import math
import bpy                                                      # brings mathutils with it
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree
from shipkit import mesh, Mesh, T, chain, detail, fine, fittings as F, parts as K, rooms, rot
from shipkit.mats import BLACK, COPPER, DARK, MIRROR, STEEL, pal
from shipkit.ship import Part
from .volt import BRONZE, COMP, EDGE, INK, LINE, LINEP, ORANGE, PALE, RED, REDP, TITAN, P, bolts, collar, grip, mix, pipe, sides, sliced, spare

QUILT, HARD, SHELL = pal("#55524D", .92), pal("#45433F", .55, .1), pal("#C9C6BF", .5)
STUFF, WEB, FROST = pal("#34322F", .9), pal("#B4531F", .85), pal("#DDE2E4", .7)
WEAVE = .20                                                     # one tile of the woven composite, in metres
UPRIGHT = rot("x", -90)                                          # stands a thing drawn along z up along y


def panel_frame(at, faces):
    """Transform: local x along the wall, y up, z out of it. faces must be level."""
    z = np.asarray(faces, float)/np.linalg.norm(faces)
    y = np.array([0, 0, 1.0])
    m = np.eye(4)
    m[:3, 0], m[:3, 1], m[:3, 2], m[:3, 3] = np.cross(y, z), y, z, at
    return m


def lean(at, s, z, w, h):
    """Panel frame for a thing w wide and h high laid on a wall that leans in and tapers; at(s, z) gives the point on the wall."""
    p = [np.asarray(at(s+e, z+q), float) for e, q in ((-w/2, 0), (w/2, 0), (0, -h/2), (0, h/2))]
    m, u, x = np.eye(4), p[3]-p[2], p[1]-p[0]
    u /= np.linalg.norm(u)
    x -= u*x.dot(u)
    x /= np.linalg.norm(x)
    if np.cross(x, u)[0]*p[0][0] > 0:                               # face the middle of the ship
        x = -x
    m[:3, 0], m[:3, 1], m[:3, 2], m[:3, 3] = x, u, np.cross(x, u), (p[2]+p[3])/2
    return m


def box_solid(ship, at, faces, w, h, d, **k):
    f = np.asarray(faces, float)/np.linalg.norm(faces)
    mid = np.asarray(at, float)+f*d/2+np.array([0, 0, h/2])
    ship.solid(tuple(mid), (w, d, h) if abs(f[1]) > .5 else (d, w, h), kind=k.get("kind", "furniture"))


def weave(ship):
    """Lay the woven composite at its true scale on everything that has no place for it yet, and drop what is out of sight. Call it last."""
    for p in ship.parts:
        v = np.asarray(p.v)
        for i, (ids, mat, smooth, uv) in enumerate(p.f):
            if mat == "composite" and uv is None:
                q = v[list(ids)]
                n = np.abs(np.cross(q[1]-q[0], q[2]-q[0]))
                a = int(np.argmax(n))
                p.f[i] = (ids, mat, smooth, [tuple(c) for c in q[:, [k for k in range(3) if k != a]]/WEAVE])
    if fine():
        drop_hidden(ship.inside)
    sort_rooms(ship)


def sort_rooms(ship):
    """The kit deals the inside out to its rooms by where most of a piece is. Here every corner has a say: what reaches past
    a room, or past the wall of its door, is always drawn, and what stands inside a room within a room goes with the inner one."""
    deal = ship._split
    def split(parts):
        parts, rooms = deal(parts), ship.data["rooms"]
        if len(rooms) < 2:
            return parts
        for o in ship.data["openings"]:                           # a stair hides part of its own well from the kit
            for a, b in getattr(ship, "wells", ()):
                if all(a[k]-.1 < (o["min"][k]+o["max"][k])/2 < b[k]+.1 for k in range(3)):
                    o["min"], o["max"] = [round(float(c), 3) for c in a], [round(float(c), 3) for c in b]
        lo, hi = (np.array([r[k] for r in rooms]) for k in ("min", "max"))
        names = [r["name"] for r in rooms]
        share = lambda a, b: np.prod(np.maximum(np.minimum(hi[a], hi[b])-np.maximum(lo[a], lo[b]), 0))/np.prod(hi[a]-lo[a])
        inner = [a for a in range(len(rooms)) if any(a != b and share(a, b) > .8 for b in range(len(rooms)))]
        heaps, keep, mine = collections.defaultdict(Mesh), {}, {"rooms": -1, **{"room_"+n: i for i, n in enumerate(names)}}
        def fits(g, far, r):
            if (far[:, r] > np.delete(far, r, 1).min(1)+.02).any():
                return False
            for o in range(len(rooms)):                           # nor past its end wall, where the next room is narrower than it
                if o != r and min(hi[o][1], hi[r][1]) > max(lo[o][1], lo[r][1]):
                    if ((g[:, 2] < lo[r][2]-.05) & (g[:, 2] > lo[o][2]) | (g[:, 2] > hi[r][2]+.05) & (g[:, 2] < hi[o][2])).any():
                        return False
            for d in ship.data["doors"]:
                if names[r] in d["joins"] and "outside" not in d["joins"]:
                    o = names.index(next(n for n in d["joins"] if n != names[r]))
                    k = max((0, 2), key=lambda k: max(lo[o][k]-hi[r][k], lo[r][k]-hi[o][k]))
                    if ((g[:, k]-d["pos"][k])*(1 if lo[r][k]+hi[r][k] > lo[o][k]+hi[o][k] else -1) < 0).any():
                        return False
            return True
        for p in parts:
            small = p.name.startswith("small_") and p.name[6:] in names
            if small:
                mine[p.name] = names.index(p.name[6:])
            if p.name not in mine or not p.f:
                continue
            v, piece = np.asarray(p.v, float), p.pieces()
            for i in np.unique(piece):
                f = [p.f[j] for j in np.flatnonzero(piece == i)]
                ids = sorted({k for x in f for k in x[0]})
                g = v[ids][:, [0, 2, 1]]*(1, 1, -1)
                far = np.linalg.norm(np.maximum(0, np.maximum(lo-g[:, None], g[:, None]-hi)), axis=2)
                to = mine[p.name]
                if small and (to in inner or fits(g, far, to)):
                    keep.setdefault(p.name, []).extend(f)
                    continue
                into = next((a for a in inner if far[:, a].max() < .03), None)
                if into is None and to in inner:              # beside the inner room, not in it
                    to = -1
                to = to if into is None else into
                if to >= 0 and to not in inner and not fits(g, far, to):
                    to = -1
                new, h = {k: len(heaps[to].v)+j for j, k in enumerate(ids)}, heaps[to]
                h.v += [p.v[k] for k in ids]
                h.f += [(tuple(new[k] for k in x[0]), *x[1:]) for x in f]
        out = [p for p in parts if p.name not in mine]
        for p in parts:
            if p.name in keep:
                p.f = keep[p.name]
                ids = sorted({k for f in p.f for k in f[0]})
                new = {k: i for i, k in enumerate(ids)}
                p.v, p.f = [p.v[k] for k in ids], [(tuple(new[k] for k in f[0]), *f[1:]) for f in p.f]
                out.append(p)
            elif p.name in mine and not p.name.startswith("small_") and mine[p.name] in heaps:
                h = heaps.pop(mine[p.name])
                p.v, p.f = h.v, h.f
                out.append(p)
        for to, h in heaps.items():
            q = Part("rooms" if to < 0 else "room_"+names[to], (0, 0, 0), None, "inside")
            q.v, q.f = h.v, h.f
            out.append(q)
        return out
    ship._split = split


def drop_hidden(m, near=.006, inside=.4):
    """Throw away faces nobody can see: those that lie against another face, and those sunk into something."""
    tree = BVHTree.FromPolygons([tuple(map(float, p)) for p in m.v], [f[0] for f in m.f])
    v, keep = np.asarray(m.v, float), []
    clear = [f[1] in ("grate", "glass") or f[1].startswith("glassclear") for f in m.f]

    middle = [tuple(np.floor(v[list(f[0])].mean(0)*2000).astype(int)) for f in m.f]
    twins = collections.Counter(middle)                          # a cloth has two faces in one place: it hides nothing and stays whole
    clear = [c or twins[k] > 1 for c, k in zip(clear, middle)]

    def covered(p, n, me):
        """Is there something right in front of p, or are we looking at the back of something close by?"""
        o, d, t = Vector(p-n*.0015), Vector(n), -.0015
        for _ in range(5):
            _, normal, k, go = tree.ray_cast(o, d, inside)
            if k is None:
                return False
            t += go
            back = normal.dot(d) > 0
            if k != me and not clear[k] and t > -.0004 and not (back and t < .0002):
                return back or t < near
            o, t = o+d*(go+.0001), t+.0001
        return False

    for i, f in enumerate(m.f):
        p = v[list(f[0])]
        q = np.roll(p, -1, 0)
        n = np.array([np.sum((p[:, a]-q[:, a])*(p[:, b]+q[:, b])) for a, b in ((1, 2), (2, 0), (0, 1))])
        ln = np.linalg.norm(n)
        c = p.mean(0)
        far = np.linalg.norm(p-c, axis=1).max()
        ks = np.linspace(.97, 0, max(1, math.ceil(far/.10)), endpoint=False)
        rim = p[::max(1, len(p)//8)] if far < .1 else np.concatenate([p+(np.roll(p, -1, 0)-p)*e for e in (0, .25, .5, .75)])
        if clear[i] or ln < 1e-12 or not all(covered(c+(e-c)*k, n/ln, i) for e, k in itertools.chain([(c, 0)], itertools.product(rim, ks))):
            keep.append(f)
    m.f = keep


# ---------------------------------------------------------------- walls
def pull(at, along="x", faces=(0, -1, 0), length=.26):
    """Orange pull handle at a point, standing out along `faces`."""
    z = np.asarray(faces, float)/np.linalg.norm(faces)
    x = np.array({"x": (1, 0, 0), "y": (0, 1, 0), "z": (0, 0, 1)}[along], float)
    m = np.eye(4)
    m[:3, 0], m[:3, 1], m[:3, 2], m[:3, 3] = x, np.cross(z, x), z, at
    return grip(length, ORANGE, .014, .06).moved(m)


def wall_rows(hull, s, z0, z1, n):
    a, b = hull.q_at(s, z0), hull.q_at(s, z1)
    return [z0]+[hull.point(s, q)[2] for q in np.linspace(a, b, n+1)[1:-1]]+[z1]


def straighten(points, wide, keep=(), longest=9, off=None):
    """Leave out points between which a wall is straight. wide(point): how far out the wall is there, at several places."""
    out, w, off = [0], [np.array(wide(p)) for p in points], off or (.004 if spare() else .0015)
    for i in range(1, len(points)-1):
        a, b = out[-1], i+1
        t = lambda j: (points[j]-points[a])/(points[b]-points[a])
        if points[b]-points[a] > longest or min([abs(points[i]-k) for k in keep] or [1]) < 1e-6 or any(np.abs(w[a]+(w[b]-w[a])*t(j)-w[j]).max() > off for j in range(a+1, b)):
            out.append(i)
    return [points[i] for i in out]+[points[-1]]


def lining(hull, s0, s1, z0, z1, inset=.14, mat="composite", sides=(1, -1), holes=(), step=None):
    """Walls that meet the floor and the ceiling exactly."""
    m, mid = Mesh(), (s0+s1)/2
    rows = wall_rows(hull, mid, z0, z1, 24 if fine() else 6)
    if fine():                                                    # points only where the wall curves, or panels laid on it would sink in
        rows = straighten(rows, lambda z: [rooms._hw(hull, s, z, inset) for s in np.linspace(s0, s1, 5)])
    for sg in sides:
        mine = []
        for a, b, c, d in holes:
            if (c+d > 1) == (sg < 0):
                z = sorted(hull.point((a+b)/2, q, -inset)[2] for q in (c, d))
                mine.append((a, b, z0 if z[0] < z0+.05 else z[0], min(z[1], z1)))
        ss = hull.lines(step or (.125 if fine() else .5), [e for h in mine for e in h[:2]], s0, s1)
        if fine() and not step:
            ss = straighten(ss, lambda s: [rooms._hw(hull, s, z, inset) for z in rows], [e for h in mine for e in h[:2]], 4)
        extra = {z for h in mine for z in h[2:]}
        zs = sorted(extra | {z for z in rows if min([abs(z-e) for e in extra] or [1]) > .03 or z in (z0, z1)})
        k = 1/WEAVE if mat == "composite" else 1/1.2
        w = [[rooms._hw(hull, s, z, inset) for z in zs] for s in ss]
        run = [np.r_[0, np.cumsum(np.hypot(np.diff(zs), np.diff(r)))] for r in w]
        n, f, uv = len(zs), [], []
        for i in range(len(ss)-1):
            for j in range(n-1):
                if not any(p-1e-6 < (ss[i]+ss[i+1])/2 < q+1e-6 and e < (zs[j]+zs[j+1])/2 < g for p, q, e, g in mine):
                    f.append([(i+a)*n+j+b for a, b in ((0, 0), (1, 0), (1, 1), (0, 1))][::-sg])
                    uv.append([(ss[i+a]*k, run[i+a][j+b]*k) for a, b in ((0, 0), (1, 0), (1, 1), (0, 1))][::-sg])
        m.add([(sg*w[i][j], ss[i]-hull.o, zs[j]) for i in range(len(ss)) for j in range(n)], f, mat, uv, smooth=True)
    return m


def room(ship, hull, name, label, s0, s1, z0, z1, deck, inset=.14, wall_mat="composite", floor_mat="grate", ceil_mat="composite",
         holes=(), floor_hole=None, ceil_hole=None, sides=(1, -1), floors=None, **k):
    """rooms.room, with walls that leave no gap at the floor or the ceiling.
    floors: lengths (s0, s1, half width) of a floor that is narrower where a leg folds up beside it.
    ceil_hole: (s0, s1, x0, x1), or for more than one a list of (hole, (x0, x1) of the strip of ceiling it is cut from)."""
    whole, ship.inside = ship.inside, Mesh()
    rooms.room(ship, hull, name, label, s0, s1, z0, z1, deck, inset, holes=holes, floor_hole=floor_hole, **k)
    ship.inside = whole
    for a, b, w in floors or ((s0, s1, 0),):
        whole.join(rooms.floor(hull, a, b, z0, inset-.03, floor_mat, True, floor_hole, xs=(-w, w) if w else None))
    for cut, xs in ceil_hole if isinstance(ceil_hole, list) else [(ceil_hole, None)]:
        whole.join(rooms.floor(hull, s0, s1, z1, inset-.03, ceil_mat, False, cut, xs=xs))
    whole.join(lining(hull, s0, s1, z0, z1, inset, wall_mat, sides, holes))


def on_wall(m, hull, s, z, port, inset=.14, out=0.0, skin=False):
    """Bend a flat thing (x along, y up, z into the room) onto the side wall of a room, its origin at (s, z).
    skin: the wall is a copy of the hull, moved in squarely. Where it leans, that is further in than a lining at the same inset."""
    if skin:
        def wide(s, z, deep):
            a = math.atan2(hull.half_width(s, z-.02, 0)-hull.half_width(s, z+.02, 0), .04)
            return hull.half_width(s, z, 0)-deep/max(.3, math.cos(a))
    else:
        wide = lambda s, z, deep: rooms._hw(hull, s, z, deep)
    zs = np.linspace(max(z-2.2, hull.params(s)[1]+.05), min(z+2.2, hull.params(s)[2]-.02), 120)
    w = np.array([wide(s, q, inset) for q in zs])
    run = np.r_[0, np.cumsum(np.hypot(np.diff(zs), np.diff(w)))]
    run -= np.interp(z, zs, run)
    sg, g = -1 if port else 1, Mesh()
    for x, y, o in m.v:
        zz = float(np.interp(y, run, zs))
        ss = min(max(s-sg*x, hull.s0), hull.s1)
        e = .02
        a = math.atan2(wide(ss, zz-e, inset)-wide(ss, zz+e, inset), 2*e)
        o += out
        g.v.append((float(sg*(wide(ss, zz, inset)-o*math.cos(a))), float(ss-hull.o), float(zz-o*math.sin(a))))
    g.f = list(m.f)
    return g


def quilt(w, h, mat=QUILT, cell=.26, puff=.022):
    """Insulating blanket: soft squares sewn together, studs where they meet. Middle on the origin."""
    cell /= mesh.ROUND                                        # bigger squares on ships that run out of triangles
    nx, ny, k = max(1, round(w/cell)), max(1, round(h/cell)), (4 if mesh.ROUND > .8 else 3) if fine() else 2
    m = Mesh()
    a, b = np.linspace(-w/2, w/2, nx*k+1), np.linspace(-h/2, h/2, ny*k+1)
    f = lambda t: 1-abs(2*(t % 1)-1)**3.2 if abs(t-round(t)) > 1e-6 else 0
    v = [(x, y, .004+puff*(f(i/k)*f(j/k))**.6) for i, x in enumerate(a) for j, y in enumerate(b)]
    n = len(b)
    m.add(v, [(i*n+j, (i+1)*n+j, (i+1)*n+j+1, i*n+j+1) for i in range(len(a)-1) for j in range(n-1)], mat, smooth=True)
    if fine():
        for i in range(nx+1):
            for j in range(ny+1):
                m.join(P.lathe([(.011, 0), (.0095, .008), (0, .011)] if mesh.ROUND > .8 else [(.013, 0), (0, .010)], STEEL, 7 if mesh.ROUND > .8 else 5).at(-w/2+w*i/nx*.995, -h/2+h*j/ny*.995, .002))
    return m


def plate(w, h, mat=HARD, thick=.012, r=.03, screws=.24):
    """Hard panel with a bevelled edge and its screws. Middle on the origin, back on z = 0."""
    b = min(.006, thick*.5)
    o, i = P.rounded(w, h, r), P.rounded(w-2*b, h-2*b, max(.004, r-b))
    n = len(o)
    rows = [(o, 0), (o, thick-b), (i, thick)][spare():]           # a ship short of triangles has one slanted edge
    if spare():
        rows[0] = (o, 0)
    c = len(rows)-1
    m = Mesh().add([(x, y, z) for p, z in rows for x, y in p],
                   [(k*n+j, k*n+(j+1) % n, (k+1)*n+(j+1) % n, (k+1)*n+j) for k in range(c) for j in range(n)]+[tuple(range(c*n, c*n+n))], mat)
    if fine() and screws:
        e, screws = .022, screws/mesh.ROUND**1.5
        xs, ys = np.linspace(-w/2+e, w/2-e, max(2, round(w/screws)+1)), np.linspace(-h/2+e, h/2-e, max(2, round(h/screws)+1))
        for p in [(x, y) for x in xs for y in (ys[0], ys[-1])]+[(x, y) for x in (xs[0], xs[-1]) for y in ys[1:-1]]:
            m.join(bolts([(*p, thick)], .0065, .003, STEEL))
    return m


def bent_plate(w, h, mat=HARD, thick=.012, flat=False):
    """A plate cut small enough to follow a wall."""
    m = plate(w, h, mat, thick, screws=0)
    m = m if flat else sliced(m, .5 if spare() else .2, .12)
    return m.join(bolts([(x*(w/2-.03), y*(h/2-.03), thick) for x in ((-1, 0, 1) if w > .9 else (-1, 1)) for y in (-1, 1)], .0065, .003, STEEL, False))


def dress(ship, hull, bays, z0, z1, inset=.14, rail=.95, sides=(1, -1), skip=(), low=True, high=True, mat=QUILT, soft=True, bar=True, hard=HARD):
    """Clothes the side walls between hoops: hard panels below, a quilt above, an orange rail between them.
    bays: (s0, s1) pairs. skip: (s0, s1, side) places left bare for a window, door or cupboard. soft: False puts hard panels above too."""
    for a, b in bays:
        for sg in sides:
            if any(p < b-.02 and q > a+.02 and s in (sg, 0) for p, q, s in skip):
                continue
            s, w, zr = (a+b)/2, b-a-.10, z0+rail
            wide = lambda c, d: math.hypot(d-c, rooms._hw(hull, s, c, inset)-rooms._hw(hull, s, d, inset))
            flat = hull.params(s)[4] > 20                        # square stand-in hulls have straight walls
            if low:
                ship.inside.join(on_wall(bent_plate(w, wide(z0+.06, zr-.07), flat=flat), hull, s, (z0+zr)/2, sg < 0, inset, .001))
            if high:
                ship.inside.join(on_wall(quilt(w, wide(zr+.07, z1-.08), mat) if soft else bent_plate(w, wide(zr+.07, z1-.08), hard, flat=flat), hull, s, (zr+z1)/2, sg < 0, inset, .001))
            if bar and fine() and w > .5:
                ship.inside.join(on_wall(grip(w-.12, ORANGE, .013, .055), hull, s, zr, sg < 0, inset))


def hoop(hull, s, z0, z1, inset=.14, r=.032, mat=TITAN, sides=(1, -1)):
    """Ring frame standing against each wall, with a foot on the floor, one on the ceiling and lugs into the wall."""
    m, y = Mesh(), s-hull.o
    at = lambda z: rooms._hw(hull, s, z, inset+r*.9)
    zs = [z0+.004]
    for z, after in zip(wall_rows(hull, s, z0+.004, z1-.004, 18 if fine() else 8)[1:], wall_rows(hull, s, z0+.004, z1-.004, 18 if fine() else 8)[2:]+[None]):
        a = zs[-1]                                               # straight walls need no points between
        if after is None or abs(at(z)-np.interp(z, (a, after), (at(a), at(after)))) > (.016 if spare() else .004)*(z-a):
            zs.append(z)
    for sg in sides:
        m.join(P.tube([(sg*at(z), y, z) for z in zs], r, mat, 10))
        if fine():
            for z, e in ((z0, 1), (z1, -1)):
                x = sg*at(z0+.004 if e > 0 else z1-.004)
                m.join(P.box(r*3.2, r*4.4, .012, mat, .003, (x-sg*r*.5, y, z+e*.006)))
                m.join(bolts([(x-sg*r*1.5, y+q*r*1.6, .012) for q in (-1, 1)], .008, .005, DARK), chain(T(0, 0, z), rot("x", 0 if e > 0 else 180), T(0, y*(e-1), 0)))
            for z in np.linspace(z0, z1, 4 if spare() else 6)[1:-1]:
                x = sg*at(z)
                m.join(P.box(.02, .13, .05, mat, .006, (x+sg*r*.72, y, z)))
                for e in () if spare() else (-.05, .05):
                    m.join(K.bolt(.008, .005, STEEL, False).turned("y", -90*sg).at(x+sg*(r*.72-.010), y+e, z))
    return m


def fasteners(hull, s0, s1, z, inset=.14, every=.22, sides=(1, -1)):
    """Row of exposed bolt heads along the walls."""
    m = Mesh()
    if fine():
        for s in np.arange(s0+every/2, s1, every):
            w = rooms._hw(hull, s, z, inset)
            for sg in sides:
                m.join(K.bolt(.011, .008, STEEL).turned("y", -90*sg).at(sg*w, s-hull.o, z))
    return m


def cables(points, n=3, r=.012, pitch=.032, axis=(1, 0, 0), mats=(ORANGE, BLACK, BLACK, COPPER), every=.75, ends=(1, 1)):
    """Bundle of cables side by side along axis, in saddles, going into a gland plate at each end."""
    m, ax = Mesh(), np.asarray(axis, float)
    p = [np.asarray(q, float) for q in points]
    for k in range(n if detail() < 2 else 1):
        m.join(P.tube([tuple(q+ax*(k-(n-1)/2)*pitch) for q in p], r, mats[k % len(mats)], 10, .08))
    if not fine():
        return m
    def across(a, b):
        z = (b-a)/np.linalg.norm(b-a)
        f = np.eye(4)
        f[:3, 0], f[:3, 1], f[:3, 2], f[:3, 3] = ax, np.cross(z, ax), z, a
        return f
    wide = n*pitch+.03
    for on, a, b in ((ends[0], p[0], p[1]), (ends[1], p[-1], p[-2])):
        if on:
            f = across(a, b)
            m.join(P.box(wide, r*2+.045, .012, TITAN, .004, (0, 0, .006)), f)
            for k in range(n):
                m.join(P.lathe([(r*1.5, .012), (r*1.5, .022), (r*1.02, .034)], DARK, 14), f @ T((k-(n-1)/2)*pitch, 0, 0))
    for a, b in zip(p, p[1:]):
        ln = float(np.linalg.norm(b-a))
        for t in np.arange(1, round(ln/every))/max(1, round(ln/every)):
            m.join(P.box(wide, r*2+.012, .022, DARK, .005), across(a+(b-a)*t, b))
    return m


def lamp(ship, name, at, length=1.0, energy=1.0, reach=5.0, across=False, width=.07, color="#EEF3FF"):
    """Thin cool strip on the ceiling, with the real light for the game."""
    m = P.box(width+.05, length+.07, .012, TITAN, .004, (0, 0, -.006)).join(P.box(width+.02, length+.04, .026, DARK, .008, (0, 0, -.024)))
    m.join(P.box(width-.012, length, .010, "light", .003, (0, 0, -.040)))
    if fine():
        for e in (-1, 1):
            m.join(P.box(width+.022, .02, .032, TITAN, .006, (0, e*(length/2+.012), -.028)))
            for x in (-1, 1):
                m.join(K.bolt(.005, .003, STEEL, False).moved(chain(T(x*(width/2+.016), e*length/2, -.012), rot("x", 180))))
    ship.inside.join(m.turned("z", 90 if across else 0).at(*at))
    ship.lamp(name, (at[0], at[1], at[2]-.12), color, energy, reach)


def glow(ship, name, a, b, shine, energy, reach, color="#EEF3FF", mat="lightcool"):
    """A thin lit line from a to b, for a cockpit that would be black in space. shine: where its real light is, from the middle of the line."""
    a, b = np.array(a, float), np.array(b, float)
    ship.inside.join(P.rod(a, b, .006, mat, 8))
    if fine():
        d = (b-a)/np.linalg.norm(b-a)
        for p, q in ((a, a+d*.02), (b-d*.02, b)):
            ship.inside.join(P.rod(p, q, .010, TITAN, 10))
    ship.lamp(name, tuple((a+b)/2+np.array(shine)), color, energy, reach)


def rail_glow(ship, hull, canopy, s0, s1, out, shine, energy, reach):
    """A lit line under the canopy's rail on both sides, and its light. out: as for hull.point."""
    for sg, q in ((1, canopy[2]), (-1, canopy[3])):
        a, b = (np.array(hull.point(s, q, out))-(0, 0, .03) for s in (s0, s1))
        glow(ship, f"light_rail_{'right' if sg > 0 else 'left'}", a, b, (-sg*shine, 0, .05), energy, reach)


def side_solids(ship, hull, s0, s1, z0, z1, inset=.14, every=1.5):
    """Wall boxes down both sides, for rooms not made with rooms.room."""
    n = max(1, round((s1-s0)/every))
    for i in range(n):
        p, q = s0+(s1-s0)*i/n, s0+(s1-s0)*(i+1)/n
        w = min(rooms._hw(hull, s, z, inset) for s in (p, q) for z in (z0+.05, z1))
        for sg in (1, -1):
            ship.solid((sg*(w+.15), (p+q)/2-hull.o, (z0+z1)/2), (.3, q-p, z1-z0))


def nose_wall(ship, hull, s, z0, inset=.04):
    """Closes the nose off from the cockpit at the front edge of the glass."""
    top = hull.params(s)[2]
    m = rooms.wall(hull, s, z0, top-.012, inset, "composite", forward=False, rows=16)
    for x in np.linspace(-.8, .8, 7):
        z = z0+(top-z0)*.35
        m.join(bolts([(0, 0, 0)], .010, .008).turned("x", 90).at(x*hull.half_width(s, z), s-hull.o, z))
    ship.inside.join(m)


def porthole_trim(hull, s, z, w, h, port, inset=.14):
    """Frame round a small window, on the room side."""
    a, b = P.rounded(w+.12, h+.12, .10, 6), P.rounded(w-.03, h-.03, .06, 6)
    m = P.ring(a, b, -.012, .022, TITAN)
    m.join(P.ring(P.rounded(w-.03, h-.03, .06, 6), P.rounded(w-.05, h-.05, .055, 6), -.05, .012, pal("#141413", .75)))
    m.join(bolts([(x*(w/2+.034), y*(h/2+.034), .022) for x, y in ((-.7, 1), (0, 1), (.7, 1), (-.7, -1), (0, -1), (.7, -1), (1, 0), (-1, 0))], .008, .004, STEEL, False))
    return on_wall(m, hull, s, z, port, inset)


# ---------------------------------------------------------------- doors
def snip(pts, w, h, cut):
    """An outline with one top corner cut off. cut: (width, height, side)."""
    if not cut:
        return pts
    dx, dz, sg = cut
    at = [i for i, (x, y) in enumerate(pts) if sg*x > w/2-.06 and y > h/2-.06]
    ends = [(sg*w/2, h/2-dz), (sg*(w/2-dx), h/2)][::sg]
    for i, t in zip(at, np.linspace(0, 1, len(at))):
        pts[i] = tuple(np.add(ends[0], np.subtract(ends[1], ends[0])*t))
    return pts


def leaf(w, h, thick=.05, window=True, mat="composite", cut=None):
    """Sliding door: woven plate in a metal edge, a real window, flush orange pulls. Nothing stands out far enough to foul the wall it slides into."""
    t = thick/2
    up = rot("x", 90)                                            # drawn flat facing +z, stood up facing -Y
    if detail():
        return P.box(w, thick, h, mat, 0, (0, 0, h/2))
    a = snip(P.rounded(w, h, .02), w, h, cut)
    ww, wh, wz = w*.34, h*.24, h*.24
    b = [(x, y+wz) for x, y in P.rounded(ww, wh, .07)]
    m = P.ring(a, b, -t, t, mat) if window else P.slab(a, -t, t, mat)
    m.join(P.ring(snip(P.rounded(w+.002, h+.002, .02), w+.002, h+.002, cut), snip(P.rounded(w-.05, h-.05, .012), w-.05, h-.05, cut), -t-.004, t+.004, TITAN))
    for s in (1, -1):
        g = Mesh()
        if window:
            g.join(P.ring(P.rounded(ww+.07, wh+.07, .09), P.rounded(ww-.012, wh-.012, .064), t-.003, t+.012, TITAN).at(0, wz, 0))
            g.join(bolts([(x*(ww/2+.018), y*wh*.36+wz, t+.012) for x in (-1, 1) for y in (-1, 0, 1)], .006, .003, STEEL, False))
        g.join(plate(w-.12, h*.24, HARD, .008, .02).at(0, -h/2+h*.12+.05, t))                         # kick plate
        g.join(plate(w-.12, h*.17, HARD, .006, .02, 0).at(0, -h*.13, t))
        for x in (-1, 1):
            g.join(P.slab(P.rounded(.055, .30, .02), t, t+.004, DARK).at(x*w*.40, .02, 0))
            g.join(grip(.22, ORANGE, .010, .012).moved(chain(T(x*w*.40, .02, t+.003), rot("z", 90)))) if w > .6 or not cut or x*cut[2]*s < 0 else None
        g.join(P.box(.30, .035, .006, LINEP, .002, (0, -h*.13, t+.008)))
        m.join(g if s > 0 else g.turned("y", 180))
    if window:
        m.f.append((tuple(range(len(m.v), len(m.v)+len(b))), "glassclear", False, None))
        m.f.append((tuple(range(len(m.v), len(m.v)+len(b)))[::-1], "glassclear", False, None))
        m.v += [(x, y, 0.0) for x, y in b]
    return m.moved(chain(T(0, 0, h/2), up))


def pair(ship, d, thick, cut):
    """Makes a door part in two in the middle, for walls too narrow to slide a whole one into. cut: size of the corners it lacks at the top,
    where the hull leans in; the doorway lacks them too."""
    a = next(p for p in ship.parts if p.name == d["name"])
    b, w, h = ship.part(d["name"]+"_b", a.pivot, where="inside"), d["w"]/2, d["h"]
    for p, sg in ((a, -1), (b, 1)):
        p.v, p.f = [], []
        p.join(leaf(w-.004, h-.01, thick*.4, True, cut=(*cut, sg)).at(sg*w/2, 0, 0))
    next(m for m in ship.data["motions"] if m["part"] == a.name)["amount"] = -round(w, 5)
    ship.moves(b, d["name"], slide=w, axis="x")
    for sg in (-1, 1):
        for e in (-1, 1):
            o = [(sg*w, h), (sg*w, h-cut[1]), (sg*(w-cut[0]), h)][::sg]
            ship.inside.join(P.slab(o, *sorted((e*.027, e*(thick/2+.04))), TITAN).moved(chain(T(d["x"], a.pivot[1], a.pivot[2]), rot("x", 90))))


def partition(ship, hull, s, z0, z1, doors=(), inset=.14, thick=.1, mats=("composite", "composite"), clad=(1, 1), panes=True, gaps=(), tone=(HARD, HARD)):
    """rooms.partition with Volt's doors, and panels on the wall beside them. clad: which faces get panels, aft and fore.
    gaps: (x, width, height) left open at the floor for a leg. tone: colour of the panels above the lowest row, aft and fore.
    A door with "cut" parts in the middle, see pair()."""
    wall = rooms.wall
    try:
        def cut(h, s, a, b, i, mat, holes=(), *k):
            m = wall(h, s, a, b, i, mat, [*holes, *gaps], *k)
            if gaps:                                              # a gap that reaches the hull leaves a sliver beyond it
                m.f = [f for f in m.f if all(abs(m.v[q][0]) < rooms._hw(h, s, m.v[q][2], i)+.004 for q in f[0])]
            return m
        rooms.wall = cut
        rooms.partition(ship, hull, s, z0, z1, [dict(d, frame=TITAN) for d in doors], inset, thick, mats)
    finally:
        rooms.wall = wall
    for d in doors:
        if d.get("leaf", True):
            p = next(p for p in ship.parts if p.name == d["name"])
            p.v, p.f = [], []
            p.join(leaf(d["w"]-.01, d["h"]-.01, thick*.4, panes))
            if d.get("cut"):
                pair(ship, d, thick, d["cut"])
    if not fine():
        return
    y, ins = s-hull.o, ship.inside
    for d in doors:                                               # a sill, bolts and a lit line on the frame
        ins.join(P.box(d["w"], thick+.10, .012, TITAN, 0, (d["x"], y, z0-.002)))
        for sg in (-1, 1):
            f = panel_frame((d["x"], y+sg*(thick/2+.04), z0), (0, sg, 0))
            for x in (-1, 1):
                ins.join(bolts([(x*(d["w"]/2+.045), v, 0) for v in np.arange(.15, d["h"], .30/mesh.ROUND)], .009, .005, DARK), f)
            if d["h"]+.09 < z1-z0:
                ins.join(P.box(d["w"]*.4, .012, .006, "lightamber", 0, (0, d["h"]+min(.09, (z1-z0-d["h"])*.9)/2, .003)), f)
    for on, sg, upper in zip(clad, (-1, 1), tone):
        if not on:
            continue
        f = panel_frame((0, y+sg*thick/2, z0), (0, sg, 0))
        W = lambda z: rooms._hw(hull, s, z, inset)
        edges = [-9]+[e for d in sorted(doors, key=lambda d: d["x"]) for e in (d["x"]-d["w"]/2-.12, d["x"]+d["w"]/2+.12)]+[9]
        H = z1-z0
        for a, b in zip(edges[::2], edges[1::2]):
            for lo, hi, soft in ((.06, H*.42, 0), (H*.42+.05, H*.70, 1), (H*.70+.02, H-.06, 1)):
                w = min(W(z0+lo), W(z0+hi), W(z0+(lo+hi)/2))-.05
                p, q = max(a, -w), min(b, w)
                for x, gw, gh in gaps:                            # none across the way of a leg
                    if lo < gh and x-gw/2 < q and x+gw/2 > p:
                        p, q = (p, min(q, x-gw/2-.02)) if x > 0 else (max(p, x+gw/2+.02), q)
                if q-p < .16:
                    continue
                edge = [(W(z0+z)-.05, z) for z in np.linspace(lo+.004, hi-.004, 4)]
                for e in (-1, 1):                                 # what is left between square panels and the curve of the hull
                    if (e < 0) == (a < -8) and (e > 0) == (b > 8) and max(x for x, _ in edge) > w+.05:
                        o = [(w+.004, edge[0][1])]+[(max(x, w+.006), z) for x, z in edge]+[(w+.004, edge[-1][1])]
                        o = [(sg*-e*x, z) for x, z in o]
                        ins.join(P.slab(o[::-sg*e], .001, .013, upper if soft else HARD), f)
                n = max(1, round((q-p)/1.3))
                for k in range(n):
                    c0, c1 = p+(q-p)*k/n+.015, p+(q-p)*(k+1)/n-.015
                    g = plate(c1-c0, hi-lo, upper) if soft and upper is not HARD else quilt(c1-c0, hi-lo) if soft else plate(c1-c0, hi-lo)
                    ins.join(g.at(sg*-(c0+c1)/2, (lo+hi)/2, .001), f)


def cross_wall(hull, s, x0, x1, z0, z1, thick=.06, inset=.12, mat="composite"):
    """Closed wall across part of the ship at s, from x0 (towards the middle) to the hull or x1, whichever comes first."""
    sg, y = (1 if x1 > x0 else -1), s-hull.o
    zs = np.linspace(z0, z1, 17)
    out = [sg*min(abs(x1), rooms._hw(hull, s, z, inset)) for z in zs]
    v = [(x, y+e, z) for e in (-thick/2, thick/2) for z, w in zip(zs, out) for x in (x0, w)]
    n = 2*len(zs)
    f = []
    for i in range(len(zs)-1):
        a = (2*i, 2*i+1, 2*i+3, 2*i+2)
        f += [a[::sg], tuple(n+k for k in a[::-sg]), (2*i, 2*i+2, n+2*i+2, n+2*i)[::sg]]
    return Mesh().add(v, f, mat)


def side_wall(ship, hull, x, s0, s1, z0, z1, doors=(), thick=.09, mat="composite", clad=True):
    """Wall along the ship at x, with sliding doors: (name, s, width, height, joins)."""
    ins, a, y = ship.inside, s0, lambda s: s-hull.o
    def bit(p, q, lo, hi):
        ins.join(P.box(thick, q-p, hi-lo, mat, 0, (x, y((p+q)/2), (lo+hi)/2)))
        ship.solid((x, y((p+q)/2), (lo+hi)/2), (thick, q-p, hi-lo))
        if fine() and clad and q-p > .3 and hi-lo > .9:
            n, H = max(1, round((q-p)/1.3)), hi-lo
            for sg in (-1, 1):
                f = panel_frame((x+sg*thick/2, 0, lo), (sg, 0, 0))
                for k in range(n):
                    c0, c1 = p+.06+(q-p-.12)*k/n+.012, p+.06+(q-p-.12)*(k+1)/n-.012
                    ins.join(plate(c1-c0, H*.38).at(sg*y((c0+c1)/2), H*.22, .001), f).join(plate(c1-c0, H*.52, QUILT, .012, .03, .5).at(sg*y((c0+c1)/2), H*.70, .001), f)
    for name, s, w, h, joins in sorted(doors, key=lambda d: d[1]):
        if s-w/2-a > .02:
            bit(a, s-w/2, z0, z1)
        bit(s-w/2, s+w/2, z0+h, z1)
        ins.join(P.door_frame(w, h, thick+.05, TITAN, .05).turned("z", 90).at(x, y(s), z0))
        d = ship.part(name, (x, y(s), z0), where="inside")
        d.join(leaf(w-.01, h-.01, .034, False).turned("z", 90))
        ship.moves(d, name, slide=w*.98, axis="y")
        ship.door(name, (x, y(s), z0), (w, h), joins)
        ship.solid((x, y(s), z0+h/2), (.04, w, h), door=name)
        a = s+w/2
    bit(a, s1, z0, z1)


# ---------------------------------------------------------------- things on machines
def gauge(r=.04, turn=30, face=PALE):
    """Round dial on z = 0."""
    m = P.lathe([(r*1.2, 0), (r*1.2, .010), (r*1.12, .018), (r*.98, .018), (r*.94, .008), (0, .008)], [TITAN]*4+[face], 28)
    if fine():
        for k in range(0, 9, 2 if spare() else 1):
            a = math.radians(225-270*k/8)
            m.join(P.box(r*.16, r*(.07 if k % 2 else .10), .0012, REDP if k > 6 else pal(INK, .5)).moved(chain(rot("z", math.degrees(a)), T(r*.76, 0, .0090))))
        m.join(P.slab([(-r*.06, -r*.22), (r*.06, -r*.22), (r*.02, r*.74), (-r*.02, r*.74)], .0100, .0116, REDP).turned("z", turn)).join(P.cyl(r*.12, .006, DARK, 12).at(0, 0, .008))
    return m


def lights(n=3, pitch=.03, mats=("lightgreen", "lightgreen", "lightamber")):
    """Row of status lamps in their bezels, on z = 0."""
    m = Mesh()
    for k in range(n if fine() else 0):
        x = (k-(n-1)/2)*pitch
        if spare():
            m.join(P.lathe([(.010, 0), (.0075, .007), (0, .012)], [STEEL, mats[k % len(mats)]], 9).at(x, 0, 0))
            continue
        m.join(P.lathe([(.010, 0), (.010, .006), (.007, .008)], STEEL, 14).at(x, 0, 0)).join(P.lathe([(.007, .004), (.0065, .009), (.004, .012), (0, .013)], mats[k % len(mats)], 12).at(x, 0, 0))
    return m


def toggle(mat=STEEL, up=1, guard=None):
    """Lever switch on z = 0, with an optional flip-up guard."""
    if spare():
        m = P.lathe([(.009, 0), (.007, .008), (0, .009)], STEEL, 8).join(P.lathe([(.003, .006), (.005, .034), (0, .038)], mat, 7).turned("x", -18*up))
    else:
        m = P.cyl(.009, .008, STEEL, 12).join(P.rod((0, 0, .006), (0, up*.011, .032), .0032, mat, 8)).join(P.lathe([(0, 0), (.0048, .002), (.0048, .008), (0, .010)], mat, 10).at(0, up*.011, .028))
    if guard:
        for x in (-.013, .013):
            m.join(P.box(.003, .034, .024, guard, .001, (x, 0, .012)))
        m.join(P.box(.029, .004, .030, guard, .001).turned("x", 35).at(0, .022, .032))
    return m


def handwheel(r=.05, mat=REDP):
    """Valve wheel on its stem, standing on z = 0."""
    m = P.cyl(r*.18, r*.9, STEEL, 12).join(P.cyl(r*.36, r*.35, TITAN, 6))
    ring = [(r*math.cos(a), r*math.sin(a), r*.85) for a in np.linspace(0, 2*math.pi, 25)]
    m.join(P.tube(ring, r*.12, mat, 10)).join(P.cyl(r*.26, r*.22, mat, 14).at(z=r*.74))
    for k in range(3 if fine() else 0):
        m.join(P.rod((0, 0, r*.85), (r*math.cos(k*2.1), r*math.sin(k*2.1), r*.85), r*.08, mat, 8))
    return m


def tag(text, w, h, color, ink=PALE):
    """Label plate with raised letters, on z = 0."""
    m = P.slab(P.rounded(w, h, h*.2), 0, .004, pal(color, .5))
    if fine():
        m.join(K.letters(text, h*.5, ink).at(0, 0, .0055))
        for x in (-1, 1):
            m.join(K.bolt(.0045, .002, STEEL, False).at(x*(w/2-h*.28), 0, .004))
    return m


def status(w=.24, h=.16, screen=True):
    """Small control box: a lit trace, lamps, switches and a dial, on z = 0."""
    m = P.box(w, h, .035, DARK, .008, (0, 0, .0175))
    if fine():
        m.join(plate(w-.016, h-.016, HARD, .004, .008, 0).at(0, 0, .034))
        if screen:
            sw, sh = w*.50, h*.50
            m.join(P.slab(P.rounded(sw, sh, .008), .037, .041, pal("#0A1A17", .2)).at(-w*.17, h*.16, 0))
            p = [(-w*.17-sw*.42+sw*.84*t, h*.16+sh*.28*math.sin(t*11)*math.exp(-3*(t-.5)**2), .0418) for t in np.linspace(0, 1, 15)]
            m.join(P.tube(p, .0014, "lightgreen", 6))
        m.join(gauge(min(w, h)*.17, -40).at(w*.29, h*.16, .038))
        m.join(lights(3, w*.13).at(-w*.22, -h*.27, .038))
        for k, x in enumerate((.10, .22, .34)):
            m.join(toggle(ORANGE if k == 2 else STEEL, 1 if k else -1).at(w*x, -h*.27, .038))
    return m


def louvre(w, h, n=None, mat=HARD):
    """Vent with slanting slats, on z = 0."""
    m = P.ring(P.rounded(w, h, .012), P.rounded(w-.03, h-.03, .006), 0, .014, mat).join(P.box(w-.03, h-.03, .002, BLACK, 0, (0, 0, .001)))
    for y in np.linspace(-h/2+.03, h/2-.03, n or max(2, round(h/.028))) if fine() else ():
        m.join(P.box(w-.032, .020, .003, mat).turned("x", -40).at(0, y, .009))
    return m


def plug(r=.014):
    """Screw-on cable connector on z = 0."""
    return P.lathe([(r*1.35, 0), (r*1.35, .006), (r, .008), (r, .030), (r*.62, .044), (r*.62, .052)], [STEEL, STEEL, TITAN, DARK, BLACK], 14)


def loom(points, r=.009, mat=BLACK):
    """Cable with a connector at each end."""
    m = P.tube(points, r, mat, 10, .06)
    if fine():
        for a, b in ((points[0], points[1]), (points[-1], points[-2])):
            m.join(plug(r*1.5), P.between(a, b))
    return m


def vessel(r, h, mat, dome=.35, n=40):
    """Pressure vessel standing on z = 0 with domed ends."""
    d = r*dome
    e = [(r*math.cos(a), d*math.sin(a)) for a in np.linspace(0, math.pi/2, 7 if fine() else 3)]
    return P.lathe([(x, d-z) for x, z in e[::-1]]+[(x, h-d+z) for x, z in e], mat, n)


def band(r, w=.03, t=.006, mat=TITAN, clamp=True):
    """Strap round a vessel, middle on z = 0, with its screw."""
    m = P.lathe([(r, -w/2), (r+t, -w/2), (r+t, w/2), (r, w/2)], mat, 24 if r < .15 else 40)
    if clamp and fine():
        m.join(P.box(.02, .05, w*.8, mat, .003, (r+.012, 0, 0))).join(P.rod((r+.014, -.04, 0), (r+.014, .04, 0), .005, STEEL, 8))
    return m


def flanges(r, n=12, t=.014, mat=TITAN, over=.022):
    """Bolted joint round a pipe or vessel, middle on z = 0."""
    k = 24 if r < .15 else 40
    m = P.lathe([(r, -t), (r+over, -t), (r+over, t), (r, t)], mat, k).join(P.lathe([(r+over+.0006, -.0012), (r+over+.0006, .0012)], BLACK, k))
    n = max(6, n//2) if spare() else n
    return m.join(bolts(K.round_about(r+over*.55, n, t), over*.22, .007, STEEL, False)).join(bolts(K.round_about(r+over*.55, n, t), over*.22, .007, STEEL, False).turned("x", 180))


def coil(r, h, turns, wire, mat=COPPER):
    """Winding round z, from z = 0 to h."""
    k = 5 if spare() else 9
    return P.tube([(r*math.cos(a), r*math.sin(a), h*a/(2*math.pi*turns)) for a in np.linspace(0, 2*math.pi*turns, round(turns*k)+1)], wire, mat, 6)


def insulator(r, h, mat=SHELL, n=5):
    """Ribbed ceramic post on z = 0."""
    p = []
    for k in range(n):
        z = h*k/n
        p += [(r*.6, z), (r, z+h/n*.25), (r, z+h/n*.45), (r*.6, z+h/n*.8)]
    return P.lathe(p+[(r*.6, h)], mat, 20, True, True)


# ---------------------------------------------------------------- the eight machines
LABEL = {"reactor": "#8A6A1E", "cooler": "#2F6680", "shield": "#5B6A74", "long_drive": "#5D4070",
         "air_plant": "#3E6E6A", "scanner": "#3C5F52", "engines": RED, "tanks": "#8A6426"}
NAME = {"long_drive": "LONG DRIVE", "air_plant": "AIR"}
USE = {"long_drive": "drive", "air_plant": "air"}                # the words the Tern uses


def rack(w, h, d):
    """Open frame of bolted metal posts with a woven back plate. x middle, y up from 0, z out from 0."""
    m = P.box(w-.02, h-.02, .02, "composite", .004, (0, h/2, .012))
    b = .032
    for sx in (-1, 1):
        x = sx*(w/2-b/2)
        for z in (b/2+.004, d-b/2):
            m.join(P.box(b, h, b, TITAN, .005, (x, h/2, z)))
        for y in (b/2, h-b/2):
            m.join(P.box(b*.9, b*.9, d-2*b, TITAN, .004, (x, y, d/2)))
        if fine():
            for y, e in ((b, 1), (h-b, -1)):                     # corner gussets
                m.join(P.slab([(0, 0), (.09, 0), (0, .09)][::e], -.0035, .0035, TITAN).moved(np.array([[0, 0, 1, x+sx*b/2], [0, e, 0, y], [-1, 0, 0, d-b], [0, 0, 0, 1.0]])))
            m.join(bolts([(x, y, d) for y in (.05, h*.33, h*.67, h-.05)], .008, .006, STEEL))
    for y in (b/2, h-b/2):
        m.join(P.box(w-2*b, b*.9, b*.9, TITAN, .004, (0, y, d-b/2)))
        m.join(P.box(w-2*b, .042, d-.02, DARK, .003, (0, .026, d/2-.01))) if y < h/2 else None
    return m


def _reactor(m, w, h, d):
    y0, c = .045, d*.54
    r = min(d*.36, w*.26)
    tall = h-.16
    n = max(6, round(r*36))
    up = lambda g, y, x=0: m.join(g, chain(T(x, y, c), UPRIGHT))
    up(P.cyl(r*.94, .05, TITAN, 36, bevel=.008), y0)
    up(vessel(r*.86, tall*.80, "darkmetal"), y0+.03)
    up(P.lathe([(r*.90, 0), (r*.90, tall*.07)], "lightcool", 40), y0+tall*.40)           # the core shows through a slit
    for k in range(n):
        a = 2*math.pi*k/n
        m.join(P.box(r*.10, tall*.09, r*.10, TITAN, .004, (r*.93*math.cos(a), y0+tall*.435, c+r*.93*math.sin(a))))
    for a, b in ((.10, .38), (.49, .68)):                                               # foil jackets between straps
        up(P.lathe([(r*.88, 0), (r*.96, .012), (r*.96, tall*(b-a)-.012), (r*.88, tall*(b-a))], "foil", 40), y0+tall*a)
        for t in (.2, .8):
            up(band(r*.96, .022, .005, TITAN), y0+tall*(a+(b-a)*t))
    for t in (.09, .39, .48, .69):
        up(flanges(r*.88, n*2, .010, TITAN, r*.13), y0+tall*t)
    for x, z, _ in [(0, 0, 0)]+K.round_about(r*.45, 6):                                 # rod drives on the lid
        m.join(P.cyl(r*.10, tall*.14, STEEL, 14, bevel=.004), chain(T(x, y0+tall*.78, c+z), UPRIGHT)).join(P.cyl(r*.13, .02, DARK, 6), chain(T(x, y0+tall*.80, c+z), UPRIGHT))
        m.join(P.lathe([(r*.05, 0), (r*.05, .012), (0, .016)], "lightamber", 10), chain(T(x, y0+tall*.92, c+z), UPRIGHT))
    e = w/2-.075                                                                        # hot and cold lines to the back plate
    for sx, mat in ((-1, BRONZE), (1, STEEL)):
        for t, z in ((.18, c+r*.2), (.58, c-r*.1)):
            m.join(pipe([(sx*r*.80, y0+tall*t, z), (sx*e, y0+tall*t, z), (sx*e, y0+tall*t+tall*.10, z), (sx*e, y0+tall*t+tall*.10, .022)], r*.11, mat, .05))
        m.join(handwheel(r*.22).at(sx*e, y0+tall*.63, z+r*.09))
    if w > 1.1:
        for sx in (-1, 1):
            X = sx*(r+(w/2-r)*.55)
            up(vessel((w/2-r)*.26, tall*.62, SHELL), y0+.06, X)
            for t in (.16, .5):
                up(band((w/2-r)*.26, .03), y0+tall*t, X)
            m.join(pipe([(X, y0+tall*.62+.05, c), (X, y0+tall*.74, c), (sx*r*.6, y0+tall*.74, c)], r*.09, BRONZE, .08))
    m.join(status(min(.24, w*.34), .15).at(0, y0+tall*.24, c+r*1.0))
    m.join(P.box(.06, .08, r*.06+.02, DARK, 0, (0, y0+tall*.24, c+r*.97)))


def _cooler(m, w, h, d):
    x0, x1, y0, y1, c = -w/2+.06, w/2-.06, h*.34, h-.12, d*.50
    n = max(14, round((x1-x0)/.032)) if fine() else 4
    t = d*.42
    for k in range(n):
        m.join(P.box(.004, y1-y0, t, COPPER, 0, (x0+(x1-x0)*(k+.5)/n, (y0+y1)/2, c)))
    for y in np.linspace(y0+.05, y1-.05, max(3, round((y1-y0)/.11))):
        m.join(P.rod((x0, y, c+t*.3), (x1, y, c+t*.3), .011, STEEL, 12)).join(P.rod((x0, y, c-t*.2), (x1, y, c-t*.2), .011, STEEL, 12))
    for x in (x0, x1):
        m.join(P.box(.035, y1-y0+.05, t+.04, TITAN, .008, (x, (y0+y1)/2, c)))
    for y in (y0-.012, y1+.012):
        m.join(P.box(x1-x0, .024, t+.05, TITAN, .006, (0, y, c)))
    f = c+t/2+.012                                                                      # two fans on the front
    q = max(1, round((x1-x0)/(y1-y0)))
    R = min((x1-x0)/q, y1-y0)*.42
    for k in range(q):
        X = x0+(x1-x0)*(k+.5)/q
        Y = (y0+y1)/2
        m.join(P.lathe([(R*.98, 0), (R*1.06, 0), (R*1.06, .035), (R*1.02, .042), (R*.98, .035)], DARK, 40), T(X, Y, f))
        if fine():
            for j in range(9):
                m.join(P.slab([(R*.24, -R*.06), (R*.94, -R*.16), (R*.94, R*.16), (R*.24, R*.06)], -.0015, .0015, HARD).moved(chain(T(X, Y, f+.014), rot("z", 40*j), rot("x", 28))))
            for a in (.36, .62, .86):
                m.join(P.tube([(X+R*a*math.cos(b), Y+R*a*math.sin(b), f+.036) for b in np.linspace(0, 2*math.pi, 29)], .0022, STEEL, 6))
            for a in range(4):
                m.join(P.rod((X, Y, f+.036), (X+R*math.cos(a*1.571+.78), Y+R*math.sin(a*1.571+.78), f+.036), .003, STEEL, 6))
        m.join(P.cyl(R*.25, .030, DARK, 24, bevel=.004).at(X, Y, f+.006))
    X, r = -w*.20, min(.075, h*.09)                                                     # pump and header tank below
    m.join(P.cyl(r, w*.30, "darkmetal", 28, bevel=.006).moved(chain(T(X-w*.15, h*.17, c), rot("y", 90))))
    for k in range(7 if fine() else 0):
        m.join(P.lathe([(r, -.003), (r*1.12, -.003), (r*1.12, .003), (r, .003)], DARK, 28).moved(chain(T(X-w*.11+w*.022*k, h*.17, c), rot("y", 90))))
    m.join(P.lathe([(r*1.25, 0), (r*1.35, .02), (r*1.35, .05), (r*1.1, .07), (r*.4, .075)], CASTP, 28, True, True).moved(chain(T(X+w*.15, h*.17, c), rot("y", 90))))
    for z in (-r*.6, r*.6):
        m.join(P.box(w*.24, h*.17-r-.03, .03, TITAN, .004, (X, (h*.17-r)/2+.02, c+z)))
    b = X+w*.15+.035
    m.join(pipe([(b, h*.17+r*1.2, c), (b, y0-.10, c), (x1-.05, y0-.10, c), (x1-.05, y0-.024, c)], .018, BRONZE, .05))
    m.join(pipe([(b+.045, h*.17, c), (w/2-.10, h*.17, c), (w/2-.10, h*.17, .022)], .018, STEEL, .05))
    m.join(pipe([(x0+.05, y0-.024, c), (x0+.05, h*.17+r+.05, c), (x0+.05, h*.17+r+.05, .022)], .018, STEEL, .05))
    m.join(status(min(.22, w*.3), .12).at(w*.24, h*.17, d-.06)).join(P.box(.14, .08, d-.071, DARK, 0, (w*.24, h*.17, d/2-.0145)))


CASTP = pal("#77766F", .5, .6)


def _shield(m, w, h, d):
    c, y0 = d*.52, .045
    n = max(1, round(w/.8))
    for i in range(n):
        X = (i-(n-1)/2)*w/n
        r = min(d*.38, w/n*.33)
        H = h-.17
        up = lambda g, y, x=X: m.join(g, chain(T(x, y, c), UPRIGHT))
        up(insulator(r*.42, H, n=9), y0)
        up(P.cyl(r*.95, .035, TITAN, 32, bevel=.006), y0)
        k = 3
        for j in range(k):                                                               # wound rings, each clamped to the post
            y, R, a = y0+H*(j+.62)/(k+.25), r*.74, r*.24
            up(P.lathe([(R+a*math.cos(t), a*math.sin(t)) for t in np.linspace(-math.pi, math.pi, (9 if spare() else 17) if fine() else 7)], COPPER, 40), y)
            for q in range((6 if spare() else 12) if fine() else 0):
                t = math.radians((60 if spare() else 30)*q)
                ring = [((R+a*1.05*math.cos(b))*math.cos(t), a*1.05*math.sin(b), (R+a*1.05*math.cos(b))*math.sin(t)) for b in np.linspace(0, 2*math.pi, 8 if spare() else 11)]
                m.join(P.tube(ring, a*.12, BRONZE, 5 if spare() else 6).at(X, y, c))
            for q in range(3):
                t = math.radians(120*q+30)
                m.join(P.rod((X+r*.2*math.cos(t), y, c+r*.2*math.sin(t)), (X+R*.72*math.cos(t), y, c+R*.72*math.sin(t)), r*.05, TITAN, 10))
            m.join(loom([(X-r*.98, y, c), (X-w/n*.5+.06, y, c), (X-w/n*.5+.06, y+.06, .02)], .010, ORANGE))
        up(P.lathe([(0, 0), (r*.5, 0), (r*.5, .02), (r*.2, .05), (0, .055)], "lightcool", 28), y0+H-.02)
        for q in (-1, 1):                                                                # tie rods
            m.join(P.rod((X+q*r*1.12, y0, c+r*.3), (X+q*r*1.12, h-.05, c+r*.3), .010, STEEL, 12))
        m.join(P.box(r*2.4, .02, .05, TITAN, .004, (X, h-.055, c+r*.3)))
        for q in range(4 if fine() else 0):                                              # charge store on the back plate
            m.join(P.cyl(.032, .07, SHELL, 20, bevel=.004).at(X+w/n*.5-.09, y0+.10+q*.09, .022)).join(P.cyl(.008, .02, COPPER, 8).at(X+w/n*.5-.09, y0+.10+q*.09, .092))
    m.join(status(min(.22, w*.3), .13).at(w/2-.16, h*.40, d-.045)).join(P.box(.03, .04, d-.050, DARK, 0, (w/2-.16, h*.40, d/2-.005)))


def _long_drive(m, w, h, d):
    c, y = d*.53, h*.52
    r, L = min(h*.27, d*.37), w-.18
    side = lambda g, x: m.join(g, chain(T(x, y, c), rot("y", 90)))
    side(vessel(r*.80, L, "darkmetal", .5), -L/2)
    n = max(5, 2*round(L/.24)+1)
    for k in range(n):
        x = -L*.36+L*.72*k/(n-1)
        col = pal(mix(["#8A6A3E", "#7D5870", "#5C5C8C", "#7D5870", "#8A6A3E"], k/(n-1)), .32, .85)
        q = min(.045, L*.72/n*.36)
        side(P.lathe([(r*.80, -q), (r*.96, -q), (r*1.02, -q*.5), (r*1.02, q*.5), (r*.96, q), (r*.80, q)], col, 48), x)
        if fine():
            m.join(P.box(q*1.2, .03, .03, TITAN, .004, (x, y+r*1.03, c))).join(P.box(q*1.2, .03, .03, TITAN, .004, (x, y-r*1.03, c)))
    for x in (-L*.40, L*.40):
        side(flanges(r*.80, 14, .012, TITAN, r*.2), x)
    side(P.lathe([(r*.83, -.008), (r*.83, .008)], "lightcool", 40), 0) if n % 2 == 0 else None
    m.join(P.rod((-L*.38, y+r*1.09, c), (L*.38, y+r*1.09, c), .012, ORANGE, 12))
    for x in (-L*.30, L*.30):                                                            # saddles
        m.join(P.slab([(-r*.9, 0), (r*.9, 0), (r*.62, y-r*.86), (-r*.62, y-r*.86)], -.02, .02, TITAN).moved(np.array([[0, 0, 1, x], [0, 1, 0, .03], [1, 0, 0, c], [0, 0, 0, 1.0]])))
    for sx in (-1, 1):                                                                   # cold lines, lagged white
        X = sx*(L*.5-.01)
        m.join(P.tube([(sx*L*.42, y+r*.4, c), (X+sx*.05, y+r*.4, c), (X+sx*.05, h-.13, c), (X+sx*.05, h-.13, .022)], .021, FROST, 14, .05))
        m.join(collar(.021).at(X+sx*.05, h-.13, .022))
        for k in range(3 if fine() else 0):
            m.join(P.lathe([(.019, -.008), (.026, 0), (.019, .008)], STEEL, 16).moved(chain(T(X+sx*.05, y+r*.4+.05+k*.05, c), UPRIGHT)))
        m.join(loom([(sx*L*.18, y-r*.95, c+.03), (sx*L*.18, .11, c+.05), (sx*L*.44, .11, c+.05), (sx*L*.44, .11, .03)], .010, ORANGE if sx > 0 else BLACK))
    m.join(status(min(.26, w*.32), .13).at(0, .115, d-.05)).join(P.box(.05, .09, d*.4, DARK, 0, (0, .085, d-.05-d*.2)))


def _air_plant(m, w, h, d):
    c, n = d*.52, max(3, round(w/.25))
    x0, W = -w/2+.05, w-.10
    a = min(W/n*.36, d*.30)
    H = h*.52
    m.join(P.box(W, h*.24, d*.70, HARD, .012, (0, .045+h*.12, c)))                         # fan box with filters in drawers
    q = max(2, round(w/.4))
    for k in range(q):
        X = x0+W*(k+.5)/q
        if k == 0:
            m.join(louvre(W/q-.05, h*.18).at(X, .045+h*.12, c+d*.35))
        else:
            m.join(plate(W/q-.04, h*.18, SHELL, .012, .012, 0).at(X, .045+h*.12, c+d*.35)).join(grip(min(.12, W/q*.5), ORANGE, .007, .030).at(X, .045+h*.12, c+d*.35+.012))
    y0 = .045+h*.24
    for k in range(n):                                                                   # scrubbers
        X = x0+W*(k+.5)/n
        up = lambda g, y: m.join(g, chain(T(X, y, c), UPRIGHT))
        up(P.cyl(a*1.06, .03, DARK, 32, bevel=.005), y0)
        up(P.lathe([(a, 0), (a, H*.80), (a*.92, H*.88), (a*.45, H*.94), (a*.40, H)], [SHELL if k % 3 else pal("#3E6E6A", .5)]*4, 36), y0+.03)
        for t in (.14, .62):
            up(band(a, .022), y0+.03+H*t)
        up(P.lathe([(a*1.001, 0), (a*1.001, .05)], LINEP, 36), y0+.03+H*.34)
        up(P.cyl(a*.52, .025, STEEL, 6), y0+.03+H*.97)
        m.join(P.tube([(X, y0+.05+H, c), (X, h-.075, c), (X, h-.075, .06)], a*.30, pal("#141413", .75), 14, a*.7))
        for j in range(7 if fine() else 0):                                              # ribs of the hose
            m.join(P.lathe([(a*.30, -.004), (a*.36, 0), (a*.30, .004)], pal("#22211F", .8), 16).moved(chain(T(X, h-.075, .09+j*(c-.13)/7), np.eye(4))))
    m.join(P.box(W, a*1.0, .05, TITAN, .008, (0, h-.075, .045)))
    m.join(gauge(min(.035, a*.5), 20).at(x0+W/n, y0+H*.55, c+a*.62)).join(P.rod((x0+W/n, y0+H*.55, .02), (x0+W/n, y0+H*.55, c+a*.62+.009), .010, STEEL, 10))
    m.join(lights(3).at(x0+W*.25, .045+h*.12+h*.105, c+d*.35))


def _scanner(m, w, h, d):
    cols, n = max(1, round(w/.75)), max(3, round((h-.14)/.15))
    H = (h-.13)/n
    for i in range(cols):
        W = (w-.09)/cols
        X = -w/2+.045+W*(i+.5)
        for k in range(n):
            y, e, z = .05+H*(k+.5), H-.012, d-.075
            m.join(P.box(W-.012, e, z-.02, DARK, .004, (X, y, z/2+.010))).join(P.box(W-.006, e, .012, HARD, .003, (X, y, z)))
            if not fine():
                continue
            f, g, kind = T(X, y, z+.006), Mesh(), (k*2+i) % 4
            for sx in (-1, 1):
                g.join(grip(e*.62, STEEL, .005, .024).turned("z", 90).at(sx*(W/2-.026), 0, 0))
                g.join(bolts([(sx*(W/2-.010), s*(e/2-.012), 0) for s in (-1, 1)], .0045, .0025, STEEL, False))
            u = W-.10
            if kind == 0:                                                                # sweep display
                r = e*.36
                g.join(P.lathe([(r*1.14, 0), (r*1.14, .008), (r, .008), (r, .003), (0, .003)], [STEEL]*3+[pal("#0A1A17", .2)], 32).at(-u*.28, 0, 0))
                g.join(P.slab([(0, 0), (r*.94, 0), (r*.66, r*.66)], .0036, .0044, "lightgreen").turned("z", 25).at(-u*.28, 0, 0))
                for q in (.35, .7):
                    g.join(P.lathe([(r*q, .0036), (r*q+.0012, .0036)][::-1], "lightgreen", 32).at(-u*.28, 0, 0))
                for q in range(6):
                    g.join(P.lathe([(.011, 0), (.010, .014), (0, .015)], BLACK, 14).at(u*(.04+.13*(q % 3)), e*(.2 if q < 3 else -.2), 0)).join(P.box(.002, .009, .001, PALE).at(u*(.04+.13*(q % 3)), e*(.2 if q < 3 else -.2)+.004, .0155))
            elif kind == 1:                                                              # patch bay
                for q in range(max(6, round(u/.045))):
                    x = -u*.46+q*.045
                    for s in (-.2, .2):
                        g.join(P.lathe([(.009, 0), (.009, .004), (.005, .004), (.005, .001), (0, .001)], [STEEL]*3+[BLACK], 12).at(x, e*s, 0))
                for a, b, mat in ((1, 4, ORANGE), (0, 3, BLACK), (2, 5, BRONZE)):
                    p, q = (-u*.46+a*.045, e*.2), (-u*.46+b*.045, -e*.2)
                    g.join(P.tube([(*p, .002), (*p, .035), ((p[0]+q[0])/2, -e*.34, .040), (*q, .035), (*q, .002)], .0042, mat, 8, .02))
            elif kind == 2:                                                              # cooling slots and lamps
                for q in range(round(u*.55/.016)):
                    g.join(P.box(.006, e*.6, .008, BLACK, 0, (-u*.46+q*.016, 0, -.002)))
                g.join(lights(4, .028, ("lightgreen", "lightgreen", "lightamber", "lightgreen")).at(u*.34, e*.2, 0)).join(toggle().at(u*.28, -e*.2, 0)).join(toggle(ORANGE, -1).at(u*.40, -e*.2, 0))
            else:                                                                        # bar meters
                for q in range(8):
                    a = .25+.6*abs(math.sin(q*1.7+i))
                    x = -u*.42+q*.034
                    g.join(P.box(.020, e*.70, .002, BLACK, 0, (x, 0, .001))).join(P.box(.013, e*.64*a, .002, "lightgreen" if a < .7 else "lightamber", 0, (x, -e*.32+e*.32*a, .0025)))
                g.join(gauge(e*.26, -70).at(u*.36, 0, 0))
            m.join(g, f)


def _engines(m, w, h, d):
    c, n = d*.55, max(2, round(w/.55))
    for i in range(n):                                                                   # turbopumps
        X, r = -w/2+w*(i+.5)/n, min(w/n*.30, d*.33)
        y = h*.34
        for g, z in ((P.cyl(r*.55, d*.36+.01, "darkmetal", 28, bevel=.006), .02), (flanges(r*.55, 10, .010, TITAN, r*.22), .03+d*.36)):
            m.join(g.at(X, y, z))
        rad = [(r*(.62+.36*t), a) for t, a in zip(np.linspace(0, 1, 25), np.linspace(.2, 2*math.pi+.2, 25))]          # snail-shaped housing
        m.join(P.tube([(X+q*math.cos(a), y+q*math.sin(a), c) for q, a in rad], r*.24, CASTP, 16))
        m.join(P.cyl(r*.80, r*.34, CASTP, 36, bevel=.012).at(X, y, c-r*.17)).join(P.lathe([(r*.46, 0), (r*.46, .03), (r*.38, .045), (r*.30, .045), (r*.26, .01), (0, .01)], [TITAN]*4+[BLACK], 28).at(X, y, c+r*.15))
        m.join(bolts(K.round_about(r*.62, 10, 0), .008, .008).at(X, y, c+r*.17))
        m.join(P.box(r*1.2, y-r*.6, .05, TITAN, .006, (X, (y-r*.6)/2+.02, c-r*.1)))
        a = rad[-1][1]
        px, py = X+r*.98*math.cos(a), y+r*.98*math.sin(a)
        m.join(pipe([(px, py, c), (px, h-.135-d*.095, c)], r*.20, BRONZE, .08))
        m.join(P.cyl(r*.34, r*.55, TITAN, 24, bevel=.006).moved(chain(T(px, h*.52, c), UPRIGHT, T(0, 0, -r*.27)))).join(handwheel(r*.38).at(px, h*.52, c+r*.30))    # valve in the line
        m.join(P.box(r*.5, r*.9, r*.5, DARK, .012, (px-r*.56, h*.52, c))).join(loom([(px-r*.56, h*.52+r*.45, c), (px-r*.56, h*.80, c), (px-r*.56, h*.80, .02)], .009, ORANGE))
    y = h-.135
    m.join(P.rod((-w/2+.05, y, c), (w/2-.05, y, c), d*.095, "bare", 28))                   # manifold across the top
    for x in (-w/2+.05, w/2-.05):
        m.join(flanges(d*.095, 8, .008, TITAN, .018).moved(chain(T(x*.985, y, c), rot("y", 90))))
    for i in range(n*2):
        x = -w/2+w*(i+.5)/(2*n)
        m.join(gauge(.030, 60-40*i).at(x, y, c+d*.10)).join(P.cyl(.012, .03, STEEL, 10).at(x, y, c+d*.075))


def _tanks(m, w, h, d):
    n, c = max(2, round(w/.42)), d*.52
    r = min(w/n*.42, d*.42, h*.30)
    y = h*.50
    for i in range(n):
        X = -w/2+.03+(w-.06)*(i+.5)/n
        up = lambda g, z=0: m.join(g, chain(T(X, y+z, c), UPRIGHT))
        k = 13 if fine() else 5
        up(P.lathe([(r*math.cos(a), r*math.sin(a)) for a in np.linspace(-math.pi/2, math.pi/2, k)], "foil", 44))
        up(P.lathe([(r*.995, -.016), (r*1.035, -.012), (r*1.035, .012), (r*.995, .016)], TITAN, 44))
        for a in (0, 90):                                                                # cage straps
            ring = [(r*1.012*math.cos(b), r*1.012*math.sin(b), 0) for b in np.linspace(0, 2*math.pi, 41 if fine() else 13)]
            m.join(P.tube(ring, .007, STEEL, 8).moved(chain(T(X, y, c), rot("y", a+45))))
        up(P.lathe([(r*.20, 0), (r*.20, .035), (r*.12, .045), (r*.12, .07)], TITAN, 20, False, True), r*.97)
        m.join(P.lathe([(r*.80, 0), (r*.88, 0), (r*.70, y-r*.62), (r*.62, y-r*.62)], TITAN, 32).moved(chain(T(X, .03, c), UPRIGHT)))      # skirt
        m.join(bolts(K.round_about(r*.84, 8), .007, .006).moved(chain(T(X, .032, c), UPRIGHT)))
        m.join(gauge(.028, 50-60*i).at(X, y+r+.055, c+r*.13+.012)).join(P.rod((X, y+r+.055, c), (X, y+r+.055, c+r*.13+.021), .008, STEEL, 10))
    a, b = -w/2+.03+(w-.06)*.5/n, w/2-.03-(w-.06)*.5/n
    t = min(h-.07, y+r+.13)
    for X in np.linspace(a, b, n):
        m.join(P.rod((X, y+r+.03, c), (X, t, c), .013, STEEL, 12))
    m.join(P.rod((a, t, c), (b, t, c), .016, STEEL, 14)).join(pipe([((a+b)/2, t, c), ((a+b)/2, t, .022)], .016, STEEL, ends=(0, 1)))
    m.join(handwheel(.032).at((a+b)/2, t, c+.012))
    m.join(status(min(.2, w*.26), .11, False).at((a+b)/2, .12, d-.05)).join(P.box(.05, .09, d*.4, DARK, 0, ((a+b)/2, .085, d-.05-d*.2)))


MACHINE = {"reactor": _reactor, "cooler": _cooler, "shield": _shield, "long_drive": _long_drive, "air_plant": _air_plant,
           "scanner": _scanner, "engines": _engines, "tanks": _tanks}


def unit(ship, use, at, faces, w=.7, h=.8, d=.36, solid=True, name=None, along=0):
    """One of the eight ship parts in an open rack, back against a wall. at: middle of the floor edge
    of its back. Each kind looks like what it is, and pulls out by its orange handles.
    along: how far to the side its control sits, where the middle is out of reach."""
    big = 2.2 if w > 1.5 else 1                                   # big ships have the same machines, only larger
    w, h, d = w/big, h/big, d/big
    keep = mesh.ROUND
    mesh.ROUND *= big**.15
    m = rack(w, h, d)
    MACHINE[use](m, w, h, d)
    mesh.ROUND = keep
    f = panel_frame(at, faces) @ np.diag([big, big, big, 1.0])
    for sx in (-1, 1):
        m.join(grip(.18, ORANGE, .011, .042).moved(chain(T(sx*(w/2-.016), h*.5, d), rot("z", 90))))
    m.join(tag(NAME.get(use, use.upper()), min(.30, w*.5), .034, LABEL[use]).at(0, h-.016, d))
    ship.inside.join(m, f)
    w, h, d = w*big, h*big, d*big
    if solid:
        box_solid(ship, at, faces, w, h, d)
    f = np.asarray(faces, float)/np.linalg.norm(faces)
    ship.term(name or f"term_{use}", tuple(np.asarray(at, float)+f*(d+.02)+np.array([-f[1]*along, f[0]*along, h*.6])), USE.get(use, use), tuple(f))


def fuses(ship, at, faces):
    """Tray of eight glass fuses in clips, on brackets."""
    m = P.box(.62, .20, .018, "composite", .006, (0, 0, .012)).join(P.box(.62, .016, .20, TITAN, .004, (0, -.10, .10)))
    m.join(P.box(.62, .03, .012, TITAN, .003, (0, -.115, .19)))
    for x in (-.28, .28):
        m.join(P.slab([(0, 0), (0, -.10), (.16, 0)][::-1], -.004, .004, TITAN).moved(np.array([[0, 0, 1, x], [0, 1, 0, -.108], [1, 0, 0, .012], [0, 0, 0, 1.0]])))
    for k in range(8 if fine() else 0):
        x = -.245+.07*k
        m.join(P.cyl(.016, .10, "glassclear", 16).moved(chain(T(x, -.055, .10), UPRIGHT)))
        m.join(P.cyl(.004, .10, COPPER, 6).moved(chain(T(x, -.055, .10), UPRIGHT))) if spare() else m.join(coil(.007, .10, 4, .0014, COPPER).moved(chain(T(x, -.055, .10), UPRIGHT)))
        for y in (-.075, .040):
            m.join(P.cyl(.019, .024, STEEL, 20, bevel=.003).moved(chain(T(x, y, .10), UPRIGHT)))
            m.join(P.box(.030, .010, .070, BRONZE, .002, (x, y+.012, .055)))
    m.join(tag("FUSES", .16, .028, INK).at(-.2, .080, .021))
    ship.inside.join(m, panel_frame(at, faces))
    ship.term("term_fuses", at, "fuses", faces)


# ---------------------------------------------------------------- cockpit
def screen(ship, name, at, w, h, tilt=20, faces_aft=True, where="inside"):
    """A display on its own part so the interface can draw on it. Tilted back by `tilt` degrees."""
    part = ship.part(name, at, where=where)
    stand = rot("x", 90)
    m = P.ring(P.rounded(w+.05, h+.05, .018), P.rounded(w-.001, h-.001, .004), -.022, .007, BLACK).moved(stand)
    m.join(P.box(w+.03, .012, h+.03, DARK, .004, (0, .020, 0))).join(P.box(w*.7, .05, h*.7, DARK, .012, (0, .05, 0)))
    v = [(-w/2, 0, -h/2), (w/2, 0, -h/2), (w/2, 0, h/2), (-w/2, 0, h/2)]
    m.add(v, [(0, 1, 2, 3)], "screen", [(0, 0), (1, 0), (1, 1), (0, 1)])
    if fine():
        m.join(bolts([(x*(w/2+.0125), y*(h/2+.0125), .007) for x in (-1, 1) for y in (-1, 1)], .0045, .0025, STEEL, False).moved(stand))
        for k in range(6):
            m.join(P.slab(P.rounded(.016, .009, .003), .007, .010, HARD).at((k-2.5)*w/7, -h/2-.0125, 0).moved(stand))
    part.join(m.turned("x", -tilt))
    ship.screen(name, part, (w, h))
    return part


def gaiter(r, h, mat=BLACK):
    """Folded rubber boot round the foot of a lever, on z = 0."""
    p = [(r*1.15, 0), (r*1.15, .005), (r, .006)]
    for k in range(4):
        q = r*(1-.18*k)
        p += [(q*.86, .006+h*(k+.35)/4), (q, .006+h*(k+.6)/4), (q*.80, .006+h*(k+1)/4)]
    return P.lathe(p, mat, 24, cap1=True)


def console(w, l, h, mat="composite"):
    """Side console along Y, middle of its foot on the origin, with a bolted metal top and a hatch in each side."""
    m = P.box(w, l, h, mat, .02, (0, 0, h/2)).join(plate(w-.012, l-.012, HARD, .008, .012, .2).at(0, 0, h-.001))
    for sg in (-1, 1) if fine() else ():
        f = panel_frame((sg*w/2, 0, h*.5), (sg, 0, 0))
        m.join(plate(l*.42, h*.6, HARD, .006, .02).at(-l*.23, 0, 0), f).join(louvre(l*.36, h*.45).at(l*.24, 0, 0), f)
    return m


def stick(ship, at, name="stick"):
    """The control stick: a moving part shaped for a hand."""
    st = ship.part(name, at, where="inside")
    st.join(P.lathe([(.013, -.02), (.013, .06), (.018, .066), (.022, .075), (.0245, .10), (.021, .125), (.023, .150), (.026, .175), (.024, .20), (.014, .212), (0, .215)], BLACK, 24).moved(np.diag([.86, 1.12, 1, 1])))
    st.join(P.lathe([(.034, 0), (.030, .012), (.018, .020)], BLACK, 24).at(0, 0, .058))
    if fine():
        st.join(P.box(.010, .014, .030, ORANGE, .003, (0, .026, .176))).join(P.cyl(.006, .006, REDP, 14).at(-.009, -.006, .211)).join(P.cyl(.007, .004, STEEL, 8).at(.008, .004, .211)).join(P.cyl(.004, .008, DARK, 8).at(.008, .004, .213))
    ship.moves(st, "stick_pitch", turn=-28, axis="x", rest=.5)
    ship.moves(st, "stick_roll", turn=28, axis="y", rest=.5)


def throttle(ship, at, r=.17, bar=0.0, name="lever_throttle"):
    """One big lever in a slotted quadrant. bar: width of a double lever."""
    ins = ship.inside
    x, y, z = at
    a = np.radians(np.linspace(-8, 58, 12))                       # quadrant beside the slot, round the pivot
    for sg in (-1, 1):
        o = [(math.sin(t)*r*.62, math.cos(t)*r*.62) for t in a]
        g = P.slab([(-.03, 0), (r*.62, 0)]+o[::-1], -.004, .004, TITAN)
        ins.join(g.moved(np.array([[0, 0, 1, x+sg*(.020+bar/2)], [1, 0, 0, y], [0, 1, 0, z+.004], [0, 0, 0, 1.0]])))
    lv = ship.part(name, at, where="inside")
    for e in ((-bar/2, bar/2) if bar else (0,)):
        lv.join(P.box(.016, .034, r, TITAN, .004, (e, 0, r/2)))
    grip = P.lathe([(0, -.050-bar/2), (.014, -.048-bar/2), (.021, -.036-bar/2), (.023, 0), (.021, .036+bar/2), (.014, .048+bar/2), (0, .050+bar/2)], ORANGE, 24).moved(np.diag([1, 1.25, 1, 1]))
    lv.join(grip.turned("y", 90).at(0, 0, r+.012))
    if fine():
        for e in np.linspace(-.03-bar/2, .03+bar/2, 5 if not bar else 9):
            lv.join(P.lathe([(.0232, -.002), (.0244, 0), (.0232, .002)], BLACK, 24).moved(chain(T(0, 0, r+.012), rot("y", 90), T(0, 0, e), np.diag([1, 1.25, 1, 1]))))
        lv.join(P.cyl(.006, .010, REDP, 12).turned("x", 90).at(.02, -.026, r+.012))
    ship.moves(lv, name, turn=-50, axis="x")


def switches(n, pitch=.035, guard_every=3):
    """Row of toggles along Y on z = 0, some under orange guards, on their plate."""
    m = plate(.07, n*pitch+.03, DARK, .004, .008, 0)
    for k in range(n if fine() else 0):
        m.join(toggle(PALE if k % 3 else ORANGE, 1, ORANGE if k % guard_every == 0 else None).moved(chain(T(0, (k-(n-1)/2)*pitch, .004), rot("z", -90))))
        m.join(lights(1, mats=("lightgreen",) if k % 4 else ("lightamber",)).at(-.026, (k-(n-1)/2)*pitch, .003)) if k % 2 else None
    return m


def key(text, mat, w=.075):
    """Lit push button with its name under it, on z = 0."""
    m = P.box(.036, .036, .010, BLACK, .003, (0, 0, .005)).join(P.box(.026, .026, .010, mat, .003, (0, 0, .013)))
    return m.join(tag(text, w, .018, INK).at(0, -.033, 0)) if fine() else m


def pedals(ship, x, y, z, half=.14, hang=.12):
    """Two rudder pedals on an axle at (x, y, z), toes towards the nose. hang: how far up the brackets of the axle reach."""
    m = P.rod((x-half-.09, y, z), (x+half+.09, y, z), .012, STEEL, 14)
    for e in (-1, 1):
        m.join(P.box(.012, .06, hang+.03, TITAN, .004, (x+e*(half+.085), y+.01, z+hang/2)))
        at = chain(T(x+e*half, y, z), rot("x", 24))
        m.join(P.box(.022, .016, .15, TITAN, .004, (0, 0, -.07)), at).join(P.cyl(.022, .04, TITAN, 18).turned("y", 90).at(-.02, 0, 0), at)
        m.join(P.box(.10, .014, .14, BLACK, .006, (0, -.012, -.15)), at)
        for k in range(5 if fine() else 0):
            m.join(P.box(.092, .008, .008, DARK, .003, (0, -.020, -.202+.026*k)), at)
        m.join(P.box(.10, .035, .010, TITAN, .003, (0, -.025, -.222)), at)
    ship.inside.join(m)


def dash(ship, y0, y1, w, z, drop=.36, tilt=8, over=.10):
    """Instrument panel under a padded cowl, from y0 (its edge near the pilot) to the wall at y1. z: height of the cowl.
    over: how far the cowl stands out past the panel.
    Returns a frame lying on the panel: x across, y up, z towards the pilot, origin under the lip."""
    side = np.array([[0, 0, 1, 0], [1, 0, 0, 0], [0, 1, 0, 0], [0, 0, 0, 1.0]])
    k = math.tan(math.radians(tilt))
    f = y0+over
    ins = ship.inside
    ins.join(P.slab([(f+k*drop, z-.05-drop), (y1, z-.05-drop-.06), (y1, z-.03), (f, z-.05)][::1], -w/2+.02, w/2-.02, HARD).moved(side))
    lip = [(y0+.018*(1-math.sin(a)), z-.022+.022*math.cos(a)) for a in np.linspace(-.2, math.pi, 8)]
    ins.join(P.slab([(y1, z-.052), (y1, z-.012), (y0+(y1-y0)*.45, z+.006)]+lip, -w/2, w/2, STUFF).moved(side))
    if fine():
        for sg in (-1, 1):
            ins.join(P.tube([(sg*w/2, p[0], p[1]) for p in [(y1, z-.012), (y0+(y1-y0)*.45, z+.006)]+lip[1:]], .009, STUFF, 10))
            ins.join(plate((y1-f)*.7, drop*.6, HARD, .006, .02).moved(panel_frame((sg*(w/2-.02), (f+y1)/2+.03, z-.06-drop*.5), (sg, 0, 0))))
    m = np.eye(4)
    m[:3, 1], m[:3, 2], m[:3, 3] = (0, -k, 1), (0, -1, -k), (0, f, z-.05)
    m[:3, 1] /= np.linalg.norm(m[:3, 1])
    m[:3, 2] /= np.linalg.norm(m[:3, 2])
    return m


def ring_mark(w, l, mat=LINEP, bar=.03):
    """Painted square on the floor round a crate, thick enough not to flicker."""
    m = Mesh()
    for s in (-1, 1):
        m.join(P.box(w, bar, .008, mat, 0, (0, s*(l-bar)/2, .004))).join(P.box(bar, l-2*bar, .008, mat, 0, (s*(w-bar)/2, 0, .004)))
        for t in (-s,) if fine() else ():                         # lashing rings
            m.join(P.cyl(.032, .010, TITAN, 20, bevel=.002).at(s*(w/2+.05), t*(l/2-.06), 0)).join(P.lathe([(.022+.005*math.cos(a), .012+.005*math.sin(a)) for a in np.linspace(-math.pi, math.pi, 7)], STEEL, 16).at(s*(w/2+.05), t*(l/2-.06), 0))
    return m


def cockpit_controls(ship, x, y, floor, side=.36, throttle_side=-1):
    """Side stick, one big throttle and guarded switches on consoles beside a tub seat at (x, y)."""
    ins = ship.inside
    for sg in (-1, 1):
        ins.join(console(.17, .74, .36).at(x+sg*side, y+.06, floor+.16))
        if fine():
            for a in (-.28, .28):                                 # legs of the console
                ins.join(P.rod((x+sg*side, y+.06+a, floor), (x+sg*side, y+.06+a, floor+.17), .018, TITAN, 12))
    ins.join(gaiter(.045, .045).at(x-throttle_side*side, y+.26, floor+.525))
    stick(ship, (x-throttle_side*side, y+.26, floor+.535))
    throttle(ship, (x+throttle_side*side, y+.18, floor+.52))
    ins.join(switches(6).at(x+throttle_side*side, y-.10, floor+.527))
    if fine():
        ins.join(gauge(.028, 40).at(x-throttle_side*side-.03, y+.08, floor+.527)).join(gauge(.028, -60).at(x-throttle_side*side+.035, y+.08, floor+.527))
        ins.join(lights(4).at(x-throttle_side*side, y-.02, floor+.527)).join(F.pad(.13, .30, .035, STUFF, .015).at(x-throttle_side*side, y-.16, floor+.542))
    ship.term("term_engines_start", (x+throttle_side*side, y-.05, floor+.55), "start", (0, 0, 1))


# ---------------------------------------------------------------- seats and beds
def tub_seat(padding=STUFF, belts=WEB, wide=1.0):
    """One-piece composite racing shell with pads in it, facing +Y, on floor rails, hip point (0, 0, .36)."""
    path = np.array([(.37, .225), (.31, .255), (.12, .205), (-.10, .165), (-.23, .20), (-.30, .33), (-.35, .56), (-.42, .84), (-.475, 1.04), (-.52, 1.27)])
    wid = np.array([.215, .235, .245, .245, .240, .235, .245, .255, .175, .135])*wide
    wing = np.array([.02, .09, .12, .14, .19, .16, .14, .15, .11, .05])
    t = np.r_[0, np.cumsum(np.linalg.norm(np.diff(path, axis=0), axis=1))]
    t /= t[-1]
    from shipkit import pchip
    fy, fz, fw, fg = pchip(t, path[:, 0]), pchip(t, path[:, 1]), pchip(t, wid), pchip(t, wing)
    def at(u, v, off=0.0):
        """u along the seat from its front edge to the headrest, v across from -1 to 1, off out of the pad side."""
        e = .008
        d = np.array([float(fy(u+e)-fy(u-e)), float(fz(u+e)-fz(u-e))])
        d /= np.linalg.norm(d)
        n = np.array([-d[1], d[0]])*-1                             # towards the sitter
        a = min(1, abs(v))
        lift, x = float(fg(u))*a**3.2, float(fw(u))*(v if a < 1 else math.copysign(1, v))
        s = 3.2*float(fg(u))*a**2.2/float(fw(u))
        c = 1/math.hypot(1, s)
        p = np.array([float(fy(u)), float(fz(u))])+n*(lift+off*c)
        return (x-math.copysign(off*s*c, v) if v else x, float(p[0]), float(p[1]))
    nu, nv = (20, 12) if fine() else (9, 6)
    us, vs = np.linspace(.012, .988, nu+1), np.linspace(-1, 1, nv+1)
    def sheet(us, vs, off, mat, flip=False):
        n = len(vs)
        f = [(i*n+j, i*n+j+1, (i+1)*n+j+1, (i+1)*n+j) for i in range(len(us)-1) for j in range(n-1)]
        a = [np.array(at(us[i], vs[j], 0)) for i, j in ((3, 2), (3, 3), (4, 2))] if len(us) > 4 else None
        return Mesh().add([at(u, v, off(u, v) if callable(off) else off) for u in us for v in vs], [q[::-1] for q in f] if flip else f, mat, smooth=True)
    m = sheet(us, vs, 0, "composite", False).join(sheet(us, vs, -.014, "composite", True))
    rim = [(u, 1) for u in us]+[(us[-1], v) for v in vs[::-1][1:]]+[(u, -1) for u in us[::-1][1:]]+[(us[0], v) for v in vs[1:]]
    m.join(P.tube([at(*q, -.007) for q in rim], .0105, COMP, 10))
    def cushion(u0, u1, v0, v1, thick, mat=padding, nu=8, nv=7):
        """A pad lying in the shell, puffed in the middle and closed at its edges."""
        nu, nv = (nu, nv) if fine() else (3, 2)
        f = lambda q: (1-abs(2*q-1)**5)**.5
        puff = lambda u, v: .002+thick*f((u-u0)/(u1-u0))*f((v-v0)/(v1-v0))
        return sheet(u0+(u1-u0)*(.5-.5*np.cos(np.linspace(0, math.pi, nu+1))), v0+(v1-v0)*(.5-.5*np.cos(np.linspace(0, math.pi, nv+1))), puff, mat)
    m.join(cushion(.03, .245, -.66, .66, .055)).join(cushion(.25, .37, -.66, .66, .045))
    m.join(cushion(.385, .53, -.62, .62, .050)).join(cushion(.54, .745, -.62, .62, .050)).join(cushion(.845, .975, -.80, .80, .060))
    for sg in (-1, 1):
        for a, b in ((.06, .33), (.40, .74)):
            m.join(cushion(a, b, *sorted((sg*.68, sg*.97)), .026, HARD))
    if fine():
        def strap(p, w=.045, mat=belts):
            """Flat belt through (u, v, off) places."""
            q = [np.array(at(*k)) for k in p]
            v = []
            for i, c in enumerate(q):
                d = q[min(i+1, len(q)-1)]-q[max(i-1, 0)]
                n = np.array(at(p[i][0], p[i][1], p[i][2]+.02))-c
                x = np.cross(d, n)
                x /= np.linalg.norm(x)
                v += [tuple(c+x*w/2), tuple(c-x*w/2)]
            f = [(2*i, 2*i+1, 2*i+3, 2*i+2) for i in range(len(q)-1)]
            g = Mesh().add(v, f, mat, smooth=True)
            return g.join(Mesh().add(v, [k[::-1] for k in f], mat, smooth=True))
        for sg in (-1, 1):
            m.join(strap([(u, sg*(.34-.30*(.80-u)/.42), .064 if u < .75 else .02) for u in np.linspace(.80, .385, 16)]))
            m.join(strap([(.30-.02*abs(v), sg*v, .060 if v < .6 else .06-(v-.6)*.1) for v in np.linspace(.10, .92, 10)]))
            a = np.array(at(.60, sg*.21, .068))
            m.join(P.box(.058, .014, .036, STEEL, .004).turned("x", 14).at(*a))
            m.join(P.box(.07, .010, .034, BLACK, .004).turned("x", 14).at(*at(.80, sg*.34, .004)))      # slots the belts come through
        m.join(strap([(u, 0, .064-.006*min(1, (.345-u)/.08)) for u in np.linspace(.345, .10, 9)]+[(.09, 0, .030)], .04))      # and down through the pad
        b = np.array(at(.345, 0, .070))
        m.join(P.cyl(.036, .018, STEEL, 28, bevel=.004).turned("x", -62).at(*b)).join(P.cyl(.024, .007, REDP, 20, bevel=.002).turned("x", -62).at(*(b+[0, .016, .0085])))
        for sg in (-1, 1):                                          # rails, carriages and struts
            x = sg*.17
            m.join(P.box(.05, .60, .022, "darkmetal", .004, (x, -.02, .011))).join(P.box(.034, .46, .022, STEEL, .004, (x, -.02, .031)))
            m.join(bolts([(x, y, .022) for y in (-.30, .26)], .009, .006))
            for a, b, c in ((.16, .13, .11), (-.20, -.17, .27)):
                e = np.array(at(c, sg*.62, -.012))
                m.join(P.rod((x, a, .035), tuple(e), .013, TITAN, 12)).join(P.box(.05, .05, .012, TITAN, .003).at(e[0], e[1], e[2]-.006))
        m.join(P.tube([(.10, .27, .236), (.10, .36, .15), (-.10, .36, .15), (-.10, .27, .236)], .008, ORANGE, 10, .03))
    return m


def pillow(w=.44, l=.30, h=.11, mat=pal("#CFCBC2", .95)):
    """Soft cushion lying on z = 0, long side along X, corners drawn out."""
    k = (7 if spare() else 12) if fine() else 4
    m, a = Mesh(), np.linspace(-1, 1, k+1)
    f = lambda x, y: max(0, (1-x**4)*(1-y**4))**.55
    for top in (1, 0):
        v = []
        for x in a:
            for y in a:
                r = 1-.07*(1-abs(x)**2)*abs(y)**3-.07*(1-abs(y)**2)*abs(x)**3
                z = h*.34+(h*.66 if top else -h*.34)*f(x, y)*(1-.16*math.exp(-5*(x*x+y*y)) if top else 1)
                v.append((x*w/2*r, y*l/2*r, z))
        n = k+1
        q = [(i*n+j, (i+1)*n+j, (i+1)*n+j+1, i*n+j+1) for i in range(k) for j in range(k)]
        m.add(v, q if top else [p[::-1] for p in q], mat, smooth=True)
    return m


def blanket(w, l, drop=.10, mat=pal("#7A2A20", .95), fold=pal("#C9C6BF", .92), seed=3):
    """Cover lying over a mattress top at z = 0, from y = 0 back to -l, tucked down both long sides, with its end turned back."""
    k, n = ((7, 9) if spare() else (18, 24)) if fine() else (4, 6)
    rng = np.random.default_rng(seed)
    wave = [(rng.uniform(3, 9), rng.uniform(5, 14), rng.uniform(0, 6), rng.uniform(.0015, .004)) for _ in range(6)]
    r = .035
    half = w/2+.006
    line = [(-half, -drop)]+[(-half, -drop*t) for t in (.6, .35)]+[(-half+r-r*math.cos(a), .008-r+r*math.sin(a)) for a in np.linspace(0, math.pi/2, 5)]
    flat = np.linspace(-half+r, half-r, 7 if spare() else 11)[1:-1]
    sec = line+[(x, .008) for x in flat]+[(-x, z) for x, z in line[::-1]]
    m, c = Mesh(), len(sec)
    def sheet(y0, y1, up, mat, k):
        v = []
        for y in np.linspace(y0, y1, k+1):
            for x, z in sec:
                e = sum(a*math.sin(p*x*2+q*y+s) for p, q, s, a in wave)*(1 if z > -.01 else .5)
                v.append((x*(1+up/half), y, z+e*.8+up+(0 if z > -drop+1e-6 else .010*math.sin(y*9))))
        m.add(v, [(i*c+j+1, (i+1)*c+j+1, (i+1)*c+j, i*c+j)[::1 if y1 > y0 else -1] for i in range(k) for j in range(c-1)], mat, smooth=True)
        return v[:c], v[-c:]
    a, b = sheet(-l, -.004, .004, mat, k)
    a2, b2 = sheet(-.24, -.004, .013, fold, max(2, k//4))
    m.add(b+[(x, y+.012, z-.002) for x, y, z in b2]+b2, [(i*c+j+1, (i+1)*c+j+1, (i+1)*c+j, i*c+j) for i in range(2) for j in range(c-1)], fold, smooth=True)
    base = [(x, y-.004, z-.012) for x, y, z in a2]
    m.add(a2+base, [(c+j, c+j+1, j+1, j)[::-1] for j in range(c-1)], fold, smooth=True)
    m.add(a+[(x*.99, y+.004, min(z, 0)-.01) for x, y, z in a], [(j, j+1, c+j+1, c+j)[::-1] for j in range(c-1)], mat, smooth=True)
    return m


def bunk(length=1.95, w=.72, cover=pal("#7A2A20", .95), seed=3):
    """Bed along Y with its middle on the origin, top of the frame at z = 0, head towards +Y."""
    m = P.box(w, length, .05, "composite", .01, (0, 0, -.025))
    for x in (-1, 1):
        m.join(P.tube([(x*(w/2-.012), e*(length/2-.020), z) for e, z in ((-1, -.02), (-1, .012), (1, .012), (1, -.02))], .014, TITAN, 12, .02))
    m.join(F.pad(w-.07, length-.06, .12, pal("#8B8880", .95), .04, .004).at(0, 0, .062))
    m.join(pillow(w*.70, .34, .11).at(0, length/2-.23, .121))
    return m.join(blanket(w-.07, length*.66, .095, cover, seed=seed).at(0, length/2-.44, .125))


# ---------------------------------------------------------------- suits
def boot(h=.26, mat=BLACK, sole=pal("#3B3A38", .85)):
    """Pressure boot on the origin, toe along +Z, up along +Y."""
    m = P.lathe([(.052, .05), (.056, .09), (.050, .13), (.052, h-.02), (.060, h-.012), (.060, h), (.050, h)], mat, 24).moved(chain(T(0, 0, -.03), UPRIGHT, np.diag([1, 1.15, 1, 1])))
    rows = [(-.095, .030, .055), (-.085, .043, .085), (-.04, .047, .105), (.02, .046, .098), (.08, .050, .072), (.13, .048, .056), (.165, .034, .044), (.175, .016, .034)]
    n = 14 if fine() else 6
    v = [(x*math.copysign(abs(math.cos(a))**.7, math.cos(a)), .018+(y-.018)*max(0, math.sin(a))**.6, z) for z, x, y in rows for a in np.linspace(0, math.pi, n+1)]
    f = [(i*(n+1)+j, i*(n+1)+j+1, (i+1)*(n+1)+j+1, (i+1)*(n+1)+j)[::-1] for i in range(len(rows)-1) for j in range(n)]
    m.add(v, f+[tuple(range(n+1)), tuple(range((len(rows)-1)*(n+1), len(rows)*(n+1)))[::-1]], mat, smooth=True)
    o = [(x*1.10, z*1.03) for z, x, _ in rows]
    m.join(P.slab([(x, -z) for x, z in o]+[(-x, -z) for x, z in o[::-1]], 0, .024, sole).moved(rot("x", -90)))
    if fine():
        for y, z in ((.105, .035), (.150, .03)):                  # straps
            m.join(P.lathe([(.058, -.009), (.061, -.009), (.061, .009), (.058, .009)], ORANGE, 24).moved(chain(T(0, y, -.03), UPRIGHT, np.diag([1, 1.15, 1, 1]))))
            m.join(P.box(.022, .022, .008, STEEL, .002, (.040, y, .026)))
    return m


def helmet(mat=SHELL):
    """Bubble helmet on its neck ring, looking along +Z, standing on y = 0."""
    m = P.lathe([(.105, 0), (.118, 0), (.118, .022), (.105, .028)], TITAN, 36).moved(UPRIGHT)
    p = [(.105, .02), (.128, .06), (.140, .12), (.134, .18), (.110, .225), (.070, .255), (.030, .268), (0, .270)]
    m.join(P.lathe(p, mat, 36).moved(chain(UPRIGHT, np.diag([.94, 1.08, 1, 1]))))
    n = 13 if fine() else 5
    a, b = np.linspace(-66, 66, n), np.linspace(.075, .195, 7)
    r = lambda y: float(np.interp(y, [z for _, z in p], [q for q, _ in p]))
    v = [((r(y)+.005)*.94*math.sin(math.radians(q)), y, (r(y)+.005)*1.08*math.cos(math.radians(q))) for q in a for y in b]
    k = len(b)
    m.add(v, [(i*k+j, (i+1)*k+j, (i+1)*k+j+1, i*k+j+1) for i in range(n-1) for j in range(k-1)], pal("#8A6A2E", .12, .9), smooth=True)
    rim = [v[i*k] for i in range(n)]+[v[(n-1)*k+j] for j in range(1, k)]+[v[i*k+k-1] for i in range(n-2, -1, -1)]+[v[j] for j in range(k-2, -1, -1)]
    m.join(P.tube(rim, .006, BLACK, 8))
    if fine():
        for sg in (-1, 1):
            m.join(P.cyl(.026, .014, TITAN, 20, bevel=.003).moved(chain(T(sg*.126, .115, 0), rot("y", 90*sg))))
    return m


def suit(h=1.4, mat=SHELL, trim=REDP):
    """Empty pressure suit hanging by its neck ring, ring at y = h, boots just clear of the ground. Faces +Z."""
    m, s = Mesh(), (h-.02)/1.40
    def limb(points, radii, mat, squash=1.0):
        """Soft tube whose thickness changes along it, with folds."""
        p = np.array(points, float)
        k = sides(16) if fine() else 6
        t = np.linspace(0, 1, k+1)
        g = np.linspace(0, 1, len(p))
        c = np.stack([np.interp(t, g, p[:, j]) for j in range(3)], 1)
        c[1:-1] = (c[:-2]+c[1:-1]*2+c[2:])/4
        r = np.interp(t, g, radii)
        n = sides(14) if fine() else 7
        v = []
        for i in range(k+1):
            d = c[min(i+1, k)]-c[max(i-1, 0)]
            d /= np.linalg.norm(d)
            a = np.cross(d, (0, 0, 1))
            a /= np.linalg.norm(a)
            b = np.cross(d, a)
            q = r[i]*(1+.05*math.sin(i*2.9))
            v += [tuple(c[i]+a*q*math.cos(w)+b*q*squash*math.sin(w)) for w in np.linspace(0, 2*math.pi, n, endpoint=False)]
        f = [(i*n+j, i*n+(j+1) % n, (i+1)*n+(j+1) % n, (i+1)*n+j) for i in range(k) for j in range(n)]
        return Mesh().add(v, f+[tuple(range(n))[::-1], tuple(range(k*n, k*n+n))], mat, smooth=True)
    m.join(limb([(0, 1.36, 0), (0, 1.29, 0), (0, 1.16, .0), (0, .98, 0), (0, .82, 0), (0, .74, 0)], [.10, .185, .205, .180, .170, .13], mat, .62))
    for sg in (-1, 1):
        m.join(limb([(sg*.15, 1.24, 0), (sg*.235, 1.14, .005), (sg*.265, .95, .02), (sg*.265, .74, .045)], [.075, .068, .058, .045], mat))
        m.join(limb([(sg*.265, .765, .043), (sg*.268, .68, .05), (sg*.262, .62, .055), (sg*.25, .57, .06)], [.040, .046, .042, .018], BLACK, .6))      # gloves
        m.join(limb([(sg*.262, .67, .075), (sg*.24, .64, .10), (sg*.232, .61, .105)], [.017, .016, .010], BLACK))
        m.join(limb([(sg*.075, .82, 0), (sg*.095, .62, .0), (sg*.10, .42, .0), (sg*.10, .22, -.01)], [.092, .082, .072, .058], mat))
        m.join(boot(.27).at(sg*.10, .0, .02))
        if fine():
            m.join(P.lathe([(.044, -.010), (.052, -.008), (.052, .008), (.044, .010)], TITAN, 24).moved(chain(T(sg*.265, .735, .045), UPRIGHT)))
            m.join(P.lathe([(.062, -.02), (.066, -.02), (.066, .02), (.062, .02)], trim, 24).moved(chain(T(sg*.262, 1.0, .015), UPRIGHT)))
            m.join(plate(.10, .10, HARD, .010, .02, 0).turned("x", 0).at(sg*.10, .47, .070))       # knee pads
    m.join(P.lathe([(.108, 0), (.120, .004), (.120, .024), (.108, .030), (.098, .030), (.098, 0)], TITAN, 32).moved(chain(T(0, 1.355, 0), UPRIGHT, np.diag([1, .92, 1, 1]))))
    if fine():
        m.join((P.box(.20, .16, .05, HARD, .015) if spare() else F.pad(.20, .16, .05, HARD, .015)).at(0, 1.13, .125)).join(gauge(.018, 20).at(-.05, 1.15, .150)).join(lights(2, .026).at(.04, 1.155, .150)).join(toggle(ORANGE).at(.04, 1.10, .150))
        for sg in (-1, 1):
            m.join(P.tube([(sg*.07, 1.06, .13), (sg*.10, 1.00, .15), (sg*.17, 1.02, .10), (sg*.19, 1.14, .02)], .011, ORANGE if sg > 0 else BLACK, 10, .05))
        m.join(P.lathe([(.176, -.018), (.181, -.018), (.181, .018), (.176, .018)], trim, 32).moved(chain(T(0, .90, 0), UPRIGHT, np.diag([1, .64, 1, 1]))))
        m.join(P.box(.05, .035, .012, STEEL, .003, (0, .90, .118)))
    return m.moved(np.diag([s, s, s, 1]))


def panel_side(sx, x, y, z):
    """In the wall frame: on the outer face of a cupboard's side, x across its depth."""
    return np.array([[0, 0, sx, sx*x], [0, 1, 0, y], [-sx, 0, 0, z], [0, 0, 0, 1.0]])


def casing(ship, at, faces, w, h, d, rows, shut):
    """Low cupboard over a leg or a lift engine, wall frame as everywhere. shut(p): False for a face with its middle there that the leg
    passes, p in the ship's axes: it stays out, nobody can see it from the room."""
    m = cabinet(w, h, d, rows, top=TITAN).moved(panel_frame(at, faces))
    v = np.asarray(m.v)
    m.f = [f for f in m.f if shut(v[list(f[0])].mean(0))]
    ship.inside.join(m)


def over_engine(m, floor, sg):
    """A cupboard that covers a lift engine, placed already: without its bottom and its back, which would cut through
    the bell where it stands up inside. sg: the side of the ship, +1 starboard."""
    def seen(f):
        v = np.array([m.v[k] for k in f[0][:3]])
        n = np.cross(v[1]-v[0], v[2]-v[0])
        n /= np.linalg.norm(n)+1e-12
        return not (n[2] < -.9 and v[:, 2].max() < floor+.1 or n[0]*sg > .9)
    m.f = [f for f in m.f if seen(f)]
    return m


def suit_locker(ship, at, faces, w=.6, h=1.75, d=.42, shut=False):
    """Open locker: a suit on its hanger, the helmet on a shelf above. shut: with its doors closed."""
    m = P.box(w, h, .016, "composite", .004, (0, h/2, .010))
    for sx in (-1, 1):
        m.join(P.box(.022, h, d, COMP, .006, (sx*(w/2-.011), h/2, d/2))).join(P.box(.026, h, .022, TITAN, .005, (sx*(w/2-.013), h/2, d)))
        if fine():
            m.join(plate(d-.06, h*.44, HARD, .006, .02).moved(panel_side(sx, w/2, h*.26, d/2))).join(plate(d-.06, h*.44, HARD, .006, .02).moved(panel_side(sx, w/2, h*.74, d/2)))
    tall = h >= 1.7
    top = h-.33
    for y in (.02, top, h-.012) if tall else (.02, h-.012):
        m.join(P.box(w-.044, .022, d-.02, COMP, .004, (0, y, d/2))).join(P.box(w-.044, .026, .018, TITAN, .004, (0, y, d-.002)))
    if shut:
        m.join(front(w-.05, top-.05, "door").at(0, top/2+.02, d-.012)).join(front(w-.05, h-top-.05, "door").at(0, (top+h)/2, d-.012)).join(louvre(w*.5, .12).at(0, .25, d+.006)).join(louvre(w*.5, .12).at(0, top-.18, d+.006))
    elif detail() < 2:
        z, k = d*.50, min(1, (w-.10)/.62)
        if tall:                                                  # helmet on the shelf, suit on a hanger under it
            ring = top-.115
            m.join(P.rod((-w/2+.02, top-.055, z), (w/2-.02, top-.055, z), .012, STEEL, 12))
            m.join(P.tube([(-.10, ring+.01, z), (-.10, ring+.03, z), (0, ring+.055, z), (.10, ring+.03, z), (.10, ring+.01, z)], .007, STEEL, 8, .03)).join(P.rod((0, ring+.05, z), (0, top-.060, z), .006, STEEL, 8))
            m.join(helmet().at(0, top+.012, d*.46))
        else:                                                     # low lockers: the suit stands with its helmet on, held at the shoulders
            ring = (h-.09)/1.62*1.36
            m.join(helmet().moved(np.diag([ring/1.36]*3+[1])).at(0, ring+.055*ring, z))
            for sg in (-1, 1):
                m.join(P.tube([(sg*.12, ring*.93, .02), (sg*.12, ring*.93, z-.05), (sg*.12, ring*.955, z)], .009, ORANGE, 10, .03)).join(F.flange(.009, TITAN).at(sg*.12, ring*.93, .018))
        m.join(suit(ring).moved(np.diag([k, 1, .95, 1])).at(0, .035, z))
    if fine():
        m.join(tag("SUIT", .14, .030, INK).at(0, h-.012, d+.008))
        for sx in (-1, 1):
            m.join(P.cyl(.05, .30, REDP if sx < 0 else pal("#3E6E6A", .5), 24, bevel=.02).moved(chain(T(sx*(w/2-.085), .045, .07), UPRIGHT))) if w > .75 else None
    ship.inside.join(m, panel_frame(at, faces))
    box_solid(ship, at, faces, w, h, d)


# ---------------------------------------------------------------- cupboards
def front(w, h, kind="door", mat=HARD, knob=ORANGE):
    """One cupboard front, middle on the origin, standing 18 mm out of z = 0. kind: door, drawer, open or slats."""
    if kind == "open":
        return P.box(w-.01, h-.01, .002, BLACK, 0, (0, 0, .001))
    m = plate(w-.008, h-.008, mat, .018, .010, 0)
    if fine():
        if kind == "slats":
            m.join(louvre(w*.7, h*.35).at(0, -h*.18, .017))
        if kind == "drawer":
            m.join(grip(min(.16, w*.5), knob, .006, .026).at(0, h*.12, .018))
        else:
            m.join(grip(min(.14, h*.4), knob, .006, .026).turned("z", 90).at(w/2-.045, h*.12, .018))
            for y in (-1, 1):                                      # hinges
                m.join(P.cyl(.006, .05, STEEL, 10).moved(chain(T(-w/2+.004, y*h*.36-.025, .016), UPRIGHT)))
        m.join(bolts([(x*(w/2-.018), y*(h/2-.018), .018) for x in (-1, 1) for y in (-1, 1)], .004, .002, STEEL, False))
    return m


def cabinet(w, h, d, rows, mat=HARD, top=None, foot=.07, body=COMP, bowl=None):
    """Row of cupboards in the wall frame, foot on y = 0, back on z = 0.
    rows: from the bottom, (share of the height, how many side by side, kind). top: material of a worktop. bowl: x of a sink in it."""
    m = P.box(w-.02, foot, d-.05, BLACK, 0, (0, foot/2, d/2-.02)) if foot else Mesh()
    H = h-foot-(.03 if top else 0)
    box = P.box(w, H, d-.02, body, .006, (0, foot+H/2, (d-.02)/2))
    if bowl is not None:                                          # open at the top, the sink hangs in it
        box.f = [f for f in box.f if min(box.v[k][1] for k in f[0]) < foot+H-.0061]
    m.join(box)
    if H > .3 and d > .25 and not spare():                                        # panels on both ends
        for sx in (-1, 1):
            m.join(plate(d-.08, H-.07, mat, .008, .02, .5).moved(panel_side(-sx, w/2+.001, foot+H/2, (d-.02)/2)))
    tot, y = sum(r[0] for r in rows), foot+.006
    for share, n, kind in rows:
        e = (H-.012)*share/tot
        for k in range(n):
            m.join(front((w-.012)/n, e, kind, mat).at(-w/2+.006+(w-.012)*(k+.5)/n, y+e/2, d-.021))
        y += e
    if top and bowl is None:
        m.join(P.box(w+.012, .03, d+.018, top, .007, (0, h-.015, d/2+.006)))
    elif top:
        a, b, W, D = bowl-.19, bowl+.19, (w+.012)/2, d+.015
        z0 = d*.46-.14
        for x0, x1, p, q in ((-W, a, -.003, D), (b, W, -.003, D), (a, b, -.003, z0), (a, b, z0+.28, D)):
            m.join(P.box(x1-x0, .034, q-p, top, 0, ((x0+x1)/2, h-.017, (p+q)/2)))
        m.join(sink(.40, .30).turned("x", -90).at(bowl, h, z0+.14))
    return m


def shelf(w, d, mat="composite", lip=.05):
    """Shelf in the wall frame: top on y = 0, brackets under it, a bar in front so nothing slides off."""
    m = P.box(w, .018, d, mat, .005, (0, -.009, d/2))
    for x in (-w/2+.05, w/2-.05):
        m.join(P.slab([(0, 0), (0, -.10), (d*.8, 0)][::-1], -.004, .004, TITAN).moved(np.array([[0, 0, 1, x], [0, 1, 0, -.018], [1, 0, 0, 0], [0, 0, 0, 1.0]])))
    e = w/2-.03
    return m.join(P.tube([(-e, -.004, d-.012), (-e, lip, d-.012), (e, lip, d-.012), (e, -.004, d-.012)], .006, STEEL, 10, .015)) if lip else m


# ---------------------------------------------------------------- small things
def raised(m, t, most=30):
    """Flat letters on z = 0 made solid, t thick, with their back on z = 0. most: round ones with more corners than that get no sides, to save them."""
    v = np.asarray(m.v, float)
    g = Mesh().join(m, T(0, 0, t))
    way, piece = {(a, b): i for f, i in zip(m.f, m.pieces()) for a, b in zip(f[0], (*f[0][1:], f[0][0]))}, collections.Counter()
    for (a, b), i in way.items():
        piece[i] += (b, a) not in way
    for (a, b), i in way.items():
        if (b, a) not in way and piece[i] <= most:
            g.add([(*v[a][:2], 0), (*v[b][:2], 0), (*v[b][:2], t), (*v[a][:2], t)], [(0, 1, 2, 3)], m.f[0][1])
    return g


def mug(mat=REDP, r=.038, h=.088):
    """Mug on z = 0 with its handle along +X."""
    m = P.lathe([(r*.80, 0), (r*.94, .005), (r, .02), (r, h-.002), (r-.003, h), (r-.006, h-.003), (r-.006, .012), (0, .010)], mat, 28, True)
    a = [(r-.002, 0, h*.80), (r+.018, 0, h*.82), (r+.028, 0, h*.62), (r+.026, 0, h*.40), (r+.012, 0, h*.24), (r-.003, 0, h*.22)]
    return m.join(P.tube(a, .0052, mat, 10, .012)).join(P.lathe([(r-.006, h*.72), (0, h*.72)][::-1], pal("#2A1A10", .25), 20)) if fine() else m


def kettle(mat=STEEL):
    """Electric kettle on its base on z = 0, spout along +X."""
    m = P.cyl(.088, .018, BLACK, 32, bevel=.005)
    m.join(P.lathe([(.078, .018), (.082, .026), (.080, .09), (.070, .155), (.060, .185), (.056, .190)], mat, 36))
    m.join(P.lathe([(.058, .190), (.052, .200), (.022, .208), (0, .209)], BLACK, 32)).join(P.lathe([(.006, .208), (.013, .220), (.010, .230), (0, .233)], BLACK, 16))
    if detail() < 2:
        m.join(P.tube([(-.060, 0, .182), (-.105, 0, .185), (-.128, 0, .150), (-.122, 0, .080), (-.080, 0, .055)], .0105, BLACK, 12, .03))
        n = 9 if fine() else 5
        v = [(x, y*t, z) for x, w, z in ((.050, .030, .120), (.075, .024, .150), (.104, .013, .185)) for t, y in ((1, w*math.cos(a)) for a in np.linspace(0, math.pi, n)) for z in (z-.022*math.sin(math.acos(max(-1, min(1, y/w)))),)]
        f = [(i*n+j, i*n+j+1, (i+1)*n+j+1, (i+1)*n+j) for i in range(2) for j in range(n-1)]
        m.add(v, f, mat, smooth=True).add(v, [q[::-1] for q in f], mat, smooth=True)
        m.join(P.box(.004, .010, .070, "glass", .002, (0, -.081, .095))).join(P.lathe([(.006, 0), (.006, .004), (0, .005)], "lightred", 10).turned("x", 90).at(.03, -.086, .009))
    return m


def sink(w=.40, d=.30, deep=.14):
    """Pressed bowl to lie in a worktop at z = 0, with a drain and a tap at +Y."""
    a, b, c = P.rounded(w, d, .05), P.rounded(w-.03, d-.03, .045), P.rounded(w-.09, d-.09, .05)
    n = len(a)
    v = [(x, y, .003) for x, y in a]+[(x, y, .005) for x, y in b]+[(x, y, -deep+.02) for x, y in c]+[(x*.8, y*.8, -deep) for x, y in c]
    m = Mesh().add(v, [(i*n+k, i*n+(k+1) % n, (i+1)*n+(k+1) % n, (i+1)*n+k) for i in range(3) for k in range(n)]+[tuple(range(3*n, 4*n))], "bare", smooth=True)
    m.join(P.lathe([(.028, .001), (.024, .004), (.018, .002), (0, .001)], [STEEL, STEEL, BLACK], 20).at(0, 0, -deep))
    return m.join(tap().at(0, d/2+.028, 0))


def tap(h=.24, reach=.15):
    """Swan-neck tap on z = 0, running towards -Y."""
    m = P.cyl(.024, .012, STEEL, 24, bevel=.003).join(P.tube([(0, 0, .01), (0, 0, h*.8), (0, -reach*.35, h), (0, -reach*.85, h*.92), (0, -reach, h*.66)], .010, STEEL, 14, .05))
    return m.join(P.lathe([(.013, 0), (.013, .02), (.010, .024)], STEEL, 16, True).at(0, -reach, h*.66-.020)).join(P.tube([(.02, 0, .035), (.045, 0, .04), (.075, -.01, .062)], .006, STEEL, 10, .02)).join(P.rod((0, 0, .035), (.03, 0, .035), .011, STEEL, 14))


def toilet(mat=pal("#D8D5CE", .3), lid=HARD):
    """Vacuum toilet standing on z = 0 with its back against y = 0, facing +Y, seat 43 cm up."""
    n = sides(28) if fine() else 10
    def oval(w, l, y0, z, sq=2.4):
        return [(w/2*math.copysign(abs(math.cos(a))**(2/sq), math.cos(a)), y0+l/2+l/2*math.copysign(abs(math.sin(a))**(2/sq), math.sin(a)), z) for a in np.linspace(0, 2*math.pi, n, endpoint=False)]
    def loft(rings, mat, cap=True):
        f = [(i*n+k, i*n+(k+1) % n, (i+1)*n+(k+1) % n, (i+1)*n+k) for i in range(len(rings)-1) for k in range(n)]
        return Mesh().add([p for r in rings for p in r], f+([tuple(range((len(rings)-1)*n, len(rings)*n))] if cap else []), mat, smooth=True)
    m = loft([oval(.27, .46, .04, 0), oval(.27, .46, .04, .03), oval(.24, .42, .05, .12), oval(.30, .50, .06, .28), oval(.37, .55, .06, .38), oval(.38, .56, .06, .40),
              oval(.37, .55, .065, .41), oval(.25, .36, .19, .40), oval(.22, .32, .21, .33), oval(.10, .12, .30, .26)], mat)
    m.join(loft([oval(.385, .50, .115, .412), oval(.39, .505, .112, .418), oval(.385, .50, .115, .432), oval(.24, .335, .20, .432), oval(.23, .325, .205, .420)], lid, False))
    m.join(F.pad(.36, .045, .44, lid, .02).turned("x", 8).at(0, .085, .66))                 # lid, up
    m.join(P.box(.42, .06, .56, mat, .012, (0, .03, .28))).join(P.box(.20, .012, .05, STEEL, .004, (0, .066, .50)))
    for x in (-.07, .07):
        m.join(P.rod((x-.03, .115, .432), (x+.03, .115, .432), .012, STEEL, 12))
    return m.join(P.cyl(.022, .012, STEEL, 20).turned("x", -90).at(.15, .06, .50))


def mirror(w=.40, h=.55):
    """Polished metal mirror in a frame with a lamp over it, in the wall frame, middle on the origin."""
    m = P.slab(P.rounded(w, h, .04, 6), 0, .008, MIRROR).join(P.ring(P.rounded(w+.03, h+.03, .055, 6), P.rounded(w-.006, h-.006, .037, 6), 0, .014, TITAN))
    m.join(P.box(w*.8, .035, .05, TITAN, .006, (0, h/2+.030, .025))).join(P.box(w*.75, .010, .030, "light", .003, (0, h/2+.011, .033)))
    return m


def towel(w=.30, h=.42, mat=pal("#A9552B", .95)):
    """Towel over a rail in the wall frame, rail at the origin."""
    m = grip(w+.14, STEEL, .010, .06)
    p = [(-h*.72, .047), (-h*.3, .045), (-.03, .046)]+[(.013*math.sin(a), .06-.014*math.cos(a)) for a in np.linspace(0, math.pi, 7)]+[(-.03, .075), (-h*.4, .077), (-h, .074)]
    n, k = len(p), (8 if spare() else 16) if fine() else 3
    v = [(x, y, z+.005*math.sin(x*38+.7)*min(1, abs(y)*6)*(1 if j > n/2 else -.4)) for x in np.linspace(-w/2, w/2, k+1) for j, (y, z) in enumerate(p)]
    f = [(i*n+j, i*n+j+1, (i+1)*n+j+1, (i+1)*n+j) for i in range(k) for j in range(n-1)]
    return m.join(Mesh().add(v, f, mat, smooth=True)).join(Mesh().add(v, [q[::-1] for q in f], mat, smooth=True))


def hoist(ship, x, y0, y1, z, hang=.42, at=.3):
    """Ceiling crane: a beam with a trolley, a chain and a hook."""
    m = P.box(.09, y1-y0, .014, TITAN, .003, (x, (y0+y1)/2, z-.007)).join(P.box(.014, y1-y0, .07, TITAN, 0, (x, (y0+y1)/2, z-.045))).join(P.box(.08, y1-y0, .012, TITAN, .003, (x, (y0+y1)/2, z-.082)))
    m.join(bolts([(x+e, q, z-.018) for q in np.arange(y0+.1, y1, .45) for e in (-.032, .032)], .008, .005, STEEL, False))
    q = y0+(y1-y0)*at
    for e in (y0+.008, y1-.008):
        m.join(P.box(.10, .03, .06, ORANGE, .005, (x, e, z-.06)))
    for sg in (-1, 1):
        m.join(P.box(.010, .20, .15, DARK, .003, (x+sg*.052, q, z-.115)))
        for e in (-.06, .06):
            m.join(P.cyl(.024, .038, STEEL, 20, bevel=.003).turned("y", 90).at(x+(.012 if sg > 0 else -.050), q+e, z-.056))
    m.join(P.box(.13, .24, .13, LINEP, .018, (x, q, z-.235))).join(louvre(.18, .07).moved(panel_frame((x+.065, q, z-.235), (1, 0, 0)))).join(louvre(.18, .07).moved(panel_frame((x-.065, q, z-.235), (-1, 0, 0))))
    a, k = z-.30, 0
    while a > z-.30-hang and fine():                              # chain
        r = [(.0075*math.cos(t), 0, .015*math.sin(t)) for t in np.linspace(0, 2*math.pi, 11)]
        m.join(P.tube(r, .0028, STEEL, 6).turned("z", 90*(k % 2)).at(x, q, a-.013))
        a -= .0235
        k += 1
    h = [(0, 0, 0), (0, 0, -.035), (.030, 0, -.060), (.032, 0, -.090), (0, 0, -.112), (-.030, 0, -.092), (-.026, 0, -.070)]
    m.join(P.cyl(.017, .045, ORANGE, 18, bevel=.004).at(x, q, a-.045)).join(P.tube(h, .009, ORANGE, 12, .02).at(x, q, a-.04))
    ship.inside.join(m)


def hob(w=.44, d=.32):
    """Two-ring cooker let into a worktop at z = 0, with pan guards."""
    m = P.slab(P.rounded(w, d, .02), 0, .007, pal("#111110", .18))
    for x in (-w*.23, w*.23):
        for r in (.082, .060, .036) if fine() else (.08,):
            m.join(P.lathe([(r+.006, .0072), (r+.004, .0100), (r-.004, .0100), (r-.006, .0072)], HARD, 32).at(x, .02, 0))
    m.join(P.tube([(-w/2+.02, -d/2+.02, .006), (-w/2+.02, -d/2+.02, .045), (w/2-.02, -d/2+.02, .045), (w/2-.02, -d/2+.02, .006)], .006, STEEL, 10, .015))
    for k in range(3 if fine() else 0):
        m.join(P.lathe([(.014, 0), (.013, .016), (0, .018)], STEEL, 18).at((k-1)*.05, -d/2+.055, .007))
    return m


def first_aid(w=.32, h=.24, d=.10):
    """White box with a red cross in the wall frame, back on z = 0, middle on the origin: lid, hinges, catches and a handle."""
    m = P.box(w, h, d*.66, SHELL, .014, (0, 0, d*.33)).join(P.box(w, h, d*.32, SHELL, .014, (0, 0, d*.84)))
    c, t = h*.42, h*.13
    for a, b in ((c, t), (t, c)):
        m.join(P.box(a, b, .003, REDP, 0, (0, 0, d+.0015)))
    if fine():
        for x in (-w*.32, w*.32):
            m.join(P.box(.03, .008, .040, STEEL, .002, (x, h/2+.003, d*.66))).join(P.box(.04, .008, .02, STEEL, .002, (x, -h/2-.003, d*.66)))
        m.join(P.tube([(-.05, h/2-.002, d*.35), (-.05, h/2+.03, d*.35), (.05, h/2+.03, d*.35), (.05, h/2-.002, d*.35)], .006, BLACK, 10, .012))
        m.join(P.box(w*.7, h+.03, .004, TITAN, .001, (0, 0, .002)))
    return m


def switch_box(w=.17, h=.24):
    """Door control on the wall frame: lit button, key slot, lamp and its cable gland. Middle on the origin."""
    m = P.box(w, h, .05, DARK, .012, (0, 0, .025)).join(plate(w-.014, h-.014, HARD, .005, .012, .5).at(0, 0, .049))
    m.join(P.lathe([(.036, 0), (.036, .010), (.029, .014), (.029, .004)], STEEL, 28).at(0, -.02, .054)).join(P.lathe([(.027, .004), (.026, .016), (.018, .020), (0, .021)], "lightgreen", 28).at(0, -.02, .054))
    if fine():
        m.join(lights(2, .034, ("lightgreen", "lightamber")).at(0, h*.33, .054)).join(toggle(ORANGE).at(0, -h*.35, .054))
        m.join(P.lathe([(.014, 0), (.014, .02), (.009, .03)], DARK, 14).moved(chain(T(0, h/2-.002, .025), UPRIGHT))).join(P.rod((0, h/2, .025), (0, h/2+.16, .025), .007, BLACK, 10)).join(F.clamp(.007, .025, STEEL).turned("z", 90).at(0, h/2+.11, .025))
    return m


def extinguisher(ship, at, faces, solid=False):
    """Fire bottle strapped into its bracket. at: on the wall, under the middle of the bottle."""
    m = P.extinguisher().moved(chain(T(0, 0, .098), UPRIGHT))
    m.join(plate(.10, .46, DARK, .010, .02, 0).at(0, .24, 0)).join(P.box(.13, .012, .15, DARK, .004, (0, -.006, .085)))
    if fine():
        for y in (.13, .36):
            m.join(P.lathe([(.0755, -.013), (.079, -.013), (.079, .013), (.0755, .013)], STEEL, 32).moved(chain(T(0, y, .098), UPRIGHT)))
            m.join(P.box(.05, .024, .026, STEEL, .003, (0, y, .017))).join(P.box(.024, .036, .012, BLACK, .003, (0, y, .180)))
    ship.inside.join(m, panel_frame(at, faces))
