"""Modelling kit for gear: builds hard-surface models in Blender and exports .glb files.

Build space: metres, +Y forward (muzzle or nose), +Z up, +X right. The exporter turns that
into Godot's -Z forward, +Y up.

A model is a set of *nodes*. Geometry added while a node is open belongs to it, so a bolt or
a drum can move on its own. Empties mark where hands go and where parts mount.

Vertex colours feed client/gear/gear.gdshader:
  R edge wear (1 on exposed corners)   G ambient shade   B one random value per piece
"""
import math
import random
import sys
from contextlib import contextmanager
from pathlib import Path

import bpy  # first: it makes bmesh and mathutils importable
import bmesh
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(1, str(ROOT / "tools/inspect"))
import level  # noqa: E402

OUT = ROOT / "client" / "assets" / "gear"
FONTS = Path(__file__).resolve().parent / "fonts"


def arc(cx, cz, r, a0, a1, n=8):
    """Points on a circle in the side view, angles in degrees."""
    return [(cx + r * math.cos(math.radians(a0 + (a1 - a0) * i / n)),
             cz + r * math.sin(math.radians(a0 + (a1 - a0) * i / n))) for i in range(n + 1)]


def rounded(y0, z0, y1, z1, r, n=4):
    """Rounded rectangle outline in the side view."""
    return (arc(y1 - r, z0 + r, r, -90, 0, n) + arc(y1 - r, z1 - r, r, 0, 90, n)
            + arc(y0 + r, z1 - r, r, 90, 180, n) + arc(y0 + r, z0 + r, r, 180, 270, n))


def slot(y0, y1, z, h, n=5):
    """Outline of a slot with round ends."""
    r = h / 2
    return arc(y1 - r, z, r, -90, 90, n) + arc(y0 + r, z, r, 90, 270, n)


def smooth(points, n=6, closed=False):
    """Catmull-Rom curve through points of any dimension."""
    pts = [Vector(p) for p in points]
    m = len(pts)
    get = (lambda i: pts[i % m]) if closed else (lambda i: pts[max(0, min(m - 1, i))])
    out = []
    for i in range(m if closed else m - 1):
        a, b, c, d = get(i - 1), get(i), get(i + 1), get(i + 2)
        for s in range(n):
            t = s / n
            out.append(0.5 * ((2 * b) + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t * t
                              + (3 * b - a - 3 * c + d) * t ** 3))
    if not closed:
        out.append(pts[-1])
    return [tuple(p) for p in out]


class Kit:
    def __init__(self, name, seed=1):
        bpy.ops.wm.read_factory_settings(use_empty=True)
        self.name = name
        self.random = random.Random(f"{name}{seed}")
        self.parts = []       # (object, node name)
        self.pivots = {}      # node name -> (pivot, parent)
        self.empties = []
        self.current = "body"
        self.pivots["body"] = (Vector((0, 0, 0)), None)

    # ---- structure -------------------------------------------------------
    @contextmanager
    def node(self, name, pivot=(0, 0, 0), parent="body"):
        self.pivots[name] = (Vector(pivot), parent)
        before, self.current = self.current, name
        try:
            yield
        finally:
            self.current = before

    def empty(self, name, pos, rot=(0, 0, 0), parent=None):
        """Marker. rot in degrees (x, y, z)."""
        self.empties.append((name, Vector(pos), rot, parent or self.current))

    # ---- shapes ----------------------------------------------------------
    def _add(self, bm, mat, bevel=0.0, segments=2, cuts=(), angle=35):
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        me = bpy.data.meshes.new(mat)
        bm.to_mesh(me)
        bm.free()
        ob = bpy.data.objects.new(mat, me)
        bpy.context.scene.collection.objects.link(ob)
        me.materials.append(bpy.data.materials.get(mat) or bpy.data.materials.new(mat))
        for c in cuts:
            m = ob.modifiers.new("cut", "BOOLEAN")
            m.object, m.operation, m.solver = c, "DIFFERENCE", "EXACT"
        if bevel:
            m = ob.modifiers.new("bevel", "BEVEL")
            m.width, m.segments, m.limit_method = bevel, segments, "ANGLE"
            m.angle_limit = math.radians(angle)
            m.use_clamp_overlap, m.harden_normals = True, True
        for p in me.polygons:
            p.use_smooth = True
        me.set_sharp_from_angle(angle=math.radians(angle))
        ob["value"] = self.random.random()
        self.parts.append((ob, self.current))
        return ob

    def _cutter(self, ob):
        """Take an object out of the model so it can be used as a cutting shape."""
        self.parts = [p for p in self.parts if p[0] != ob]
        ob.hide_render = True
        return ob

    def _place(self, bm, at, rot):
        m = Matrix.Translation(Vector(at)) @ (
            Matrix.Rotation(math.radians(rot[2]), 4, "Z") @ Matrix.Rotation(math.radians(rot[1]), 4, "Y")
            @ Matrix.Rotation(math.radians(rot[0]), 4, "X"))
        bmesh.ops.transform(bm, matrix=m, verts=bm.verts)

    def plate(self, outline, width, mat, bevel=0.0012, x=0.0, cuts=(), holes=(), at=(0, 0, 0), rot=(0, 0, 0),
              segments=2, taper=None):
        """Side-view outline [(y, z)...] given thickness along X. holes are outlines cut right through.
        taper(y, z) scales the half width at a point."""
        bm = bmesh.new()
        sides = []
        for s in (-1, 1):
            sides.append([bm.verts.new((x + s * width / 2 * (taper(p[0], p[1]) if taper else 1), p[0], p[1]))
                          for p in outline])
        n = len(outline)
        bm.faces.new(sides[0])
        bm.faces.new(sides[1][::-1])
        for i in range(n):
            j = (i + 1) % n
            bm.faces.new((sides[0][i], sides[1][i], sides[1][j], sides[0][j]))
        if taper:
            bmesh.ops.triangulate(bm, faces=[f for f in bm.faces if len(f.verts) > 4])
        self._place(bm, at, rot)
        cut = list(cuts) + [self.cut_plate(h, width * 3 + abs(x) * 2 + 0.05, at=at, rot=rot) for h in holes]
        return self._add(bm, mat, bevel, segments, cut)

    def cut_plate(self, outline, width, x=0.0, at=(0, 0, 0), rot=(0, 0, 0)):
        return self._cutter(self.plate(outline, width, "cut", 0, x, at=at, rot=rot))

    def box(self, at, size, mat, bevel=0.0015, rot=(0, 0, 0), cuts=(), segments=2):
        bm = bmesh.new()
        bmesh.ops.create_cube(bm, size=1)
        bmesh.ops.scale(bm, vec=size, verts=bm.verts)
        self._place(bm, at, rot)
        return self._add(bm, mat, bevel, segments, cuts)

    def cut_box(self, at, size, rot=(0, 0, 0)):
        return self._cutter(self.box(at, size, "cut", 0, rot))

    def lathe(self, profile, mat, at=(0, 0, 0), rot=(0, 0, 0), sides=24, bevel=0.0, cuts=(), angle=35, squash=1.0):
        """Turn a profile [(along Y, radius)...] about the Y axis. Radius 0 closes an end."""
        bm = bmesh.new()
        rings = []
        for y, r in profile:
            if r <= 1e-6:
                rings.append([bm.verts.new((0, y, 0))])
            else:
                rings.append([bm.verts.new((r * math.cos(math.tau * i / sides), y,
                                            squash * r * math.sin(math.tau * i / sides))) for i in range(sides)])
        for a, b in zip(rings, rings[1:]):
            for i in range(sides):
                j = (i + 1) % sides
                quad = [a[i % len(a)], a[j % len(a)], b[j % len(b)], b[i % len(b)]]
                face = list(dict.fromkeys(quad))
                if len(face) > 2:
                    bm.faces.new(face)
        for ring in (rings[0], rings[-1]):
            if len(ring) > 1:
                bm.faces.new(ring)
        self._place(bm, at, rot)
        return self._add(bm, mat, bevel, 2, cuts, angle)

    def tube(self, y0, y1, r, mat, at=(0, 0, 0), inner=0.0, sides=24, edge=0.0008, rot=(0, 0, 0), cuts=(), depth=None):
        """Round bar along Y. inner bores the far end, depth metres deep (all the way if None)."""
        e = min(edge, r * 0.4, abs(y1 - y0) * 0.4)
        prof = [(y0, r - e), (y0 + e, r), (y1 - e, r), (y1, r - e)]
        if inner:
            if depth is None:
                prof = [(y0, inner)] + prof + [(y1, inner), (y0, inner)]
                return self.lathe_ring(prof, mat, at, rot, sides, cuts)
            prof += [(y1, inner), (y1 - depth, inner), (y1 - depth, 0)]
        else:
            prof.append((y1, 0))
        return self.lathe([(y0, 0)] + prof, mat, at, rot, sides, 0, cuts)

    def lathe_ring(self, profile, mat, at=(0, 0, 0), rot=(0, 0, 0), sides=24, cuts=()):
        """Turn a closed profile, for rings and open tubes. First and last points are the same."""
        bm = bmesh.new()
        rings = [[bm.verts.new((r * math.cos(math.tau * i / sides), y, r * math.sin(math.tau * i / sides)))
                  for i in range(sides)] for y, r in profile[:-1]]
        for k, a in enumerate(rings):
            b = rings[(k + 1) % len(rings)]
            for i in range(sides):
                j = (i + 1) % sides
                bm.faces.new((a[i], a[j], b[j], b[i]))
        self._place(bm, at, rot)
        return self._add(bm, mat, 0, 2, cuts)

    def cut_tube(self, y0, y1, r, at=(0, 0, 0), rot=(0, 0, 0), sides=20):
        return self._cutter(self.tube(y0, y1, r, "cut", at, sides=sides, edge=0, rot=rot))

    def sweep(self, points, r, mat, sides=8, closed=False, flat=1.0, n=6, radii=None):
        """Round (or flattened) bar along a smooth path of (x, y, z) points. radii scales r along it."""
        path = [Vector(p) for p in (smooth(points, n, closed) if n else points)]
        count = len(path)
        bm = bmesh.new()
        rings = []
        up = None
        for i, p in enumerate(path):
            a = path[(i - 1) % count] if closed or i else p
            b = path[(i + 1) % count] if closed or i < count - 1 else p
            t = (b - a).normalized()
            if up is None:
                up = Vector((1, 0, 0)) if abs(t.x) < 0.9 else Vector((0, 0, 1))
            up = (up - t * up.dot(t)).normalized()
            side = t.cross(up)
            size = r
            if radii:
                f = i / max(1, count - 1) * (len(radii) - 1)
                k = min(int(f), len(radii) - 2)
                size *= radii[k] + (radii[k + 1] - radii[k]) * (f - k)
            rings.append([bm.verts.new(p + size * (math.cos(math.tau * s / sides) * up
                                                   + flat * math.sin(math.tau * s / sides) * side))
                          for s in range(sides)])
        for k in range(count if closed else count - 1):
            a, b = rings[k], rings[(k + 1) % count]
            for s in range(sides):
                q = (s + 1) % sides
                bm.faces.new((a[s], a[q], b[q], b[s]))
        if not closed:
            bm.faces.new(rings[0])
            bm.faces.new(rings[-1][::-1])
        ob = self._add(bm, mat, angle=60)
        ob["plain"] = True
        ob["ghost"] = r < 0.003
        return ob

    def wrap(self, a, b, rx, ry, turns, r, mat, sides=6):
        """Cord wound round an oval handle from point a to b. rx is across, ry front to back."""
        a, b = Vector(a), Vector(b)
        axis = (b - a).normalized()
        across = Vector((1, 0, 0))
        front = axis.cross(across).normalized()
        steps = int(turns * 14)
        pts = [tuple(a + (b - a) * (i / steps) + across * rx * math.cos(math.tau * turns * i / steps)
                     + front * ry * math.sin(math.tau * turns * i / steps)) for i in range(steps + 1)]
        return self.sweep(pts, r, mat, sides=sides, n=0)

    def screw(self, at, r=0.003, side=1, mat="steel", hexed=False, axis="x"):
        """Screw head on the +X or -X side (axis x), or facing up or down (axis z)."""
        rot = (0, 0, -90 * side) if axis == "x" else (90 * side, 0, 0)
        cut = self.cut_tube(r * 0.25, r * 2, r * 0.5, at=at, rot=rot, sides=6)
        self.lathe([(-r * 0.3, 0), (-r * 0.3, r), (r * 0.35, r), (r * 0.55, r * 0.8), (r * 0.55, 0)], mat, at, rot,
                   6 if hexed else 14, cuts=() if hexed else (cut,))

    def screws(self, spots, half_width, **kw):
        for y, z in spots:
            for side in (1, -1):
                self.screw((side * half_width, y, z), side=side, **kw)

    def text(self, words, at, size, mat, side=1, font="Barlow-Bold.ttf", depth=0.0003, rot=None, spacing=1.0):
        """Raised lettering readable from the +X (side=1) or -X side. at is the middle of the line."""
        cu = bpy.data.curves.new("text", "FONT")
        cu.body, cu.size, cu.extrude, cu.resolution_u = words, size, depth, 2
        cu.align_x, cu.align_y, cu.space_character = "CENTER", "CENTER", spacing
        cu.font = bpy.data.fonts.load(str(FONTS / font), check_existing=True)
        ob = bpy.data.objects.new("text", cu)
        me = bpy.data.meshes.new_from_object(ob)
        bpy.data.objects.remove(ob)
        bm = bmesh.new()
        bm.from_mesh(me)
        bpy.data.meshes.remove(me)
        self._place(bm, at, rot or (90, 0, 90 * side))
        ob = self._add(bm, mat)
        ob["plain"] = ob["ghost"] = True
        return ob

    def mirror(self, build):
        """Run build(side) for the right (+1) and left (-1)."""
        for side in (1, -1):
            build(side)

    # ---- output ----------------------------------------------------------
    def export(self, folder, rays=14, reach=0.05):
        """Bake edge wear and shade, join each node and write the .glb. Returns the triangle count."""
        deps = bpy.context.evaluated_depsgraph_get()
        nodes = {}
        world_v, world_f = [], []
        for ob, node in self.parts:
            me = bpy.data.meshes.new_from_object(ob.evaluated_get(deps), preserve_all_data_layers=True, depsgraph=deps)
            if not me.polygons:
                raise RuntimeError(f"{self.name}: a {ob.name} piece came out empty")
            if "move" in ob:  # after the cuts are made
                m = list(ob["move"])
                me.transform(Matrix([m[i:i + 4] for i in range(0, 16, 4)]))
            base = len(world_v)
            world_v += [v.co.copy() for v in me.vertices]
            if not ob.get("ghost"):  # lettering and thin lines cast no shade
                world_f += [[base + i for i in p.vertices] for p in me.polygons]
            nodes.setdefault(node, []).append((me, ob["value"], ob.get("plain", False), ob.get("least_shade", 0.0)))
        tree = BVHTree.FromPolygons(world_v, world_f)
        rng = random.Random(3)
        dirs = []
        while len(dirs) < rays:
            d = Vector((rng.gauss(0, 1), rng.gauss(0, 1), rng.gauss(0, 1))).normalized()
            dirs.append(d)
        for old in list(bpy.data.objects):
            bpy.data.objects.remove(old)
        made, tris = {}, 0
        for name, pieces in nodes.items():
            pivot, _ = self.pivots[name]
            objs = []
            for me, value, plain, least in pieces:
                self._bake(me, value, plain, tree, dirs, reach, least)
                me.transform(Matrix.Translation(-pivot))
                ob = bpy.data.objects.new(name, me)
                bpy.context.scene.collection.objects.link(ob)
                objs.append(ob)
            bpy.ops.object.select_all(action="DESELECT")
            for ob in objs:
                ob.select_set(True)
            bpy.context.view_layer.objects.active = objs[0]
            if len(objs) > 1:
                bpy.ops.object.join()
            ob = bpy.context.view_layer.objects.active
            ob.name = ob.data.name = name
            ob.data.calc_loop_triangles()
            tris += len(ob.data.loop_triangles)
            made[name] = ob
        for name in self.pivots:
            if name not in made:
                made[name] = bpy.data.objects.new(name, None)
                bpy.context.scene.collection.objects.link(made[name])
        for name, (pivot, parent) in self.pivots.items():
            made[name].location = pivot
            if parent:
                made[name].parent = made[parent]
                made[name].location = pivot - self.pivots[parent][0]
        for name, pos, rot, parent in self.empties:
            e = bpy.data.objects.new(name, None)
            bpy.context.scene.collection.objects.link(e)
            e.parent = made[parent]
            e.location = pos - self.pivots[parent][0]
            e.rotation_euler = [math.radians(a) for a in rot]
        path = OUT / folder / f"{self.name}.glb"
        path.parent.mkdir(parents=True, exist_ok=True)
        bpy.ops.export_scene.gltf(filepath=str(path), export_format="GLB", export_yup=True, export_apply=False,
                                  export_animations=False, export_texcoords=False, export_vertex_color="ACTIVE",
                                  export_all_vertex_colors=False)
        level.lift(path)                # no two colours in one plane: they flicker
        print(f"{path.relative_to(ROOT)}: {tris} triangles")
        return tris

    def _bake(self, me, value, plain, tree, dirs, reach, least=0.0):
        """Vertex colours: edge wear from how tightly the surface bends outward, shade from short rays. `least` keeps a coarse
        shell from showing, as dark teeth, the corners that lie buried under a piece on top of it."""
        bm = bmesh.new()
        bm.from_mesh(me)
        bm.normal_update()
        # Flat faces keep their paint. Only corners whose faces are all rounded over can wear,
        # so a worn corner never bleeds across the panel beside it.
        flat = set()
        for p in me.polygons:
            if all(me.corner_normals[i].vector.dot(p.normal) > 0.9995 for i in p.loop_indices):
                flat.update(p.vertices)
        colours = []
        for v in bm.verts:
            n = v.normal
            bend = 0.0
            if v.index not in flat and not plain:
                for e in v.link_edges:
                    o = e.other_vert(v)
                    d = o.co - v.co
                    bend = max(bend, (o.normal - n).dot(d) / max(d.length_squared, 1e-12))
            start = v.co + n * 0.0006
            hits = total = 0.0
            for d in dirs:
                f = d if d.dot(n) > 0 else -d
                w = f.dot(n)
                hit = tree.ray_cast(start, f, reach)
                total += w
                if hit[0] is not None:
                    hits += w * (1 - hit[3] / reach) ** 0.5
            shade = max(least, 1 - 0.85 * hits / max(total, 1e-6))
            edge = max(0.0, min(1.0, (bend - 200) / 300))
            colours.append((edge, shade, value, 1.0))
        bm.free()
        attr = me.color_attributes.new("Color", "FLOAT_COLOR", "POINT")
        for i, c in enumerate(colours):
            attr.data[i].color = c
        me.color_attributes.active_color = attr
