"""Rebuild places. From the repo root:
    python -m art.places.build              everything except textures
    python -m art.places.build textures     only the textures (about a minute)
    python -m art.places.build vantry       one kit or place, by module name
"""
import importlib
import inspect
import json
import pkgutil
import sys

from . import kits, sites
from .kit import leaves, textures
from .kit.materials import MATERIALS
from .kit.place import OUT


def main(names):
    if names == ["textures"]:
        textures.build(OUT + "/tex")
        leaves.build(OUT + "/tex")
        return
    with open(OUT + "/materials.json", "w") as f:
        json.dump(MATERIALS, f, indent=1)
    for pkg in (kits, sites):
        for info in pkgutil.iter_modules(pkg.__path__):
            if names and info.name not in names:
                continue
            m = importlib.import_module(f"{pkg.__name__}.{info.name}")
            if pkg is kits and not hasattr(m, "KIT"):
                continue  # shared shapes, not a kit
            if pkg is sites and (not hasattr(m, "build") or inspect.signature(m.build).parameters):
                continue  # part of another site
            if pkg is kits:
                m.KIT.save()
                print("kit", info.name, len(m.KIT.pieces), "pieces")
            else:
                m.build().save()


if __name__ == "__main__":
    main(sys.argv[1:])
