"""Finds a place for the service hatch of every bay on the finished model of its ship. `build.py` calls this.

Needs numpy and embreex (`pip install numpy embreex`), like tools/inspect.

For each bay it looks out from where people stand to work on it (STAND in tests/reach.rs), straight along x and z and
along every other way a wall near there faces, and takes a picture of how far away things are. In that picture it
slides frames of every width over whatever is flat, hard and bare, and drops those with something in the way: of the
box in front, of the cover as it swings, of a person standing there or of their eyes. What is left is ranked by
`worth`: near the part, in front of the person, at chest height, big enough. The eight of a ship are then chosen
together, so that none takes the only place of another.
"""
import pathlib, re, sys

import numpy as np

ROOT = pathlib.Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT/"tools/inspect"))

UP = np.array([0.0, 1.0, 0.0])
STEP = .02                       # of the picture, metres
LAYER = .2                       # between two such pictures, further and further out
FLUSH = .02                      # how far the surface under a frame may leave its plane
OUT = .55                        # kept clear in front
SWING = 110                      # degrees the cover opens, to the left
ARM = 1.3                        # from the feet to the hatch, along the deck
LOW, HIGH = .45, 1.9             # its middle above the deck
APART = .05                      # between two frames
BODY, KNEE, HEAD = .25, .3, 1.7  # half a standing person's width; what they step over; how tall they must fit
WIDTHS = [.9, .85, .8, .75, .7, .65, .6, .55, .5, .45, .4]
USUAL = {0: .45, 1: .5, 2: .6, 3: .7, 4: .8}    # by the size of the bay
# Nobody cuts a hatch into these.
SOFT = re.compile("light|glass|leather|canvas|linen|cloth|wool|rug|screen|foil|rubber|parquet|deck|grate|slats|throat")
MOVES = re.compile("(door|hatch|drawer|screen|stick|lever|lift|switch|fuse|out:)")
KINDS = ["level", "lean", "flat", "proud", "hung"]  # of place, in the order they are tried: see `found`
CLOSE, HELD = .15, .4            # and at least this share of what is behind it is no further than that
LIDS, HUNG = ("proud", "hung"), .08
DEEP = .45                       # at most, on average, behind a hatch that stands proud
TURNED = .6                      # cosine: how far to the side of it somebody may stand
BUSY = .001                      # square metres: smaller faces are knobs, lamps, needles and letters
SEAT = .6                        # from the middle of a seat
BED = .9                         # from the middle of a bed, at its own height
KEEP_OFF = .12                   # from the middle of somebody else's controls

# Where the rule cannot know better: (ship, part) to what to add to or change in the search. `near` is where to look first.
HINTS = {("conger", "LongDrive"): dict(pull=6)}  # not on the machine next to it
# What looks like a plain wall in the model and is none, such as a locker with its door painted on: ship to boxes.
KEEP = dict(
    drudge=[((1.6, -6, 9.2), (2.4, -3, 9.5)), ((-2.4, -6, 9.2), (-1.6, -3, 9.5))],  # two lockers
    mastiff=[((-2.4, .8, -3.5), (-.5, .95, 2))],                                    # the mess table
    stoat_crew=[((1.2, -2, .9), (1.4, 1, 2.9))],                                    # the locker wall
    stray=[((-.8, -1, -1.4), (-.7, 0, .7))],                                        # the galley's drawers
    tern=[((-2.5, 1, -19), (-1.8, 2, -14)), ((1.8, 1, -19), (2.5, 2, -14))],      # drawers under the cockpit's side windows
)


def stands():
    """Where feet can stand nearest each part."""
    text = (ROOT/"crates/tl-systems/tests/reach.rs").read_text()
    return {(s, k): (float(x), float(z)) for s, k, x, z in re.findall(r'\("(\w+)", (\w+), \(([-\d.]+), ([-\d.]+)\)\)', text)}


def crosses(tri, mid, axes, half):
    """Which triangles reach into a box. `axes` are its three directions as rows."""
    half = np.asarray(half, float)
    p = (tri-mid) @ axes.T
    hit = ((p.min(1) < half) & (p.max(1) > -half)).all(1)
    at = np.flatnonzero(hit)
    if not len(at):
        return at
    p = p[at]
    e = p[:, [1, 2, 0]]-p
    a, b = e[:, 0], e[:, 1]
    n = a[:, [1, 2, 0]]*b[:, [2, 0, 1]]-a[:, [2, 0, 1]]*b[:, [1, 2, 0]]
    ok = np.abs((n*p[:, 0]).sum(1)) <= np.abs(n) @ half
    for k in range(3):
        a = np.zeros_like(e)                                        # one way for each side of the triangle
        a[..., (k+1) % 3], a[..., (k+2) % 3] = -e[..., (k+2) % 3], e[..., (k+1) % 3]
        q = np.einsum("nij,nkj->nik", a, p)
        r = np.abs(a) @ half
        ok &= ((q.min(2) <= r) & (q.max(2) >= -r)).all(1)
    return at[ok]


def runs(words):
    """The different words in a long list, and which one each is. Much quicker than np.unique: equal ones stand together."""
    at = np.r_[0, np.flatnonzero(words[1:] != words[:-1])+1]
    few, of = np.unique(words[at], return_inverse=True)
    return few, np.repeat(of, np.diff(np.r_[at, len(words)]))


class Near:
    """Triangles sorted into cubes, to find the few that lie about a box."""
    SIDE = .25

    def __init__(self, tri, lo, hi):
        self.tri, self.lo, self.hi = tri, lo, hi
        small = (hi-lo).max(1) < self.SIDE
        self.big = np.flatnonzero(~small)
        i = np.flatnonzero(small)
        self.base = lo.min(0)-1
        cell = np.floor(((lo[i]+hi[i])/2-self.base)/self.SIDE).astype(int)
        self.size = cell.max(0)+2 if len(i) else np.ones(3, int)
        key = (cell[:, 0]*self.size[1]+cell[:, 1])*self.size[2]+cell[:, 2]
        order = np.argsort(key, kind="stable")
        self.ids, self.key = i[order], key[order]

    def ask(self, lo, hi):
        a = np.maximum(np.floor((lo-self.SIDE/2-self.base)/self.SIDE).astype(int), 0)
        b = np.minimum(np.floor((hi+self.SIDE/2-self.base)/self.SIDE).astype(int), self.size-1)
        out = [self.big]
        if (a <= b).all():
            x, y = np.meshgrid(np.arange(a[0], b[0]+1), np.arange(a[1], b[1]+1), indexing="ij")
            row = ((x*self.size[1]+y)*self.size[2]).ravel()
            for p, q in zip(np.searchsorted(self.key, row+a[2]), np.searchsorted(self.key, row+b[2], "right")):
                out.append(self.ids[p:q])
        i = np.concatenate(out)
        return i[((self.lo[i] < hi) & (self.hi[i] > lo)).all(1)]

    def crosses(self, mid, axes, half):
        """Which triangles reach into a box."""
        r = np.abs(axes.T) @ np.asarray(half, float)
        i = self.ask(mid-r, mid+r)
        return i[crosses(self.tri[i], mid, axes, half)]


def frame(faces, feet=None, at=None):
    """Right, up and out of a hatch, as whoever works on it sees them."""
    n = np.asarray(faces, float)
    v = UP-n*n[1]
    if np.linalg.norm(v) < .3:                                      # lies flat: up is away from the feet
        v = np.array([at[0]-feet[0], 0, at[2]-feet[2]])
        v = np.eye(3)[np.abs(v).argmax()]*np.sign(v[np.abs(v).argmax()])
    v /= np.linalg.norm(v)
    return np.array([np.cross(-n, v), v, n])


class Ship:
    def __init__(self, name, model):
        import measure
        from embreex import rtcore_scene
        from embreex.mesh_construction import TriangleMesh
        parts = []
        for end in ("in", "out_lod0"):
            p, _, n, m, _, _ = measure.load(ROOT/f"client/assets/ships/{name}/{name}_{end}.glb")
            parts.append((p, n.astype("U60") if end == "in" else np.full(len(n), "out:hull"), m.astype("U40")))
        tri, part, mat = (np.concatenate(x) for x in zip(*parts))
        seen = mat != "print_shadow"                                # soft dirt painted under things
        self.tri, self.part, self.mat = tri[seen], part[seen], mat[seen]
        self.kinds, self.kind = kinds, of = runs(self.mat)
        self.soft = np.array([bool(SOFT.search(k)) for k in kinds])[of]
        self.cushion = self.soft & ~np.array([bool(re.search("light|glass", k)) for k in kinds])[of]
        self.print = np.array([k.startswith("print_") for k in kinds])[of]
        names, of = runs(self.part)
        moving = {m["part"] for m in model.get("motions", [])}
        # A unit that slides out is the part itself. Any other moving piece would take its hatch along.
        self.moves = np.array([bool(MOVES.match(k)) or (k in moving and not re.match("bay_|unit_", k)) for k in names])[of]
        c = np.cross(self.tri[:, 1]-self.tri[:, 0], self.tri[:, 2]-self.tri[:, 0])
        long = np.linalg.norm(c, axis=1)
        self.area, self.n = long/2, c/np.maximum(long, 1e-20)[:, None]
        self.busy = self.soft | (self.area < BUSY)                  # knobs, lamps and needles: a panel people read and work
        self.lo, self.hi = self.tri.min(1), self.tri.max(1)
        self.scene = rtcore_scene.EmbreeScene()
        self._mesh = TriangleMesh(self.scene, self.tri.astype("f4"))
        self.name, self.model = name, model

    def cast(self, o, d, far):
        o = np.atleast_2d(o)
        d = np.broadcast_to(d, o.shape)
        r = self.scene.run(o.astype("f4"), d.astype("f4"), dists=np.broadcast_to(np.float32(far), len(o)).astype("f4"), query="INTERSECT", output=True)
        return r["primID"].astype(int), r["tfar"].astype(float)

    def near(self, at, far):
        """Triangles about a place."""
        return np.flatnonzero(((self.lo < at+far) & (self.hi > at-far)).all(1))

    def deck(self, x, z, floor):
        """How high the feet are: the floor of the room, or a step that is wide enough to stand on."""
        o = np.array([[x+a, floor+1.0, z+b] for a in (-.15, 0, .15) for b in (-.15, 0, .15)])
        h, t = self.cast(o, -UP, 1.5)
        y = floor+1.0-t
        at = float(np.median(y))
        return at if (np.abs(y-at) < .03).sum() >= 6 and -.3 < at-floor < .85 else floor


class Bay:
    """One bay with the person who works on it."""

    def __init__(self, ship, kind, room, at, size, reach, feet):
        self.ship, self.kind, self.at, self.reach = ship, kind, np.array(at, float), reach
        self.lo, self.hi = (np.array(room[k], float) for k in ("min", "max"))
        self.feet = np.array([feet[0], ship.deck(*feet, room["min"][1]), feet[1]])
        self.hint = HINTS.get((ship.name, kind), {})
        self.usual = self.hint.get("wide", USUAL[size])
        own = [t for t in ship.model["terms"] if np.linalg.norm(np.array(t["pos"])-at) < .05]
        self.faces = np.array(own[0]["faces"]) if own else None
        self.seats = np.array([s["pos"] for s in ship.model["seats"] if abs(s["pos"][1]-self.feet[1]-.5) < 1]).reshape(-1, 3)
        self.beds = np.array([t["pos"] for t in ship.model["terms"] if re.search("bed|bunk|sleep|rest|patient", t["use"])]).reshape(-1, 3)
        self.others = np.array([t["pos"] for t in ship.model["terms"] if t not in own and np.linalg.norm(np.array(t["pos"])-at) < 4]
                               + [s["pos"] for s in ship.model["seats"] if np.linalg.norm(np.array(s["pos"])-at) < 4]).reshape(-1, 3)
        self.room = {}                                              # standing places already looked at
        self.ids = ship.near(self.feet+[0, 1.1, 0], np.array([2.6, 1.6, 2.6]))
        self.about = Near(ship.tri[self.ids], ship.lo[self.ids], ship.hi[self.ids])

    def ways(self, kind):
        """Ways a hatch may face: along the axes, and out of whatever else stands about. As frames."""
        axes = [np.array(d, float) for d in ((1, 0, 0), (-1, 0, 0), (0, 0, 1), (0, 0, -1))]
        if kind == "flat":
            return [np.array([np.cross(-UP, v), v, UP]) for v in axes]
        out, lean = [] if kind == "lean" else axes, kind == "lean"
        if kind not in LIDS:
            s, i = self.ship, self.ids
            i = i[(s.area[i] > .004) & ((np.abs(s.n[i, 1]) < .03) if not lean else (np.abs(s.n[i, 1]) >= .03) & (np.abs(s.n[i, 1]) < .5))]
            n = s.n[i]*([1, 0, 1] if not lean else [1, 1, 1])
            n /= np.maximum(np.linalg.norm(n, axis=1), 1e-9)[:, None]
            area = s.area[i].copy()
            for _ in range(8):
                if not len(area) or area.max() <= 0:
                    break
                k = area.argmax()
                like = n @ n[k] > np.cos(np.radians(2))
                if area[like].sum() > .12 and all(n[k] @ d < np.cos(np.radians(1)) for d in out):
                    mean = (n[like]*area[like, None]).sum(0)
                    out.append(mean/np.linalg.norm(mean))
                area[like] = 0
        return [frame(n) for n in out]

    def worth(self, at, n, wide, rough, prints, kind):
        """Lower is better. Roughly metres away from the ideal place. For many places at once."""
        want = np.array(self.hint.get("near", self.at))
        cost = np.linalg.norm(at-want, axis=1)*self.hint.get("pull", 1 if kind not in LIDS else 2)+.3*np.abs((at-self.feet) @ np.cross(UP, n))
        cost += .4*np.abs(at[:, 1]-self.feet[1]-1.1)+1.5*max(self.usual-wide, 0)+1.0*max(wide-self.usual, 0)
        cost += rough+.5*prints+(1.5*abs(n[1]) if n[1] < .9 else 0)+(.1 if max(abs(n)) < .9999 else 0)
        return cost+(.3 if self.faces is not None and n @ self.faces < .7 and n[1] < .9 else 0)

    def found(self, kind="level"):
        """Every frame that could lie there, best first: (cost, at, faces, wide).
        level: flat on something upright. lean: flat on something that leans. flat: on a low top, facing up.
        proud: nothing near is flat, so it stands on the foremost point of the machine, like the lid of a box.
        hung: the same on next to nothing, such as the rail before a machine."""
        s, out, roll = self.ship, [], lambda g, a, b, f: f(window(f(window(g, a, 0), -1), b, 1), -1)
        for F in self.ways(kind):
            r, v, n = F
            if "faces" in self.hint and n @ np.array(self.hint["faces"]) < .99:
                continue
            us = np.arange(-1.7, 1.7001, STEP)
            vs = np.arange(.06, 2.3, STEP) if kind != "flat" else np.arange(0, 1.7, STEP)
            grid = self.feet+us[None, :, None]*r+vs[:, None, None]*v
            for start in np.arange(-.7, .71, LAYER) if kind != "flat" else np.arange(1.0, 1.96, LAYER):    # from nearer and further, past what stands between
                o = (grid+n*start).reshape(-1, 3)
                h, t = s.cast(o, -n, 2.2)
                good = (h >= 0) & (t > .03)
                fit = good & ~(s.soft | s.moves)[np.maximum(h, 0)]
                if kind in LIDS:                                 # a lid may go over a gauge or a sight glass
                    fit = good & ~(s.moves | s.cushion)[np.maximum(h, 0)]
                else:
                    good = fit & (s.n[h] @ n > .5)
                deep = np.where(good, start-t, -9).reshape(grid.shape[:2])
                fit = fit.reshape(grid.shape[:2])
                ink = (good & s.print[np.maximum(h, 0)]).reshape(grid.shape[:2])
                busy = np.where(good, s.busy[np.maximum(h, 0)], 0).reshape(grid.shape[:2])
                for wide in WIDTHS:
                    if wide > self.usual+.1001 or wide < self.hint.get("least", 0):
                        continue
                    a, b = int(np.ceil(wide*.75/STEP))+1, int(np.ceil(wide/STEP))+1
                    top, some = roll(deep, a, b, np.max), roll(ink, a, b, np.any)
                    if kind in LIDS:
                        gap = top-roll(np.maximum(deep, start-1.5), a, b, np.mean)
                        deepest = DEEP if kind == "proud" else 1.2
                        held = np.zeros_like(gap, bool)             # enough of it just behind, or it would hang in the air
                        for i, j in zip(*np.nonzero((gap < deepest) & (start-top >= OUT) & (start-top < OUT+LAYER+.01))):
                            held[i, j] = (deep[i:i+a, j:j+b] > top[i, j]-CLOSE).mean() > (HELD if kind == "proud" else HUNG)
                        y, x = np.nonzero(held & roll(fit | (deep < -5), a, b, np.all))
                        face, rough = top, 1.5*gap
                    else:
                        low = roll(deep, a, b, np.min)
                        y, x = np.nonzero((low > -5) & (top-low < 2*FLUSH-.004))
                        face, rough = (top+low)/2, 5*(top-low)+.35*(top-low > .008)
                    used = roll(busy, a, b, np.mean)
                    rough = rough+(6 if kind in LIDS else 3)*used
                    if kind not in LIDS:
                        y, x = (q[used[y, x] < .05] for q in (y, x))
                    near = start-face[y, x]                         # just clear of the box in front, or another layer has it
                    near = (near >= OUT) & (near < OUT+LAYER+.01)
                    y, x = y[near], x[near]
                    if not len(y):
                        continue
                    at = self.feet+(us[x]+(b-1)*STEP/2)[:, None]*r+(vs[y]+(a-1)*STEP/2)[:, None]*v+face[y, x][:, None]*n
                    high = at[:, 1]-self.feet[1]
                    way = (at-self.feet)*[1, 0, 1]
                    ok = (high > LOW+.01) & (high < (HIGH if kind != "flat" else 1.2)-.01) & (np.linalg.norm(way, axis=1) < ARM-.01)
                    ok &= (way @ n < -TURNED*np.linalg.norm(way, axis=1)) & (way @ n < -.15) if kind != "flat" else (way @ v > .3) & (way @ v > 1.01*np.abs(way @ r))
                    ok &= ((at > self.lo-.15) & (at < self.hi+.15)).all(1)
                    if len(self.others):
                        d = self.others[None]-at[:, None]
                        ok &= ~((np.abs(d @ r) < wide/2+KEEP_OFF) & (np.abs(d @ v) < wide*.375+KEEP_OFF) & (np.abs(d @ n) < .35)).any(1)
                    if len(self.seats):                             # nor on the back or the side of a seat
                        ok &= (np.linalg.norm((self.seats[None]-at[:, None])[..., [0, 2]], axis=2) > SEAT).all(1)
                    if len(self.beds):
                        d = self.beds[None]-at[:, None]
                        ok &= ~((np.hypot(d[..., 0], d[..., 2]) < BED) & (np.abs(d[..., 1]) < .4)).any(1)
                    for lo, hi in KEEP.get(s.name, []):
                        ok &= ~((at > np.array(lo)) & (at < np.array(hi))).all(1)
                    i = np.flatnonzero(ok)
                    cost = self.worth(at[i], n, wide, rough[y[i], x[i]], some[y[i], x[i]], kind)
                    took = np.empty((0, 3))
                    for c in np.argsort(cost, kind="stable"):       # one of each bunch
                        p = at[i[c]]
                        if (np.abs(took-p).max(1) > .055).all():
                            took = np.r_[took, [p]]
                            out.append((float(cost[c])+2*KINDS.index(kind), p, n, wide))
                            if len(took) == 60:
                                break
        out.sort(key=lambda c: (round(c[0], 6), tuple(c[1])))
        return out

    def faults(self, at, n, wide, proud=False):
        """Why a hatch cannot be there. Nothing, if it can."""
        at, n = np.asarray(at, float), np.asarray(n, float)
        r, v, _ = F = frame(n, self.feet, at)
        half = np.array([wide/2, wide*.375])
        s = self.ship
        bad = []
        way = np.linalg.norm((at-self.feet)[[0, 2]])
        if way > ARM:
            bad.append(f"{way:.2f} m from the feet")
        if not LOW <= at[1]-self.feet[1] <= (HIGH if n[1] < .9 else 1.2):
            bad.append(f"{at[1]-self.feet[1]:.2f} m above the deck")
        # Flat under the whole frame, and hard.
        g = np.stack(np.meshgrid(np.linspace(-.999, .999, int(wide/.015)), np.linspace(-.999, .999, int(wide/.02))), -1).reshape(-1, 2)*half
        h, t = s.cast(at+g[:, :1]*r+g[:, 1:]*v+n*.1, -n, .3)
        off = np.where(h >= 0, np.abs(t-.1), 9)
        if proud:                                                   # touches somewhere, and the rest is not far behind
            h, t = s.cast(at+g[:, :1]*r+g[:, 1:]*v+n*.1, -n, 1.5)
            off = np.array([max(t.min()-.1, 0) if np.where(h >= 0, t, 1.5).mean() < 1.3 and (t < .1+CLOSE+.02).mean() > HUNG-.03 else 9])
        if off.max() > FLUSH+.0015:
            bad.append(f"not flush: {(off > FLUSH+.0015).mean():.0%} of it is off" if off.max() > 8 else f"not flush: {off.max()*100:.0f} cm off")
        on = h[h >= 0]
        on = on[(s.moves | (s.cushion if proud else s.soft))[on]]
        if len(on):
            k = on[0]
            bad.append(f"on {s.part[k]}/{s.mat[k]}")
        # The box in front, then the cover every ten degrees of its swing. It is 4 cm thick.
        def free(mid, axes, size, what):
            i = self.about.crosses(mid, axes, size)
            if len(i):
                k = self.ids[i[0]]
                bad.append(f"{what}: {s.part[k]}/{s.mat[k]}")
            return not len(i)
        front = FLUSH+.002
        free(at+n*(front+OUT)/2, F, [half[0]-.001, half[1]-.001, (OUT-front)/2], "in front")
        if not bad:
            hinge = at-r*half[0]+n*.045
            for a in range(10, SWING+1, 10):
                c, q = np.cos(np.radians(a)), np.sin(np.radians(a))
                along, out = r*c+n*q, n*c-r*q
                if not free(hinge+along*(wide/2+.01), np.array([along, v, out]), [wide/2-.01, half[1]-.001, .02], f"in the way of the cover at {a} degrees"):
                    break
        if not bad and self.spot(at, n) is None:
            bad.append("nowhere to stand in front")
        if not bad:
            eye = self.feet+[0, min(1.6, self.hi[1]-self.feet[1]-.2), 0]
            marks = np.array([at+n*.03+r*half[0]*a*.9+v*half[1]*b*.9 for a, b in ((0, 0), (1, 1), (-1, 1), (1, -1), (-1, -1))])
            d = marks-eye
            far = np.linalg.norm(d, axis=1)
            h, _ = s.cast(np.repeat(eye[None], 5, 0), d/far[:, None], far)
            if h[0] >= 0 or (h >= 0).sum() > (2 if proud else 0):   # one can stoop to a lid under a hood
                k = h[h >= 0][0]
                bad.append(f"out of sight behind {s.part[k]}/{s.mat[k]}")
        return bad

    def spot(self, at, n):
        """Where half a metre square is free for somebody in front of it, nearest the usual place."""
        flat = n*[1, 0, 1]
        flat = flat/np.linalg.norm(flat) if np.linalg.norm(flat) > .1 else -frame(n, self.feet, at)[1]
        side = np.cross(UP, flat)
        axes = np.array([side, UP, flat])
        spots = [at+flat*out+side*along for out in np.arange(.3, .91, .05) for along in (0, .1, -.1, .2, -.2, .3, -.3)]
        tall = min(HEAD, self.hi[1]-self.feet[1]-.25)
        for p in sorted(spots, key=lambda p: np.linalg.norm((p-self.feet)[[0, 2]])):
            if np.linalg.norm((p-self.at)[[0, 2]]) > self.reach or (p < self.lo)[[0, 2]].any() or (p > self.hi)[[0, 2]].any():
                continue
            p = np.round(p/.02)*.02                                 # hundreds of frames ask about the same few spots
            key = (*np.round(p[[0, 2]], 2).tolist(), *np.round(np.abs(flat), 3).tolist())
            if key not in self.room:
                mid = np.array([p[0], self.feet[1]+(KNEE+tall)/2, p[2]])
                self.room[key] = not len(self.about.crosses(mid, axes, [BODY, (tall-KNEE)/2, BODY]))
            if self.room[key]:
                return p
        return None

    def places(self, kind, taken=(), most=40, tries=2500):
        """The best frames with nothing wrong with them."""
        out, self.why = [], {}
        found = self.found(kind)
        for q in taken:
            on = overlaps([c[1:] for c in found], [q]*len(found)) if found else []
            found = [c for c, o in zip(found, on) if not o]
        for cost, where, n, wide in found[:tries]:
            c = (cost, np.round(where, 3)+0.0, np.round(n, 4)+0.0, wide)   # as the file will have it
            bad = self.faults(*c[1:], proud=kind in LIDS)
            if bad:
                k = bad[0].split(":")[0].split(" at ")[0]
                self.why[k] = self.why.get(k, 0)+1
                continue
            out.append(c)
            if len(out) >= most:
                break
        return out


def window(g, n, axis):
    return np.lib.stride_tricks.sliding_window_view(g, n, axis)


def boxes(h, near, far):
    """A hatch as (middle, directions, half size), from `near` to `far` out of its face."""
    f = frame(h[1]) if h[1][1] < .9 else np.array([[1.0, 0, 0], [0, 0, -1], [0, 1, 0]])
    return np.asarray(h[0])+f[2]*(near+far)/2, f, np.array([h[2]/2, h[2]*(.375 if h[1][1] < .9 else .5), (far-near)/2])


def meet(a, b, apart):
    """Which pairs of boxes come nearer than that. `a` and `b` are each (middles, directions, half sizes) of many."""
    d, out = b[0]-a[0], np.ones(len(a[0]), bool)
    ways = [a[1][:, i] for i in range(3)]+[b[1][:, i] for i in range(3)]
    ways += [np.cross(a[1][:, i], b[1][:, k]) for i in range(3) for k in range(3)]
    for x in ways:
        l = np.linalg.norm(x, axis=1)
        size = lambda q: (np.abs(np.einsum("nij,nj->ni", q[1], x))*q[2]).sum(1)
        out &= (l < 1e-3) | (np.abs((d*x).sum(1)) < size(a)+size(b)+apart*l)
    return out


def overlaps(a, b):
    """For pairs of frames, each (at, faces, wide): whether they come within 5 cm of each other, or one stands in front of the other."""
    many = lambda hs, near, far: tuple(np.array(x) for x in zip(*(boxes(h, near, far) for h in hs)))
    fa, fb = many(a, -.03, .03), many(b, -.03, .03)
    return meet(fa, fb, APART) | meet(fa, many(b, 0, OUT), 0) | meet(fb, many(a, 0, OUT), 0)


def overlap(a, b):
    return bool(overlaps([a], [b])[0])


def choose(every):
    """One place for each bay, none on another: as many as can be, then the least cost together."""
    order = sorted(every, key=lambda k: len(every[k]))
    flat = [c for k in order for c in every[k]]
    first = np.cumsum([0]+[len(every[k]) for k in order])
    mids = np.array([c[1] for c in flat]).reshape(-1, 3)
    size = np.array([c[3] for c in flat])
    free = np.ones((len(flat), len(flat)), bool)
    whose = np.repeat(np.arange(len(order)), np.diff(first))
    far = np.linalg.norm(mids[:, None]-mids[None], axis=2) if len(flat) else np.zeros((0, 0))
    a, b = np.nonzero((far < .63*(size[:, None]+size[None])+OUT) & (whose[:, None] < whose[None]))
    if len(a):
        on = overlaps([flat[i][1:] for i in a], [flat[i][1:] for i in b])
        free[a[on], b[on]] = free[b[on], a[on]] = False
    GONE = 100.0                                                    # the cost of a bay without one
    least = [sum(every[k][0][0] for k in order[i:] if every[k]) for i in range(len(order)+1)]
    best, left = [1e9, []], [60000]
    def go(i, cost, took, open_):
        left[0] -= 1
        if cost+least[i] >= best[0] or (left[0] < 0 and best[1]):
            return
        if i == len(order):
            best[:] = [cost, took]
            return
        for c in range(first[i], first[i+1]):
            if cost+flat[c][0]+least[i+1] >= best[0]:
                break
            if open_[c]:
                go(i+1, cost+flat[c][0], took+[c], open_ & free[c])
        go(i+1, cost+GONE, took, open_)
    go(0, 0.0, [], np.ones(len(flat), bool))
    return {k: flat[c] for i, k in enumerate(order) for c in best[1] if first[i] <= c < first[i+1]}


def bays(ship, model, rows, scene=None):
    """`rows`: (part, room, at, size, reach) of each bay."""
    at = stands()
    s = scene or Ship(ship, model)
    return {k: Bay(s, k, model["rooms"][room], np.round(p, 2), size, reach, at[ship, k]) for k, room, p, size, reach in rows}


def hatches(ship, model, rows, scene=None):
    """Part to (at, faces, wide)."""
    people, took = bays(ship, model, rows, scene), {}
    every = {k: [] for k in people}
    for kind in KINDS:                                              # a lesser kind of place only for who has none
        for again in (False, True):                                 # and what the others leave before that
            for k in every:
                if k not in took:
                    every[k] += people[k].places(kind, [c[1:] for c in took.values()] if again else [])
                    every[k].sort(key=lambda c: c[0])
            took = choose(every)
            if len(took) == len(every):
                break
        else:
            continue
        break
    for k in every:
        if k not in took:
            print(f"{ship} {k}: no place for a hatch.", "Others have taken them all." if every[k] else people[k].why)
    return {k: took[k][1:] for k in people if k in took}


BACK, LEG = .38, 1.7             # of a hatch 0.6 m wide, how deep the unit in it lies; the longest foot under a housing


def housing(ship, at, faces, wide):
    """What holds a hatch that does not lie flat on something: how deep a box behind it has to be to meet what is there,
    and how long a foot below that box, both in metres. 0 and 0 for one set flush into a flat side."""
    at, n = np.asarray(at, float), np.asarray(faces, float)
    r, v, _ = boxes((at, n, wide), 0, 0)[1]
    tall = wide*(.375 if n[1] < .9 else .5)
    g = np.stack(np.meshgrid(np.linspace(-.97, .97, 24), np.linspace(-.97, .97, 18)), -1).reshape(-1, 2)*[wide/2, wide*.375]
    h, t = ship.cast(at+g[:, :1]*r+g[:, 1:]*v+n*.1, -n, 3)
    gap = np.where(h >= 0, t-.1, 9)
    near = gap[gap < DEEP]
    if np.quantile(gap, .97) < FLUSH+.003 or not len(near):
        return 0.0, 0.0
    bare = 1-len(near)/len(gap)                                     # of it has nothing at all behind it
    deep = np.quantile(near, .95)+.02
    if bare > .15:                                                  # the unit must not stick out of a thin plate in mid-air
        deep = max(deep, BACK*wide/.6)
    deep = float(np.clip(deep, .03, DEEP))
    if bare < .35 or n[1] > .9:
        return round(deep, 2), 0.0
    under = at-n*deep*.5-v*(tall+.005)
    h, t = ship.cast(np.array([under+r*wide*a for a in (-.3, 0, .3)]), -UP, LEG)
    foot = float(np.median(np.where(h >= 0, t, 0)))
    return round(deep, 2), round(foot, 3) if foot > .03 else 0.0


def check(ship, model, rows, have, scene=None):
    """What is wrong with the hatches in a file, and which of them stand proud of a machine that has no flat side."""
    wrong, proud = [], []
    for k, b in bays(ship, model, rows, scene).items():
        if k not in have:
            wrong.append(f"{ship} {k}: no hatch")
            continue
        bad = b.faults(*have[k])
        if any(x.startswith("not flush") for x in bad) and not b.faults(*have[k], proud=True):
            proud.append(f"{ship} {k}")
        else:
            wrong += [f"{ship} {k}: {x}" for x in bad]
        wrong += [f"{ship} {k}: on the hatch of the {q}" for q in have if q < k and overlap(have[k], have[q])]
    return wrong, proud
