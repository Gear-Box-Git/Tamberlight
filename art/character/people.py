"""Who the people are, as a table of target weights, and `shaped(name)` which turns one into a body.

Macro values follow MakeHuman: muscle and weight 0..1 with 0.5 average, race weights are normalised,
age in years (25 is the "young" target, 90 is "old"). `face` holds plain detail targets.
Add a person by adding a line.
"""
from collections import namedtuple
from functools import lru_cache
from itertools import product

import numpy as np

import mh

Body = namedtuple("Body", "verts joints faces uvs weights names")


def both(name, w, skew=0.0):
    """A left/right pair of targets, with the left side `skew` stronger than the right."""
    d, t = name.split("/")
    return {f"{d}/l-{t}": w * (1 + skew), f"{d}/r-{t}": w * (1 - skew)}


PEOPLE = {
    "body_m": dict(
        gender="male", age=36, muscle=0.52, weight=0.56, race=dict(caucasian=1), height=1.78,
        skin="middleage_caucasian_male", aged=0.3, skin_mul=(1.0, 0.97, 0.95), stubble=0.55, grey=0.0,
        eyes="brownlight", brows="eyebrow001", lashes="eyelashes02", hair="short01", hair_rgb=(70, 50, 36),
        face={"nose/nose-hump-incr": 0.35, "nose/nose-width2-incr": 0.25, "asym/asym-nose-1-l": 0.35,
              "asym/asym-jaw-1-r": 0.3, "asym/asym-brown-1-l": 0.35, "chin/chin-width-incr": 0.25,
              "head/head-rectangular": 0.35, "head/head-age-incr": 0.3, "mouth/mouth-scale-horiz-incr": 0.2,
              **both("eyes/eye-bag-incr", 0.35, 0.2), **both("eyes/eye-height2-decr", 0.25, 0.3),
              **both("ears/ear-wing-incr", 0.3, 0.2), **both("cheek/cheek-volume-decr", 0.2, 0.2)}),
    "body_f": dict(
        gender="female", age=36, muscle=0.5, weight=0.55, race=dict(caucasian=0.85, african=0.15), height=1.67,
        skin="middleage_caucasian_female", aged=0.35, skin_mul=(0.97, 0.93, 0.9), stubble=0, grey=0.0,
        eyes="green", brows="eyebrow001", lashes="eyelashes01", hair="ponytail01", hair_rgb=(92, 58, 38),
        face={"nose/nose-point-up": 0.15, "nose/nose-width3-incr": 0.35, "asym/asym-mouth-1-l": 0.3,
              "asym/asym-eye-3-r": 0.3, "asym/asym-cheek-1-l": 0.35, "head/head-round": 0.35, "head/head-age-incr": 0.35,
              "chin/chin-width-incr": 0.3, **both("eyes/eye-bag-incr", 0.3, 0.25),
              **both("eyes/eye-scale-decr", 0.3, 0.1), **both("cheek/cheek-volume-incr", 0.2, 0.2)}),
    "body_m2": dict(
        gender="male", age=64, muscle=0.42, weight=1.0, race=dict(african=0.9, caucasian=0.1), height=1.75,
        skin="old_african_male", skin_mul=(0.90, 1.02, 1.12), stubble=0.5, grey=0.85,
        eyes="darkbrown", brows="eyebrow009", lashes="eyelashes02", hair="cropped", hair_rgb=(46, 42, 40),
        face={"nose/nose-width1-incr": 0.2, "asym/asym-nose-2-r": 0.3, "asym/asym-jaw-2-l": 0.3,
              "asym/asym-brown-2-r": 0.35, "head/head-fat-incr": 0.6, "head/head-age-incr": 0.8, "stomach/stomach-pregnant-incr": 0.3, "neck/neck-double-incr": 0.5,
              **both("eyes/eye-bag-incr", 0.5, 0.2), **both("eyes/eye-height2-decr", 0.2, 0.3),
              **both("cheek/cheek-volume-incr", 0.25, 0.15)}),
    "body_f2": dict(
        gender="female", age=50, muscle=0.62, weight=0.36, race=dict(asian=1), height=1.61,
        skin="middleage_asian_female", aged=0.6, skin_mul=(0.97, 0.95, 0.91), stubble=0, grey=0.04,
        eyes="darkbrown", brows="eyebrow010", lashes="eyelashes01", hair="rehmanpolanski_hair_bun_brown", hair_rgb=(40, 34, 31),
        face={"nose/nose-width2-incr": 0.2, "asym/asym-nose-3-l": 0.3, "asym/asym-mouth-2-r": 0.3,
              "asym/asym-eye-1-l": 0.3, "head/head-oval": 0.25, "chin/chin-prominent-incr": 0.2,
              **both("cheek/cheek-bones-incr", 0.4, 0.1), **both("cheek/cheek-volume-decr", 0.35, 0.2),
              **both("eyes/eye-bag-incr", 0.6, 0.2),
              "mouth/mouth-laugh-lines-in": 0.4, "head/head-age-incr": 0.6}),
}


def _tri(x, lo, mid, hi):
    """Split a 0..1 slider between min / average / max targets."""
    x = min(max(x, 0.0), 1.0)
    out = {lo: max(0, 1 - 2 * x), hi: max(0, 2 * x - 1)}
    out[mid] = 1 - out[lo] - out[hi]
    return {k: w for k, w in out.items() if w > 1e-6}


def targets(p, height=0.0):
    """MakeHuman's macro blend for a person. height -1..1 mixes the min/max height targets."""
    old = min(max((p["age"] - 25) / 65, 0), 1)
    ages = {k: w for k, w in (("young", 1 - old), ("old", old)) if w > 0}
    g, out = p["gender"], {}
    total = sum(p["race"].values())
    for (r, rw), (a, aw) in product(p["race"].items(), ages.items()):
        out[f"macrodetails/{r}-{g}-{a}"] = rw / total * aw
    muscle = _tri(p["muscle"], "minmuscle", "averagemuscle", "maxmuscle")
    weight = _tri(p["weight"], "minweight", "averageweight", "maxweight")
    for (a, aw), (m, mw), (k, kw) in product(ages.items(), muscle.items(), weight.items()):
        w = aw * mw * kw
        out[f"macrodetails/universal-{g}-{a}-{m}-{k}"] = w
        if height:
            out[f"macrodetails/height/{g}-{a}-{m}-{k}-{'max' if height > 0 else 'min'}height"] = w * abs(height)
    return {**out, **p["face"]}


@lru_cache(None)
def base():
    return mh.load_base()


@lru_cache(None)
def base_weights():
    return mh.load_weights(len(base()[0]))


@lru_cache(None)
def shaped(name):
    """The person `name` in game axes, feet on y=0, in the rest (A) pose.

    verts   (19158, 3) metres. 0..13379 is the bare body, the rest MakeHuman helpers and joint cubes.
    joints  {joint name: (3,)} rest positions, same axes.
    faces   (13378, 4, 2) body quads, [..., 0] indexes verts and weights, [..., 1] indexes uvs.
    uvs     (21334, 2) with v up (flip v for glTF).
    weights (19158, 53) in the order of `names` (= mh.joint_order()).
    """
    b, uv, faces, groups = base()
    p = PEOPLE[name]

    def tall(h):
        v = mh.shape(b, targets(p, h))
        return v, (v[:13380, 1].max() - v[:13380, 1].min()) * 0.1

    lo, hi = -1.0, 1.0
    for _ in range(12):
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if tall(mid)[1] < p["height"] else (lo, mid)
    v, got = tall((lo + hi) / 2)
    v = v * (p["height"] / got)     # only bites when the height targets run out
    joints, floor = mh.joints(v, faces, groups)
    g = mh.to_game(v) - floor
    names, w = base_weights()
    body = np.array([f for f, k in zip(faces, groups) if k == "body"])
    return Body(g, joints, body, uv, w, names)
