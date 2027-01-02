"""Marker poles that lead off over open ground, the way drivers mark a road that dust or snow keeps wiping out.

They give bare land a scale: each pole is as tall as a tall person, and the gaps between them grow smaller with distance.
"""
import numpy as np

from .mesh import Mesh, ry

TALL, DEEP = 2.3, 2.5      # metres over the yard's level, and below it: the land may fall away by as much


def poles(path, step=9.0):
    """Where the poles of a marked way stand: [(x, z, turn)] every `step` metres along `path`, [(x, z), ...]."""
    q = np.asarray(path, float)
    run = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(q, axis=0), axis=1))])
    at = np.arange(0, run[-1] + 0.01, step)
    x, z = (np.interp(at, run, q[:, k]) for k in (0, 1))
    return [(a, b, 23.0 * i % 60 - 30) for i, (a, b) in enumerate(zip(x, z))]


def waymarks(p, name, path, step=9.0, color="#C8502A", pale="#E6E0D2"):
    """One line of poles along `path`, as a model `name` of its own. Every third bears a tin arrow back to the yard."""
    m = Mesh()
    first = np.asarray(path[0], float)
    for i, (x, z, turn) in enumerate(poles(path, step)):
        lean = np.array([0.03 * np.sin(2.1 * i), 1.0, 0.03 * np.cos(1.7 * i)])
        foot = np.array([x, 0.0, z])
        on = lambda y: foot + lean * y
        m.rod("steel_dark", on(-DEEP), on(TALL), 0.032, seg=10, caps=True)
        for k, y in enumerate((1.05, 1.30, 1.55, 1.80, 2.05)):
            m.rod("white", on(y), on(y + 0.25), 0.038, seg=12, caps=True, color=pale if k % 2 else color)
        m.rod("lamp_amber", on(TALL), on(TALL + 0.07), 0.03, seg=10, caps=True)
        if i % 3 == 1:
            away = first - (x, z)
            r = ry(float(np.degrees(np.arctan2(-away[1], away[0]))))      # +X of the arrow points home
            m.prism("white", [(-0.28, -0.09), (0.16, -0.09), (0.34, 0.0), (0.16, 0.09), (-0.28, 0.09)], 0.008, on(0.84) + r @ np.array([0, 0, 0.036]), r @ np.array([[1.0, 0, 0], [0, 0, -1], [0, 1, 0]]), color=pale)
        m.collide((0.12, TALL + DEEP, 0.12), foot + [0, (TALL - DEEP) / 2, 0])
    p.own_mesh(name, m)
