"""Reads `<model>.anim.json`, and guesses what it leaves out from common Blender and Godot names."""
import json
import math
import re

GROUND = {"walk", "run", "crouch", "sidestep", "stairs"}
SWIM = {"swim", "zero_g"}
TRAVEL = GROUND | SWIM | {"climb"}
POSED = {"action", "door", "mechanism"}  # must name a start and an end pose
KINDS = TRAVEL | POSED | {"idle", "pose"}


def number(v):
    return type(v) in (int, float) and math.isfinite(v)


def vector(v):
    return isinstance(v, list) and len(v) == 3 and all(map(number, v))


def text(v):
    return isinstance(v, str) and v != ""


def boolean(v):
    return isinstance(v, bool)


def positive(v):
    return number(v) and v > 0


def moment(v):
    return v in ("start", "end") or number(v)


def table(value_ok):
    return lambda v: isinstance(v, dict) and all(map(value_ok, v.values()))


TOP = {"format": lambda v: v == 1, "forward": lambda v: isinstance(v, (list, dict)), "bones": table(text),
       "poses": lambda v: isinstance(v, dict), "clips": table(lambda c: isinstance(c, dict))}
CLIP = {"kind": lambda v: v in KINDS, "source": text, "velocity": vector, "loop": boolean, "speed": number,
        "reverse": boolean, "start_pose": text, "end_pose": text, "events": lambda v: isinstance(v, list),
        "transitions": lambda v: isinstance(v, list), "exempt": table(text)}
EVENT = {"name": text, "time": number, "node": text, "does": lambda v: v in ("starts", "stops"),
         "touch": lambda v: isinstance(v, list) and len(v) == 2 and all(map(text, v))}
TRANSITION = {"to": text, "blend": lambda v: number(v) and v >= 0, "sync": boolean, "from": lambda v: v == "end"}
POSE = {"clip": text, "at": moment, "nodes": lambda v: isinstance(v, dict)}
EXEMPT = {"head_leads", "strokes"}


def wrong(where, item, fields, required=()):
    """Unknown names are faults: a misspelt field would otherwise switch a check off without a word."""
    if not isinstance(item, dict):
        return [f"{where} must be a set of named fields"]
    return ([f"{where} has an unknown field '{k}'" for k in item if k not in fields]
            + [f"{where} has a bad value for '{k}': {json.dumps(v)}" for k, v in item.items()
               if k in fields and not fields[k](v)]
            + [f"{where} needs '{k}'" for k in required if k not in item])


def unique(pairs):
    seen = dict(pairs)
    if len(seen) != len(pairs):
        names = [k for k, _ in pairs]
        raise ValueError(f"'{next(k for k in names if names.count(k) > 1)}' appears twice")
    return seen


def load(path):
    """Returns (sidecar, problems). A sidecar with problems is not used, since checks could be skipped."""
    try:
        with open(path, encoding="utf-8") as f:
            side = json.load(f, object_pairs_hook=unique)
    except (ValueError, OSError) as e:
        return None, [f"cannot be read: {e}"]
    bad = wrong("the file", side, TOP, ["format", "clips"])
    if bad:
        return None, bad
    clips, poses = side["clips"], side.get("poses", {})
    for name, p in poses.items():
        if p != "rest":
            bad += wrong(f"pose '{name}'", p, POSE)
            if isinstance(p, dict) and ("clip" in p) == ("nodes" in p):
                bad.append(f"pose '{name}' needs either 'clip' and 'at', or 'nodes'")
            elif isinstance(p, dict) and ("clip" in p) != ("at" in p):
                bad.append(f"pose '{name}' needs 'clip' and 'at' together")
    for name, c in clips.items():
        here = f"clip '{name}'"
        problems = wrong(here, c, CLIP, ["kind"])
        kind = c.get("kind")
        if not problems:
            if kind in TRAVEL and "velocity" not in c:
                problems.append(f"{here} needs 'velocity'")
            if kind in POSED:
                problems += [f"{here} needs '{k}'" for k in ("start_pose", "end_pose") if k not in c]
            if kind in ("action", "door") and not c.get("events"):
                problems.append(f"{here} needs its 'events' in order")
            problems += [f"{here} cannot be exempt from '{k}'" for k in c.get("exempt", {}) if k not in EXEMPT]
            for i, e in enumerate(c.get("events", [])):
                problems += wrong(f"{here} event {i + 1}", e, EVENT, ["name", "time"])
                if isinstance(e, dict) and ("node" in e) != ("does" in e):
                    problems.append(f"{here} event {i + 1} needs 'node' and 'does' together")
            for i, t in enumerate(c.get("transitions", [])):
                problems += wrong(f"{here} transition {i + 1}", t, TRANSITION, ["to", "blend"])
                if isinstance(t, dict) and text(t.get("to")) and t["to"] not in clips:
                    problems.append(f"{here} has a transition to '{t['to']}', which is not listed")
        bad += problems
    return side, bad


def words(name):
    """'mixamorig:LeftToeBase' -> ['mixamorig', 'left', 'toe', 'base']; 'DEF-foot.L' -> ['def', 'foot', 'l']"""
    return [w.lower() for w in re.findall(r"[A-Z]?[a-z]+|[A-Z]+(?![a-z])|\d+", name)]


PARTS = {"hips": {"hips", "hip", "pelvis"}, "head": {"head"}, "foot": {"foot", "ankle"},
         "toe": {"toe", "toes", "ball"}, "hand": {"hand", "wrist"}}
HELPERS = {"ik", "fk", "ctrl", "control", "mch", "org", "target", "pole", "roll", "end", "top", "tip", "heel", "socket",
           "thumb", "index", "middle", "ring", "pinky", "finger", "col", "attach", "look", "aim", "grip"}
SIDES = {"l": "l", "left": "l", "r": "r", "right": "r"}


def guess_bones(names):
    """Role -> node name, only where exactly one node fits."""
    found = {}
    for name in names:
        w = words(name)
        if HELPERS & set(w):
            continue
        for part, known in PARTS.items():
            sides = {SIDES[x] for x in w if x in SIDES}
            if known & set(w) and (part in ("hips", "head")) == (not sides) and len(sides) < 2:
                found.setdefault(part + "".join("_" + s for s in sides), []).append(name)
    out = {}
    for role, fits in found.items():
        fits = [f for f in fits if "def" in words(f)] or fits
        if len(fits) == 1:
            out[role] = fits[0]
    return out


FRONT = {"nose", "cockpit", "cab", "canopy", "bow", "snout", "front", "bumper", "muzzle"}
BACK = {"tail", "stern", "rudder", "nozzle", "aft", "rear", "back"}


def guess_forward(names, bones):
    pairs = [{"front": bones["toe" + s], "back": bones["foot" + s]} for s in ("_l", "_r")
             if "toe" + s in bones and "foot" + s in bones]
    if pairs:
        return pairs
    front = [n for n in names if FRONT & set(words(n)) and not BACK & set(words(n)) and "col" not in words(n)]
    back = [n for n in names if BACK & set(words(n)) and not FRONT & set(words(n)) and "col" not in words(n)]
    back = back or [n for n in names if {"engine", "main"} <= set(words(n))]
    return [{"front": front[0], "back": back[0]}] if front and back else []
