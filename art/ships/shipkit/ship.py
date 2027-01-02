"""A ship: named parts, the numbers the game needs, and the export."""
import json
import math
import os
import shutil
import tempfile
import numpy as np
from .mesh import Mesh, T, detail
from . import mats, pressure_suit
from .mats import TILE, PLAIN, Palette


def game(p):
    """Build axes to game axes."""
    return [round(float(p[0]), 4)+0.0, round(float(p[2]), 4)+0.0, round(-float(p[1]), 4)+0.0]


class Part(Mesh):
    def __init__(self, name, pivot, parent, where):
        super().__init__()
        self.name, self.pivot, self.parent, self.where = name, tuple(pivot), parent, where


class Ship:
    """
    ship = Ship("tern", "Dray & Sons", length=40, ground=-3.8)
    ship.outside / ship.inside   static geometry, in ship coordinates
    ship.part(...)               anything that moves: geometry relative to its own pivot
    """

    def __init__(self, name, maker, length, ground, flies=("wings",)):
        self.name = name
        self.parts = []
        self.outside = self.part("hull", where="outside")
        self.inside = self.part("rooms", where="inside")
        self.atlas = None
        self.shafts = []
        self.data = {
            "format": 1, "name": name, "maker": maker, "length": length, "ground": ground,
            "flies": list(flies), "motions": [], "docks": [], "engines": [], "gear": [], "rooms": [], "doors": [],
            "seats": [], "ladders": [], "terms": [], "lifts": [], "bays": [], "crates": [], "lamps": [],
            "solids": [], "shape": [], "screens": [], "entries": [], "turrets": [], "marks": {},
        }

    # ------------------------------------------------------------ building
    def part(self, name, pivot=(0, 0, 0), parent=None, where="outside"):
        if any(p.name == name for p in self.parts):
            raise ValueError(f"two parts called {name}")
        p = Part(name, pivot, parent, where)
        self.parts.append(p)
        return p

    def moves(self, part, group, turn=None, slide=None, axis="x", start=0.0, end=1.0, rest=0):
        """Tell the game how a part moves as `group` goes 0 (stowed, shut) to 1 (out, open).
        rest: which end you modelled it at. Legs are easiest drawn hanging down, so rest=1.
        turn: degrees about axis at the pivot. slide: metres along axis.
        start and end say when in the group's travel it happens, so doors open before legs drop."""
        ax = {"x": (1, 0, 0), "y": (0, 1, 0), "z": (0, 0, 1)}.get(axis, axis) if isinstance(axis, str) else axis
        ax = np.asarray(ax, float)/np.linalg.norm(ax)
        self.data["motions"].append({
            "part": part.name, "group": group, "kind": "turn" if turn is not None else "slide",
            "axis": game(ax), "amount": round(math.radians(turn) if turn is not None else slide, 5),
            "start": start, "end": end, "rest": rest})

    def engine(self, name, pos, fires, r, kind="main", thrust=1.0, bay=None):
        """fires: direction the flame goes. kind: main, lift or small. thrust: share within its kind.
        bay: motion group that must be open first."""
        self.data["engines"].append({"name": name, "pos": game(pos), "fires": game(np.asarray(fires, float)/np.linalg.norm(fires)),
                                     "radius": r, "kind": kind, "thrust": thrust, "bay": bay})

    def foot(self, name, pos, group="gear"):
        """Where a wheel or pad touches the ground, gear down."""
        self.data["gear"].append({"name": name, "pos": game(pos), "group": group})

    def room(self, name, label, lo, hi, deck):
        self.data["rooms"].append({"name": name, "label": label, "min": [min(a, b) for a, b in zip(game(lo), game(hi))],
                                   "max": [max(a, b) for a, b in zip(game(lo), game(hi))], "deck": deck})

    def shaft(self, joins, x, y, z):
        """A way between two rooms too far apart for _openings to find, such as a stairwell through a thick deck,
        or one it measures short because steps are in the way. It replaces what was found between the two.
        x, y: from and to. z: a height in the shaft; what is above goes with one room and what is below with the other."""
        lo, hi = game((x[0], y[1], z)), game((x[1], y[0], z))
        self.shafts.append({"joins": list(joins), "min": lo, "max": hi})

    def door(self, name, pos, size, joins, airtight=False, group=None, seconds=0.8):
        """pos: middle of the opening at floor height. size: width, height. joins: two room names, or 'outside'."""
        self.data["doors"].append({"name": name, "pos": game(pos), "size": list(size), "joins": list(joins),
                                   "airtight": airtight, "group": group or name, "seconds": seconds})

    def dock(self, name, pos, faces, size, door, group, seconds=6):
        """A doorway that can meet a station or another ship. pos: middle of the opening at floor height. faces: outwards.
        size: width, height. door: the door it opens. group: motion group that opens the leaf and folds any steps out of
        the way. While docked that group goes to 1, the door's own stays at 0, and the door's "shut" boxes must go."""
        self.data["docks"].append({"name": name, "pos": game(pos), "faces": game(faces), "size": list(size),
                                   "door": door, "group": group, "seconds": seconds})

    def button(self, door, pos):
        """One more place to work a door that leads outside: a button a person on the ground can reach."""
        next(d for d in self.data["doors"] if d["name"] == door).setdefault("buttons", []).append(game(pos))

    def seat(self, name, pos, eye, role="crew", faces=(0, 1, 0)):
        """pos: hip point. eye: where the camera goes."""
        self.data["seats"].append({"name": name, "pos": game(pos), "eye": game(eye), "faces": game(faces), "role": role})

    def ladder(self, name, foot, top, faces):
        self.data["ladders"].append({"name": name, "foot": game(foot), "top": game(top), "faces": game(faces)})

    def term(self, name, pos, use, faces=(0, -1, 0), reach=1.2):
        """Something a person uses: a switch, locker, screen or part bay."""
        self.data["terms"].append({"name": name, "pos": game(pos), "use": use, "faces": game(faces), "reach": reach})

    def crate_slot(self, pos, size=1.2):
        """Floor-centre of a crate place in the hold."""
        self.data["crates"].append({"pos": game(pos), "size": size})

    def lamp(self, name, pos, color="#FFF4E0", energy=1.0, reach=6.0, group="cabin", spot=None):
        """A real light for the game to create. spot: direction, for lamps that point."""
        self.data["lamps"].append({"name": name, "pos": game(pos), "color": color, "energy": energy,
                                   "range": reach, "group": group, "fires": game(spot) if spot else None})

    def screen(self, name, part, size):
        """A part whose 'screen' material the interface draws on. size in metres."""
        self.data["screens"].append({"name": name, "part": part.name, "size": list(size)})

    def solid(self, center, size, m=None, kind="wall", door=None, when="shut"):
        """A box people bump into. m: optional extra rotation (4x4) about the centre.
        door: motion group it belongs to; the box exists only while that group is `when`
        ("shut" for a door leaf, "open" for a ramp)."""
        if min(size) < .001:                                     # the last of a row of walls can come out with no length
            return
        from_m = np.eye(3) if m is None else np.asarray(m)[:3, :3]
        c = np.array([[1, 0, 0], [0, 0, 1], [0, -1, 0]], float)     # build to game
        r = c @ from_m @ c.T
        self.data["solids"].append({"pos": game(center), "half": [round(size[0]/2, 4), round(size[2]/2, 4), round(size[1]/2, 4)],
                                    "quat": _quat(r), "kind": kind, "door": door,
                                    "when": when if door else None})

    def shape(self, name, points):
        """A convex lump of the outside, for ship-to-world contact."""
        self.data["shape"].append({"name": name, "points": [game(p) for p in points]})

    def entry(self, name, pos, group=None):
        """Where a person on the ground starts when boarding. group: what must be open first."""
        self.data["entries"].append({"name": name, "pos": game(pos), "group": group})

    def mark(self, name, pos):
        self.data["marks"][name] = game(pos)

    def turret(self, name, turn, gun, muzzle, rest=(0, 1, 0), up=(0, 0, 1), low=-5, high=85, guns=None):
        """A gun the game aims; guns.turret() makes a whole one. Model it folded away, pointing along `rest` and level.
        name: as in data/systems, with _ for spaces, and also the motion group that brings it out, if it folds.
        turn: part that swings round `up` at its pivot. gun: part inside it that tilts, with its pivot at the barrel's height.
        muzzle: metres from that pivot to the mouth. low, high: degrees it can tilt.
        guns: [(hardpoint, (x, y, z) sideways from the gun's pivot)] when several share the turret."""
        rest, up = np.array(rest, float), np.array(up, float)
        axis, pivot = np.array(turn.pivot, float), np.array(gun.pivot, float)
        for m in self.data["motions"]:
            if m["group"] == name and m["kind"] == "slide":           # where they are once it is out
                x, y, z = m["axis"]
                out = np.array([x, -z, y])*m["amount"]*(1-m["rest"])
                axis, pivot = axis+out, pivot+out
        hub = axis+up*np.dot(pivot-axis, up)                          # does not move as it turns
        self.data["turrets"].append({
            "name": name, "turn": turn.name, "gun": gun.name, "pivot": game(hub), "arm": game(pivot-hub), "muzzle": round(muzzle, 4),
            "rest": game(rest), "up": game(up), "low": round(math.radians(low), 4), "high": round(math.radians(high), 4),
            "guns": [{"name": n, "at": game(p)} for n, p in guns or [(name, (0, 0, 0))]]})

    # ------------------------------------------------------------ export
    def export(self, folder, fast=False):
        """Write <name>_out_lodN.glb and, at full detail, <name>_in.glb and <name>.json."""
        import bpy
        os.makedirs(folder, exist_ok=True)
        tmp = tempfile.mkdtemp()
        lod = detail()
        files = {}
        try:
            for where, stem in (("outside", f"{self.name}_out_lod{lod}"), ("inside", f"{self.name}_in")):
                mine = [p for p in self.parts if p.where == where]
                if lod == 2:
                    mine = self._far(mine)
                if where == "inside" and lod == 0:
                    mine = self._split(self._small(mine))
                parents = {p.parent for p in mine if p.f}
                parts = [p for p in mine if p.f or p.name in parents]   # empty links keep their children attached
                if not parts or (where == "inside" and lod):
                    continue
                bpy.ops.wm.read_factory_settings(use_empty=True)
                path = os.path.join(folder, stem+".glb")
                self._write(bpy, parts, path, tmp, fast, lod)
                facing = _facing({p.name: p.pivot for p in parts if p.name not in ("hull", "rooms") and not p.name.startswith(("small_", "room_"))})
                with open(os.path.join(folder, stem+".anim.json"), "w") as f:      # for tools/check/anim
                    json.dump({"format": 1, "forward": facing, "clips": {}}, f)
                    f.write("\n")
                files[stem] = sum(p.tris() for p in parts)
        finally:
            shutil.rmtree(tmp, ignore_errors=True)
        if lod == 0:
            with open(os.path.join(folder, self.name+".json"), "w") as f:
                f.write(_tidy(self.data))
        return files

    def _small(self, parts, size=.30):
        """Move loose pieces under `size` metres out of the big room mesh into one part per room, small_<room>,
        so a slower computer can draw them only from close by. Lamps, glass and screens stay put."""
        whole = self.inside
        if whole not in parts or not self.data["rooms"]:
            return parts
        v, piece = np.asarray(whole.v), whole.pieces()
        order = np.argsort(piece, kind="stable")
        lo = [np.array(r["min"]) for r in self.data["rooms"]]
        hi = [np.array(r["max"]) for r in self.data["rooms"]]
        rest, small = Part("rooms", whole.pivot, whole.parent, "inside"), {}
        rest.v = whole.v
        for run in np.split(order, np.flatnonzero(np.diff(piece[order]))+1):
            faces = [whole.f[i] for i in run]
            ids = sorted({k for f in faces for k in f[0]})
            p = v[ids]
            if (np.linalg.norm(p.max(0)-p.min(0)) > size
                    or any(f[1].startswith(("light", "glass", "screen")) for f in faces)):
                rest.f += faces
                continue
            c = np.array(game((p.max(0)+p.min(0))/2))
            far = [np.linalg.norm(np.maximum(0, np.maximum(a-c, c-b))) for a, b in zip(lo, hi)]
            r = int(np.argmin(far))
            if sum(f < far[r]+.02 for f in far) > 1:          # between two rooms: draw it with either
                rest.f += faces
                continue
            to = small.setdefault(r, Part("small_"+self.data["rooms"][r]["name"], (0, 0, 0), None, "inside"))
            new = {k: len(to.v)+i for i, k in enumerate(ids)}
            to.v += [whole.v[k] for k in ids]
            to.f += [(tuple(new[k] for k in f[0]), *f[1:]) for f in faces]
        used = sorted({k for f in rest.f for k in f[0]})
        new = {k: i for i, k in enumerate(used)}
        rest.v, rest.f = [whole.v[k] for k in used], [(tuple(new[k] for k in f[0]), *f[1:]) for f in rest.f]
        return [rest if p is whole else p for p in parts]+[small[r] for r in sorted(small)]

    def _split(self, parts, reach=1.5, clear=.02):
        """Move what belongs to one room alone out of the big mesh into room_<name>, so the game need not draw rooms out of sight.
        A face goes with a room when every corner, and the air in front of it, is nearer to it than to any other room, and within `reach` metres.
        Whatever lies between rooms stays in "rooms", which is always drawn. Also finds the holes people can see through."""
        whole = next((p for p in parts if p.name == "rooms"), None)
        rooms = self.data["rooms"]
        if whole is None or len(rooms) < 2:
            return parts
        v, names = np.asarray(whole.v), [r["name"] for r in rooms]

        def homes(p):
            """The room each point is nearest to, or -1 if two are as near."""
            g = p[:, [0, 2, 1]]*(1, 1, -1)
            far = np.stack([np.linalg.norm(np.maximum(0, np.maximum(np.array(r["min"])-g, g-np.array(r["max"]))), axis=1) for r in rooms], 1)
            order = np.argsort(far, 1, kind="stable")
            near = np.take_along_axis(far, order[:, :2], 1)
            home = np.where((near[:, 0] <= reach) & (near[:, 1] > near[:, 0]+clear), order[:, 0], -1)
            for d in self.data["doors"]:                  # past a door means past its whole wall, as high as that goes
                if d["joins"][0] in names and d["joins"][1] in names and d["joins"][0] != d["joins"][1]:
                    for me, other in (d["joins"], d["joins"][::-1]):
                        a, b = rooms[names.index(me)], rooms[names.index(other)]
                        gap = [max(b["min"][k]-a["max"][k], a["min"][k]-b["max"][k]) for k in (0, 2)]
                        k = (0, 2)[int(np.argmax(gap))]
                        side = 1 if a["min"][k]+a["max"][k] > b["min"][k]+b["max"][k] else -1
                        home[(home == names.index(me)) & ((g[:, k]-d["pos"][k])*side < 0)] = -1
            return home
        home = homes(v)
        ends = np.array([[f[0][0], f[0][1], f[0][2]] for f in whole.f])
        way = np.cross(v[ends[:, 1]]-v[ends[:, 0]], v[ends[:, 2]]-v[ends[:, 0]])
        way /= np.maximum(np.linalg.norm(way, axis=1), 1e-12)[:, None]
        faced = homes(np.array([v[list(f[0])].mean(0) for f in whole.f])+way*.3)
        heaps = {}
        for f, to in zip(whole.f, faced):
            h = {int(home[k]) for k in f[0]} | {int(to)}
            heaps.setdefault(h.pop() if len(h) == 1 else -1, []).append(f)
        # a piece let into a wall goes with its room too, if nothing of it is nearer to another
        left = Mesh()
        left.v, left.f = whole.v, heaps.pop(-1, [])
        if left.f:
            piece = left.pieces()
            at = {id(f): int(to) for f, to in zip(whole.f, faced)}
            for q in np.unique(piece):
                mine = [left.f[j] for j in np.flatnonzero(piece == q)]
                h = ({int(home[k]) for f in mine for k in f[0]} | {at[id(f)] for f in mine}) - {-1}
                heaps.setdefault(h.pop() if len(h) == 1 else -1, []).extend(mine)
        made = []
        for r in [-1]+list(range(len(rooms))):
            if r >= 0 and r not in heaps:
                continue
            m = Part("rooms" if r < 0 else "room_"+rooms[r]["name"], whole.pivot, whole.parent, "inside")
            ids = sorted({k for f in heaps.get(r, []) for k in f[0]})
            new = {k: i for i, k in enumerate(ids)}
            m.v = [whole.v[k] for k in ids]
            m.f = [(tuple(new[k] for k in f[0]), *f[1:]) for f in heaps.get(r, [])]
            made.append(m)
        given = [set(s["joins"]) for s in self.shafts]
        self.data["openings"] = [o for o in self._openings() if set(o["joins"]) not in given]+self.shafts
        return [q for p in parts for q in (made if p is whole else [p])]

    def _openings(self, cell=.04):
        """Holes between rooms that touch, doors aside, found by looking through the finished walls and floors.
        Moving parts and glass do not count as walls."""
        from mathutils.bvhtree import BVHTree
        faces = [f[0] for f in self.inside.f if not f[1].startswith("glass")]
        tree = BVHTree.FromPolygons([tuple(p) for p in self.inside.v], faces)
        around = [(x, y, z) for x in (-1, 0, 1) for y in (-1, 0, 1) for z in (-1, 0, 1) if x or y or z]

        def indoors(p):                                   # behind the lining most of what you see is the back of it, or nothing
            seen = [(tree.ray_cast(p, d), d) for d in around]
            return sum(h[0] is not None and h[1].dot(d) < 0 for h, d in seen) > len(around)*.4
        rooms, out = self.data["rooms"], []
        for i, a in enumerate(rooms):
            for b in rooms[i+1:]:
                lo, hi = np.maximum(a["min"], b["min"]), np.minimum(a["max"], b["max"])
                over = hi-lo
                k = int(np.argmin(over))
                u, w = [q for q in range(3) if q != k]
                if over[k] < -.6 or over[u] < .2 or over[w] < .2:
                    continue
                mid, half = (lo[k]+hi[k])/2, abs(over[k])/2+.12
                us, ws = np.arange(lo[u]+cell/2, hi[u], cell), np.arange(lo[w]+cell/2, hi[w], cell)
                doors = [d for d in self.data["doors"] if set(d["joins"]) == {a["name"], b["name"]}]
                hole = np.zeros((len(us), len(ws)), bool)
                for x, p in enumerate(us):
                    for y, q in enumerate(ws):
                        at, way = np.zeros(3), np.zeros(3)
                        at[u], at[w], at[k], way[k] = p, q, mid-half, 1
                        along = at[2] if k == 0 else at[0]             # the doorway itself is left out
                        if k != 1 and any(abs(along-d["pos"][2 if k == 0 else 0]) < d["size"][0]/2+.12
                                          and -.12 < at[1]-d["pos"][1] < d["size"][1]+.12 for d in doors):
                            continue
                        if tree.ray_cast((at[0], -at[2], at[1]), (way[0], -way[2], way[1]), 2*half)[0] is None:
                            at[k] = mid
                            hole[x, y] = indoors((at[0], -at[2], at[1]))
                for x0, x1, y0, y1 in _patches(hole):
                    p, q = np.zeros(3), np.zeros(3)
                    p[k] = q[k] = mid
                    p[u], q[u], p[w], q[w] = us[x0]-cell, us[x1]+cell, ws[y0]-cell, ws[y1]+cell
                    out.append({"joins": [a["name"], b["name"]], "min": [round(float(c), 3) for c in p], "max": [round(float(c), 3) for c in q]})
        return out

    def _far(self, parts):
        """Far away, nothing but the legs moves: fold the rest into one mesh to save draw calls."""
        keeps = {m["part"] for m in self.data["motions"] if m["rest"]}
        whole = Part("hull", (0, 0, 0), None, "outside")
        for p in parts:
            if p.name not in keeps:
                whole.join(p, T(*p.pivot))
        return [whole]+[p for p in parts if p.name in keeps]

    def _tint(self, mat):
        """What to multiply the picture's base colour by to get this one. Of a suit, what it is dyed in."""
        if mat.startswith("worn"):
            return pressure_suit.tint(mat)
        if not mat.startswith("paint:"):
            return (1, 1, 1, 1)
        want, base = (np.where(c <= .04045, c/12.92, ((c+.055)/1.055)**2.4) for c in (mats.rgb(mat[6:]), mats.rgb(self.atlas.base)))
        k = np.clip(want/base, 0, 1)                               # the game reads a mesh's own colours as sRGB
        return (*np.where(k <= .0031308, k*12.92, 1.055*np.maximum(k, 1e-9)**(1/2.4)-.055), 1)

    def _write(self, bpy, parts, path, tmp, fast, lod):
        pal, used, objs = Palette(), {}, {}
        mats_ = {}

        def slot(name):
            key = "palette" if name.startswith("pal:") else "paint" if name.startswith("paint:") else "worn" if name.startswith("worn:") else name
            if key not in mats_:
                mats_[key] = bpy.data.materials.new(key)
            return mats_[key]
        for p in parts:
            me = bpy.data.meshes.new(p.name)
            v = np.asarray(p.v)
            me.from_pydata([tuple(q) for q in v], [], [i for i, *_ in p.f])
            names = []
            uvl = me.uv_layers.new(name="UVMap")
            uvs = np.zeros((sum(len(i) for i, *_ in p.f), 2), np.float32)
            mi, sm, k = [], [], 0
            grain = _grain(p)
            for j, (idx, mat, smooth, uv) in enumerate(p.f):
                m = slot(mat)
                if m.name not in names:
                    names.append(m.name)
                    me.materials.append(m)
                mi.append(names.index(m.name))
                sm.append(smooth)
                n = len(idx)
                if mat.startswith("pal:"):
                    uvs[k:k+n] = pal.uv(mat)
                elif uv is not None:
                    uvs[k:k+n] = uv
                elif j in grain:
                    uvs[k:k+n] = _along(v[list(idx)], TILE[mat][3], *grain[j])
                elif mat in TILE:
                    uvs[k:k+n] = _boxmap(v[list(idx)], TILE[mat][3])
                elif mat == "screen":
                    uvs[k:k+n] = [(0, 0), (1, 0), (1, 1), (0, 1)][:n]
                k += n
            uvl.data.foreach_set("uv", uvs.ravel())
            if any(mat.startswith(("paint:", "worn")) for _, mat, *_ in p.f):       # colours cut into the mesh multiply the picture
                tint = me.color_attributes.new("Color", "FLOAT_COLOR", "CORNER")
                c = [q for i, mat, *_ in p.f for q in [self._tint(mat)]*len(i)]
                tint.data.foreach_set("color", np.asarray(c, np.float32).ravel())
                me.color_attributes.active_color = tint
            me.polygons.foreach_set("material_index", mi)
            me.polygons.foreach_set("use_smooth", sm)
            me.update()
            if len(me.polygons) != len(p.f):
                raise ValueError(f"{p.name}: Blender dropped faces")
            me.set_sharp_from_angle(angle=math.radians(38))
            ob = bpy.data.objects.new(p.name, me)
            bpy.context.scene.collection.objects.link(ob)
            objs[p.name] = ob
        for p in parts:
            ob = objs[p.name]
            par = objs.get(p.parent)
            base = next((q.pivot for q in self.parts if q.name == p.parent), (0, 0, 0)) if par else (0, 0, 0)
            ob.parent = par
            ob.location = tuple(np.subtract(p.pivot, base))
        psets = pal.save(tmp)
        for key, m in mats_.items():
            if key == "palette":
                _material(bpy, m, psets)
            elif key == "paint":
                tex = self.atlas.files(self.name)
                if lod:                                          # smaller pictures far away
                    from PIL import Image
                    small = {}
                    for c, q in tex.items():
                        im = Image.open(q)
                        small[c] = os.path.join(tmp, f"l{lod}_{c}.jpg")
                        im.resize((im.width >> (lod*2-1), im.height >> (lod*2-1)), Image.LANCZOS).save(small[c], quality=88)
                    tex = small
                _material(bpy, m, tex)
            elif key in TILE:
                _material(bpy, m, mats.make_tile(key, tmp, 512 if lod == 0 else 128))
            elif key in PLAIN:
                _plain(bpy, m, *PLAIN[key])
            elif key == "worn":                                  # the game puts the suit's own pictures on: ShipModel
                _plain(bpy, m, "#85857F", .9, 0, 0, 1)
            elif key == "print_shadow":                          # the game puts the real pictures on these two: PrintPaper
                _plain(bpy, m, "#000000", 1, 0, 0, .4)
            elif key.startswith("print_"):
                _plain(bpy, m, "#DAD4C5", .9, 0, 0, 1)
            else:
                raise ValueError(f"no material called {key!r}; add it to shipkit/mats.py")
        bpy.ops.export_scene.gltf(filepath=path, export_format="GLB", export_yup=True, export_apply=False,
                                  export_animations=False, export_image_format="AUTO", export_extras=False, export_vertex_color="ACTIVE",
                                  export_materials="EXPORT", export_cameras=False, export_lights=False)


def _facing(at):
    """A front and a back part that show which way the ship points: well apart, and as near in line as can be.
    at: part name to pivot."""
    pairs = [(b[1]-a[1], abs(b[0]-a[0]), f, r) for r, a in at.items() for f, b in at.items() if b[1]-a[1] > 1]
    if not pairs:
        return {"none": "one fixed piece"}
    long = max(p[0] for p in pairs)/2
    ahead, _, front, back = min((p for p in pairs if p[0] >= long), key=lambda p: (round(p[1]/p[0], 3), -p[0]))
    return [{"front": front, "back": back}]


def _patches(hole):
    """Boxes (first and last row, first and last column) round each patch of touching cells."""
    left, out = {tuple(c) for c in np.argwhere(hole)}, []
    while left:
        todo, patch = [left.pop()], []
        while todo:
            x, y = todo.pop()
            patch.append((x, y))
            for c in [(x+i, y+j) for i in (-1, 0, 1) for j in (-1, 0, 1)]:
                if c in left:
                    left.remove(c)
                    todo.append(c)
        p = np.array(patch)
        out.append((*(int(q) for q in (p[:, 0].min(), p[:, 0].max(), p[:, 1].min(), p[:, 1].max())),))
    return sorted(out)


def _grain(m):
    """For every wooden face: which axis its piece is longest along, and the piece's low corner. Wood is cut along the grain."""
    at = [j for j, f in enumerate(m.f) if TILE.get(f[1], ("",)*5)[4] == "wood" and f[3] is None]
    if not at:
        return {}
    some = Mesh()
    some.v, some.f = m.v, [m.f[j] for j in at]
    v, piece, out = np.asarray(m.v), some.pieces(), {}
    for q in np.unique(piece):
        mine = np.flatnonzero(piece == q)
        p = v[sorted({i for j in mine for i in some.f[j][0]})]
        low, size = p.min(0), np.ptp(p, axis=0)
        for j in mine:
            out[at[j]] = (int(np.argmax(size)), low)
    return out


def _along(p, size, axis, low):
    """Flat mapping with the picture's x along `axis`, so grain runs the length of a board."""
    n = np.cross(p[1]-p[0], p[2]-p[0])
    a = int(np.argmax(np.abs(n)))
    if a == axis:                                            # the cut end
        u, w = [k for k in (0, 1, 2) if k != a]
    else:
        u, w = axis, 3-a-axis
    shift = np.array([.37*low[0]+.61*low[1]+.23*low[2], .013])
    return (p-low)[:, [u, w]]/size+shift


def _boxmap(p, size):
    n = np.cross(p[1]-p[0], p[2]-p[0])
    a = int(np.argmax(np.abs(n)))
    if a == 2:
        uv = p[:, [0, 1]]
    elif a == 1:
        uv = p[:, [0, 2]]
    else:
        uv = p[:, [1, 2]]
    return uv/size


def _material(bpy, m, tex):
    m.use_nodes = True
    nt = m.node_tree
    b = nt.nodes["Principled BSDF"]

    def image(path, data):
        i = nt.nodes.new("ShaderNodeTexImage")
        i.image = bpy.data.images.load(path)
        if data:
            i.image.colorspace_settings.name = "Non-Color"
        return i
    nt.links.new(image(tex["col"], False).outputs["Color"], b.inputs["Base Color"])
    s = nt.nodes.new("ShaderNodeSeparateColor")
    nt.links.new(image(tex["orm"], True).outputs["Color"], s.inputs["Color"])
    nt.links.new(s.outputs["Green"], b.inputs["Roughness"])
    nt.links.new(s.outputs["Blue"], b.inputs["Metallic"])
    if "nrm" in tex:
        n = nt.nodes.new("ShaderNodeNormalMap")
        nt.links.new(image(tex["nrm"], True).outputs["Color"], n.inputs["Color"])
        nt.links.new(n.outputs["Normal"], b.inputs["Normal"])
    if "heat" in tex:                       # next to nothing here; the game turns it up as the skin gets hot
        nt.links.new(image(tex["heat"], False).outputs["Color"], b.inputs["Emission Color"])
        b.inputs["Emission Strength"].default_value = .001
    m.use_backface_culling = True


def _plain(bpy, m, color, rough, metal, glow, alpha):
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    lin = [c/12.92 if c <= .04045 else ((c+.055)/1.055)**2.4 for c in mats.rgb(color).tolist()]
    b.inputs["Base Color"].default_value = (*lin, 1)
    b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metal
    b.inputs["Alpha"].default_value = alpha
    if glow:
        b.inputs["Emission Color"].default_value = (*lin, 1)
        b.inputs["Emission Strength"].default_value = glow
    if alpha < 1:
        m.surface_render_method = "BLENDED"
    m.use_backface_culling = alpha >= 1


def _quat(r):
    """Rotation matrix to [x, y, z, w]."""
    w = math.sqrt(max(0, 1+r[0][0]+r[1][1]+r[2][2]))/2
    x = math.copysign(math.sqrt(max(0, 1+r[0][0]-r[1][1]-r[2][2]))/2, r[2][1]-r[1][2])
    y = math.copysign(math.sqrt(max(0, 1-r[0][0]+r[1][1]-r[2][2]))/2, r[0][2]-r[2][0])
    z = math.copysign(math.sqrt(max(0, 1-r[0][0]-r[1][1]+r[2][2]))/2, r[1][0]-r[0][1])
    return [round(float(q), 6)+0.0 for q in (x, y, z, w)]


def _tidy(d):
    """JSON with one entry per line, so changes show up clearly in git."""
    out = []
    for k, v in d.items():
        if isinstance(v, list) and v and isinstance(v[0], dict):
            out.append(f' {json.dumps(k)}: [\n  ' + ",\n  ".join(json.dumps(i) for i in v) + "\n ]")
        else:
            out.append(f" {json.dumps(k)}: {json.dumps(v)}")
    return "{\n" + ",\n".join(out) + "\n}\n"
