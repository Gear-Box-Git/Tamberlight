"""Sets how Godot imports the character pictures: mipmaps, and compressed in video memory.

    python art/character/imports.py

Run it after body.py or suits.py and after Godot has imported the new pictures once, then commit the
.import files. It sees to the models and pictures of looks.py too. Godot only works these settings out by itself in its editor window, which nobody opens here.

When a picture replaces another, give its .import file the uid of the old one: anybody who has the game
imported already gets errors about a missing uid otherwise, and so do the automatic checks.
"""
import glob
import json
import os
import re
import struct

HERE = os.path.dirname(os.path.abspath(__file__))
ASSETS = os.path.abspath(os.path.join(HERE, "../../client/assets/character"))


def uses():
    """Picture name to the set of things models use it for: base, normal, cut (base with holes) or other."""
    out = {}
    for path in glob.glob(f"{ASSETS}/*.glb") + glob.glob(f"{ASSETS}/looks/*.glb"):
        with open(path, "rb") as f:
            data = f.read()
        doc = json.loads(data[20:20 + struct.unpack("<I", data[12:16])[0]])
        for m in doc.get("materials", []):
            pbr = m.get("pbrMetallicRoughness", {})
            slots = {"cut" if m.get("alphaMode") else "base": pbr.get("baseColorTexture"),
                     "normal": m.get("normalTexture"), "other": pbr.get("metallicRoughnessTexture"),
                     "glow": m.get("emissiveTexture"), "shade": m.get("occlusionTexture")}
            for use, slot in slots.items():
                if slot:
                    name = doc["images"][doc["textures"][slot["index"]]["source"]]["uri"]
                    out.setdefault(os.path.basename(name), set()).add(use)
    return out


def main():
    used, missing = uses(), []
    for name, use in sorted(used.items()):
        path = f"{ASSETS}/tex/{name}.import"
        if not os.path.exists(path):
            path = f"{ASSETS}/looks/tex/{name}.import"
        if not os.path.exists(path):
            missing.append(name)
            continue
        with open(path) as f:
            text = f.read()
        want = {"compress/mode": 2, "compress/normal_map": 1 if "normal" in use else 2, "mipmaps/generate": "true",
                # Hair keeps its thickness far away.
                "mipmaps/preserve_alpha_test_coverage": "true" if "cut" in use else "false", "detect_3d/compress_to": 0}
        for key, value in want.items():
            text, n = re.subn(rf"^{re.escape(key)}=.*$", f"{key}={value}", text, flags=re.M)
            assert n == 1, f"{path}: no {key}"
        with open(path, "w") as f:
            f.write(text)
    for path in glob.glob(f"{ASSETS}/looks/*.import"):
        with open(path) as f:
            text = f.read()
        if path.endswith(".glb.import"):
            text = text.replace('import_script/path=""', 'import_script/path="res://character/person_import.gd"')
        else:
            for key, value in {"compress/mode": 2, "compress/normal_map": 2, "mipmaps/generate": "true", "detect_3d/compress_to": 0}.items():
                text = re.sub(rf"^{re.escape(key)}=.*$", f"{key}={value}", text, flags=re.M)
        with open(path, "w") as f:
            f.write(text)
    print(f"{len(used) - len(missing)} set")
    assert not missing, f"not imported by Godot yet: {missing}"


if __name__ == "__main__":
    main()
