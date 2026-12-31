"""Renders a character glb to /tmp/preview for checking.

    python art/character/preview.py <glb> [views, comma separated] [--samples N] [--size N]

Views: front side back threeq face face34 faceside hands boots, and poses: down forward knee crouch turn fists shrug.
Also prints a facing test. Blender axes: game (x, y, z) becomes (x, -z, y), so the person faces +Y.
"""
import math
import os
import sys

import bpy
from mathutils import Matrix, Vector

args = [a for a in sys.argv[1:] if not a.startswith("--")]
opt = {sys.argv[i][2:]: sys.argv[i + 1] for i in range(len(sys.argv) - 1) if sys.argv[i].startswith("--")}
args = [a for a in args if a not in opt.values()]
glb = os.path.abspath(args[0])
views = args[1].split(",") if len(args) > 1 else ["front", "threeq", "face"]
size = int(opt.get("size", 700))
name = os.path.basename(glb)[:-4]
os.makedirs("/tmp/preview", exist_ok=True)

bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=glb)
sc = bpy.context.scene
arm = next(o for o in sc.objects if o.type == "ARMATURE")
arm.hide_render = True
for o in list(sc.objects):
    if o.type == "MESH" and o.parent is None and not o.vertex_groups:
        bpy.data.objects.remove(o)


def b(x, y, z):
    return Vector((x, -z, y))


def head_of(n):
    return arm.matrix_world @ arm.pose.bones[n].head


sc.render.engine = "CYCLES"
sc.cycles.samples = int(opt.get("samples", 32))
sc.cycles.use_denoising = True
sc.cycles.transparent_max_bounces = 24
sc.render.film_transparent = False
sc.view_settings.view_transform = "AgX"
w = bpy.data.worlds.new("w")
sc.world = w
w.use_nodes = True
w.node_tree.nodes["Background"].inputs[0].default_value = (0.32, 0.36, 0.42, 1)
w.node_tree.nodes["Background"].inputs[1].default_value = 0.55


def lamp(at, to, power, size_m, col=(1, 1, 1)):
    d = bpy.data.lights.new("l", "AREA")
    d.energy, d.size, d.color = power, size_m, col
    o = bpy.data.objects.new("l", d)
    o.location = at
    o.rotation_euler = (Vector(to) - Vector(at)).to_track_quat("-Z", "Y").to_euler()
    sc.collection.objects.link(o)


lamp((-1.6, 2.2, 2.6), (0, 0, 1.4), 95, 0.8, (1, 0.94, 0.86))
lamp((2.4, 1.2, 1.7), (0, 0, 1.2), 30, 1.5, (0.8, 0.88, 1))
lamp((0.8, -2.2, 2.4), (0, 0, 1.4), 70, 0.8)
bpy.ops.mesh.primitive_plane_add(size=8)
floor = bpy.context.object
m = bpy.data.materials.new("floor")
m.use_nodes = True
m.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.18, 0.18, 0.19, 1)
floor.data.materials.append(m)
cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
sc.collection.objects.link(cam)
sc.camera = cam


def shot(tag, at, to, fov, wh=(1, 1)):
    cam.location = at
    cam.rotation_euler = (Vector(to) - Vector(at)).to_track_quat("-Z", "Y").to_euler()
    cam.data.angle = math.radians(fov)
    cam.data.clip_start = 0.02
    sc.render.resolution_x, sc.render.resolution_y = int(size * wh[0]), int(size * wh[1])
    sc.render.filepath = f"/tmp/preview/{name}_{tag}.png"
    bpy.ops.render.render(write_still=True)


def turn(bone, axis, deg):
    """Turn a joint about a game axis (x right, y up, z back) through its own head."""
    bpy.context.view_layer.update()
    pb = arm.pose.bones[bone]
    ax = b(*{"x": (1, 0, 0), "y": (0, 1, 0), "z": (0, 0, 1)}[axis]) if isinstance(axis, str) else axis
    p = pb.head.copy()
    pb.matrix = Matrix.Translation(p) @ Matrix.Rotation(math.radians(deg), 4, ax) @ Matrix.Translation(-p) @ pb.matrix
    bpy.context.view_layer.update()


def aim(bone, child, to):
    """Swing a joint so its child lies in game direction `to`."""
    bpy.context.view_layer.update()
    pb = arm.pose.bones[bone]
    d = (arm.pose.bones[child].head - pb.head).normalized()
    q = d.rotation_difference(b(*to).normalized())
    p = pb.head.copy()
    pb.matrix = Matrix.Translation(p) @ q.to_matrix().to_4x4() @ Matrix.Translation(-p) @ pb.matrix
    bpy.context.view_layer.update()


def rest():
    for pb in arm.pose.bones:
        pb.matrix_basis = Matrix()
    bpy.context.view_layer.update()


def fists(amount=1.0):
    for sd in "lr":
        side = 1 if sd == "l" else -1
        hand = arm.pose.bones[f"hand_{sd}"].head.copy()
        k = [arm.pose.bones[f"{f}_01_{sd}"].head.copy() for f in ("index", "pinky")]
        palm = (k[0] - hand).cross(k[1] - hand).normalized() * side
        for f in ("index", "middle", "ring", "pinky"):
            along = arm.pose.bones[f"{f}_02_{sd}"].head - arm.pose.bones[f"{f}_01_{sd}"].head
            ax = along.cross(-palm).normalized()
            for i, a in ((1, 75), (2, 95), (3, 60)):
                turn(f"{f}_0{i}_{sd}", ax, a * amount)
        ax = (arm.pose.bones[f"middle_01_{sd}"].head - hand).normalized() * side
        for i, a in ((1, 35), (2, 25), (3, 45)):
            turn(f"thumb_0{i}_{sd}", ax if i == 1 else palm * -side, a * amount)


H = head_of("head").z

for v in views:
    rest()
    mid = Vector((0, 0, H * 0.53))
    if v == "front":
        shot(v, (0, 4.6, H * 0.6), mid, 25, (0.75, 1.1))
    elif v == "back":
        shot(v, (0.8, -4.5, H * 0.6), mid, 25, (0.75, 1.1))
    elif v == "side":
        shot(v, (-4.6, 0, H * 0.6), mid, 25, (0.6, 1.1))
    elif v == "threeq":
        shot(v, (-3, 3.5, H * 0.75), mid, 25, (0.75, 1.1))
    elif v.startswith("face") or v == "neck":
        at = {"face": (0, 1.5, 0), "face34": (-0.95, 1.15, 0.03), "faceside": (-1.5, 0.1, 0),
              "faceback": (0.7, -1.3, 0.1), "facenear": (-0.12, 0.62, 0), "neck": (-0.5, 1.2, 0.1)}[v]
        c = Vector((0, 0.03 if v != "faceback" else 0, H + (0.03 if v != "neck" else -0.09)))
        shot(v, c + Vector(at), c, 14 if v != "facenear" else 17, (1, 1.1))
    elif v == "hands":
        h = head_of("middle_01_l")
        shot(v, h + Vector((-0.35, 0.45, 0.25)), h, 24)
    elif v == "palms":
        h = head_of("middle_01_l")
        shot(v, h + Vector((0.45, 0.1, -0.25)), h, 24)
    elif v == "boots":
        shot(v, (-0.9, 1.3, 0.5), (0, 0.05, 0.12), 20)
    elif v == "torso":
        shot(v, (-0.9, 2.4, 1.45), (0, 0, H * 0.72), 22)
    elif v == "down":
        for sd, x in (("l", -0.12), ("r", 0.12)):
            aim(f"upperarm_{sd}", f"lowerarm_{sd}", (x, -1, 0.02))
            aim(f"lowerarm_{sd}", f"hand_{sd}", (x * 0.5, -1, -0.15))
        shot(v, (-2, 4, H * 0.8), mid, 25, (0.7, 1.1))
    elif v == "forward":
        for sd, x in (("l", -0.05), ("r", 0.05)):
            aim(f"upperarm_{sd}", f"lowerarm_{sd}", (x, 0, -1))
            aim(f"lowerarm_{sd}", f"hand_{sd}", (-x, 0, -1))
        shot(v, (-2.2, 2.2, H * 1.15), (0, 0.15, H * 0.8), 26)
    elif v == "elbow":
        for sd, x in (("l", -0.2), ("r", 0.2)):
            aim(f"upperarm_{sd}", f"lowerarm_{sd}", (x, -1, 0))
            aim(f"lowerarm_{sd}", f"hand_{sd}", (-x, 0.35, -1))
            turn(f"hand_{sd}", (head_of(f"hand_{sd}") - head_of(f"lowerarm_{sd}")).normalized(), 60 if sd == "l" else -60)
        shot(v, (-1.8, 1.6, H * 0.95), (0, 0.1, H * 0.68), 26)
    elif v in ("knee", "crouch"):
        hip, knee, lean = (0, 90, 0) if v == "knee" else (115, 140, 28)
        for sd in "lr":
            if v == "crouch":
                turn(f"thigh_{sd}", "x", hip)
            else:
                turn(f"thigh_{sd}", "x", 45 if sd == "l" else 0)
            turn(f"calf_{sd}", "x", -knee)
            turn(f"foot_{sd}", "x", knee - hip if v == "crouch" else 0)
        turn("spine_01", "x", -lean)
        floor.hide_render = True
        c = head_of("pelvis")
        shot(v, c + Vector((-2.6, 1.6, 0.3)), c + Vector((0, 0.15, 0.05)), 32)
        floor.hide_render = False
    elif v == "turn":
        turn("neck_01", "y", 25)
        turn("head", "y", 40)
        shot(v, (-0.5, 1.4, H + 0.05), (0, 0, H - 0.03), 17)
    elif v == "nod":
        turn("neck_01", "x", -15)
        turn("head", "x", -25)
        shot(v, (-1.2, 0.9, H + 0.05), (0, 0, H - 0.03), 17)
    elif v == "fists":
        fists()
        h = head_of("middle_01_l")
        shot(v, h + Vector((-0.35, 0.45, 0.2)), h, 24)
        shot(v + "2", h + Vector((0.4, 0.3, 0.1)), h, 24)

rest()
nose = max((o.matrix_world @ x.co for o in sc.objects if o.name.startswith("skin_head") for x in o.data.vertices),
           key=lambda p: p.y)
toes = max(((o.matrix_world @ x.co) for o in sc.objects if o.name.startswith("suit_skin") for x in o.data.vertices
            if (o.matrix_world @ x.co).z < 0.05), key=lambda p: p.y)
hand = head_of("hand_l")
ok = nose.y > 0.05 and toes.y > 0.12 and hand.x < -0.2
print(f"facing: nose z={-nose.y:.3f} toes z={-toes.y:.3f} left hand x={hand.x:.3f} -> {'OK' if ok else 'WRONG'}")
sys.exit(0 if ok else 1)
