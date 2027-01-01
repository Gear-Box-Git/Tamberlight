"""python tools/check/anim/test_check.py
One good person and one good door pass; each test then breaks a single thing and names the check that must catch it."""
import contextlib
import copy
import io
import json
import math
import struct
import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import check  # noqa: E402
import sidecar  # noqa: E402
from glb import Model  # noqa: E402

FPS = 30
T, R, S = "translation", "rotation", "scale"


def write_glb(path, nodes, clips, boxes=None, raw=None):
    """nodes: {name: (parent, translation)}. clips: {name: [(node, path, times, values, mode)]}. boxes: {name: (lo, hi)}."""
    names, blob, views, accessors, meshes = list(nodes), bytearray(), [], [], []

    def put(values, kind="VEC4", **extra):
        a = np.asarray(values, "<f4")
        views.append({"buffer": 0, "byteOffset": len(blob), "byteLength": a.nbytes})
        blob.extend(a.tobytes())
        accessors.append({"bufferView": len(views) - 1, "componentType": 5126, "count": len(a), "type": kind, **extra})
        return len(accessors) - 1

    out = [{"name": n, "translation": list(at)} for n, (_, at) in nodes.items()]
    for n, (parent, _) in nodes.items():
        if parent:
            out[names.index(parent)].setdefault("children", []).append(names.index(n))
    for n, (lo, hi) in (boxes or {}).items():
        meshes.append({"primitives": [{"attributes": {"POSITION": put([lo, hi], "VEC3", min=list(lo), max=list(hi))}}]})
        out[names.index(n)]["mesh"] = len(meshes) - 1
    animations = []
    for name, channels in clips.items():
        a = {"name": name, "channels": [], "samplers": []}
        for node, part, times, values, mode in channels:
            a["samplers"].append({"input": put(times, "SCALAR"), "output": put(values, "VEC4" if part == R else "VEC3"), "interpolation": mode})
            a["channels"].append({"sampler": len(a["samplers"]) - 1, "target": {"node": names.index(node), "path": part}})
        animations.append(a)
    g = {"asset": {"version": "2.0"}, "nodes": out, "meshes": meshes, "animations": animations,
         "bufferViews": views, "accessors": accessors, "buffers": [{"byteLength": len(blob)}]}
    if raw:
        raw(g, blob)
    g = {k: v for k, v in g.items() if v}
    text = json.dumps(g).encode()
    text += b" " * (-len(text) % 4)
    blob += b"\0" * (-len(blob) % 4)
    body = struct.pack("<II", len(text), 0x4E4F534A) + text + struct.pack("<II", len(blob), 0x004E4942) + bytes(blob)
    Path(path).write_bytes(struct.pack("<4sII", b"glTF", 2, 12 + len(body)) + body)


# ---- a good person: hips lead everything, hands and feet are keyed straight in model space

BODY = {"root": (None, (0, 0, 0)), "hips": ("root", (0, 1, 0)), "head": ("hips", (0, .7, 0)),
        "hand.L": ("root", (-.3, .9, 0)), "hand.R": ("root", (.3, .9, 0)),
        "foot.L": ("root", (-.1, .08, 0)), "foot.R": ("root", (.1, .08, 0)),
        "toe.L": ("foot.L", (0, -.05, -.15)), "toe.R": ("foot.R", (0, -.05, -.15))}


def move(node, seconds, f, part=T, mode="LINEAR"):
    t = np.linspace(0, seconds, round(seconds * FPS) + 1)
    return node, part, t, np.array([f(x) for x in t]), mode


def gait(velocity, seconds=1.0, stance=.6, lift=.12):
    v = np.array(velocity, float)

    def foot(x, side, phase):
        u = (x / seconds + phase) % 1
        if u < stance:
            along, up = .5 - u / stance, 0
        else:
            w = (u - stance) / (1 - stance)
            along, up = -.5 + w * w * (3 - 2 * w), lift * math.sin(math.pi * w)
        return np.array([side, .08 + up, 0]) + v * stance * seconds * along

    return [move("foot.L", seconds, lambda x: foot(x, -.1, 0)), move("foot.R", seconds, lambda x: foot(x, .1, .5)),
            move("hips", seconds, lambda x: (0, 1 + .02 * math.cos(4 * math.pi * x / seconds), 0))]


def swim():
    """Head first along -Z, belly down; hands sweep back low and return high, feet kick back quicker than they return."""
    def hand(x, side, phase):
        a = 2 * math.pi * (x + phase)
        return side, .5 - .25 * math.sin(a), -.5 - .4 * math.cos(a)

    def foot(x, side):
        back = .5 - .5 * math.cos(math.pi * x / .3) if x < .3 else .5 + .5 * math.cos(math.pi * (x - .3) / .7)
        return side, .5, .6 + .3 * back
    flat = (-math.sqrt(.5), 0, 0, math.sqrt(.5))
    return [move("hips", 1, lambda x: (0, .5, 0)), move("hips", 1, lambda x: flat, R),
            move("hand.L", 1, lambda x: hand(x, -.25, 0)), move("hand.R", 1, lambda x: hand(x, .25, .5)),
            move("foot.L", 1, lambda x: foot(x, -.15)), move("foot.R", 1, lambda x: foot(x, .15))]


def ease(w):
    w = min(max(w, 0), 1)
    return w * w * (3 - 2 * w)


def reverse(channels):
    return [(n, p, t, v[::-1].copy(), m) for n, p, t, v, m in channels]


def person():
    clips = {"idle": [move("hips", 2, lambda x: (0, 1 + .005 * math.sin(math.pi * x), 0))],
             "walk": gait((0, 0, -1.4)), "walk_back": gait((0, 0, 1)), "sidestep_left": gait((-.8, 0, 0)),
             "run": gait((0, 0, -4), .7, .3, .2), "stairs_up": gait((0, .5, -.8)), "swim": swim(),
             "sit_idle": [move("hips", 1, lambda x: (0, .5, .3))],
             "sit_down": [move("hips", 1, lambda x: (0, 1 - .5 * ease(x), .3 * ease(x)))]}

    def go(kind, *v, **more):
        return {"kind": kind, "velocity": list(v), "loop": True, **more}
    side = {"format": 1, "poses": {"stand": {"clip": "idle", "at": "start"}, "sit": {"clip": "sit_idle", "at": "start"}},
            "clips": {"idle": {"kind": "idle", "loop": True, "transitions": [{"to": "walk", "blend": .25}, {"to": "sit_down", "blend": .2}]},
                      "walk": go("walk", 0, 0, -1.4, transitions=[{"to": "run", "blend": .25, "sync": True}, {"to": "idle", "blend": .25}]),
                      "walk_back": go("walk", 0, 0, 1), "sidestep_left": go("sidestep", -.8, 0, 0), "run": go("run", 0, 0, -4),
                      "stairs_up": go("stairs", 0, .5, -.8), "swim": go("swim", 0, 0, -1.2), "sit_idle": {"kind": "idle", "loop": True},
                      "sit_down": {"kind": "action", "start_pose": "stand", "end_pose": "sit",
                                   "events": [{"name": "bend", "time": .1}, {"name": "seated", "time": .95}],
                                   "transitions": [{"to": "sit_idle", "blend": .2}]}}}
    return dict(nodes=copy.deepcopy(BODY), clips=clips, side=side, boxes={})


def rolling():
    m, v, ankle, toe = person(), 1.4, np.array([.08, 0]), np.array([.03, -.15])

    def pitch(u):  # positive lifts the toe
        return .35 * (1 - ease(u / .08)) if u < .3 else -.6 * ease((u - .4) / .2) if u < .6 else -.6 + .95 * ease((u - .6) / .4)

    def foot(u, side):
        a, base = pitch(u), v * (min(u, .6) - .3)
        if u < .6:
            pivot = np.array([0, .05]) if a > 0 else toe  # heel, then ball of the foot
            y, z = ankle - pivot
            return side, pivot[0] + y * math.cos(a) - z * math.sin(a), pivot[1] + y * math.sin(a) + z * math.cos(a) + base
        w, start, end = (u - .6) / .4, foot(.599999, side), foot(0, side)
        return side, start[1] + (end[1] - start[1]) * w + .1 * math.sin(math.pi * w), start[2] + (end[2] - start[2]) * ease(w)

    m["clips"]["walk"][:2] = [move(n, 1, lambda x, s=s, q=q: foot((x + q) % 1, s)) for n, s, q in (("foot.L", -.1, 0), ("foot.R", .1, .5))] + [
        move(n, 1, lambda x, q=q: (math.sin(pitch((x + q) % 1) / 2), 0, 0, math.cos(pitch((x + q) % 1) / 2)), R) for n, q in (("foot.L", 0), ("foot.R", .5))] + [
        move(n, 1, lambda x, q=q: (math.sin(max(-pitch((x + q) % 1), 0) / 2), 0, 0, math.cos(max(-pitch((x + q) % 1), 0) / 2)), R)
        for n, q in (("toe.L", 0), ("toe.R", .5))]  # the toes bend to stay flat
    return m


def with_more():
    m = person()
    m["clips"]["breast"] = [c for c in swim() if not c[0].startswith("hand")] + [
        move(n, 1, lambda x, s=s: (s * (.35 + .2 * math.cos(2 * math.pi * (x - .25))), .4, -.6 - .35 * math.cos(2 * math.pi * x)))
        for n, s in (("hand.L", -1), ("hand.R", 1))]

    def rung(x, side, y, z, phase):
        u = (x + phase) % 1
        w = max(u - .6, 0) / .4
        return side, y + (.18 - .6 * u if u < .6 else -.18 + .36 * ease(w)), z + .1 * math.sin(math.pi * w)
    m["clips"]["ladder_up"] = [move(n, 1, lambda x, a=a: rung(x, *a)) for n, a in (
        ("hand.L", (-.2, 1.4, -.4, 0)), ("hand.R", (.2, 1.4, -.4, .5)), ("foot.L", (-.1, .3, -.2, .5)), ("foot.R", (.1, .3, -.2, 0)))]
    m["side"]["clips"] |= {"breast": {"kind": "swim", "velocity": [0, 0, -1], "loop": True},
                           "ladder_up": {"kind": "climb", "velocity": [0, .6, 0], "loop": True}}
    return m


def door():
    slide = [move("door_side", 1, lambda x: (0, 1, -.9 * ease(x)))]
    return dict(nodes={"nose": (None, (0, 0, 0)), "engine_main": (None, (0, 0, 0)), "door_side": (None, (0, 1, 0))},
                boxes={"nose": ((-1, 0, -9), (1, 1, -8)), "engine_main": ((-1, 0, 8), (1, 1, 9)), "door_side": ((0, -1, -.45), (.1, 1, .45))},
                clips={"door_open": slide},
                side={"format": 1, "poses": {"open": {"nodes": {"door_side": {T: [0, 1, -.9]}}}}, "clips": {
                    "door_open": {"kind": "door", "start_pose": "shut", "end_pose": "open",
                                  "events": [{"name": "door_move", "time": .06, "node": "door_side", "does": "starts"}, {"name": "open", "time": .95}]},
                    "door_close": {"kind": "door", "source": "door_open", "speed": -1, "reverse": True, "start_pose": "open", "end_pose": "shut",
                                   "events": [{"name": "door_move", "time": .06}, {"name": "shut", "time": .95}]}}})


class Case(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.dir = Path(folder.name)

    def check(self, m, raw=None, sidecar=True):
        write_glb(self.dir / "m.glb", m["nodes"], m["clips"], m["boxes"], raw)
        if sidecar:
            (self.dir / "m.anim.json").write_text(json.dumps(m["side"]))
        return check.Checker(self.dir / "m.glb").run()

    def passes(self, m, **k):
        self.assertEqual([str(f) for f in self.check(m, **k).faults], [])

    def caught(self, m, code, says, clip=None, **k):
        """Exactly this check must fire, on this clip alone, so that a fault is not caught by luck."""
        faults = self.check(m, **k).faults
        lines = "\n".join(map(str, faults))
        self.assertEqual({f.code for f in faults}, {code}, lines)
        self.assertIn(says, lines)
        if clip:
            self.assertEqual({f.clip for f in faults}, {clip}, lines)


class Good(Case):
    def test_person(self):
        self.passes(person())

    def test_door(self):
        self.passes(door())

    def test_marked_reverse_walk_is_judged_as_played(self):
        m = person()
        m["clips"]["walk"] = reverse(m["clips"]["walk"])
        m["side"]["clips"]["walk"] |= {"speed": -1, "reverse": True}
        self.passes(m)

    def test_faster_playback_with_matching_velocity(self):
        m = person()
        m["side"]["clips"]["walk"] |= {"speed": 1.25, "velocity": [0, 0, -1.75]}
        self.passes(m)

    def test_flipped_quaternion_signs_are_the_same_rotation(self):
        m = person()
        for c in m["clips"]["swim"]:
            if c[1] == R:
                c[3][::2] *= -1
        self.passes(m)

    def test_zero_g_pull(self):
        m = person()
        m["clips"]["zero_g_pull"] = m["clips"]["swim"]
        m["side"]["clips"]["zero_g_pull"] = {"kind": "zero_g", "velocity": [0, 0, -3], "loop": True}
        self.passes(m)


    def test_rolling_foot(self):
        """Heel lands first, the foot flattens, then rolls over the toe: the ankle moves but nothing slides."""
        self.passes(rolling())

    def test_breaststroke_and_ladder(self):
        self.passes(with_more())


class Feet(Case):
    def test_reversed_rolling_foot(self):
        m = rolling()
        m["clips"]["walk"] = reverse(m["clips"]["walk"])
        self.caught(m, "ANI-001", "moves the same way as the body", "walk")

    def test_climbing_down_a_ladder_labelled_up(self):
        m = with_more()
        m["clips"]["ladder_up"] = reverse(m["clips"]["ladder_up"])
        self.caught(m, "ANI-001", "hand l moves the same way as the body", "ladder_up")

    def test_reversed_gaits(self):
        for clip in ("walk", "walk_back", "sidestep_left", "run", "stairs_up"):
            with self.subTest(clip):
                m = person()
                m["clips"][clip] = reverse(m["clips"][clip])
                self.caught(m, "ANI-001", "moves the same way as the body", clip)

    def test_backwards_walk_excused_by_its_velocity(self):
        m = person()
        m["clips"]["walk"] = reverse(m["clips"]["walk"])
        m["side"]["clips"]["walk"]["velocity"] = [0, 0, 1.4]
        self.caught(m, "ANI-001", "should travel forward", "walk")

    def test_stationary_walk(self):
        m = person()
        m["clips"]["walk"] = m["clips"]["idle"]
        self.caught(m, "ANI-001", "does not move back", "walk")

    def test_slide_against_stated_velocity(self):
        m = person()
        m["side"]["clips"]["walk"]["velocity"] = [0, 0, -1.8]
        self.caught(m, "ANI-007", "slides", "walk")

    def test_speed_without_matching_velocity(self):
        m = person()
        m["side"]["clips"]["walk"]["speed"] = 1.3
        self.caught(m, "ANI-007", "slides", "walk")

    def test_brief_slide_in_one_plant(self):
        m = person()
        m["clips"]["walk"][0][3][8:12, 0] += (.01, .02, .03, .04)
        m["clips"]["walk"][0][3][12:, 0] += .04
        m["clips"]["walk"][0][3][20:, 0] -= .04
        self.caught(m, "ANI-007", "slides", "walk")

    def test_idle_foot_drifts(self):
        m = person()
        m["clips"]["idle"].append(move("foot.L", 2, lambda x: (-.1, .08, .15 * math.sin(math.pi * x))))
        self.caught(m, "ANI-007", "slides", "idle")

    def test_hovering_feet(self):
        m = person()
        for c in m["clips"]["walk"][:2]:
            c[3][:, 1] += .03
        self.caught(m, "ANI-007", "hardly ever planted")

    def test_foot_through_floor(self):
        m = person()
        for c in m["clips"]["walk"][:2]:
            c[3][:, 1] -= .05
        self.caught(m, "ANI-007", "through the floor")


class Swim(Case):
    def test_reversed_breaststroke(self):
        m = with_more()
        m["clips"]["breast"] = reverse(m["clips"]["breast"])
        self.caught(m, "ANI-002", "hand r moves back while tucked in", "breast")

    def test_reversed(self):
        m = person()
        m["clips"]["swim"] = reverse(m["clips"]["swim"])
        self.caught(m, "ANI-002", "pushes the same way as travel", "swim")
        said = " ".join(f.message for f in self.check(m).faults)
        for limb in ("hand l", "hand r", "foot l", "foot r"):
            self.assertIn(limb, said)

    def test_feet_first(self):
        m = person()
        m["side"]["clips"]["swim"] |= {"velocity": [0, 0, 1.2]}
        m["side"]["clips"]["swim_back"] = m["side"]["clips"].pop("swim") | {"source": "swim"}
        self.caught(m, "ANI-002", "head does not lead", "swim_back")

    def test_no_stroke(self):
        m = person()
        m["clips"]["swim"] = [c for c in m["clips"]["swim"] if c[0] != "hand.L"]
        self.caught(m, "ANI-002", "hand l makes no stroke", "swim")


class Facing(Case):
    def test_person_backwards(self):
        m = person()
        m["nodes"] = {n: (p, (-x, y, -z)) for n, (p, (x, y, z)) in m["nodes"].items()}
        m["clips"], m["side"]["clips"], m["side"]["poses"] = {}, {}, {}
        self.caught(m, "ANI-003", "faces the wrong way")

    def test_ship_backwards_with_origins_at_zero(self):
        m = door()
        m["boxes"] = {"nose": m["boxes"]["engine_main"], "engine_main": m["boxes"]["nose"], "door_side": m["boxes"]["door_side"]}
        self.caught(m, "ANI-003", "180 degrees")

    def test_evidence_swapped_to_match(self):
        m = door()
        m["boxes"] = {"nose": m["boxes"]["engine_main"], "engine_main": m["boxes"]["nose"], "door_side": m["boxes"]["door_side"]}
        m["side"]["forward"] = [{"front": "engine_main", "back": "nose"}]
        self.caught(m, "ANI-003", "names say otherwise")

    def test_a_door_to_the_cockpit_may_be_behind_a_screen(self):
        m = door()
        for part in ("nodes", "boxes"):
            m[part]["door_cockpit"] = m[part].pop("engine_main")
        m["side"]["forward"] = [{"front": "nose", "back": "door_cockpit"}]
        self.passes(m)

    def test_no_evidence(self):
        m = door()
        m["nodes"] = {n.replace("nose", "part"): v for n, v in m["nodes"].items()}
        m["boxes"] = {n.replace("nose", "part"): v for n, v in m["boxes"].items()}
        self.caught(m, "ANI-003", "nothing shows which way")

    def test_body_turned_inside_a_clip(self):
        m = person()
        turn = [move("root", 2, lambda x: (0, 1, 0, 0), R)]
        m["clips"]["look"] = turn
        m["side"]["clips"]["look"] = {"kind": "idle", "loop": True}
        self.caught(m, "ANI-003", "turned away", "look")


class Poses(Case):
    def test_swapped_sit(self):
        m = person()
        m["clips"]["sit_down"] = reverse(m["clips"]["sit_down"])
        self.caught(m, "ANI-004", "does not start in pose 'stand'", "sit_down")

    def test_swapped_sit_with_swapped_sidecar(self):
        m = person()
        m["clips"]["sit_down"] = reverse(m["clips"]["sit_down"])
        m["side"]["clips"]["sit_down"] |= {"start_pose": "sit", "end_pose": "stand"}
        self.caught(m, "ANI-004", "must start in pose 'stand'", "sit_down")

    def test_swapped_sit_with_swapped_poses(self):
        m = person()
        m["clips"]["sit_down"] = reverse(m["clips"]["sit_down"])
        m["side"]["poses"] = {"stand": m["side"]["poses"]["sit"], "sit": m["side"]["poses"]["stand"]}
        self.caught(m, "ANI-004", "wrong height for its name")

    def test_clip_compared_with_itself(self):
        m = person()
        m["side"]["poses"] = {"stand": {"clip": "sit_down", "at": "start"}, "sit": {"clip": "sit_down", "at": "end"}}
        self.caught(m, "ANI-004", "only compared with itself")

    def test_door_starts_open(self):
        m = door()
        m["clips"]["door_open"] = reverse(m["clips"]["door_open"])
        self.caught(m, "ANI-004", "does not start in pose 'shut'")

    def test_shut_pose_redefined(self):
        m = door()
        m["side"]["poses"]["shut"] = {"nodes": {"door_side": {T: [0, 1, -.02]}}}
        self.caught(m, "ANI-004", "must be the model as exported")


class Events(Case):
    def test_listed_order(self):
        m = person()
        m["side"]["clips"]["sit_down"]["events"][0]["time"] = .97
        self.caught(m, "ANI-005", "against the listed order", "sit_down")

    def test_impossible_order(self):
        m = person()
        m["side"]["clips"]["sit_down"]["events"] = [{"name": "mag_in", "time": .2}, {"name": "mag_out", "time": .5}]
        self.caught(m, "ANI-005", "cannot come before 'mag_out'", "sit_down")

    def test_event_without_its_movement(self):
        m = door()
        m["side"]["clips"]["door_open"]["events"][0]["time"] = .5
        self.caught(m, "ANI-005", "does not start moving", "door_open")

    def test_missed_hand(self):
        m = person()
        m["side"]["clips"]["sit_down"]["events"][1]["touch"] = ["hand.L", "hips"]
        self.caught(m, "ANI-007", "misses", "sit_down")


class Jumps(Case):
    def test_one_bad_frame(self):
        m = person()
        m["clips"]["idle"][0][3][20, 0] += .15
        self.caught(m, "ANI-007", "jumps", "idle")

    def test_lasting_jump(self):
        m = person()
        m["clips"]["sit_down"][0][3][5:10, 0] += .2
        self.caught(m, "ANI-007", "jumps", "sit_down")

    def test_stepped_keys(self):
        m = door()
        m["clips"]["door_open"] = [move("door_side", 1, lambda x: (0, 1, -.9 * (x > .5)), T, "STEP")]
        m["side"]["clips"]["door_open"]["events"][0]["time"] = m["side"]["clips"]["door_close"]["events"][0]["time"] = .5
        self.caught(m, "ANI-007", "jumps")

    def test_loop_seam(self):
        m = person()
        m["clips"]["idle"][0] = move("hips", 2, lambda x: (.05 * x, 1, 0))
        m["side"]["clips"]["idle"]["transitions"] = []
        self.caught(m, "ANI-007", "loop does not join", "idle")

    def test_late_first_key(self):
        m = person()
        m["clips"]["idle"][0] = ("hips", T, np.array([.05, 2.0]), np.array([[0, 1, 0], [0, 1, 0]]), "LINEAR")
        self.caught(m, "ANI-007", "first key is late", "idle")

    def test_change_without_blend(self):
        m = person()
        m["side"]["clips"]["idle"]["transitions"].append({"to": "sit_idle", "blend": 0})
        self.caught(m, "ANI-007", "jumps when changing", "idle > sit_idle")
        self.assertEqual({w for f in self.check(m).faults for w in ("start", "middle", "end") if f"at the {w}" in f.message}, {"start", "middle", "end"})

    def test_blend_too_short(self):
        m = person()
        m["side"]["clips"]["idle"]["transitions"].append({"to": "sit_idle", "blend": .1})
        self.caught(m, "ANI-007", "too far apart", "idle > sit_idle")


class Listing(Case):
    def test_negative_speed(self):
        m = door()
        del m["side"]["clips"]["door_close"]["reverse"]
        self.caught(m, "ANI-008", "plays backwards", "door_close")

    def test_undeclared_clip(self):
        m = person()
        m["clips"]["wave"] = m["clips"]["idle"]
        self.caught(m, "SIDECAR", "not listed", "wave")

    def test_listed_clip_missing(self):
        m = person()
        del m["clips"]["swim"]
        self.caught(m, "SIDECAR", "no such clip", "swim")

    def test_no_sidecar(self):
        self.caught(person(), "SIDECAR", "is missing", sidecar=False)

    def test_misspelt_field(self):
        m = door()
        m["side"]["clips"]["door_close"]["revers"] = True
        self.caught(m, "SIDECAR", "unknown field 'revers'")

    def test_unknown_foot_bone(self):
        m = json.loads(json.dumps(person()["side"]))
        p = person()
        p["side"] = m | {"bones": {"foot_l": "nobody"}}
        self.assertIn("SIDECAR", {f.code for f in self.check(p).faults})

    def test_common_bone_names(self):
        for left, right in (("mixamorig:LeftFoot", "mixamorig:RightFoot"), ("LeftFoot", "RightFoot"), ("DEF-foot.L", "DEF-foot.R"), ("foot_l", "foot_r")):
            got = sidecar.guess_bones([left, right, "ORG-foot.L", "foot_ik.L", "HeadTop_End", "Head"])
            self.assertEqual(got, {"foot_l": left, "foot_r": right, "head": "Head"})


class Reading(Case):
    def test_matrix_normalised_stride_cubic(self):
        """A turned matrix node above a joint keyed with interleaved 16-bit rotations, plus a cubic slide."""
        def raw(g, blob):
            half = math.sqrt(.5)
            g["nodes"][0] = {"name": "top", "children": [1], "matrix": [0, 0, -1, 0, 0, 1, 0, 0, 1, 0, 0, 0, 5, 0, 0, 1]}  # 90 degrees about Y
            blob += b"\0" * (-len(blob) % 4)
            start = len(blob)
            for q in ((0, 0, 0, 1), (0, 0, half, half)):
                blob += struct.pack("<4h", *(round(c * 32767) for c in q)) + b"\x7f" * 4
            g["bufferViews"].append({"buffer": 0, "byteOffset": start, "byteLength": 24, "byteStride": 12})
            g["accessors"].append({"bufferView": len(g["bufferViews"]) - 1, "componentType": 5122, "normalized": True, "count": 2, "type": "VEC4"})
            g["animations"][0]["samplers"][0]["output"] = len(g["accessors"]) - 1
        two = np.array([0.0, 1.0])
        cubic = np.array([[0, 0, 0], [0, 0, 0], [0, 0, 0], [0, 0, 0], [0, 0, 2], [0, 0, 0]], float)
        write_glb(self.dir / "r.glb", {"top": (None, (0, 0, 0)), "arm": ("top", (0, 0, 0)), "tip": ("arm", (1, 0, 0))},
                  {"c": [("arm", R, two, np.array([[0, 0, 0, 1]] * 2), "LINEAR"), ("arm", T, two, cubic, "CUBICSPLINE")]}, raw=raw)
        m = Model(self.dir / "r.glb")
        tip = m.world(m.sample(m.clips[0], [0, .25, 1]))[:, 2, :3, 3]
        np.testing.assert_allclose(tip[0], [5, 0, -1], atol=1e-3)
        np.testing.assert_allclose(tip[1], [5 + 2 * .15625, math.sin(math.pi / 8), -math.cos(math.pi / 8)], atol=1e-3)
        np.testing.assert_allclose(tip[2], [7, 1, 0], atol=1e-3)

    def test_skinned_mesh_facing_against_its_bones(self):
        def raw(g, blob):
            blob += b"\0" * (-len(blob) % 4)
            foot, toe = 5, 7
            place = {5: (-.1, .08, 0), 7: (-.1, .03, -.15)}
            inverse = b"".join(struct.pack("<16f", 1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, *(-c for c in place[j]), 1) for j in (foot, toe))
            parts = [(struct.pack("<6f", -.1, 0, 0, -.1, 0, .2), 5126, "VEC3", 2),  # the toe's skin sits behind the foot's
                     (bytes([0, 0, 0, 0, 1, 0, 0, 0]), 5121, "VEC4", 2), (struct.pack("<8f", 1, 0, 0, 0, 1, 0, 0, 0), 5126, "VEC4", 2),
                     (inverse, 5126, "MAT4", 2)]
            ids = []
            for data, kind, shape, count in parts:
                g["bufferViews"].append({"buffer": 0, "byteOffset": len(blob), "byteLength": len(data)})
                g["accessors"].append({"bufferView": len(g["bufferViews"]) - 1, "componentType": kind, "count": count, "type": shape})
                ids.append(len(g["accessors"]) - 1)
                blob.extend(data)
            g["meshes"] = [{"primitives": [{"attributes": dict(zip(("POSITION", "JOINTS_0", "WEIGHTS_0"), ids))}]}]
            g["skins"] = [{"joints": [foot, toe], "inverseBindMatrices": ids[3]}]
            g["nodes"].append({"name": "skin", "mesh": 0, "skin": 0})
        m = person()
        m["clips"], m["side"] = {}, {"format": 1, "clips": {}}
        found = self.check(m, raw=raw).faults
        self.assertTrue(any(f.code == "ANI-003" and "'toe.L' is not in front" in f.message for f in found), found)

    def test_damaged_file(self):
        (self.dir / "m.glb").write_bytes(b"glTF junk")
        self.assertEqual([f.code for f in check.Checker(self.dir / "m.glb").run().faults], ["GLB"])


class Command(Case):
    def main(self, *args):
        with contextlib.redirect_stdout(io.StringIO()) as out:
            status = check.main([str(a) for a in args])
        return status, out.getvalue()

    def test_nothing_to_check(self):
        status, out = self.main(self.dir)
        self.assertEqual(status, 2)
        self.assertIn("nothing checked", out)
        self.assertEqual(self.main(self.dir, "--allow-empty")[0], 0)
        self.assertEqual(self.main(self.dir / "typo.glb", "--allow-empty")[0], 1)

    def test_good_and_bad_exit_and_report(self):
        m = door()
        self.check(m)
        self.assertEqual(self.main(self.dir)[0], 0)
        del m["side"]["clips"]["door_close"]["reverse"]
        self.check(m)
        status, out = self.main(self.dir, "--json", self.dir / "out.json")
        report = json.loads((self.dir / "out.json").read_text())
        self.assertEqual((status, report["status"], report["faults"][0]["code"]), (1, 1, "ANI-008"))
        self.assertIn("speed -1", out)


if __name__ == "__main__":
    unittest.main()
