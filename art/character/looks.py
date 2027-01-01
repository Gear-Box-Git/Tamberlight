"""Builds what the character creator mixes: client/assets/character/looks/.

    TL_CHAR_SRC=/tmp/src python art/character/looks.py [name ...]

For each body: `<body>_face.glb`, its head, brows and lashes again with a blend shape for each other head and each slider
(the fields of `Heads` and `Shape` in crates/tl-core/src/look.rs); `<body>_hair_<style>.glb` and `<body>_<beard>.glb`;
the skin in three tones; and pictures with a mask in each of red, green and blue: stubble and the two hairlines
(`hairs`), lips, lids and lash line (`paint`), blush, freckles and brows (`marks`) and the three scars (`scars`).
client/character/person_look.gd puts them on a PersonRig. What people see of others, body_*.glb, is not touched.
"""
import os
import sys

import numpy as np
import scipy.ndimage as ndi
from scipy.spatial import cKDTree

import body
import extras
import groom
import mh
from body import jpg, normal_map, png, smooth, triangulate, unit, vertex_normals
from groom import join
from people import PEOPLE, Body, base, both, shaped, targets

OUT = f"{body.OUT}/looks"


def lr(name, w, folder=None):
    return both(f"{folder or name.split('-')[0] + 's'}/{name}", w)


# Each works from -1 to 1. Up, out, bigger and heavier are more.
SHAPES = {
    "nose": {"nose/nose-scale-horiz-incr": 0.25, "nose/nose-scale-vert-incr": 0.6, "nose/nose-scale-depth-incr": 0.8},
    "nose_wide": {"nose/nose-width3-incr": 0.7, "nose/nose-nostrils-width-incr": 0.6, "nose/nose-scale-horiz-incr": 0.5},
    "nose_tip": {"nose/nose-point-up": 0.8, "nose/nose-base-up": 0.5},
    "hook": {"nose/nose-hump-incr": 1.0, "nose/nose-curve-convex": 0.3},
    "bridge": {"nose/nose-width1-incr": 0.9, "nose/nose-width2-incr": 0.8},
    "chin": {"chin/chin-prominent-incr": 0.9, "chin/chin-height-incr": 0.5},
    "chin_wide": {"chin/chin-width-incr": 0.9},
    "jaw": {"chin/chin-bones-incr": 1.0, "chin/chin-width-incr": 0.35},
    "cheeks": {**lr("cheek-volume-incr", 0.8, "cheek"), **lr("cheek-inner-incr", 0.8, "cheek")},
    "cheekbones": lr("cheek-bones-incr", 1.0, "cheek"),
    "mouth": {"mouth/mouth-scale-horiz-incr": 0.9},
    "mouth_high": {"mouth/mouth-trans-up": 0.7},
    "lips": {"mouth/mouth-upperlip-volume-incr": 0.7, "mouth/mouth-lowerlip-volume-incr": 0.7,
             "mouth/mouth-upperlip-height-incr": 0.4, "mouth/mouth-lowerlip-height-incr": 0.4},
    "smile": {"mouth/mouth-angles-up": 0.9},
    "brow": {"eyebrows/eyebrows-trans-up": 0.8},
    "eye_open": {**lr("eye-height1-incr", 0.4), **lr("eye-height2-incr", 0.5), **lr("eye-height3-incr", 0.4)},
    "eye_slant": {**lr("eye-corner2-up", 0.8), **lr("eye-corner1-down", 0.4)},
    "eye_fold": {**lr("eye-epicanthus-in", 0.9), **lr("eye-eyefold-down", 0.5)},
    "ears": {**lr("ear-wing-incr", 0.6), **lr("ear-scale-incr", 0.5)},
    "face_long": {"chin/chin-jaw-drop-incr": 0.7, "chin/chin-height-incr": 0.5},
    "old": {"head/head-age-incr": 0.8, "mouth/mouth-laugh-lines-in": 0.6, "mouth/mouth-angles-down": 0.4, **lr("eye-bag-incr", 0.5)},
}
AT_EYES = ("brow", "eye_open", "eye_slant", "eye_fold")

# Other people's heads, in the order of the alphabet. What they are is in the words of people.py.
HEADS = {
    "ada": dict(gender="female", age=30, race=dict(african=1), face={"head/head-oval": 0.5, "nose/nose-width3-incr": 0.2}),
    "bela": dict(gender="male", age=58, race=dict(caucasian=1), face={"head/head-square": 0.6, "nose/nose-hump-incr": 0.5, "chin/chin-width-incr": 0.5}),
    "chen": dict(gender="male", age=30, race=dict(asian=1), face={"head/head-round": 0.3, "chin/chin-width-incr": 0.2}),
    "dov": dict(gender="male", age=26, race=dict(caucasian=0.6, asian=0.4), face={"head/head-invertedtriangular": 0.6, "nose/nose-scale-vert-incr": 0.4}),
    "emil": dict(gender="male", age=40, race=dict(caucasian=1), face={"head/head-rectangular": 0.7, "chin/chin-prominent-incr": 0.4, "nose/nose-scale-depth-incr": 0.3}),
    "femi": dict(gender="male", age=32, race=dict(african=1), face={"head/head-rectangular": 0.3, **lr("cheek-bones-incr", 0.4, "cheek")}),
    "goro": dict(gender="male", age=66, race=dict(asian=1), face={"head/head-square": 0.3, "head/head-age-incr": 0.5}),
    "hana": dict(gender="female", age=27, race=dict(asian=0.7, caucasian=0.3), face={"head/head-round": 0.4, "mouth/mouth-scale-horiz-decr": 0.2}),
}

# Deep, middle and fair. The last one is the one whose lips are found most surely: the masks come from it.
SKINS = {
    "deep": dict(race="african", skin_mul=(1.12, 1.20, 1.25)),
    "mid": dict(race="asian", skin_mul=(0.93, 0.90, 0.85)),
    "fair": dict(race="caucasian", skin_mul=(1.0, 0.985, 0.98)),
}
BEARDS = {"beard_full": "full", "beard_short": "short", "moustache": "moustache"}


class Moves:
    """Where every point of a body's skin goes for each head and slider."""

    def __init__(self, name, s, eyes, ear, line):
        """`ear` marks the ears of the whole skin and `line` is how far inside the hairline each point is."""
        self.pos = pos = s.verts[:13380]
        tris = triangulate(s.faces[..., 0])
        was = vertex_normals(pos, tris)
        self.eyes = eyes
        hold = smooth(body.collar(s, pos), 0.0, 0.03) * smooth(-line, -0.002, 0.016)     # neck ring and scalp stay
        centres = [c for c, _ in eyes]
        off = np.min([np.linalg.norm(pos - c, axis=1) for c in centres], 0)
        away = smooth(off, 0.020, 0.034) * smooth(-pos[:, 1], -centres[0][1] - 0.022, -centres[0][1] - 0.004)
        no_ear = 1 - ear
        self.shape = {}
        for h, who in HEADS.items():
            self.shape["head_" + h] = self.head(name, s, who) * (hold * no_ear)[:, None]
        for k, mix in SHAPES.items():
            move = np.zeros_like(pos)
            for target, w in mix.items():
                i, d = mh.load_target(target)
                np.add.at(move, i[i < 13380], mh.to_game(d[i < 13380]) * w)
            if k == "ears":
                move *= smooth(ear, 0, 0.6)[:, None]
            elif k in AT_EYES:
                move *= hold[:, None]
            else:
                move *= (hold * away * no_ear)[:, None]
            self.shape[k] = move
        for k in self.shape:
            self.shape[k] = self.clear(self.shape[k])
        self.turn = {k: vertex_normals(pos + d, tris) - was for k, d in self.shape.items()}

    def head(self, name, s, who):
        """The way from this head to another, with the skull and the eyes laid over each other."""
        p = {"muscle": 0.5, "weight": 0.5, **who}
        other = Body(mh.to_game(mh.shape(base()[0], targets(p))), *s[1:])
        a = [body.eye_shape(s, sd)[0] for sd in "lr"]
        b = [body.eye_shape(other, sd)[0] for sd in "lr"]
        here, there = s.verts[:13380], other.verts[:13380]
        skull = (here[:, 1] > np.mean(a, 0)[1] + 0.02)
        ma, mb = np.mean(a, 0), np.mean(b, 0)
        size = np.sqrt(((here[skull] - ma) ** 2).sum() / ((there[skull] - mb) ** 2).sum())
        u, _, vt = np.linalg.svd(((there[skull] - mb) * size).T @ (here[skull] - ma))
        turn = (vt.T @ np.diag([1, 1, np.sign(np.linalg.det(vt.T @ u.T))]) @ u.T)
        fit = lambda q: (q - mb) * size @ turn.T + ma
        move = fit(there) - here
        # Eyes stay where the eyeballs are. Only the shape of the lids changes.
        for ca, cb in zip(a, b):
            near = smooth(-np.linalg.norm(here - ca, axis=1), -0.045, -0.018)
            move -= near[:, None] * (fit(cb[None])[0] - ca)
        return move

    def clear(self, move):
        """Keeps lids off the eyeball, whichever way a slider goes."""
        move = move.copy()
        for c, r in self.eyes:
            k = np.flatnonzero((np.linalg.norm(self.pos - c, axis=1) < 0.030) & (self.pos[:, 2] < c[2]))
            was = np.linalg.norm((self.pos[k] - c) / r, axis=1)
            for sg in (1, -1):
                q = self.pos[k] + sg * move[k] - c
                far = np.linalg.norm(q / r, axis=1)
                least = np.minimum(was, 1.045)
                short = far < least
                q[short] *= (least / far)[short, None]
                move[k] = sg * (q + c - self.pos[k])
        return move

    def give(self, m, strand=0, only=None, turn=True):
        """Adds the shapes to a mesh. `strand`: points in one hair, which all go with its root. `only`: leaves out shapes that
        move nothing by this much."""
        at = m["pos"]
        if strand:
            at = at.reshape(-1, strand, 3)[:, :2].mean(1).repeat(strand, 0)
        d, k = cKDTree(self.pos).query(at, 4)
        w = 1 / np.maximum(d, 1e-6) ** 3
        w = (w / w.sum(1, keepdims=True))[..., None]
        take = lambda v: (v[k] * w).sum(1)
        for n, move in self.shape.items():
            go = take(move)
            if only is None or np.abs(go).max() > only:
                m.setdefault("shapes", {})[n] = np.round(go, 6), np.round(take(self.turn[n]), 4) if turn else None
        return m


def scars(layers, sc, eye):
    """Three old wounds, as how deep each is: through a brow and on below the eye, across a cheek, and over the lip."""
    pos, zone, mouth = layers["pos"], layers["zone"], layers["mouth"]
    x = -abs(eye[0][0][0])
    y = eye[0][0][1]
    lines = [
        [[(x - 0.001, y + 0.046), (x - 0.006, y + 0.030), (x - 0.008, y + 0.017)], [(x - 0.010, y - 0.016), (x - 0.013, y - 0.027), (x - 0.012, y - 0.036)]],
        [[(-x + 0.026, y - 0.022), (-x + 0.014, y - 0.036), (-x + 0.004, y - 0.048), (-x - 0.004, y - 0.055)]],
        [[(0.0105, mouth[1] + 0.021), (0.0125, mouth[1] + 0.010), (0.0115, mouth[1] - 0.001), (0.0135, mouth[1] - 0.013)]],
    ]
    out, rng = [], np.random.default_rng(3)
    # Laid on the points of the picture, which are close together. Those of the head are not, and made a string of beads.
    front = pos[zone][pos[zone][:, 2] < eye[0][0][2] + 0.035]
    tree = cKDTree(front[:, :2])
    for runs in lines:
        v = np.zeros(pos.shape[:2], np.float32)
        for run in runs:
            run = np.array(run)
            d = np.r_[0, np.cumsum(np.linalg.norm(np.diff(run, axis=0), axis=1))]
            t = np.linspace(0, d[-1], 160)
            p = np.stack([np.interp(t, d, c) for c in run.T], 1)
            p[:, 0] += 0.0008 * ndi.gaussian_filter1d(rng.standard_normal(160), 12) * 3
            at = front[tree.query(p)[1]]
            far, i = cKDTree(at).query(pos[zone], distance_upper_bound=0.006, workers=-1)
            i = np.minimum(i, 159)
            u = t[i] / d[-1]
            wide = (0.0017 + 0.0006 * np.sin(u * 7 + 1)) * smooth(np.minimum(u, 1 - u), -0.03, 0.3)
            one = np.zeros_like(v)
            one[zone] = np.where(np.isfinite(far), np.exp(-(far / np.maximum(wide, 1e-5)) ** 2), 0)
            v = np.maximum(v, one)
        out.append(v)
    return out


def write(path, data):
    with open(path, "wb") as f:
        f.write(data)


def build(name):
    p, s = PEOPLE[name], shaped(name)
    head, hands = body.kept_skin(s)
    body.tuck(s, head)
    eyes = [body.eye_shape(s, sd) for sd in "lr"]
    lids = [groom.lid_line(head, *e) for e in eyes]
    balls = [body.eyeball(s, sd) for sd in "lr"]
    sc, _, brow, brows = body.grow(name, s, head)
    eye = np.mean([c for c, _ in eyes], 0)
    crops = {k: groom.Scalp(head, sc.ear, eye, k, 0, seed=5) for k in ("short", "ponytail", "bun")}

    # Skin.
    g_word, layers = p["gender"], {"crops": {k: crops[k] for k in ("short", "ponytail")}}
    laid = [m["uv"] for m in (head, hands)]      # skin_maps lays these out anew, and must start from the same each time
    for tone, t in SKINS.items():
        head["uv"], hands["uv"] = laid
        who = dict(skin=f"{'middleage' if p['age'] > 30 else 'young'}_{t['race']}_{g_word}", aged=min(p.get("aged", 0.5), 0.35), skin_mul=t["skin_mul"],
                   freckles=0.12, grey=0)
        maps = body.skin_maps(name, s, head, hands, sc, eyes, lids, balls, brow, who, layers)
        write(f"{OUT}/{name}_skin_{tone}.jpg", jpg(maps["head"][0], 2048, 90))
        write(f"{OUT}/{name}_hands_{tone}.jpg", jpg(maps["hands"][0], 1024, 88))
    sheet = lambda *v: np.stack(v, -1)
    write(f"{OUT}/{name}_hairs.jpg", jpg(sheet(layers["stubble"], layers["under"]["short"], layers["under"]["ponytail"]), 2048, 91))
    write(f"{OUT}/{name}_paint.jpg", jpg(sheet(layers["lips"], layers["shadow"], layers["liner"]), 1024, 91))
    write(f"{OUT}/{name}_marks.jpg", jpg(sheet(layers["blush"], layers["freckles"], layers["brows"]), 1024, 91))
    write(f"{OUT}/{name}_scars.jpg", jpg(sheet(*scars(layers, sc, eyes)), 1024, 91))

    # The face.
    whole = s.verts[:13380]
    near = cKDTree(head["pos"]).query(whole)
    ear = ndi_smooth(whole, np.where(near[0] < 0.002, sc.ear[near[1]], 0))
    line = np.minimum(crops["short"].depth(whole), crops["ponytail"].depth(whole))
    moves = Moves(name, s, eyes, ear, line)
    close = body.shut(s, eyes, lids)
    lashes, wet = groom.lashes(lids, eyes, s.names, np.random.default_rng(2)), groom.tears(lids, eyes, s.names)
    for lod in ("", "_lod1"):
        g = mh.Glb(s.joints)
        plain = g.material("plain", pbrMetallicRoughness=dict(metallicFactor=0.0))
        skin = dict(head) if not lod else body.decimate(head, body.LODS[lod]["skin_head"])
        skin.pop("shapes", None)
        if not lod:
            close(skin)
        g.mesh("skin_head", [{**moves.give(skin), "material": plain}])
        hair = dict(brows)
        g.mesh("brows", [{**moves.give(hair, 6), "material": plain}])
        if not lod:
            two = []
            for m, strand in ((dict(lashes), 8), (dict(wet), 0)):
                close(m, strand)
                two.append({**moves.give(m, strand), "material": plain})
            g.mesh("lashes", two)
        g.save(f"{OUT}/{name}_face{lod}.glb")

    # Hair and beards.
    jaw = extras.Jaw(s, sc, head, eye)
    skull = extras.Hull(sc, whole[np.linalg.norm(whole - sc.c, axis=1) < 0.135])
    low = jaw.mouth[1] - 0.020
    atlas, curl = groom.atlas(), groom.curl_picture(0.0)
    curl[0][..., :3] = (curl[0][..., :3] * 3.3).clip(0, 1)       # as light as the other hair, since the game dyes it
    for level, lod in enumerate(("", "_lod1", "_lod2")):
        full = level == 0

        def save(what, parts, curly=False):
            g = mh.Glb(s.joints)
            img, high = curl if curly else atlas
            k = (1, 0.5, 0.125)[level]
            size, more = max(int(img.shape[1] * k), 64), {}
            if k > 0.3:
                more["normalTexture"] = dict(index=g.texture(jpg(normal_map(ndi.gaussian_filter(high, 0.8), 2.6), size, 84), "image/jpeg"))
            t = g.texture(png(img, size, 128), "image/png")
            mat = g.material("hair", alphaMode="MASK", alphaCutoff=0.5 if curly else 0.4, doubleSided=True, **more, pbrMetallicRoughness=dict(
                baseColorTexture=dict(index=t), metallicFactor=0.0, roughnessFactor=0.7))
            for nm, m in parts.items():
                g.mesh(nm, [{**(join(m) if isinstance(m, list) else m), "material": mat}])
            path = f"{OUT}/{name}_{what}{lod}.glb"
            g.save(path)
            mh.externalise(path)

        short, tied = crops["short"], crops["ponytail"]
        for c in crops.values():
            c.rng = np.random.default_rng(9)
        under = groom.cap(short, s.names, 0.0003)              # no skin shows between the locks, and it thins out towards the hairline
        under["uv"] = np.array(groom.SOLID[:2]) + np.array(groom.SOLID[2:]) * 0.5 + (under["uv"] - under["uv"].mean(0)) * 0.1     # plain: its strands would run in rings
        under["color"][:, :3] = 0.55
        under["color"][:, 3] = smooth(short.depth(under["pos"]), 0.003, 0.019) * 0.98
        lay = lambda m: {**m, "pos": m["pos"] + m["normal"] * 0.0011}      # clear of what is beneath, also at the sides
        save("hair_short", {"hair_short": [lay(groom.short_hair(short, s.names)), under] if full else
                            [groom.short_hair(short, s.names, 420, 3, 2.1), groom.cap(short, s.names, 0.002)] if level == 1 else groom.cap(short, s.names, 0.006)})
        save("hair_crop", {"hair_crop": [lay(groom.short_hair(short, s.names, 3600, 3, 1.0, 0.34)), under] if full else groom.cap(short, s.names, 0.0015 * level)})
        curly = groom.Scalp(head, sc.ear, eye, "curls", 0, seed=5)
        save("hair_curls", {"hair_curls": groom.curls(curly, s.names, (8, 3, 1)[level])}, True)
        for style, back, few in (("tail", groom.tail, (26, 5)), ("bun", groom.bun, (34, 5))):
            c = crops["ponytail" if style == "tail" else "bun"]
            hair = ([groom.tied_hair(c, s.names)] if full else [groom.tied_hair(c, s.names, 130, 5, 2.1), groom.cap(c, s.names, 0.0015)] if level == 1
                    else [groom.cap(c, s.names, 0.003)])
            end = back(c, s.names) if full else back(c, s.names, *few, 2.0) if level == 1 else back(c, s.names, 4, 3, 2.0)
            save("hair_" + style, {"hair_back": hair, "hair_tail": end})
        for style, side in (("bob", 0), ("half", 1)):
            sc.rng = np.random.default_rng(9)
            locks = groom.bob(sc, s.names, skull.reach, low, (1000, 260, 90)[level], (9, 6, 4)[level], (1, 2.0, 3.2)[level], side)
            shaved = [lay(groom.short_hair(short, s.names, 3600, 3, 1.0, 0.34))] if side and full else []
            save("hair_" + style, {"hair_back": shaved + [under if side else groom.cap(tied, s.names, 0.0022)], "hair_tail": locks})
        for what, kind in BEARDS.items():
            shade = jaw.shade_under(head, kind)
            shade["color"][:, 3] = smooth(shade["color"][:, 3], 0.45, 0.98) * 0.98
            if level == 2:
                save(what, {what: extras.far_beard(shade, {"full": 150, "short": 110, "moustache": 40}[kind], {"full": 0.007, "short": 0.004, "moustache": 0.005}[kind])})
                continue
            m = jaw.grow(s.names, np.random.default_rng(7), kind, {"full": (1100, 330), "short": (1000, 300), "moustache": (260, 80)}[kind][level], (4, 3)[level], (1.15, 2.0)[level])
            moves.give(m, m.pop("strand"), 0.0008, False)
            moves.give(shade, 0, 0.0, False)
            shapes = {n: (np.concatenate([d, shade["shapes"].get(n, (np.zeros_like(shade["pos"]),))[0]]), None) for n, (d, _) in m.pop("shapes").items()}
            shade.pop("shapes", None)
            save(what, {what: {**join([m, shade]), "shapes": shapes}})
    print(name, "done", flush=True)


def ndi_smooth(pos, v, reach=0.012):
    """Spreads a value over its neighbours, so that what it masks has no step."""
    t = cKDTree(pos)
    d, i = t.query(pos, 24, distance_upper_bound=reach)
    ok = np.isfinite(d)
    v = np.append(v, 0)
    return np.where(ok, v[np.minimum(i, len(v) - 1)], 0).max(1) * 0.5 + np.where(ok, v[np.minimum(i, len(v) - 1)], 0).sum(1) / np.maximum(ok.sum(1), 1) * 0.5


if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    for n in sys.argv[1:] or PEOPLE:
        build(n)
