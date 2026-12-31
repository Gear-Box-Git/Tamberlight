"""Bank `fight`: guns, their moving parts, what bullets do, thrown things and blows.

Run: python art/audio/gen_fight.py

A shot is put together from what makes the noise: the blast at the muzzle, the crack of a fast bullet,
the action of the gun, and the place it goes off in. Nothing is recorded.
"""
from multiprocessing import Pool
import numpy as np
from gen_world import air, burst, grit, metal, mix, motor, norm, thud
from tl_audio import SR, Bank, band, noise, reverb, rng, soft, t

B = Bank("fight")


def blast(name, body, dec, bright, dirt=0.8):
    """Muzzle gas: a pressure pulse that sags to `body` Hz, under torn noise."""
    tt = t(dec * 8)
    r = rng("blast" + name)
    f = body * r.uniform(0.95, 1.05) * (1 + 2.2 * np.exp(-tt / 0.006))
    low = np.sin(2 * np.pi * np.cumsum(f) / SR + 0.6) * np.exp(-tt / dec) * np.minimum(1, tt / 0.0004)
    torn = band(noise(dec * 8, name + "torn", -2.5), body * 1.5, bright) * np.exp(-tt / (dec * 0.45)) * np.minimum(1, tt / 0.0002)
    return norm(soft(norm(low) + dirt * norm(torn), 2.2))


def crack(name, bright=14000):
    """A bullet faster than sound."""
    return burst(name + "crack", 0.0016, 1800, bright, 0.00006)


def tail(x, name, secs, wet, bright=2600):
    """The place answering: a couple of hard walls, then the rest of the room."""
    r = rng("tail" + name)
    back = [(band(x, 120, 2400), d, g) for d, g in zip(r.uniform(0.03, 0.11, 3), (0.16, 0.11, 0.08))]
    return norm(reverb(mix((x, 0, 1), *back), secs, name, bright, wet)[:, 0])


def shot(name, body, dec, bright, supersonic=0.6, action=0.12, room=0.7, wet=0.22, clack=(900, 6500)):
    parts = [(blast(name, body, dec, bright), 0, 1.0), (metal(name + "act", *clack, 7, 0.018, 1.4), 0.028, action),
             (metal(name + "act2", clack[0] * 0.8, clack[1], 6, 0.02, 1.2), 0.062, action * 0.8)]
    if supersonic:
        parts.append((crack(name), 0, supersonic))
    return tail(mix(*parts), name, room, wet)


SHOTS = {
    # id: body Hz, seconds of blast, brightest Hz, crack, action, room, wet
    "pistol": (150, 0.030, 7000, 0.25, 0.16, 0.5, 0.18), "short": (165, 0.026, 7500, 0.35, 0.16, 0.45, 0.16),
    "shotgun": (78, 0.062, 5200, 0.0, 0.10, 0.8, 0.24), "rifle": (112, 0.040, 9000, 0.75, 0.12, 0.8, 0.22),
    "long": (72, 0.075, 8000, 0.95, 0.06, 1.3, 0.30), "support": (96, 0.046, 7600, 0.65, 0.16, 0.7, 0.20),
}


def beam(name):
    """Stored charge let go: a hard snap, and air closing on a hot line. No falling whistle."""
    tt = t(0.22)
    buzz = np.sign(np.sin(2 * np.pi * 118 * tt)) * 0.4 + np.sin(2 * np.pi * 236 * tt)
    hum = band(buzz * np.exp(-tt / 0.045), 90, 2600)
    return tail(mix((crack(name, 16000), 0, 0.9), (norm(hum), 0.001, 0.55), (burst(name + "air", 0.03, 500, 7000, 0.002), 0.002, 0.5),
                    (thud(name, 95, 0.03), 0, 0.6)), name, 0.35, 0.14, 4000)


def rail(name):
    return tail(mix((crack(name, 17000), 0, 1.0), (blast(name, 60, 0.05, 5000, 0.5), 0, 0.8), (metal(name, 380, 5200, 9, 0.12, 1.2), 0.002, 0.35)), name, 1.0, 0.24)


def far(name):
    """The same shot from a long way off: no crack left, only weight and echo."""
    x = band(blast(name, 85, 0.07, 1500, 0.6), 45, 900)
    r = rng("far" + name)
    echo = [(x, a, g) for a, g in zip(np.cumsum(r.uniform(0.09, 0.22, 4)), (0.4, 0.28, 0.17, 0.1))]
    return norm(reverb(mix((x, 0, 1), *echo), 2.2, name, 900, 0.55)[:, 0])


def boom(name, body=42, dec=0.16, debris=0.5):
    x = mix((blast(name, body, dec, 5000, 0.9), 0, 1), (crack(name), 0, 0.5), (grit(name, [(0, 0), (0.15, 1), (1.3, 0)], 420, 400, 5000), 0.08, 0.22 * debris * 2))
    return tail(x, name, 1.6, 0.34, 2200)


def click(name, lo, hi, dec=0.012, weight=0.0):
    x = metal(name, lo, hi, 6, dec, 1.6)
    return norm(mix((x, 0, 1), (thud(name, 130, 0.02), 0, weight))) if weight else x


def make(job):
    sid, how = job
    return sid, how[0](*how[1:])


JOBS, SAVE = [], {}


def add(sid, takes, how, **save):
    for i in range(1, takes + 1):
        full = f"{sid}.{i}" if takes > 1 else sid
        JOBS.append((full, (how[0], full, *how[1:])))
        SAVE[full] = save


def two(name, a, b, gap, weight=0.3):
    return norm(mix((click(name + "a", *a), 0, 0.8), (click(name + "b", *b, weight=weight), gap, 1)))


def slide(name, secs, lo, hi):
    """Metal running along metal, then stopping."""
    s = air(name, [(0, 0), (secs * 0.3, 1), (secs, 0.2)], lo, hi, 0.5)
    return norm(mix((s, 0, 0.45), (click(name, 700, 7000, 0.02, 0.4), secs * 0.92, 1)))


def flesh(name):
    return norm(mix((thud(name, 72, 0.045, 0.7), 0, 1), (burst(name + "wet", 0.02, 300, 2600, 0.003, -3), 0.004, 0.5)))


def plate(name):
    return norm(mix((metal(name, 620, 7000, 9, 0.05, 1.3), 0, 0.8), (thud(name, 110, 0.035), 0, 0.8), (grit(name, [(0, 1), (0.12, 0)], 300, 2000, 8000), 0.005, 0.25)))


def wall(name):
    return norm(mix((burst(name, 0.007, 700, 9000, 0.0002), 0, 1), (thud(name, 160, 0.02), 0, 0.5), (grit(name, [(0, 1), (0.3, 0)], 200, 1200, 7000), 0.012, 0.3)))


def swing(name):
    return air(name, [(0, 0), (0.09, 1), (0.22, 0)], 350, 2600, 0.1)


def hiss(name, secs):
    """Gas let out all at once."""
    return air(name, [(0, 0), (0.03, 1), (secs * 0.4, 0.6), (secs, 0)], 500, 6500, 0.4)


def pulse(name):
    return tail(mix((crack(name), 0, 0.5), (norm(motor(name, 0.7, 62, 10, 0.02, 0.3, [(0, 1.6), (0.7, 0.5)]) * np.exp(-t(0.7) / 0.2)), 0, 1)), name, 0.8, 0.3)


for kind, how in SHOTS.items():
    add("gun/" + kind, 4, (shot, *how), bus="World", radius=14)
add("gun/launcher", 3, (shot, 66, 0.055, 2600, 0.0, 0.22, 0.6, 0.2), bus="World", radius=12)
add("gun/beam", 4, (beam,), bus="World", radius=8, gain=-3)
add("gun/rail", 3, (rail,), bus="World", radius=14)
add("gun/torch", 3, (hiss, 0.18), bus="World", radius=4, gain=-8)
add("gun/far", 4, (far,), bus="World", radius=60, gain=-6)
add("gun/empty", 2, (click, 1500, 8000, 0.007), bus="World", radius=2, gain=-8)
add("gun/hot", 2, (click, 500, 3000, 0.03), bus="World", radius=2, gain=-8)
add("gun/lever", 2, (click, 1900, 9000, 0.006), bus="World", radius=2, gain=-10)
add("gun/jam", 2, (two, (500, 4200, 0.02), (380, 3000, 0.03), 0.045), bus="World", radius=2, gain=-3)
add("gun/bolt", 3, (two, (820, 6800, 0.018), (640, 6000, 0.022), 0.13), bus="World", radius=2, gain=-4)
add("gun/mag_out", 2, (slide, 0.16, 900, 5000), bus="World", radius=2, gain=-6)
add("gun/mag_in", 2, (slide, 0.12, 700, 4200), bus="World", radius=2, gain=-4)
add("gun/open", 2, (two, (700, 5000, 0.02), (300, 2600, 0.04), 0.09), bus="World", radius=2, gain=-5)
add("gun/close", 2, (two, (420, 4000, 0.03), (520, 5200, 0.03), 0.03), bus="World", radius=2, gain=-4)
add("gun/round_in", 3, (slide, 0.07, 1200, 6000), bus="World", radius=2, gain=-7)
add("hit/body", 4, (flesh,), bus="World", radius=4, gain=-2)
add("hit/plate", 4, (plate,), bus="World", radius=5, gain=-1)
add("hit/wall", 5, (wall,), bus="World", radius=5, gain=-5)
add("hit/fall", 2, (flesh,), bus="World", radius=4, gain=-1)
add("melee/swing", 3, (swing,), bus="World", radius=2, gain=-9)
add("melee/throw", 2, (swing,), bus="World", radius=2, gain=-10)
add("melee/flare", 1, (shot, 120, 0.05, 2400, 0.0, 0.05, 0.9, 0.3), bus="World", radius=12, gain=-3)
add("blast/frag", 3, (boom,), bus="World", radius=30)
add("blast/flash", 2, (boom, 70, 0.07, 0.1), bus="World", radius=25)
add("blast/pulse", 1, (pulse,), bus="World", radius=15)
add("blast/smoke", 1, (hiss, 2.6), bus="World", radius=5)


if __name__ == "__main__":
    with Pool(4) as pool:
        made = pool.map(make, JOBS)
    for sid, x in made:
        B.save(sid, x, **SAVE[sid])
    B.close()
