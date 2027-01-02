#!/usr/bin/env python3
"""Draws every service hatch on the finished models, from the eyes of whoever stands there to work on it.

    python crates/tl-systems/layouts/look_hatches.py OUT [ship ...]

One picture per bay in OUT/<ship>/ and a sheet of eight per ship. The hatch is a red frame with a yellow arrow out of
it and a blue line along the hinge. It casts rays itself, so it needs no graphics card, only numpy, embreex and pillow:
a tenth of a second a picture. Colours are the models' own, the light is a lamp at the eye.
"""
import io, json, pathlib, struct, sys

import numpy as np
from PIL import Image, ImageDraw

import build
import hatches as H

W, HIGH, FOV = 480, 360, 78


def images(path):
    """Picture or plain colour of each material in a .glb, by name."""
    raw = path.read_bytes()
    n = struct.unpack("<I", raw[12:16])[0]
    g, blob, out = json.loads(raw[20:20+n]), raw[28+n:], {}
    for m in g["materials"]:
        p = m.get("pbrMetallicRoughness", {})
        if "baseColorTexture" in p:
            t = g["textures"][p["baseColorTexture"]["index"]]
            source = t.get("source", next(iter(t.get("extensions", {}).values()), {}).get("source"))
            v = g["bufferViews"][g["images"][source]["bufferView"]]
            at = v.get("byteOffset", 0)
            out[m["name"]] = np.asarray(Image.open(io.BytesIO(blob[at:at+v["byteLength"]])).convert("RGB"))/255.0
        else:
            out[m["name"]] = np.array(p.get("baseColorFactor", [.8, .8, .8])[:3])[None, None]**(1/2.2)
    return out


def box(mid, axes, half, colour):
    c = np.array([[x, y, z] for x in (-1, 1) for y in (-1, 1) for z in (-1, 1)])*half @ axes+mid
    q = [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)]
    t = np.array([c[[a, b, d]] for a, b, _, d in q]+[c[[b, c_, d]] for _, b, c_, d in q])
    return t, np.repeat(np.array(colour, float)[None], 12, 0)


class View:
    def __init__(self, ship):
        import measure
        self.s, parts, self.pics = ship, [], {}
        for end in ("in", "out_lod0"):
            path = H.ROOT/f"client/assets/ships/{ship.name}/{ship.name}_{end}.glb"
            parts.append(measure.load(path)[1:4:2])
            self.pics = {**images(path), **self.pics}
        uv, mat = (np.concatenate(x) for x in zip(*parts))
        self.uv = uv[mat != "print_shadow"]

    def draw(self, eye, to, marks):
        from embreex import rtcore_scene
        from embreex.mesh_construction import TriangleMesh
        s = self.s
        z = np.asarray(to, float)-eye
        z /= np.linalg.norm(z)
        x = np.cross(z, H.UP)+[1e-6, 0, 0]
        x /= np.linalg.norm(x)
        y = np.cross(x, z)
        k = np.tan(np.radians(FOV/2))
        px, py = np.meshgrid((np.arange(W)+.5)/W*2-1, 1-(np.arange(HIGH)+.5)/HIGH*2)
        d = (z+px[..., None]*k*x+py[..., None]*k*HIGH/W*y).reshape(-1, 3)
        d /= np.linalg.norm(d, axis=1)[:, None]
        o = np.repeat(np.asarray(eye, float)[None], len(d), 0)
        h, t = s.cast(o, d, 60)
        glass = np.char.startswith(s.kinds, "glass")
        for _ in range(3):                                          # through glass
            g = (h >= 0) & glass[s.kind[np.maximum(h, 0)]]
            if not g.any():
                break
            h2, t2 = s.cast(o[g]+d[g]*(t[g, None]+1e-3), d[g], 60)
            h[g], t[g] = h2, t[g]+1e-3+t2
        k = np.maximum(h, 0)
        p, n = o+d*t[:, None], s.n[k]
        n = n*-np.sign((n*d).sum(1))[:, None]
        a, b, c = s.tri[k, 0], s.tri[k, 1], s.tri[k, 2]
        area = lambda u, v: np.linalg.norm(np.cross(u, v), axis=1)
        full = np.maximum(area(b-a, c-a), 1e-12)
        w = np.stack([area(b-p, c-p), area(c-p, a-p), area(a-p, b-p)], 1)/full[:, None]
        uv = np.nan_to_num((self.uv[k]*w[..., None]).sum(1))
        col = np.zeros((len(d), 3))
        kind = s.kind[k]
        for m in np.unique(kind):
            i, q = kind == m, self.pics[s.kinds[m]]
            col[i] = q[(uv[i, 1] % 1*q.shape[0]).astype(int) % q.shape[0], (uv[i, 0] % 1*q.shape[1]).astype(int) % q.shape[1]]
        # Corners are darker: four short rays from each point.
        open_ = np.zeros(len(d))
        for e in ((.5, .7, .3), (-.6, .5, -.4), (.3, -.5, .7), (-.3, .2, .8)):
            e = np.array(e)/np.linalg.norm(e)
            e = np.where(((n @ e) > 0)[:, None], e, -e)+n*.3
            hh, tt = s.cast(p+n*2e-3, e/np.linalg.norm(e, axis=1)[:, None], .5)
            open_ += np.where(hh >= 0, np.clip(tt/.5, 0, 1), 1)/4
        light = (.35+.65*np.abs((n*d).sum(1)))*(.4+.6*open_)*np.clip(1.25-t/25, .4, 1.1)
        glow = np.char.startswith(s.kinds, "light")[kind]
        out = np.where(h[:, None] >= 0, np.clip(col*1.15+.04, 0, 1)*np.where(glow, 1, light)[:, None], [.05, .1, .05])
        scene = rtcore_scene.EmbreeScene()
        tri, tint = (np.concatenate(q) for q in zip(*marks))
        keep = TriangleMesh(scene, tri.astype("f4"))
        r = scene.run(o.astype("f4"), d.astype("f4"), dists=np.full(len(o), 60, "f4"), query="INTERSECT", output=True)
        del keep
        on = r["primID"] >= 0
        front = on & ((r["tfar"] < t) | (h < 0))
        nn = np.cross(tri[:, 1]-tri[:, 0], tri[:, 2]-tri[:, 0])
        nn /= np.linalg.norm(nn, axis=1)[:, None]
        q = r["primID"][front]
        out[front] = .15*out[front]+.85*tint[q]*(.5+.5*np.abs((nn[q]*d[front]).sum(1)))[:, None]
        return Image.fromarray((np.clip(out, 0, 1)**.9*255).astype("u1").reshape(HIGH, W, 3))


def marks(at, n, wide, feet):
    r, v, n = F = H.frame(n, feet, at)
    w, h, e = wide/2, wide*.375, .03
    at, red, out = np.asarray(at), (.95, .12, .08), []
    for m, s, c in ((r*(w-e/2), (e/2, h, .015), red), (-r*(w-e/2), (e/2, h, .02), (.1, .35, 1)), (v*(h-e/2), (w, e/2, .015), red), (-v*(h-e/2), (w, e/2, .015), red)):
        out.append(box(at+m+n*.01, F, np.array(s), c))
    out.append(box(at+n*.14, F, np.array([.012, .012, .14]), (1, .85, 0)))
    out.append(box(at+n*.28, F, np.array([.03, .03, .02]), (1, .85, 0)))
    return out


def ship_sheet(out, name, rows, have, scene):
    (out/name).mkdir(parents=True, exist_ok=True)
    view, sheet = View(scene), Image.new("RGB", (W*4, (HIGH+20)*2))
    for i, (k, b) in enumerate(H.bays(name, scene.model, rows, scene).items()):
        eye = b.feet+[0, min(1.62, b.hi[1]-b.feet[1]-.15), 0]
        if k in have:
            at, n, wide = np.array(have[k][0]), np.array(have[k][1]), have[k][2]
            others = [m for q in have if q != k for m in marks(*have[q], b.feet)[:4]]
            pic = view.draw(eye, eye*0+at*.85+(b.at*.15 if np.linalg.norm(b.at-at) < 1.5 else at*.15), marks(at, n, wide, b.feet)+[(t, c*.45) for t, c in others])
            say = f"{name} {k} {wide:.2f} m, {np.linalg.norm((at-b.feet)[[0, 2]]):.2f} away, {at[1]-b.feet[1]:.2f} up, {np.linalg.norm(at-b.at):.2f} from part"
        else:
            pic, say = view.draw(eye, b.at, [box(b.at, np.eye(3), np.full(3, .03), (1, 0, 1))]), f"{name} {k}: NO HATCH"
        pic.save(out/name/f"{k}.png")
        x, y = i % 4*W, i//4*(HIGH+20)
        sheet.paste(pic, (x, y+20))
        ImageDraw.Draw(sheet).text((x+4, y+4), say, fill=(255, 230, 120))
    sheet.save(out/f"{name}.jpg", quality=88)


if __name__ == "__main__":
    out = pathlib.Path(sys.argv[1])
    for ship in sys.argv[2:] or sorted(p.stem for p in (H.ROOT/"data/systems").glob("*.ron") if p.stem != "guns"):
        model = json.loads((H.ROOT/f"client/assets/ships/{ship}/{ship}.json").read_text())
        ship_sheet(out, ship, *build.read((H.ROOT/"data/systems"/f"{ship}.ron").read_text()), H.Ship(ship, model))
        print(ship, flush=True)
