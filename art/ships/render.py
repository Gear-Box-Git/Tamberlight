#!/usr/bin/env python3
"""Pictures of a finished ship: python art/ships/render.py tern side front --pose gear=1

Named views: side front back top under quarter rear seat, or room:<name>, or x,y,z>x,y,z@fov in build axes.
Reads the exported files, so it shows exactly what the game gets.
"""
import argparse
import json
import math
import os
import numpy as np
import bpy
from mathutils import Matrix, Quaternion, Vector

HERE = os.path.dirname(os.path.abspath(__file__))


def bl(p):
    return Vector((p[0], -p[2], p[1]))


def main():
    a = argparse.ArgumentParser()
    a.add_argument("ship")
    a.add_argument("views", nargs="+")
    a.add_argument("--pose", default="", help="gear=1,panels=0.5")
    a.add_argument("--lod", default=0)
    a.add_argument("--size", default="1200x675")
    a.add_argument("--samples", type=int, default=24)
    a.add_argument("--dir", default="/tmp/shots")
    a.add_argument("--folder", default=None)
    a.add_argument("--space", action="store_true", help="black sky, no ground")
    a.add_argument("--cut", type=float, default=None, help="hide everything to starboard of this x")
    o = a.parse_args()
    folder = o.folder or os.path.join(HERE, "..", "..", "client", "assets", "ships", o.ship)
    d = json.load(open(os.path.join(folder, o.ship+".json")))
    pose = dict((k, float(v)) for k, v in (q.split("=") for q in o.pose.split(",") if q))
    bpy.ops.wm.read_factory_settings(use_empty=True)
    for f in (f"{o.ship}_out_lod{o.lod}.glb", f"{o.ship}_in.glb"):
        if os.path.exists(os.path.join(folder, f)):
            bpy.ops.import_scene.gltf(filepath=os.path.join(folder, f))
    for m in d["motions"]:
        ob = bpy.data.objects.get(m["part"])
        if not ob:
            continue
        t = min(1, max(0, (pose.get(m["group"], 0)-m["start"])/(m["end"]-m["start"])))-m["rest"]
        ob.rotation_mode = "QUATERNION"
        ax = bl(m["axis"])
        if m["kind"] == "turn":
            ob.rotation_quaternion = ob.rotation_quaternion @ Quaternion(ax, m["amount"]*t)
        else:
            ob.location = ob.location+ax*m["amount"]*t
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    sc.cycles.samples, sc.cycles.use_denoising = o.samples, True
    sc.cycles.max_bounces, sc.cycles.transparent_max_bounces = 4, 12
    sc.view_settings.view_transform = "AgX"
    sc.render.resolution_x, sc.render.resolution_y = map(int, o.size.split("x"))
    w = bpy.data.worlds.new("w")
    sc.world = w
    w.use_nodes = True
    w.node_tree.nodes["Background"].inputs[0].default_value = (0, 0, 0, 1) if o.space else (.55, .6, .66, 1)
    w.node_tree.nodes["Background"].inputs[1].default_value = .6
    sun = bpy.data.objects.new("sun", bpy.data.lights.new("sun", "SUN"))
    sun.data.energy, sun.data.angle = 4, .02
    sun.rotation_euler = (math.radians(48), 0, math.radians(35))
    sc.collection.objects.link(sun)
    if not o.space:
        bpy.ops.mesh.primitive_plane_add(size=400, location=(0, 0, d["ground"]))
        g = bpy.data.materials.new("ground")
        g.use_nodes = True
        g.node_tree.nodes["Principled BSDF"].inputs[0].default_value = (.16, .16, .16, 1)
        g.node_tree.nodes["Principled BSDF"].inputs["Roughness"].default_value = .45
        bpy.context.object.data.materials.append(g)
    for k, l in enumerate(d["lamps"]):
        if l["group"] in ("nav", "landing") or l["fires"]:
            continue
        p = bpy.data.objects.new(f"lamp{k}", bpy.data.lights.new(f"lamp{k}", "POINT"))
        p.data.energy, p.data.shadow_soft_size = l["energy"]*45, .25
        c = l["color"].lstrip("#")
        p.data.color = [(int(c[i:i+2], 16)/255)**2.2 for i in (0, 2, 4)]
        p.location = bl(l["pos"])
        sc.collection.objects.link(p)
    L, gz = d["length"], d["ground"]
    c = Vector((0, L*.03, gz*.3))
    named = {
        "side": ((L*1.4, c.y, 1), c, 40), "port": ((-L*1.4, c.y, 1), c, 40), "front": ((0, L*1.5, 1), c, 32),
        "back": ((0, -L*1.4, 2), c, 32), "top": ((.01, c.y, L*1.6), c, 40), "under": ((L*.5, L*.5, gz+.4), c, 60),
        "quarter": ((L*.68, L*.85, L*.24), c, 42), "rear": ((L*.45, -L*.85, L*.32), c, 42),
    }
    cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
    cam.data.clip_start = .03
    cam.data.clip_end = 2000
    sc.collection.objects.link(cam)
    sc.camera = cam
    os.makedirs(o.dir, exist_ok=True)
    for v in o.views:
        if v == "seat":
            s = next(s for s in d["seats"] if s["role"] == "pilot")
            p = bl(s["eye"])
            t, fov = p+bl(s["faces"])*5+Vector((0, 0, -.9)), 80
        elif v.startswith("room:"):
            r = next(r for r in d["rooms"] if r["name"] == v[5:])
            lo, hi = bl(r["min"]), bl(r["max"])
            y0, y1 = sorted((lo.y, hi.y))
            p = Vector((0, y0+.15, lo.z+1.65))
            t, fov = Vector((0, y1, lo.z+1.2)), 85
        elif v in named:
            p, t, fov = named[v]
        else:
            q, fov = (v.split("@")+["60"])[:2]
            p, t = (Vector(map(float, e.split(","))) for e in q.split(">"))
        p, t = Vector(p), Vector(t)
        cam.location = p
        cam.rotation_mode = "QUATERNION"
        cam.rotation_quaternion = (t-p).to_track_quat("-Z", "Y")
        cam.data.angle = math.radians(float(fov))
        cam.data.clip_start = max(.03, p.x-o.cut) if o.cut is not None and v == "side" else .03
        sc.render.filepath = os.path.join(o.dir, f"{o.ship}_{v.replace(':', '_').replace(',', '_').replace('>', '-')}.png")
        bpy.ops.render.render(write_still=True)
        print("saved", sc.render.filepath, flush=True)


if __name__ == "__main__":
    main()
