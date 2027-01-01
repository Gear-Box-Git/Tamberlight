#!/usr/bin/env python3
"""The fire extinguisher as a thing to hold: python art/ships/tools/extinguisher.py [out folder]

The same bottle that hangs on every ship's wall (prims.extinguisher_parts), taken out of its bracket.
Origin: middle of the carry handle, where the right hand closes. In the game -Z is forward and the bottle hangs
below the hand. Like the guns it carries only material names, which GearLook.dress turns into looks.
    body
      lever        pivot on its hinge: turn about X, +14 degrees squeezes it shut
      pin          slides out along +X (to the holder's right); hide it once pulled
      hose         from the valve to the nozzle, held out to the front left
      hand_right, hand_left, nozzle    empty marks; foam leaves `nozzle` towards -Z
"""
import json
import os
import struct
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, ".."))
from shipkit import Mesh, prims as P                       # noqa: E402
from shipkit.mats import PLAIN, BLACK, DARK, GREEN, RED, STEEL, WHITE, YELLOW, pal   # noqa: E402
from shipkit.ship import Part, Ship                        # noqa: E402

OUT = os.path.join(HERE, "..", "..", "..", "client", "assets", "gear", "tool", "extinguisher.glb")
# looks in client/gear/gear_look.gd. Those with a paint slot keep their colour as long as nobody paints an extinguisher
LOOKS = {RED: "warn_red", BLACK: "rubber", DARK: "dark_steel", STEEL: "steel", WHITE: "ink_pale", GREEN: "dray_green", YELLOW: "volt_yellow",
         pal("#A98B4C", .35, .9): "brass", "pal:#50627A:0.60:0.00": "ostrell_grey"}
for _pal, _look in LOOKS.items():                          # so the model shows its colours in other programs too
    PLAIN.setdefault(_look, (_pal.split(":")[1], float(_pal.split(":")[2]), float(_pal.split(":")[3]), 0, 1))
GRIP = (-.062, 0, .520)                                    # in the bottle's own axes, where the levers point to -X


def place(m):
    """Bottle axes to held axes: the levers point back at the holder, the hose forward."""
    return m.at(*(-c for c in GRIP)).turned("z", 90)


def build():
    q = P.extinguisher_parts()
    hose = P.tube([(.030, 0, .494), (.085, .004, .492), (.125, .030, .400), (.180, .075, .400), (.235, .100, .455), (.300, .105, .470)], .0085, BLACK, 12, .05)
    hose.join(P.cyl(.0115, .016, STEEL, 14).turned("y", 90).at(.030, 0, .494))
    horn = P.lathe([(.0085, 0), (.013, .008), (.013, .046), (.0105, .052), (.017, .115), (.0185, .118), (.016, .115), (.009, .05)], BLACK, 18, True)
    horn.join(P.lathe([(.0145, .014), (.0145, .040)], BLACK, 18, True, True))
    hose.join(horn.turned("y", 90).at(.292, .105, .470))
    q["hose"] = hose
    at = {"body": GRIP, "lever": (.004, 0, .526), "pin": (-.014, 0, .524), "hose": (.030, 0, .494),
          "hand_right": GRIP, "hand_left": (.322, .105, .470), "nozzle": (.412, .105, .470)}
    parts = []
    for name, pivot in at.items():
        p = place(Mesh().add([pivot], [], BLACK)).v[0]
        part = Part(name, p, None if name == "body" else "body", "outside")
        if name in q:
            m = place(q[name]).at(*(-c for c in p))
            part.v, part.f = m.v, [(i, LOOKS.get(mat, mat), smooth, uv) for i, mat, smooth, uv in m.f]
        parts.append(part)
    return parts


def unworn(path):
    """GearLook reads vertex colours: red is where paint rubs off, green is open to the air, blue shifts the pattern.
    A model without any counts as worn all over, so say: not worn, all open."""
    raw = open(path, "rb").read()
    n = struct.unpack("<I", raw[12:16])[0]
    doc, blob = json.loads(raw[20:20+n]), bytearray(raw[28+n:])
    for q in (q for m in doc["meshes"] for q in m["primitives"]):
        many = doc["accessors"][q["attributes"]["POSITION"]]["count"]
        doc["bufferViews"].append({"buffer": 0, "byteOffset": len(blob), "byteLength": many*4, "byteStride": 4, "target": 34962})
        doc["accessors"].append({"bufferView": len(doc["bufferViews"])-1, "componentType": 5121, "normalized": True, "count": many, "type": "VEC4"})
        q["attributes"]["COLOR_0"] = len(doc["accessors"])-1
        blob += bytes((0, 255, 128, 255))*many
    doc["buffers"][0]["byteLength"] = len(blob)
    text = json.dumps(doc, separators=(",", ":")).encode()
    text += b" "*(-len(text) % 4)
    with open(path, "wb") as f:
        f.write(struct.pack("<4sII", b"glTF", 2, 28+len(text)+len(blob)) + struct.pack("<I4s", len(text), b"JSON") + text
                + struct.pack("<I4s", len(blob), b"BIN\0") + blob)


def main():
    import bpy
    out = os.path.abspath(os.path.join(sys.argv[1], "extinguisher.glb") if len(sys.argv) > 1 else OUT)
    os.makedirs(os.path.dirname(out), exist_ok=True)
    ship = Ship("extinguisher", "Dray & Sons", length=1, ground=0)
    ship.parts = build()
    bpy.ops.wm.read_factory_settings(use_empty=True)
    with tempfile.TemporaryDirectory() as tmp:
        ship._write(bpy, ship.parts, out, tmp, False, 0)
    unworn(out)
    print(out, sum(p.tris() for p in ship.parts), "triangles")


if __name__ == "__main__":
    main()
