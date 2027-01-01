#!/usr/bin/env python3
"""Animation checker for Tamberlight: python tools/check/anim/check.py <glb or folder>... [--json out] [--allow-empty]

Exit 0: everything found was checked and passed. 1: at least one fault. 2: a path held nothing to check.
See README.md for the sidecar file each model needs. Metres, seconds, +Y up, -Z forward, left is -X.
"""
import argparse
import json
import sys
from dataclasses import asdict, dataclass
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import sidecar  # noqa: E402
from glb import GlbError, Model, blend  # noqa: E402
from sidecar import GROUND, POSED, SWIM, TRAVEL, words  # noqa: E402

STEP = 1 / 120            # time between samples
WINDOW = 5                # samples a speed or a jump is measured over (0.042 s)
FACING_EACH = 45          # degrees one front/back pair may point away from -Z
FACING_MEAN = 20          # degrees all pairs together may
FACING_CLIP = 60          # degrees the body may be turned inside a clip
CONTACT = 0.015           # m above its standing height at which a foot counts as planted
SETTLE = 3                # samples ignored at each end of a plant, for landing and lift-off
SLIDE = (0.10, 0.10)      # m/s, or this share of travel speed if larger
BACK_SHARE = 0.5          # a planted foot must move back at no less than this share of travel speed
PLANTED = {"run": 0.12}   # least share of the clip each foot is planted ...
PLANTED_OTHER = 0.35      # ... for every other gait
AIRBORNE = 0.10           # most of a walk, crouch or stairs clip with no foot planted
FLOOR = 0.02              # m a foot may sink
STROKE = 0.10             # m a limb must travel along the body to count as a stroke
HAND_REACH = 0.02         # m further out or below the body in the push than in the return
KICK = 1.1                # how much faster a kick must be than its return
HAND_SPEED = 0.8          # a swimmer's hand must push back at this share of travel speed
POSE = 0.03               # m any part may be from a named pose
SEAM = 0.02               # m any part may move between a loop's last and first frame
JUMP = (0.03, 0.06, 0.5)  # m out of line in 0.042 s: body, hands and feet; or this share of the motion around it if larger
LIMB_SPEED = 15.0         # m/s any body part may reach inside a clip
BLEND = (0.03, 4.0, 0.05) # m two poses may differ by at a cut, plus m/s for each second of blend past the first 0.05
MOVES = 0.05              # m two differently named poses must differ by, and a door must move
TOUCH = 0.05              # m between two nodes said to touch
EVENT_SLACK = 0.10        # s between an event and the movement it names
HEIGHTS = {"stand": (0.85, 1.2), "sit": (0, 0.8), "crouch": (0, 0.92), "lie": (0, 0.5), "lying": (0, 0.5)}
ORDER = [("mag_out", "mag_in"), ("mag_in", "bolt_close"), ("unlock", "open"), ("unlatch", "open"),
         ("unlock", "door_move"), ("unlatch", "door_move"), ("door_move", "open"), ("door_move", "shut"),
         ("shut", "lock"), ("shut", "latch"), ("grab", "lift"), ("lift", "place"), ("place", "release"),
         ("helmet_on", "helmet_seal"), ("helmet_unseal", "helmet_off")]
WAYS = {"forward": (0, 0, -1), "forwards": (0, 0, -1), "fwd": (0, 0, -1), "back": (0, 0, 1), "backward": (0, 0, 1),
        "backwards": (0, 0, 1), "bwd": (0, 0, 1), "left": (-1, 0, 0), "right": (1, 0, 0),
        "up": (0, 1, 0), "down": (0, -1, 0)}
UP = np.array([0.0, 1, 0])


@dataclass
class Fault:
    code: str
    file: str
    clip: str | None
    time: float | None
    message: str
    measured: str | None = None
    limit: str | None = None

    def __str__(self):
        where = self.file + (f" [{self.clip}]" if self.clip else "")
        where += f" at {self.time:.2f} s" if self.time is not None else ""
        numbers = f" (measured {self.measured}, limit {self.limit})" if self.measured else ""
        return f"{self.code} {where}: {self.message}{numbers}"


def unit(v):
    v = np.asarray(v, float)
    return v / max(np.linalg.norm(v), 1e-9)


def degrees(cosine):
    return float(np.degrees(np.arccos(np.clip(cosine, -1, 1))))


def runs(mask):
    """(first, last) index of each unbroken stretch of True."""
    edge = np.diff(np.concatenate([[0], np.asarray(mask, int), [0]]))
    return list(zip(np.flatnonzero(edge == 1), np.flatnonzero(edge == -1) - 1))


class Play:
    """A clip as the player sees it: `speed` applied, so a reversed clip really runs backwards here."""

    def __init__(self, model, name, spec, clip):
        self.model, self.name, self.spec, self.clip = model, name, spec, clip
        self.kind, self.loop = spec["kind"], spec.get("loop", False)
        self.speed = spec.get("speed", 1)
        self.velocity = np.array(spec.get("velocity", [0, 0, 0]), float)
        self.travel = float(np.linalg.norm(self.velocity))
        self.duration = clip.duration / abs(self.speed)
        self.t = np.linspace(0, self.duration, max(int(round(self.duration / STEP)), 1) + 1)
        self.dt = self.t[1] - self.t[0] or STEP
        self.pose = self.at(self.t)
        self.world = model.world(self.pose)

    def at(self, t):
        t = np.asarray(t, float) * abs(self.speed)
        if self.loop and self.clip.duration:
            t = np.where((t < 0) | (t > self.clip.duration + 1e-6), t % self.clip.duration, t)
        t = np.clip(t, 0, self.clip.duration)
        return self.model.sample(self.clip, self.clip.duration - t if self.speed < 0 else t)


class Checker:
    def __init__(self, path):
        self.path, self.file = Path(path), str(path)
        self.faults, self.notes, self.plays = [], [], {}

    def fault(self, code, clip, time, message, measured=None, limit=None):
        self.faults.append(Fault(code, self.file, clip, None if time is None else float(time), message, measured, limit))

    def note(self, message):
        self.notes.append(f"{self.file}: {message}")

    def run(self):
        try:
            self.model = m = Model(self.path)
        except (GlbError, OSError) as e:
            self.fault("GLB", None, None, str(e))
            return self
        side_path = self.path.with_suffix(".anim.json")
        self.side, problems = {"clips": {}}, []
        if side_path.exists():
            side, problems = sidecar.load(side_path)
            for p in problems:
                self.fault("SIDECAR", None, None, f"{side_path.name}: {p}")
            self.side = side or self.side
        elif m.clips:
            self.fault("SIDECAR", None, None, f"{side_path.name} is missing, so its {len(m.clips)} clips are unchecked")
        self.bones = sidecar.guess_bones(m.names) | self.side.get("bones", {})
        self.index = {n: i for i, n in enumerate(m.names)}
        if len(self.index) != len(m.names):
            twice = {n for n in m.names if m.names.count(n) > 1}
            self.note(f"these node names appear more than once: {', '.join(sorted(twice)[:5])}")
        for role, name in list(self.bones.items()):
            if name not in self.index:
                self.fault("SIDECAR", None, None, f"bone '{role}' is set to '{name}', which is not in the model")
                del self.bones[role]
        self.role = {r: self.index[n] for r, n in self.bones.items()}
        self.feet = sorted(r for r in self.role if r.startswith("foot_"))
        self.hands = sorted(r for r in self.role if r.startswith("hand_"))
        for r in self.feet + self.hands:
            if m.joints and self.role[r] not in m.joints:
                self.fault("SIDECAR", None, None, f"bone '{r}' is '{self.bones[r]}', which moves no skin")
        self.check_facing()
        for s in sorted(m.skipped):
            self.note(f"not checked: {s}")
        if not m.clips:
            self.note("holds no clips, so only its facing was checked")
        if problems:
            return self
        self.load_clips()
        self.check_poses()
        for p in self.plays.values():
            self.check_clip(p)
        return self

    # ---- ANI-003 facing

    def seen_at(self, i):
        """Middle of what is visible of a node at rest, or None if nothing is."""
        p = self.model.points(i)
        w = self.model.rest_world[i]
        return w[:3, :3] @ ((p.min(0) + p.max(0)) / 2) + w[:3, 3] if len(p) else None

    def check_facing(self):
        m, given = self.model, self.side.get("forward")
        if isinstance(given, dict):
            if set(given) == {"none"} and sidecar.text(given["none"]) and not (self.feet or self.hands):
                self.note(f"facing not checked: {given['none']}")
            else:
                self.fault("SIDECAR", None, None, "'forward' must be a list of front/back pairs, or {\"none\": reason} "
                           "for a thing with no front, never for a body")
            return
        pairs = given or sidecar.guess_forward(m.names, self.bones)
        if not pairs:
            self.fault("ANI-003", None, None, "nothing shows which way it faces; name a front and a back node in 'forward'")
        found = []
        for p in pairs:
            if not isinstance(p, dict) or set(p) != {"front", "back"} or not {p["front"], p["back"]} <= self.index.keys():
                self.fault("SIDECAR", None, None, f"'forward' needs a front and a back node from the model, not {json.dumps(p)}")
                continue
            # A door is named after the room it leads to, so its name says nothing about where it is.
            front_says, back_says = (set() if "door" in words(p[end]) else set(words(p[end])) for end in ("front", "back"))
            if sidecar.BACK & front_says or sidecar.FRONT & back_says:
                self.fault("ANI-003", None, None, f"'{p['front']}' is given as front and '{p['back']}' as back, "
                           "but their names say otherwise")
            a, b = self.index[p["front"]], self.index[p["back"]]
            ends = [(self.seen_at(a), self.seen_at(b))]
            if ends[0][0] is None or ends[0][1] is None or {a, b} <= m.joints:
                ends.append((m.rest_world[a][:3, 3], m.rest_world[b][:3, 3]))
            for front, back in ends:
                if front is None or back is None:
                    continue
                d = (front - back) * [1, 0, 1]
                if np.linalg.norm(d) < 0.01:
                    self.fault("ANI-003", None, None, f"'{p['front']}' and '{p['back']}' are in the same place, so they show no facing")
                    continue
                found.append(unit(d))
                angle = degrees(-found[-1][2])
                if angle > FACING_EACH:
                    self.fault("ANI-003", None, None, f"faces the wrong way: '{p['front']}' is not in front of '{p['back']}' along -Z",
                               f"{angle:.0f} degrees off", f"{FACING_EACH} degrees")
        if found and degrees(-unit(np.sum(found, 0))[2]) > FACING_MEAN and not self.has("ANI-003"):
            self.fault("ANI-003", None, None, "front and back nodes together point away from -Z",
                       f"{degrees(-unit(np.sum(found, 0))[2]):.0f} degrees off", f"{FACING_MEAN} degrees")
        rest = m.rest_world[:, :3, 3]
        for left, right in self.sides():
            if rest[self.role[left], 0] >= rest[self.role[right], 0]:
                self.fault("ANI-003", None, None, f"{left} is not on the left (-X) of {right}: model turned round, or sides swapped",
                           f"{rest[self.role[left], 0]:.2f} m", f"below {rest[self.role[right], 0]:.2f} m")
        if len(self.feet) == 2 and {"head", "hips"} <= self.role.keys():
            head, hips, foot = (rest[self.role[r], 1] for r in ("head", "hips", "foot_l" if "foot_l" in self.role else self.feet[0]))
            if not head > hips > foot:
                self.fault("ANI-003", None, None, "does not stand upright: head, hips and feet are out of order",
                           f"heights {head:.2f}, {hips:.2f}, {foot:.2f} m", "head highest, feet lowest")

    def sides(self):
        """Left and right role names that pair up, such as foot_l/foot_r, or foot_fl/foot_fr on an animal."""
        return [(r, r[:-1] + "r") for r in self.role if "_" in r and r.endswith("l") and r[:-1] + "r" in self.role]

    def has(self, code, clip=None):
        return any(f.code == code and f.clip == clip for f in self.faults)

    # ---- clips and poses

    def load_clips(self):
        by_name, listed = {}, self.side["clips"]
        for c in self.model.clips:
            if c.name in by_name:
                self.fault("SIDECAR", c.name, None, "two clips have this name, so the game cannot tell them apart")
            by_name[c.name] = c
        used = {spec.get("source", name) for name, spec in listed.items()}
        for name in by_name.keys() - used if self.path.with_suffix(".anim.json").exists() else ():
            self.fault("SIDECAR", name, None, "is in the model but not listed in the sidecar, so it is unchecked")
        for name, spec in listed.items():
            clip, speed, reverse = by_name.get(spec.get("source", name)), spec.get("speed", 1), spec.get("reverse", False)
            if clip is None:
                self.fault("SIDECAR", name, None, "is listed but the model has no such clip")
                continue
            if speed < 0 and not reverse:
                self.fault("ANI-008", name, None, "plays backwards without \"reverse\": true", f"speed {speed:g}", "above 0")
            if reverse and speed >= 0:
                self.fault("ANI-008", name, None, "is marked as reversed but its speed is not negative", f"speed {speed:g}", "below 0")
            if speed == 0:
                self.fault("ANI-008", name, None, "has a speed of 0, so it never plays", "speed 0", "not 0")
                continue
            if not clip.channels or (clip.duration == 0 and spec["kind"] != "pose"):
                self.fault("SIDECAR", name, None, "has no length; only kind 'pose' may be a single frame",
                           f"{clip.duration:.2f} s", "above 0 s")
                continue
            self.plays[name] = Play(self.model, name, spec, clip)

    def named_pose(self, name):
        """World matrices of a named pose, or None after reporting why not."""
        spec = self.side.get("poses", {}).get(name, "rest" if name == "shut" else None)
        if spec == "rest":
            return self.model.rest_world
        if spec and "clip" in spec and spec["clip"] in self.plays:
            p = self.plays[spec["clip"]]
            at = {"start": 0, "end": p.duration}.get(spec["at"], spec["at"])
            return self.model.world(p.at([at]))[0] if 0 <= at <= p.duration + 1e-6 else None
        if spec and "nodes" in spec:
            pose = tuple(x.copy() for x in self.model.rest)
            for node, parts in spec["nodes"].items():
                if node not in self.index or self.index[node] in self.model.matrix or not isinstance(parts, dict):
                    return None
                for part, value in parts.items():
                    k = {"translation": 0, "rotation": 1, "scale": 2}.get(part)
                    if k is None or np.shape(value) != pose[k][0, 0].shape:
                        return None
                    pose[k][0, self.index[node]] = unit(value) if k == 1 else value
            return self.model.world(pose)[0]
        return None

    def check_poses(self):
        """Find each named pose, and see that its body height suits its name."""
        wanted = {p.spec[k] for p in self.plays.values() for k in ("start_pose", "end_pose") if k in p.spec}
        self.poses, feet = {}, [self.role[f] for f in self.feet]
        for name in sorted(wanted | set(self.side.get("poses", {}))):
            pose = self.named_pose(name)
            if pose is None:
                self.fault("SIDECAR", None, None, f"pose '{name}' is not given, or points at a clip, time or node that does not exist")
                continue
            self.poses[name] = pose
            if name == "shut" and self.side.get("poses", {}).get("shut", "rest") != "rest":
                self.fault("ANI-004", None, None, "'shut' must be the model as exported: export with every door shut")
            limits = next((v for k, v in HEIGHTS.items() if words(name)[:1] and words(name)[0].startswith(k)), None)
            if limits and "hips" in self.role and feet:
                rest, hips = self.model.rest_world, self.role["hips"]
                floor = rest[feet, 1, 3].min()
                share = (pose[hips, 1, 3] - floor) / max(rest[hips, 1, 3] - floor, 1e-6)
                if not limits[0] <= share <= limits[1]:
                    self.fault("ANI-004", None, None, f"pose '{name}' has the hips at the wrong height for its name",
                               f"{share:.0%} of standing", f"{limits[0]:.0%} to {limits[1]:.0%}")

    def probes(self, nodes, world):
        """Three points per node, spread as wide as the part is, so a turn shows up as the distance its edge moves."""
        reach = [max(0.1, *np.linalg.norm(p, axis=1)) if len(p := self.model.points(i)) else 0.1 for i in nodes]
        local = np.array([[[0, 0, 0, 1], [r, 0, 0, 1], [0, r, 0, 1]] for r in reach])
        return np.einsum("...nij,nkj->...nki", world[..., nodes, :3, :], local).reshape(world.shape[:-3] + (-1, 3))

    def apart(self, a, b):
        """(furthest distance between two poses, the node it is at)"""
        nodes = list(range(len(self.index)))
        d = np.linalg.norm(self.probes(nodes, a) - self.probes(nodes, b), axis=-1)
        k = int(d.argmax())
        return float(d[k]), self.model.names[k // 3]

    # ---- one clip

    def check_clip(self, p):
        self.moving = self.model.under(p.clip.nodes)
        self.track = self.probes(self.moving, p.world)
        span = np.linalg.norm(np.ptp(self.track, 0), axis=-1).max()
        if p.kind in POSED and span < 0.01:
            self.fault("ANI-007", p.name, None, "nothing moves", f"{span:.3f} m", "at least 0.010 m")
        if p.kind in GROUND | {"climb"}:
            self.need(p, ["hips", "head"], 2, 2 if p.kind == "climb" else 0)
        elif p.kind in SWIM:
            self.need(p, ["hips", "head"], 2, 2)
        if p.kind in TRAVEL:
            self.check_direction(p)
        if p.kind in SWIM:
            self.check_strokes(p)
        elif p.kind not in ("door", "mechanism"):
            self.check_turned(p)
            if self.feet:
                self.check_planted(p)
            elif self.model.joints:
                self.note(f"[{p.name}] feet not checked: no foot bones known")
        self.check_start_end(p)
        self.check_events(p)
        self.check_jumps(p)
        for t in p.spec.get("transitions", []):
            if t["to"] in self.plays:
                self.check_transition(p, self.plays[t["to"]], t)

    def need(self, p, roles, feet, hands):
        missing = [r for r in roles if r not in self.role]
        for part, have, least in (("foot", self.feet, feet), ("hand", self.hands, hands)):
            if len(have) < least:
                missing += [r for r in (part + "_l", part + "_r") if r not in have]
        if missing:
            self.fault("SIDECAR", p.name, None, f"cannot be checked until 'bones' names: {', '.join(missing)}")

    def check_direction(self, p):
        """The stated travel must suit the clip's name, or a backwards walk could be excused as 'walking backwards'."""
        code = "ANI-002" if p.kind in SWIM else "ANI-001"
        if p.travel < 0.05:
            self.fault(code, p.name, None, "travels nowhere; use kind 'idle' for staying put", f"{p.travel:.2f} m/s", "at least 0.05 m/s")
            return
        way, named = p.velocity / p.travel, [w for w in words(p.name) if w in WAYS]
        for w in named:
            if way @ WAYS[w] < 0.3:
                self.fault(code, p.name, None, f"is named '{w}' but its velocity goes elsewhere", f"velocity {p.velocity.tolist()}", f"towards {w}")
        level = [w for w in named if w not in ("up", "down")]
        if p.kind == "sidestep" and abs(way[0]) < 0.7:
            self.fault(code, p.name, None, "is a sidestep that does not travel sideways", f"velocity {p.velocity.tolist()}", "mostly along X")
        elif p.kind in GROUND - {"sidestep"} and not level or p.kind in SWIM and not named:
            if way @ (0, 0, -1) < (0.3 if p.kind == "stairs" else 0.7):
                self.fault(code, p.name, None, "should travel forward; say 'back', 'left' or 'right' in its name if it does not",
                           f"velocity {p.velocity.tolist()}", "towards -Z")
        if p.kind == "stairs" and abs(way[1]) < 0.2:
            self.fault(code, p.name, None, "is on stairs but neither climbs nor descends", f"{p.velocity[1]:.2f} m/s", "up or down")

    def right(self, p, frames):
        """Which way the body's right side points, from hands and feet."""
        total = np.zeros(3)
        for left, right in self.sides():
            total += (p.world[frames, self.role[right], :3, 3] - p.world[frames, self.role[left], :3, 3]).mean(0)
        return total

    def check_turned(self, p):
        side = self.right(p, slice(None) if p.kind in TRAVEL else slice(0, 1)) * [1, 0, 1]
        if np.linalg.norm(side) > 0.05 and (angle := degrees(unit(side)[0])) > FACING_CLIP:
            self.fault("ANI-003", p.name, 0, "the body is turned away from -Z", f"{angle:.0f} degrees off", f"{FACING_CLIP} degrees")

    # ---- ANI-001 and ANI-007: feet

    def limb(self, p, role):
        return p.world[:, self.role[role], :3, 3]

    def check_planted(self, p):
        rest = self.model.rest_world
        sloped = p.kind in ("stairs", "climb")
        # Height is measured square to the travel: up from the slope of the stairs, or out from the ladder.
        out = np.array([0.0, 0, 1]) if p.kind == "climb" else UP
        if sloped and p.travel:
            out = unit(out - out @ p.velocity / p.travel**2 * p.velocity)
        limbs = self.feet + (self.hands if p.kind == "climb" else [])
        if not sloped:
            visible = self.lowest(rest[None])
            stands = visible[0] if visible is not None else min(rest[self.role[f], 1, 3] for f in self.feet)
            if not -0.03 <= stands <= (0.03 if visible is not None else 0.2):
                self.fault("ANI-007", p.name, None, "the model at rest does not stand on the floor (y = 0), so feet cannot be judged",
                           f"{stands:.2f} m", "within 0.03 m")
                return
        tracks = {l: [self.limb(p, l)] if p.kind == "climb" else self.sole(p.world, l) for l in limbs}
        height = {l: [x @ out for x in points] for l, points in tracks.items()}
        if sloped:  # nothing says where the treads are, so the lowest each part gets is taken as standing on one
            for part in ("foot", "hand"):
                alike = [l for l in limbs if l.startswith(part)]
                for k in range(min((len(height[l]) for l in alike), default=0)):
                    base = min(height[l][k].min() for l in alike)
                    for l in alike:
                        height[l][k] = height[l][k] - base
        else:
            self.check_floor(p.name, "feet", p.world, p.t)
        any_down = np.zeros(len(p.t), bool)
        for l in limbs:
            down = [h <= CONTACT for h in height[l]]
            any_down |= np.any(down, 0)
            self.check_foot(p, l, tracks[l], down)
        if p.kind in ("walk", "crouch", "stairs") and (gap := 1 - any_down.mean()) > AIRBORNE:
            self.fault("ANI-007", p.name, p.t[~any_down][0], "both feet are off the floor", f"{gap:.0%} of the clip", f"{AIRBORNE:.0%}")

    def check_foot(self, p, limb, tracks, down):
        name = limb.replace("_", " ")
        share = np.any(down, 0).mean()
        if p.kind in TRAVEL and share < (least := PLANTED.get(p.kind, PLANTED_OTHER)):
            self.fault("ANI-007", p.name, None, f"{name} is hardly ever planted, so it floats or skates", f"{share:.0%} of the clip", f"at least {least:.0%}")
        # A loop is laid end to end three times, so a plant that crosses the seam is judged whole.
        times, n = 3 if p.loop else 1, len(p.t) - 1
        slides, backs = [], []
        for track, on in zip(tracks, down):
            if p.loop:
                track = np.concatenate([track[:-1]] * times + [track[-1:]])
                on = np.concatenate([on[:-1]] * times + [on[-1:]])
            slip, back = np.full(len(track), np.inf), np.full(len(track), np.nan)
            for a, b in runs(on):
                a, b = a + (SETTLE if a else 0), b - (SETTLE if b < len(on) - 1 else 0) - WINDOW
                if b < a:
                    continue
                v = (track[a + WINDOW:b + WINDOW + 1] - track[a:b + 1]) / (WINDOW * p.dt)
                slip[a:b + 1] = np.linalg.norm(v + p.velocity, axis=1)
                back[a:b + 1] = -v @ p.velocity / max(p.travel, 1e-9)
            slides.append(slip)
            backs.append(back)
        slides, backs = np.array(slides), np.array(backs)
        best = slides.argmin(0)  # a foot rolling over its heel or toe is not sliding: judge its stillest point
        slip = slides[best, np.arange(slides.shape[1])]
        seen = np.flatnonzero(np.isfinite(slip))
        if not len(seen):
            return
        if p.kind in TRAVEL and p.travel >= 0.05:
            back = float(np.mean(backs[best[seen], seen]))
            if back < BACK_SHARE * p.travel:
                how = "moves the same way as the body" if back < -0.05 else "does not move back past the body"
                self.fault("ANI-001", p.name, (seen[0] % max(n, 1)) * p.dt, f"planted {name} {how}; the clip runs backwards, stands still, "
                           "or its velocity is wrong", f"{back:.2f} m/s back", f"about {p.travel:.2f} m/s back")
                return
        limit = max(SLIDE[0], SLIDE[1] * p.travel)
        worst = seen[slip[seen].argmax()]
        if slip[worst] > limit:
            self.fault("ANI-007", p.name, (worst % max(n, 1)) * p.dt, f"planted {name} slides", f"{slip[worst]:.2f} m/s", f"{limit:.2f} m/s")

    def sole(self, world, foot):
        """Paths of points on the sole: heel to under the ankle, then under the toe joint and ahead of it."""
        rest, f, t = self.model.rest_world, self.role[foot], self.role.get("toe" + foot[4:])
        ahead = np.array([0.0, 0, -1]) if t is None else unit((rest[t] - rest[f])[:3, 3] * [1, 0, 1])
        spots = [(f, -0.07), (f, -0.035), (f, 0)] + ([] if t is None else [(t, 0), (t, 0.05)])
        out = []
        for bone, step in spots:
            at = rest[bone][:3, 3] * [1, 0, 1] + ahead * step
            out.append(world[:, bone, :3] @ np.linalg.inv(rest[bone]) @ [*at, 1])
        return out

    def lowest(self, world):
        """Lowest visible point of any foot or toe over time, or None if feet have no geometry of their own."""
        found = []
        for r in self.role:
            if r.split("_")[0] in ("foot", "toe") and len(v := self.model.points(self.role[r])):
                m = world[:, self.role[r]]
                found.append((m[:, 1, :3] @ v.T).min(1) + m[:, 1, 3])
        return np.min(found, 0) if found else None

    def check_floor(self, clip, what, world, t):
        low = self.lowest(world)
        if low is None:  # only the ankle and toe joints are sure; the heel and tip are guesses
            low = np.min([x[:, 1] for f in self.feet for x in self.sole(world, f)[2:4]], 0)
        k = int(low.argmin())
        if low[k] < -FLOOR:
            self.fault("ANI-007", clip, t[k], f"{what} go through the floor", f"{-low[k]:.3f} m deep", f"{FLOOR:.3f} m")

    # ---- ANI-002

    def check_strokes(self, p):
        exempt = p.spec.get("exempt", {})
        for k, why in exempt.items():
            self.note(f"[{p.name}] {k} not checked: {why}")
        if p.travel < 0.05 or not {"hips", "head"} <= self.role.keys():
            return
        way, hips = p.velocity / p.travel, self.limb(p, "hips")
        body = self.limb(p, "head") - hips
        along = (body @ way) / np.linalg.norm(body, axis=1)
        if "head_leads" not in exempt:
            k = int(along.argmin())
            if degrees(along.mean()) > 60 or along[k] <= 0:
                self.fault("ANI-002", p.name, p.t[k], "the head does not lead", f"{degrees(along[k]):.0f} degrees from travel", "60 degrees on average, never past 90")
        if "strokes" in exempt:
            return
        axis, side = unit(body.mean(0)), unit(self.right(p, slice(None)))
        belly = np.cross(axis, side)
        for r in self.hands + self.feet:
            name, limb = r.replace("_", " "), self.limb(p, r) - hips
            back = -(limb @ way)
            if np.ptp(back) < STROKE:
                if r in self.hands:
                    self.fault("ANI-002", p.name, None, f"{name} makes no stroke", f"{np.ptp(back):.2f} m", f"at least {STROKE:.2f} m")
                else:
                    self.note(f"[{p.name}] {name} only flutters ({np.ptp(back):.2f} m), so its push was not judged")
                continue
            speed = np.gradient(np.concatenate([back[-3:-1], back, back[1:3]]), p.dt)[2:-2] if p.loop else np.gradient(back, p.dt)
            edge = 0.05 * np.abs(speed).max()
            push, ret = speed > edge, speed < -edge
            if not push.any() or not ret.any():
                self.fault("ANI-002", p.name, None, f"{name} never pushes back and returns")
                continue
            start = p.t[push][0]
            if r in self.hands:
                # Hands push wide or deep and come back close or high. Played backwards, this swaps over.
                reach = limb @ belly + np.abs(limb @ side)
                gain = reach[push].mean() - reach[ret].mean()
                if gain < HAND_REACH:
                    self.fault("ANI-002", p.name, start, f"{name} moves back while tucked in or raised and forward while reaching out: "
                               "the stroke pushes the same way as travel", f"{gain:.2f} m further out when pushing", f"at least {HAND_REACH:.2f} m")
                elif p.kind == "swim" and speed.max() < HAND_SPEED * p.travel:
                    self.fault("ANI-002", p.name, p.t[speed.argmax()], f"{name} pushes back too slowly to drive the body",
                               f"{speed.max():.2f} m/s", f"at least {HAND_SPEED * p.travel:.2f} m/s")
            elif (ratio := speed[push].mean() / -speed[ret].mean()) < KICK:
                self.fault("ANI-002", p.name, start, f"{name} kicks back no faster than it returns, so the kick pushes the same way as travel",
                           f"{ratio:.2f} times as fast", f"at least {KICK:.2f} times")

    # ---- ANI-004

    def check_start_end(self, p):
        spec, own = p.spec, []
        name = set(words(p.name)) - {"idle"}
        first, last = spec.get("start_pose"), spec.get("end_pose")
        for key, k in (("start_pose", 0), ("end_pose", -1)):
            if key not in spec or spec[key] not in self.poses:
                continue
            given = self.side.get("poses", {}).get(spec[key])
            if isinstance(given, dict) and "clip" in given:
                own.append(self.plays[given["clip"]].clip is p.clip)
            else:
                own.append(False)
            d, node = self.apart(p.world[k], self.poses[spec[key]])
            if d > POSE:
                self.fault("ANI-004", p.name, p.t[k], f"does not {'start' if k == 0 else 'end'} in pose '{spec[key]}'; '{node}' is furthest off",
                           f"{d:.2f} m", f"{POSE:.2f} m")
        if p.kind not in POSED:
            return
        if own and all(own):
            self.fault("ANI-004", p.name, None, "is only compared with itself; take at least one of its poses from another clip or from 'rest'")
        if first != last and first in self.poses and last in self.poses:
            d, _ = self.apart(self.poses[first], self.poses[last])
            if d < MOVES:
                self.fault("ANI-004", p.name, None, f"poses '{first}' and '{last}' are the same", f"{d:.3f} m apart", f"at least {MOVES:.2f} m")
        if p.kind == "action" and "sit" in name and not name & {"up", "stand"}:
            self.expect(p, "stand", "sit")
        elif p.kind == "action" and "stand" in name and "up" in name:
            self.expect(p, None, "stand")
            if str(first).startswith("stand"):
                self.fault("ANI-004", p.name, 0, "stands up from standing", f"'{first}'", "a lower pose")
        elif p.kind == "door":
            closing = name & {"close", "closing", "shut"} and "open" not in name
            self.expect(p, None if closing else "shut", "shut" if closing else None)
            if closing and first == "shut":
                self.fault("ANI-004", p.name, 0, "closes a door that is already shut", "'shut'", "an open pose")
            most = np.linalg.norm(self.track - self.track[0], axis=-1).max()
            if most < MOVES:
                self.fault("ANI-004", p.name, None, "the door hardly moves", f"{most:.3f} m", f"at least {MOVES:.2f} m")

    def expect(self, p, start, end):
        for want, key, at in ((start, "start_pose", 0), (end, "end_pose", -1)):
            if want and not p.spec[key].startswith(want):
                self.fault("ANI-004", p.name, p.t[at], f"must {key.split('_')[0]} in pose '{want}'", f"'{p.spec[key]}'", f"'{want}'")

    # ---- ANI-005

    def check_events(self, p):
        events = p.spec.get("events", [])
        for a, b in zip(events, events[1:]):
            if b["time"] <= a["time"]:
                self.fault("ANI-005", p.name, b["time"], f"'{b['name']}' happens before '{a['name']}', against the listed order",
                           f"{b['time']:.2f} s", f"after {a['time']:.2f} s")
        when = {}
        for e in events:
            when.setdefault(e["name"], e["time"])
            if not 0 <= e["time"] <= p.duration + 1e-3:
                self.fault("ANI-005", p.name, e["time"], f"'{e['name']}' falls outside the clip", f"{e['time']:.2f} s", f"0 to {p.duration:.2f} s")
                continue
            absent = [n for n in e.get("touch", []) + [e.get("node")] if n and n not in self.index]
            if absent:
                self.fault("SIDECAR", p.name, e["time"], f"event '{e['name']}' names '{absent[0]}', which is not in the model")
                continue
            k = int(np.abs(p.t - e["time"]).argmin())
            if "touch" in e:
                a, b = (p.world[k, self.index[n], :3, 3] for n in e["touch"])
                if (d := np.linalg.norm(a - b)) > TOUCH:
                    self.fault("ANI-007", p.name, e["time"], f"'{e['touch'][0]}' misses '{e['touch'][1]}' at '{e['name']}'", f"{d:.2f} m apart", f"{TOUCH:.2f} m")
            if "node" in e:
                self.check_event_motion(p, e)
        for a, b in ORDER:
            if a in when and b in when and when[a] >= when[b]:
                self.fault("ANI-005", p.name, when[b], f"'{b}' cannot come before '{a}'", f"{when[b]:.2f} s", f"after {when[a]:.2f} s")

    def check_event_motion(self, p, e):
        """A part must really start or stop moving, relative to its parent, at the event's time."""
        i = self.index[e["node"]]
        local = np.array(self.model.local(p.pose))[:, i][:, None]
        spots = np.einsum("tnij,kj->tki", local[..., :3, :], [[0, 0, 0, 1], [0.1, 0, 0, 1], [0, 0.1, 0, 1]])
        moving = np.linalg.norm(np.diff(spots, axis=0), axis=-1).max(1) / p.dt > 0.05
        times = [p.t[a] if e["does"] == "starts" else p.t[b + 1] for a, b in runs(moving)]
        off = min((abs(t - e["time"]) for t in times), default=None)
        if off is None or off > EVENT_SLACK:
            self.fault("ANI-005", p.name, e["time"], f"'{e['node']}' does not {e['does'][:-1]} moving at '{e['name']}'",
                       "it never moves" if off is None else f"{off:.2f} s away", f"{EVENT_SLACK:.2f} s")

    # ---- ANI-007: jumps

    def spikes(self, track, loop):
        """Largest motion that fits neither the motion before it nor after it: (metres out of line, limit, sample, point)."""
        k, pad = WINDOW, 2 * WINDOW
        if loop:
            seam, reach = track[0] - track[-1], np.arange(-2 * k, 0) % (len(track) - 1)
            before, after = track[reach] + seam, track[(np.arange(1, 2 * k + 1)) % (len(track) - 1)] - seam
        else:
            before, after = np.repeat(track[:1], pad, 0), np.repeat(track[-1:], pad, 0)
        full = np.concatenate([before, track, after])
        d = full[k:] - full[:-k]
        mid, prev, following = d[k:-k], d[:-2 * k], d[2 * k:]
        # Steady speed-up gives opposite differences, a sudden stop gives one zero; only a jump gives two alike.
        out = np.sqrt(np.maximum(np.sum((mid - prev) * (mid - following), -1), 0))
        near = np.maximum(np.linalg.norm(prev, axis=-1), np.linalg.norm(following, axis=-1))
        quick = set(self.model.under(self.role[r] for r in self.feet + self.hands))
        least = np.repeat([JUMP[i in quick] for i in self.moving], 3)
        limit = np.maximum(least, JUMP[2] * near)
        at = np.unravel_index((out / limit).argmax(), out.shape)
        i = int(np.clip(at[0] + k + k // 2 - pad, 0, len(track) - 1))
        return out[at], limit[at], i, int(at[1])

    def check_jumps(self, p):
        if p.duration == 0:
            return
        out, limit, i, point = self.spikes(self.track, p.loop)
        if out > limit:
            self.fault("ANI-007", p.name, p.t[i], f"'{self.model.names[self.moving[point // 3]]}' jumps", f"{out:.2f} m out of line", f"{limit:.2f} m")
        elif self.role and len(p.t) > WINDOW and p.kind not in ("door", "mechanism"):
            speed = np.linalg.norm(self.track[WINDOW:] - self.track[:-WINDOW], axis=-1) / (WINDOW * p.dt)
            a, b = np.unravel_index(speed.argmax(), speed.shape)
            if speed[a, b] > LIMB_SPEED:
                self.fault("ANI-007", p.name, p.t[a], f"'{self.model.names[self.moving[b // 3]]}' moves impossibly fast", f"{speed[a, b]:.1f} m/s", f"{LIMB_SPEED:.1f} m/s")
        if p.loop:
            gap = np.linalg.norm(self.track[-1] - self.track[0], axis=-1)
            if gap.max() > SEAM:
                self.fault("ANI-007", p.name, p.duration, f"the loop does not join: '{self.model.names[self.moving[gap.argmax() // 3]]}' pops "
                           "(the last frame must equal the first, and the body must stay in place)", f"{gap.max():.3f} m", f"{SEAM:.3f} m")
            if p.clip.start > 0.005:
                self.fault("ANI-007", p.name, 0, "the loop freezes at its start: its first key is late", f"{p.clip.start:.3f} s", "0.005 s")
        source = words(p.clip.name)
        if not p.loop and source and {source[0], source[-1]} & {"loop", "cycle"}:
            self.fault("ANI-007", p.name, None, "Godot will loop this clip because of its name, but the sidecar says it does not loop")

    def check_transition(self, a, b, spec):
        length = spec["blend"]
        if "from" in spec:
            self.note(f"[{a.name} > {b.name}] tested only from the end, because the sidecar allows it only there")
        points = [("end", a.duration)] if "from" in spec else [("start", 0), ("middle", a.duration / 2), ("end", a.duration)]
        nodes = self.model.under(a.clip.nodes | b.clip.nodes)
        t = np.linspace(0, length, int(length / STEP) + 2)
        w = np.clip(t / length, 0, 1) if length else np.ones(len(t))
        name, limit = f"{a.name} > {b.name}", BLEND[0] + BLEND[1] * max(length - BLEND[2], 0)
        for label, at in points:
            begin = at / a.duration * b.duration % max(b.duration, 1e-9) if spec.get("sync") and a.duration else 0
            pa, pb = a.at(at + t), b.at(begin + t)
            wa, wb = (self.probes(nodes, self.model.world(x)) for x in (pa, pb))
            gap = np.linalg.norm(wa - wb, axis=-1).max(0)
            if gap.max() > limit:
                self.fault("ANI-007", name, at, f"'{self.model.names[nodes[gap.argmax() // 3]]}' jumps when changing at the {label}: "
                           f"the poses are too far apart for a {length:.2f} s blend", f"{gap.max():.2f} m apart", f"{limit:.2f} m")
            if self.feet and not {a.kind, b.kind} & (SWIM | {"stairs", "climb", "door", "mechanism"}):
                self.check_floor(name, f"feet (changing at the {label})", self.model.world(blend(pa, pb, w)), at + t)


def find(paths):
    """(glb files, faults for things that cannot be checked, paths that held nothing)"""
    files, faults, empty = [], [], []
    for path in map(Path, paths):
        if path.suffix == ".glb":
            files.append(path)  # a named file that is missing is reported as a fault when it is opened
            continue
        here = sorted(path.rglob("*.glb")) if path.is_dir() else []
        files += here
        for lone in sorted(path.rglob("*.gltf")) if path.is_dir() else []:
            faults.append(Fault("GLB", str(lone), None, None, "is a .gltf, which is not checked; export a .glb"))
        for side in sorted(path.rglob("*.anim.json")) if path.is_dir() else []:
            if not side.with_name(side.name[:-len(".anim.json")] + ".glb").exists():
                faults.append(Fault("SIDECAR", str(side), None, None, "has no .glb beside it"))
        if not here:
            empty.append(str(path))
    return list(dict.fromkeys(files)), faults, empty


def main(argv=None):
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument("paths", nargs="+")
    a.add_argument("--json", metavar="OUT")
    a.add_argument("--allow-empty", action="store_true", help="exit 0 when a path holds no .glb")
    a = a.parse_args(argv)
    files, faults, empty = find(a.paths)
    notes, clips = [], 0
    for f in files:
        c = Checker(f).run()
        faults += c.faults
        notes += c.notes
        clips += len(c.plays)
        if not c.faults:
            print(f"ok {f}: {len(c.plays)} clips")
    for n in notes:
        print(f"note {n}")
    for f in faults:
        print(f)
    for e in empty:
        print(f"nothing checked: no .glb in {e}")
    print(f"{len(files)} models, {clips} clips, {len(faults)} faults")
    status = 1 if faults else 2 if empty and not a.allow_empty else 0
    if a.json:
        report = {"status": status, "models": list(map(str, files)), "clips": clips, "nothing_checked": empty,
                  "notes": notes, "faults": [asdict(f) for f in faults]}
        Path(a.json).write_text(json.dumps(report, indent=1), encoding="utf-8")
    return status


if __name__ == "__main__":
    sys.exit(main())
