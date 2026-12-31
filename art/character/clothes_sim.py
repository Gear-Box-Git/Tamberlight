"""The cut of the work coverall and the folds it falls into. Used by clothes.py."""
import hashlib, os
import numpy as np

import suits as S
from suits import bvh, laplacian, normals, seg_t, smooth, taubin, unit


class Cloth(S.Cloth):
    def cage(self, b):
        """The coverall before it hangs: roomy, and bridging hollows that a body has and a garment has not."""
        P = b.verts[self.src]
        L = laplacian(self.Q0, len(P))
        P = taubin(P, L, 4)
        J, k = b.joints, S.scale(b)
        y, y0 = P[:, 1].copy(), J["thigh_l"][1]
        W = b.weights[self.src]
        arms = sum(W[:, S.JI[n + s]] for n in ("upperarm", "lowerarm", "hand") for s in ("_l", "_r"))
        for _ in range(3):
            arms = L @ arms
        arm = arms > .5
        t = np.stack([seg_t(P, J["lowerarm_" + s], J["hand_" + s]) for s in "lr"]).max(0)
        up = np.stack([seg_t(P, J["upperarm_" + s], J["lowerarm_" + s]) for s in "lr"]).max(0)
        # Hollows fill: between the buttocks, under the chest, the small of the back, behind the knee.
        fill = (1 - arms) * smooth(y, .20 * k, .32 * k) * (1 - smooth(y, J["upperarm_l"][1] - .07 * k, J["upperarm_l"][1]))
        between = np.exp(-((y - y0 + .10 * k) / .09) ** 2) * (np.abs(P[:, 0]) < .05) * (P[:, 2] < J["thigh_l"][2] + .02)
        fill = fill * (1 - .8 * between)
        for _ in range(45):
            N = normals(P, self.Q0)
            d = L @ P - P
            P = P + fill[:, None] * N * np.maximum((d * N).sum(1), 0)[:, None] * .9
        N = normals(P, self.Q0)
        N = unit(N + .5 * (L @ N))
        leg = smooth(-y, -(y0 - .02 * k), -(y0 - .12 * k)) * (1 - arms)
        off = .017 + .015 * leg + .005 * arms
        seat = smooth(P[:, 2], J["thigh_l"][2], J["thigh_l"][2] + .06) * np.exp(-((y - y0 + .01) / .11) ** 2) * (1 - arms)
        off += .006 * seat
        belt = J["spine_01"][1] + .035
        off += .009 * np.exp(-((y - belt - .075 * k) / .045) ** 2) * (1 - arms)        # blouses over the belt
        off -= .006 * np.exp(-((y - belt) / .02) ** 2) * (1 - arms)
        off += .007 * np.exp(-((y - .315 * k) / .035) ** 2) * leg                      # and over the boots
        off -= .014 * smooth(t, .5, .88) * arms
        off -= .006 * smooth(y, J["neck_01"][1] - .10 * k, J["neck_01"][1] - .03 * k) * (1 - arms)
        P = P + N * off[:, None] * k
        # The crotch hangs a little; the legs stay on their own sides.
        P[:, 1] -= .016 * k * crotch(P, J)
        low = (y < y0 - .115 * k) & ~arm
        s = np.sign(P[:, 0])
        P[low, 0] = s[low] * np.maximum(np.abs(P[low, 0]), .007)
        free = 1 - smooth(up, .85, 1.) * (np.abs(P[:, 0]) > .2)
        for _ in range(3):
            P = P + .4 * (L @ P - P) * free[:, None]
        return (P + P[self.mirror0] * [-1, 1, 1]) / 2


def crotch(P, J):
    """1 where the legs meet, fading out."""
    y = J["thigh_l"][1]
    return smooth(-np.abs(P[:, 0]), -.11, -.04) * smooth(-np.abs(P[:, 1] - y + .06), -.13, -.05)


def sim(cl, b, neck, frames=50):
    """Hangs the grown coverall on body_m. Returns level-2 positions before and after."""
    import bpy
    Q, _, M = cl.levels[1]
    P = M @ cl.cage(b)
    key = hashlib.md5(P.tobytes() + open(__file__).read().split("def sim(")[1].encode()).hexdigest()[:12]
    f = f"{S.CACHE}/work_{key}.npy"
    if os.path.exists(f):
        return P, np.load(f)
    S.log("hanging the coverall,", len(P), "verts")
    os.makedirs(S.CACHE, exist_ok=True)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    B = lambda p: np.stack([p[:, 0], -p[:, 2], p[:, 1]], 1)
    inner = b.verts[cl.src]
    inner = taubin(inner, laplacian(cl.Q0, len(inner)), 4)
    inner = M @ (inner + normals(inner, cl.Q0) * .003)

    def obj(name, p):
        m = bpy.data.meshes.new(name)
        m.from_pydata(B(p).tolist(), [], Q.tolist())
        o = bpy.data.objects.new(name, m)
        bpy.context.collection.objects.link(o)
        return o

    col = obj("body", inner)
    col.modifiers.new("c", "COLLISION")
    col.collision.thickness_outer = .003
    col.collision.cloth_friction = 14
    o = obj("suit", P)
    J = b.joints
    pin, grow = np.zeros(len(P)), np.full(len(P), .22)
    torso = np.abs(P[:, 0]) < .24
    rel = (P - neck["c"]) @ neck["R"]
    pin = np.maximum(pin, 1 - smooth(np.hypot(rel[:, 0], rel[:, 2]) + 9 * (rel[:, 1] < -.06), neck["r"] + .02, neck["r"] + .06))
    grow = .22 - .08 * smooth(P[:, 1], J["spine_03"][1], J["spine_03"][1] + .15)
    for s in "lr":
        t = seg_t(P, J["lowerarm_" + s], J["hand_" + s])
        side = (P[:, 0] * (-1 if s == "l" else 1) > .2) & (P[:, 1] > 1.02)
        pin = np.maximum(pin, smooth(t, .80, .86) * side)
        tu, tl = seg_t(P, J["upperarm_" + s], J["lowerarm_" + s]), seg_t(P, J["thigh_" + s], J["calf_" + s])
        g = np.maximum(np.exp(-((tu - 1.02) / .22) ** 2) * (t < .15), np.exp(-((t - .05) / .30) ** 2) * (t > .0))
        g = np.maximum(g, .9 * np.exp(-((t - .70) / .10) ** 2))                      # bunched above the cuff
        g = np.maximum(g, .5 * np.exp(-((tu - .30) / .15) ** 2))
        grow = np.maximum(grow, g * side)
        on = (P[:, 1] < J["thigh_l"][1]) & (P[:, 0] * (-1 if s == "l" else 1) > 0) & ~(np.abs(P[:, 0]) > .33)
        tc = seg_t(P, J["calf_" + s], J["foot_" + s])
        g = np.maximum(np.exp(-((tl - 1.) / .17) ** 2) * (tc < .1), .95 * np.exp(-((tc - .05) / .17) ** 2) * (tc > 0))
        g = np.maximum(g, smooth(tc, .34, .56))                                       # stacked on the boot
        g = np.maximum(g, .45 * np.exp(-((tl - .22) / .14) ** 2))
        grow = np.maximum(grow, g * on * smooth(-P[:, 1], -J["thigh_l"][1], -J["thigh_l"][1] + .10))
    pin = np.maximum(pin, 1 - smooth(P[:, 1], .262, .278))
    y = J["spine_01"][1] + .035
    grow = np.maximum(grow, .42 * np.exp(-((P[:, 1] - y - .07) / .07) ** 2) * torso)
    grow = np.maximum(grow, .35 * np.exp(-((P[:, 1] - y + .06) / .06) ** 2) * torso)
    pin = np.maximum(pin, .9 * np.exp(-((P[:, 1] - y) / .016) ** 2) * torso)
    front = torso & (P[:, 2] < J["thigh_l"][2]) & (P[:, 1] > J["thigh_l"][1] - .06)
    pin = np.maximum(pin, .10 * np.exp(-(P[:, 0] / .02) ** 2) * front)                # the zip is stiff
    for name, w in (("pin", pin), ("grow", grow)):
        g = o.vertex_groups.new(name=name)
        for i in range(len(P)):
            if w[i] > .01:
                g.add([i], float(w[i]), "REPLACE")
    c = o.modifiers.new("cloth", "CLOTH")
    s = c.settings
    s.quality = 5
    s.mass = .35
    s.tension_stiffness = 22
    s.compression_stiffness = 14
    s.shear_stiffness = 7
    s.bending_stiffness = 1.6
    s.tension_damping = s.compression_damping = 12
    s.air_damping = 3
    s.vertex_group_mass = "pin"
    s.pin_stiffness = 3
    s.shrink_min, s.shrink_max = -.02, -.24
    s.vertex_group_shrink = "grow"
    s.use_pressure = True
    s.uniform_pressure_force = .25
    c.collision_settings.distance_min = .003
    c.collision_settings.collision_quality = 2
    c.collision_settings.use_self_collision = False
    c.point_cache.frame_end = frames
    sc = bpy.context.scene
    for fr in range(1, frames + 1):
        sc.frame_set(fr)
    ev = o.evaluated_get(bpy.context.evaluated_depsgraph_get())
    q = np.empty(len(P) * 3, np.float32)
    ev.data.vertices.foreach_get("co", q)
    q = q.reshape(-1, 3)
    q = np.stack([q[:, 0], q[:, 2], -q[:, 1]], 1).astype(float)
    S.log("hung, mean move mm", 1000 * np.linalg.norm(q - P, axis=1).mean())
    np.save(f, q)
    return P, q
