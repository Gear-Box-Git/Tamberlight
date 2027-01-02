"""Corrin Yards, the shipyard town on Hale. See yards/layout.py for the plan; each part is a module in art/places/yards."""
import importlib
import os

from ..kit.materials import MATERIALS
from ..kit.mesh import Mesh, _rgb
from ..kit.place import Place
from ..kits.array import KIT as ARRAY
from ..kits.concourse import KIT as CONCOURSE
from ..kits.harrow import KIT as HARROW
from ..kits.stackhouse import KIT as STACK, fold
from ..kits.station import KIT as STATION
from ..kits.vantry import KIT as VANTRY

PARTS = ("hall", "port", "slips", "gate", "works", "homes", "committee", "office", "clinic", "shops", "market")


# Materials that look alike from a step away: a model with one of them costs a draw call less.
LIKE = {"steel_satin": "steel", "steel_clean": "steel", "steel_bright": "steel", "timber_pale": "timber", "timber_dark": "timber", "gold_foil": "steel", "linen": "cloth",
        "satin": "skin_fruit", "plastic": "skin_fruit", "leather": "skin_fruit", "clay": "skin_fruit", "tile_white": "enamel", "glow_dull": "lamp_warm"}


# A door's handles and trim are too small to show that they are metal.
HANDLE = dict.fromkeys(("steel_satin", "steel_bright", "gold_foil", "satin", "plastic", "leather"), "white")


def alike(m, like=LIKE):
    """Draws what looks nearly the same with one material, tinted to keep its colour."""
    for a, b in like.items():
        if a in m.parts:
            c = _rgb(MATERIALS[a]["color"]) / _rgb(MATERIALS[b]["color"])
            m.parts.setdefault(b, []).extend((x, n, uv, col * c, i) for x, n, uv, col, i in m.parts.pop(a))
    return fold(m)


def lighten(p):
    """Joins what is drawn together anyway. Each part of the town has dozens of small models; the game pays for every material in each."""
    moving = {q["name"] for q in p.points}
    groups = {}
    for name in [n for n in p.own if n not in moving]:
        how = p.how.pop(name, {})
        near = 90 if 0 < how.get("far", 0.0) <= 90 else 0
        groups.setdefault((name.split("_")[0], near, how.get("shadow", True), how.get("indoors", False), p.parent.pop(name)), []).append(p.own.pop(name))
    made = {}
    for key, meshes in groups.items():
        m = made[key] = Mesh()
        for q in meshes:
            m.merge(q)
    # A handful of triangles is not worth a group of its own.
    for key in [k for k, m in made.items() if k[1] == 0 and k[2:4] != (True, False) and m.tris() < 6000]:
        plain = (key[0], 0, True, False, key[4])
        if plain in made:
            made[plain].merge(made.pop(key))
    for k, ((part, far, shadow, indoors, group), m) in enumerate(made.items()):
        p.own_mesh(f"{part}_all_{k}", alike(m), group, solid=False, far=far, shadow=shadow, indoors=indoors)
    for name in moving & set(p.own):
        alike(p.own[name], LIKE | HANDLE)


def build():
    """PARTS=slips,gate in the environment builds only those, to look at one while working on it."""
    p = Place("corrin_yards", [STATION, HARROW, ARRAY, CONCOURSE, STACK, VANTRY])
    for part in os.environ.get("PARTS", ",".join(PARTS)).split(","):
        importlib.import_module(f"..yards.{part}", __package__).add(p)
    lighten(p)
    return p
