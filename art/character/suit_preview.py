"""Renders and checks the exported suits: `python art/character/suit_preview.py [body ...] [--check] [--views a,b]`.

Reads the .glb files as shipped (skinning, weights, textures), poses them with plain linear blend skinning and
renders with Cycles into /tmp/preview_suit. `--check` prints the clipping table and exits 1 on a failure.
"""
import json, os, struct, sys
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import mh
from body import shaped
from suits import worn_ring

OUT = os.path.abspath(f"{HERE}/../../client/assets/character")
DST = os.environ.get("TL_SUIT_PREVIEW", "/tmp/preview_suit")


def R(axis, deg):
    a = np.radians(deg)
    v = np.asarray(axis, float) / np.linalg.norm(axis)
    K = np.array([[0, -v[2], v[1]], [v[2], 0, -v[0]], [-v[1], v[0], 0]])
    return np.eye(3) + np.sin(a) * K + (1 - np.cos(a)) * K @ K


def aim(a, b):
    """Rotation taking direction a to b."""
    a, b = a / np.linalg.norm(a), np.asarray(b, float) / np.linalg.norm(b)
    v = np.cross(a, b)
    s = np.linalg.norm(v)
    return np.eye(3) if s < 1e-9 else R(v, np.degrees(np.arctan2(s, a @ b)))


def pose(name, J):
    """World rotation per joint for a named pose; missing joints follow their parent."""
    W = {}
    X, Y = [1, 0, 0], [0, 1, 0]
    d = lambda a, b: J[b] - J[a]

    def arm(up, low, hand=None):
        for s, m in (("l", 1), ("r", -1)):
            f = lambda v: np.array([v[0] * m, v[1], v[2]], float)
            W["upperarm_" + s] = aim(d("upperarm_" + s, "lowerarm_" + s), f(up))
            W["clavicle_" + s] = R([0, 0, 1], -m * 22 * max(0, up[1] / np.linalg.norm(up)) * 1.2)
            e = W["upperarm_" + s] @ d("lowerarm_" + s, "hand_" + s)
            W["lowerarm_" + s] = aim(e, f(low)) @ W["upperarm_" + s]
            h = d("lowerarm_" + s, "hand_" + s)
            W["hand_" + s] = W["lowerarm_" + s] if hand is None else W["lowerarm_" + s] @ R(np.cross(h, [0, 1, 0]), hand)

    def legs(th, sh, foot=0, wide=.12, only="lr"):
        for s in only:
            sx = -1 if s == "l" else 1
            W["thigh_" + s] = aim(d("thigh_" + s, "calf_" + s), [sx * wide, -np.cos(np.radians(th)), -np.sin(np.radians(th))])
            a = np.radians(th - sh)
            e = W["thigh_" + s] @ d("calf_" + s, "foot_" + s)
            W["calf_" + s] = aim(e, [sx * wide * .5, -np.cos(a), -np.sin(a)]) @ W["thigh_" + s]
            W["foot_" + s] = R(X, foot)

    if name == "rest":
        return W
    if name in ("down", "turn", "nod", "back", "knee"):
        arm([-.16, -1, .04], [-.10, -1, -.22])
        legs(0, 0, wide=.07)
    if name == "forward":
        arm([-.15, -.05, -1], [.05, .05, -1]); legs(0, 0, wide=.07)
    if name == "elbow":
        arm([-.2, -1, 0], [.15, .1, -1], 25); legs(0, 0, wide=.07)
    if name == "knee":
        legs(90, 90, only="l")
    if name == "crouch":
        for b, a in (("pelvis", -18), ("spine_01", -26), ("spine_02", -34), ("spine_03", -40), ("neck_01", -20), ("head", -4)):
            W[b] = R(X, a)
        legs(112, 135, wide=.32); arm([-.35, -.75, -.7], [.3, -.1, -1])
    if name == "overhead":
        arm([-.42, 1, -.12], [-.12, 1, -.14]); legs(0, 0, wide=.07)
    if name == "seated":
        legs(88, 90, wide=.14); arm([-.18, -1, -.25], [.1, -.15, -1])
    if name == "turn":
        W["neck_01"], W["head"] = R(Y, 22), R(Y, 60)
    if name == "nod":
        W["neck_01"], W["head"] = R(X, -14), R(X, -40)
    if name == "back":
        W["neck_01"], W["head"] = R(X, 14), R(X, 40)
    return W


POSES = ["rest", "down", "forward", "elbow", "knee", "crouch", "overhead", "seated", "turn", "nod", "back"]


# extreme poses may press pads together this many mm; everything else uses the tighter per-pair limit
SQUEEZE = {"overhead": 20, "nod": 10, "crouch": 8}


def skin_matrices(name, J):
    W, par, M = pose(name, J), mh.parents(), {}
    for n in mh.joint_order():
        p = par[n]
        r = W.get(n, M[p][0] if p else np.eye(3))
        o = M[p][0] @ (J[n] - J[p]) + M[p][1] if p else J[n]
        M[n] = (r, o)
    return np.stack([np.c_[M[n][0], M[n][1] - M[n][0] @ J[n]] for n in mh.joint_order()])


def load(path):
    b = open(path, "rb").read()
    n = struct.unpack("<I", b[12:16])[0]
    g = json.loads(b[20:20 + n])
    raw = b[28 + n:]

    def acc(i):
        a = g["accessors"][i]
        v = g["bufferViews"][a["bufferView"]]
        dt = {5126: np.float32, 5125: np.uint32, 5123: np.uint16, 5121: np.uint8}[a["componentType"]]
        c = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4, "MAT4": 16}[a["type"]]
        return np.frombuffer(raw, dt, a["count"] * c, v.get("byteOffset", 0) + a.get("byteOffset", 0)).reshape(-1, c)
    out = []
    for m in g["meshes"]:
        for p in m["primitives"]:
            at = {k: acc(i) for k, i in p["attributes"].items()}
            out.append(dict(mesh=m["name"], mat=g["materials"][p["material"]]["name"], T=acc(p["indices"]).reshape(-1, 3).astype(int), **at))
    return out


def deform(p, M):
    m = np.einsum("nk,nkij->nij", p["WEIGHTS_0"], M[p["JOINTS_0"]])
    P = np.einsum("nij,nj->ni", m[:, :, :3], p["POSITION"]) + m[:, :, 3]
    N = np.einsum("nij,nj->ni", m[:, :, :3], p["NORMAL"])
    return P, N / np.linalg.norm(N, axis=1, keepdims=True)


# ------------------------------------------------------------------ checks

def check(body):
    """Deepest unwanted penetration (mm) between rigid pieces in every pose, and facing."""
    from mathutils.bvhtree import BVHTree
    b = shaped(body)
    ps = load(f"{OUT}/suit_dray_{body}.glb")
    bad = 0
    J = b.joints
    # facing: the visor, screen and boot toes must be on the -Z side
    c = {k: np.concatenate([p["POSITION"] for p in ps if p["mesh"] == k]).mean(0) for k in ("visor", "helmet", "pack")}
    boots = np.concatenate([p["POSITION"] for p in ps if p["mesh"] == "boots"])
    face = c["visor"][2] < c["helmet"][2] - .05 and c["pack"][2] > .05 and boots[:, 2].min() < J["foot_l"][2] - .15 and -.0251 < boots[:, 1].min() < 0
    bad += not face
    print(f"{body}: faces -Z {'ok' if face else 'FAIL'}; sole {boots[:, 1].min() * 1000:.0f} mm")
    names = mh.joint_order()

    def piece(mesh, bone=None, P=None):
        """Rigid sub-piece: the triangles of a mesh whose main bone is `bone`."""
        out = []
        for p, q in zip(ps, P):
            if p["mesh"] != mesh:
                continue
            main = p["JOINTS_0"][np.arange(len(q)), p["WEIGHTS_0"].argmax(1)]
            t = p["T"]
            if bone:
                t = t[np.isin(main[t], [names.index(x) for x in bone]).all(1)]
            if mesh == "helmet":        # the neck gasket is meant to flex
                t = t[(p["WEIGHTS_0"].max(1)[t] > .999).all(1)]
            out.append((q, t))
        V = np.concatenate([q for q, _ in out])
        o = np.cumsum([0] + [len(q) for q, _ in out])
        return V, np.concatenate([t + k for (_, t), k in zip(out, o)])

    pairs = [("helmet", "ring", 4), ("helmet", "yoke", 4), ("helmet", "pack", 2), ("helmet", "cap", 2), ("helmet", "chest", 2), ("cap", "chest", 12), ("cap", "pack", 12), ("cap", "ring", 8),
             ("fore", "chest", 25), ("glove", "chest", 25), ("boot", "shin", 6), ("thigh", "shin", 22), ("glove", "fore", 6), ("boot", "thigh", 15), ("face", "helmet", 0)]
    # thigh/shin allows for the soft straps pressing together behind a fully bent knee
    print("  pose      " + "".join(f"{a[:5]}/{c_[:5]:<6}" for a, c_, _ in pairs))
    for nm in POSES:
        M = skin_matrices(nm, J)
        P = [deform(p, M)[0] for p in ps]
        S = dict(helmet=("helmet", ["head"]), ring=("ring_neck", ["spine_03"]), yoke=("ring_neck", ["spine_03", "clavicle_l", "clavicle_r"]), pack=("pack", ["spine_03"]), cap=("plates", ["upperarm_l"]), chest=("plates", ["spine_03"]),
                 fore=("plates", ["lowerarm_l"]), glove=("gloves", [n for n in names if n.endswith("_l")]), boot=("boots", ["calf_l", "foot_l", "ball_l"]), shin=("plates", ["calf_l"]), thigh=("plates", ["thigh_l"]))
        G = {k: piece(m, bone, P) for k, (m, bone) in S.items()}
        row = []
        for a, c_, lim in pairs:
            if a == "face":
                v = b.verts[:13380]
                m = np.einsum("nj,jkl->nkl", b.weights[:13380], M)
                v = np.einsum("nij,nj->ni", m[:, :, :3], v) + m[:, :, 3]
                hm = M[names.index("head")]
                hc = json.load(open(f"{OUT}/suits.json"))["dray_starter"]["bodies"][body]
                ctr = hm[:, :3] @ (J["head"] + np.array(hc["helmet_centre_from_head_joint"])) + hm[:, 3]
                sel = b.weights[:13380, names.index("head")] > .9
                depth = max(0, np.linalg.norm(v[sel] - ctr, axis=1).max() - hc["helmet_inside_radius"]) * 1000
            elif a == "helmet":     # the shell is a sphere cut off at its base ring
                hc = json.load(open(f"{OUT}/suits.json"))["dray_starter"]["bodies"][body]
                hm = M[names.index("head")]
                v = G[c_][0][np.unique(G[c_][1])]
                if c_ in ("ring", "yoke"):      # the soft liner inside the ring belongs under the helmet
                    g, sm = worn_ring(b, body), M[names.index("spine_03")]
                    q = ((v - sm[:, 3]) @ sm[:, :3] - g["c"]) @ g["R"]
                    v = v[np.hypot(q[:, 0], q[:, 2]) > g["r"] - .002]
                q = (v - hm[:, 3]) @ hm[:, :3] - (J["head"] + np.array(hc["helmet_centre_from_head_joint"]))
                Rh = hc["helmet_inside_radius"] + .0155
                depth = 1000 * max(0, np.minimum(Rh - np.linalg.norm(q, axis=1), q[:, 1] + Rh * .715).max())
            else:
                depth = overlap(G[a], G[c_])
            lim = max(lim, SQUEEZE.get(nm, 0))
            row.append(f"{depth:5.0f}{'!' if depth > lim else ' ':<7}")
            bad += depth > lim
        print(f"  {nm:<10}" + "".join(row))
    return bad


def overlap(A, B):
    """Depth in mm: how far vertices of either piece sit behind the other's outer surface, near where they cross."""
    from mathutils.bvhtree import BVHTree
    ta, tb = (BVHTree.FromPolygons(v.tolist(), t.tolist()) for v, t in (A, B))
    hit = ta.overlap(tb)
    if not hit:
        return 0.
    worst = 0.
    for (V, T), tree, k in ((A, tb, 0), (B, ta, 1)):
        vi = np.unique(T[np.unique([h[k] for h in hit])])
        for i in vi:
            p, n, _, d = tree.find_nearest(V[i].tolist())
            if p is not None and (np.array(V[i]) - np.array(p)) @ np.array(n) < 0:
                worst = max(worst, d)
    return worst * 1000


# ------------------------------------------------------------------ renders

def render(shots, body, lod=0, samples=40):
    """shots: list of (file, pose, camera yaw, height, target, width in metres, (w, h), helmet on)."""
    import bpy
    b = shaped(body)
    ps = load(f"{OUT}/suit_dray_{body}{'' if lod == 0 else f'_lod{lod}'}.glb")
    to = lambda p: np.stack([p[:, 0], -p[:, 2], p[:, 1]], 1)
    for f, ps_name, yaw, pitch, at, width, res, hel in shots:
        bpy.ops.wm.read_factory_settings(use_empty=True)
        sc = bpy.context.scene
        sc.render.engine = "CYCLES"
        sc.cycles.samples, sc.cycles.use_denoising = samples, True
        sc.view_settings.view_transform = "AgX"
        sc.view_settings.look = "AgX - Medium High Contrast"
        w = bpy.data.worlds.new("w"); sc.world = w; w.use_nodes = True
        nt = w.node_tree
        bg = nt.nodes["Background"]; bg.inputs[1].default_value = 1.0
        # soft studio sky: bright above, dark floor
        tc, sep, rp = nt.nodes.new("ShaderNodeTexCoord"), nt.nodes.new("ShaderNodeSeparateXYZ"), nt.nodes.new("ShaderNodeValToRGB")
        nt.links.new(tc.outputs["Generated"], sep.inputs[0]); nt.links.new(sep.outputs[2], rp.inputs[0]); nt.links.new(rp.outputs[0], bg.inputs[0])
        e = rp.color_ramp.elements
        e[0].color, e[1].color, e[1].position = (.10, .095, .09, 1), (.62, .68, .78, 1), .6
        img = {k: bpy.data.images.load(f"{OUT}/tex/suit_{k}") for k in ("color.jpg", "normal.jpg", "orm.jpg")}
        for k in ("normal.jpg", "orm.jpg"):
            img[k].colorspace_settings.name = "Non-Color"
        mats = {}
        for name in ("suit", "suit_cloth", "suit_screen", "suit_visor", "skin"):
            m = bpy.data.materials.new(name); m.use_nodes = True
            n, l = m.node_tree.nodes, m.node_tree.links
            s = n["Principled BSDF"]
            if name == "skin":
                s.inputs["Base Color"].default_value = (.36, .22, .16, 1); s.inputs["Roughness"].default_value = .55
            elif name == "suit_visor":
                s.inputs["Base Color"].default_value = (.028, .032, .038, 1); s.inputs["Roughness"].default_value = .04; s.inputs["Alpha"].default_value = .62
            else:
                t = {k: n.new("ShaderNodeTexImage") for k in img}
                for k in t:
                    t[k].image = img[k]
                sp, mul, nm = n.new("ShaderNodeSeparateColor"), n.new("ShaderNodeMix"), n.new("ShaderNodeNormalMap")
                mul.data_type, mul.blend_type = "RGBA", "MULTIPLY"; mul.inputs[0].default_value = .6
                l.new(t["orm.jpg"].outputs[0], sp.inputs[0])
                l.new(t["color.jpg"].outputs[0], mul.inputs[6]); l.new(sp.outputs[0], mul.inputs[7]); l.new(mul.outputs[2], s.inputs["Base Color"])
                l.new(sp.outputs[1], s.inputs["Roughness"]); l.new(sp.outputs[2], s.inputs["Metallic"])
                l.new(t["normal.jpg"].outputs[0], nm.inputs["Color"]); l.new(nm.outputs[0], s.inputs["Normal"])
                if name == "suit_screen":
                    l.new(t["color.jpg"].outputs[0], s.inputs["Emission Color"]); s.inputs["Emission Strength"].default_value = .55
            mats[name] = m
        J = b.joints
        M = skin_matrices(ps_name, J)

        def put(P, N, T, uv, mat):
            m = bpy.data.meshes.new("m")
            m.from_pydata(to(P).tolist(), [], T.tolist())
            if uv is not None:
                m.uv_layers.new(name="uv").data.foreach_set("uv", (uv[T.ravel()] * [1, -1] + [0, 1]).astype(np.float32).ravel())
            m.shade_smooth()
            m.normals_split_custom_set_from_vertices(to(N).tolist())
            m.materials.append(mats[mat])
            o = bpy.data.objects.new("m", m); bpy.context.collection.objects.link(o)
        low = 0
        for p in ps:
            if not hel and p["mesh"] in ("helmet", "visor"):
                continue
            P, N = deform(p, M)
            low = min(low, P[:, 1].min())
            put(P, N, p["T"], p["TEXCOORD_0"], p["mat"])
        F = b.faces[..., 0]
        F = F[(b.verts[F].mean(1)[:, 1] > J["neck_01"][1] - .03) & (np.abs(b.verts[F].mean(1)[:, 0]) < .13)]
        m = np.einsum("nj,jkl->nkl", b.weights[:13380], M)
        v = np.einsum("nij,nj->ni", m[:, :, :3], b.verts[:13380]) + m[:, :, 3]
        u, inv = np.unique(F, return_inverse=True)
        F = inv.reshape(F.shape); v = v[u]
        vn = np.zeros_like(v)
        fn = np.cross(v[F[:, 2]] - v[F[:, 0]], v[F[:, 3]] - v[F[:, 1]])
        for k in range(4):
            np.add.at(vn, F[:, k], fn)
        put(v, vn / np.linalg.norm(vn, axis=1, keepdims=True), F, None, "skin")
        for en, rot_, ang, colr in ((3.0, (52, 12, 158), .05, (1, .95, .88)), (1.1, (70, 0, -50), .4, (.75, .85, 1))):
            l = bpy.data.lights.new("l", "SUN"); l.energy, l.angle, l.color = en, ang, colr
            o = bpy.data.objects.new("l", l); o.rotation_euler = np.radians(rot_); bpy.context.collection.objects.link(o)
        fl = bpy.data.meshes.new("f"); fl.from_pydata([(-9, -9, low), (9, -9, low), (9, 9, low), (-9, 9, low)], [], [(0, 1, 2, 3)])
        fm = bpy.data.materials.new("f"); fm.use_nodes = True; fm.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (.16, .16, .165, 1); fl.materials.append(fm)
        bpy.context.collection.objects.link(bpy.data.objects.new("f", fl))
        at = at(J, M) if callable(at) else np.asarray(at)
        c = bpy.data.cameras.new("c"); c.lens = 70; c.clip_start = .01
        dist = width * c.lens / 36 * max(1, res[1] / res[0]) / max(1, res[1] / res[0])
        dist = width * c.lens / c.sensor_width * (1 if res[0] >= res[1] else res[0] / res[1]) * (1 if res[0] >= res[1] else res[1] / res[0])
        a, q = np.radians(yaw), np.radians(pitch)
        o = bpy.data.objects.new("c", c)
        o.location = to((at + dist * np.array([np.sin(a) * np.cos(q), np.sin(q), -np.cos(a) * np.cos(q)]))[None])[0]
        o.rotation_euler = (np.pi / 2 - q, 0, np.pi - a)
        bpy.context.collection.objects.link(o); sc.camera = o
        sc.render.resolution_x, sc.render.resolution_y = res
        sc.render.filepath = f"{DST}/{f}.png"
        bpy.ops.render.render(write_still=True)


def sheet(files, out, cols):
    from PIL import Image
    im = [Image.open(f"{DST}/{f}.png").convert("RGB") for f in files]
    w, h = im[0].size
    S = Image.new("RGB", (w * cols, h * -(-len(im) // cols)))
    for i, x in enumerate(im):
        S.paste(x, (i % cols * w, i // cols * h))
    S.save(f"{DST}/{out}.png")


def shots(body):
    J = shaped(body).joints
    H = J["head"][1] + .19
    mid, T = [0, H / 2, 0], (620, 1040)
    hand = lambda J, M: M[mh.joint_order().index("hand_l")][:, :3] @ (J["middle_01_l"]) + M[mh.joint_order().index("hand_l")][:, 3]
    W = H * 1.12
    full = [(f"{body}_{n}", "down", y, 4, mid, W, T, h) for n, y, h in (("front", 0, 1), ("side", -90, 1), ("back", 180, 1), ("three", -35, 1), ("bare", 30, 0))]
    close = [(f"{body}_helmet", "down", -28, 4, [0, J["head"][1] - .03, 0], .62, (900, 900), 1), (f"{body}_chest", "down", -14, 4, [0, J["spine_03"][1] + .13, 0], .62, (900, 900), 0), (f"{body}_groin", "rest", 12, 0, [0, J["thigh_l"][1] - .06, 0], .62, (900, 900), 1), (f"{body}_reach", "overhead", -25, 8, [0, J["neck_01"][1] + .02, 0], .72, (900, 900), 1),
             (f"{body}_glove", "elbow", -60, 38, hand, .36, (900, 900), 1), (f"{body}_palm", "rest", 25, -12, hand, .36, (900, 900), 1),
             (f"{body}_boot", "down", -50, 14, [0, .17, -.03], .62, (900, 900), 1), (f"{body}_pack", "down", 155, 12, [0, J["spine_03"][1] + .05, .1], .72, (900, 900), 1),
             (f"{body}_knee", "down", -30, 0, [0, J["calf_l"][1] + .08, 0], .62, (900, 900), 1)]
    posed = [(f"{body}_p_{n}", n, y, 5, [0, (H * .52 if n == "crouch" else H / 2) + (.12 if n == "overhead" else 0), 0], W * (1.22 if n == "overhead" else 1), T, n not in ("turn_",)) for n, y in
             (("forward", -50), ("elbow", -40), ("knee", -60), ("crouch", -55), ("overhead", -30), ("seated", -60), ("turn", -20), ("nod", -70), ("back", -70))]
    return full, close, posed


if __name__ == "__main__":
    import bpy  # noqa: loads mathutils
    os.makedirs(DST, exist_ok=True)
    a = sys.argv[1:]
    bodies = [x for x in a if x.startswith("body_")] or ["body_m", "body_f", "body_m2", "body_f2"]
    if "--check" in a:
        sys.exit(1 if sum(check(b) for b in bodies) else 0)
    only = a[a.index("--views") + 1].split(",") if "--views" in a else None
    for b in bodies:
        for tag, group, cols in zip(("full", "close", "poses"), shots(b), (5, 4, 5)):
            g = [s for s in group if not only or tag in only or s[0].split(b + "_")[1] in only]
            if g:
                render(g, b)
                sheet([s[0] for s in g], f"{b}__{tag}", min(cols, len(g)))
