"""Where the paint schemes of client/gear/earned_looks.gd fall on the shared Dray suit: `python art/gear/suit_scheme.py`.

The suit's pictures are the same for all four bodies, so one mask does for everybody. Written to
client/assets/gear/looks/suit_scheme.png: red is slanted stripes on forearms, shoulders and shins, green a stripe over
the helmet, blue two rings
on the forearms (both arms share their part of the picture). They match the patterns in client/gear/gear.gdshaderinc.
"""
import json
import struct

import bpy  # noqa: F401  (brings mathutils)
import numpy as np
from PIL import Image

from jacket import ROOT, S

RES = 2048


def main():
    path = f"{ROOT}/client/assets/character/suit_dray_body_m.glb"
    d = open(path, "rb").read()
    n = struct.unpack_from("<I", d, 12)[0]
    j, blob = json.loads(d[20:20 + n]), d[28 + n:]

    def get(i):
        a = j["accessors"][i]
        v = j["bufferViews"][a["bufferView"]]
        t = {5126: np.float32, 5123: np.uint16, 5125: np.uint32}[a["componentType"]]
        c = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4}[a["type"]]
        return np.frombuffer(blob, t, a["count"] * c, v.get("byteOffset", 0) + a.get("byteOffset", 0)).reshape(-1, c)

    J = S.shaped("body_m").joints
    out = np.zeros((RES * RES, 3), np.float32)
    seen = np.zeros(RES * RES, bool)
    for x in j["nodes"]:
        if x.get("name") not in ("plates", "helmet"):
            continue
        p = j["meshes"][x["mesh"]]["primitives"][0]
        P, uv, T = get(p["attributes"]["POSITION"]).astype(float), get(p["attributes"]["TEXCOORD_0"]), get(p["indices"]).reshape(-1, 3).astype(int)
        ids, ba = S.raster(uv, T, RES)
        on = ids >= 0
        q = S.lerp3(P, T, ids[on], ba[on]).astype(float)
        m = np.zeros((len(q), 3))
        if x["name"] == "helmet":
            m[:, 1] = np.clip((.028 - np.abs(q[:, 0])) / .0008 + .5, 0, 1)
        else:
            arm = np.abs(q[:, 0]) > .17
            fore = arm & (q[:, 1] < J["lowerarm_l"][1] + .02)
            base = np.where(fore, J["lowerarm_l"][1], np.where(arm, J["upperarm_l"][1], J["calf_l"][1]))
            base_z = np.where(fore, J["lowerarm_l"][2], np.where(arm, J["upperarm_l"][2], J["calf_l"][2]))
            limb = arm | (q[:, 1] < J["calf_l"][1] + .05)
            way = ((q[:, 1] - base) * .82 + (q[:, 2] - base_z) * .57) / .062
            saw = np.abs(way - np.floor(way) - .5) - .25
            m[:, 0] = np.clip(saw * .062 / .0008 + .5, 0, 1) * limb
            down = -(q[:, 1] - J["lowerarm_l"][1])
            ring = np.minimum(np.abs(down - .085), np.abs(down - .125)) - .011
            m[:, 2] = np.clip(-ring / .0008 + .5, 0, 1) * fore
        out[on], seen[on] = m, True
    im = out.reshape(RES, RES, 3)
    # Past the edge of each chart, so that nothing bleeds in when it is drawn small.
    ok = seen.reshape(RES, RES)
    for _ in range(6):
        for ax, s in ((0, 1), (0, -1), (1, 1), (1, -1)):
            b, v = np.roll(ok, s, ax), np.roll(im, s, ax)
            fill = b & ~ok
            im[fill], ok = v[fill], ok | fill
    Image.fromarray((im * 255).astype(np.uint8)).resize((1024, 1024), Image.BOX).save(f"{ROOT}/client/assets/gear/looks/suit_scheme.png", optimize=True)
    print("covered", (im > .5).mean((0, 1)).round(4))


if __name__ == "__main__":
    main()
