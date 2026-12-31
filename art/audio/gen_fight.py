"""Bank `fight`: guns, what bullets do, thrown things and blows, care of wounds, gear, and being hurt.

Run: python art/audio/gen_fight.py

A shot is put together from what makes the noise: the blast at the muzzle, the crack of a fast bullet,
the action of the gun, and the place it goes off in. Nothing is recorded.
"""
from multiprocessing import Pool
import numpy as np
from gen_world import air, burst, grit, metal, mix, motor, norm, rattle, rustle, thud
from tl_audio import SR, Bank, band, env, noise, reverb, rng, soft, t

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
    x = how[0](*how[1:])
    n = min(int(0.06 * SR), len(x) // 3)
    x[-n:] *= np.linspace(1, 0, n)[(...,) + (None,) * (x.ndim - 1)] ** 2
    return sid, x


JOBS, SAVE = [], {}


def add(sid, takes, how, **save):
    for i in range(1, takes + 1):
        full = f"{sid}.{i}" if takes > 1 else sid
        JOBS.append((full, (how[0], full, *how[1:])))
        # The codec overshoots sharp starts by up to 1.5 dB, so all keep that much room and get it back when played.
        SAVE[full] = save if "peak" in save else save | {"peak": -2.5, "gain": save.get("gain", 0) + 1.5}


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


def goes_by(name):
    """A bullet that just misses: its crack, then the air it tore closing behind it."""
    return norm(mix((crack(name, 12000), 0, 0.8), (air(name, [(0, 1), (0.05, 0.5), (0.16, 0)], 900, 5200, 0.05), 0.002, 0.6), (air(name + "low", [(0, 0), (0.03, 1), (0.12, 0)], 200, 900, 0.05), 0.004, 0.4)))


def mark(name, f, dec):
    """A dull knock at the ear: a shot of one's own found somebody."""
    return norm(mix((thud(name, f, dec, 0.4), 0, 1), (click(name, 1100, 5200, 0.006), 0, 0.35)))


def wall(name):
    return norm(mix((burst(name, 0.007, 700, 9000, 0.0002), 0, 1), (thud(name, 160, 0.02), 0, 0.5), (grit(name, [(0, 1), (0.3, 0)], 200, 1200, 7000), 0.012, 0.3)))


def swing(name):
    return air(name, [(0, 0), (0.09, 1), (0.22, 0)], 350, 2600, 0.1)


def hiss(name, secs):
    """Gas let out all at once."""
    return air(name, [(0, 0), (0.03, 1), (secs * 0.4, 0.6), (secs, 0)], 500, 6500, 0.4)


def pulse(name):
    return tail(mix((crack(name), 0, 0.5), (norm(motor(name, 0.7, 62, 10, 0.02, 0.3, [(0, 1.6), (0.7, 0.5)]) * np.exp(-t(0.7) / 0.2)), 0, 1)), name, 0.8, 0.3)



# ---------------------------------------------------------------- hands, bodies and gear


def wrap(name):
    """A turn of gauze: off the roll, round, and drawn snug."""
    r = rng("wrap" + name)
    d = r.uniform(0.38, 0.5)
    return norm(mix((air(name, [(0, 0), (d * 0.35, 1), (d * 0.6, 0.3), (d, 0)], 500, 4200, 0.7), 0, 0.5), (rustle(name, d, 5), 0.02, 0.8)))


def tie(name):
    """Tape torn off and pressed down."""
    return norm(mix((grit(name, [(0, 0.3), (0.16, 1), (0.2, 0)], 900, 1500, 7000, 0.001), 0, 0.8), (burst(name, 0.02, 150, 1500, 0.004, -3), 0.42, 0.7), (rustle(name, 0.25, 3), 0.4, 0.4)))


def rub(name):
    """A palm over suit cloth, there and back."""
    return norm(mix((air(name, [(0, 0), (0.1, 1), (0.24, 0)], 220, 1700, 0.6), 0, 1), (air(name + "b", [(0, 0), (0.12, 1), (0.28, 0)], 200, 1400, 0.6), 0.27, 0.7)))


def pick(name):
    """Steel into rock, and what it loosens."""
    return norm(mix((metal(name, 900, 7000, 7, 0.018, 1.5), 0, 0.55), (thud(name, 92, 0.035, 0.7), 0, 1), (grit(name, [(0, 1), (0.1, 0.5), (0.7, 0)], 160, 500, 5000, 0.003), 0.02, 0.35)))


def pan(name):
    """A spoon along the bottom of a big pan."""
    return norm(mix((metal(name, 430, 3800, 8, 0.06, 0.6), 0, 0.5), (air(name, [(0, 0), (0.12, 1), (0.4, 0)], 700, 3200, 0.8), 0.02, 0.5), (metal(name + "b", 520, 3600, 7, 0.05, 0.6), 0.36, 0.3)))


def heart(name):
    """From inside: two soft pushes, no click."""
    beat = lambda n, f, d: band(thud(n, f, d, 0.5), 30, 420, 1)
    return norm(mix((beat(name, 56, 0.055), 0, 1), (beat(name + "b", 66, 0.04), 0.27, 0.6)))


def ringing(name):
    """Ears after a blast: a thin band that swells and goes."""
    tt, r = t(5.0), rng(name)
    x = sum(a * np.sin(2 * np.pi * f * tt + r.uniform(0, 6)) for f, a in ((3350, 0.6), (3410, 1.0), (4720, 0.35)))
    return norm((x + 0.6 * norm(band(noise(5.0, name), 3000, 3900, 4)) * 2) * env(5.0, [(0, 0), (0.25, 1), (5.0, 0)]) ** 1.8)


def waking(name):
    """One deep breath in through the mouth, and out."""
    def part(n, d, forms, peak):
        src, tt = noise(d, n, -1), t(d) / d
        return sum(g * band(src, f * 0.8, f * 1.25) for f, g in forms) * np.interp(tt, [0, peak, 1], [0, 1, 0]) ** 1.4
    return norm(mix((part(name + "in", 1.25, ((620, 0.8), (1500, 1.0), (2900, 0.2)), 0.7), 0, 0.8), (part(name + "out", 1.7, ((330, 1.0), (760, 0.8), (1500, 0.3)), 0.2), 1.4, 1)))


def breath(name, secs, out, late):
    """Through the mouth: in, or out with the throat open. `late` is where it is strongest, 0 to 1."""
    src, tt = noise(secs, name, -1), t(secs) / secs
    forms = ((330, 1.0), (760, 0.8), (1500, 0.3)) if out else ((620, 0.8), (1500, 1.0), (2900, 0.2))
    return norm(sum(g * band(src, f * 0.8, f * 1.25) for f, g in forms) * np.interp(tt, [0, late, 1], [0, 1, 0]) ** 1.4)


def gasp(name):
    """Held too long: it bursts out, then two quick ones after it."""
    parts, at = [], 0.0
    for i, (secs, out, late, loud) in enumerate(((0.45, True, 0.1, 1.0), (0.4, False, 0.6, 0.9), (0.5, True, 0.2, 0.7), (0.45, False, 0.6, 0.6), (0.7, True, 0.2, 0.5))):
        parts.append((breath(f"{name}{i}", secs, out, late), at, loud))
        at += secs * 0.85
    return norm(mix(*parts))


def buckles(name):
    """A plate settles on the body and its two buckles close."""
    r = rng("buckles" + name)
    return norm(mix((thud(name, 105, 0.03, 0.8), 0, 0.7), (rustle(name, 0.5, 4), 0, 0.5), (click(name + "a", 900, 5200, 0.012, 0.3), r.uniform(0.24, 0.3), 0.6), (click(name + "b", 820, 5000, 0.012, 0.3), r.uniform(0.44, 0.54), 0.5)))


def spray(name):
    """A paint can: the ball, then two passes."""
    return norm(mix((rattle(name, 5, 0.3, 1500, 6000, 0.01, 1.0), 0, 0.35), (air(name, [(0, 0), (0.03, 1), (0.34, 0.9), (0.4, 0)], 1800, 8000, 0.1), 0.42, 0.5), (air(name + "b", [(0, 0), (0.03, 1), (0.28, 0.9), (0.34, 0)], 1800, 8000, 0.1), 0.92, 0.45)))


def pouch(name):
    return norm(mix((rustle(name, 0.3, 4), 0, 0.8), (click(name, 700, 4000, 0.01, 0.5), 0.16, 0.45), (burst(name, 0.006, 900, 5000), 0.29, 0.4)))


def handled(name, out):
    """A gun taken from its sling or holster, or put back: strap, grip, and the weight of it."""
    grip = (norm(mix((click(name, 420, 3800, 0.02, 0.7), 0, 1), (click(name + "b", 800, 5000, 0.008), 0.05, 0.4))), 0.2 if out else 0.3, 0.7)
    return norm(mix((rustle(name, 0.4, 4), 0 if out else 0.06, 0.6), (air(name, [(0, 0), (0.1, 1), (0.26, 0)], 300, 2200, 0.5), 0, 0.3), grip))


def hull(name):
    """A bullet on plate metal: the whole panel speaks for a moment."""
    return norm(mix((burst(name, 0.004, 1200, 11000, 0.0001), 0, 0.8), (metal(name, 260, 5600, 13, 0.09, 1.4, 0.6), 0, 0.8), (thud(name, 130, 0.02), 0, 0.5)))


def dirt(name):
    return norm(mix((thud(name, 88, 0.026, 0.9), 0, 1), (grit(name, [(0, 1), (0.08, 0.5), (0.4, 0)], 700, 500, 4500, 0.002), 0.004, 0.5)))


def bounce(name):
    """A small heavy canister on a hard floor."""
    return norm(mix((metal(name, 780, 5600, 7, 0.022, 1.2), 0, 0.7), (thud(name, 170, 0.014), 0, 0.7)))


def stuck(name):
    return norm(mix((burst(name, 0.012, 180, 1900, 0.001, -3), 0, 1), (click(name, 900, 4800, 0.008), 0.012, 0.35)))


def foam(name):
    """Swells and creaks as it sets. A thick sound, not a spray can."""
    return norm(mix((air(name, [(0, 0), (0.06, 1), (0.7, 0.7), (1.7, 0)], 250, 2300, 0.8), 0, 1), (grit(name, [(0, 0.2), (0.5, 1), (2.1, 0)], 180, 500, 3200, 0.003), 0, 0.5)))


def hail(name):
    """The hailer on a marshal's belt: one hard, flat note through a small horn, twice."""
    tt = t(0.16)
    x = sum(np.sin(2 * np.pi * 610 * k * tt) / k for k in (1, 2, 3, 5)) * env(0.16, [(0, 0), (0.008, 1), (0.13, 0.9), (0.16, 0)])
    x = band(soft(norm(x), 1.6), 450, 3400)
    return norm(reverb(mix((x, 0, 1), (x, 0.24, 1)), 0.5, name, 2400, 0.18)[:, 0])


def notice(name):
    """The wrist device with bad news: two low buzzes against the bone."""
    tt = t(0.2)
    x = band(np.tanh(2 * np.sin(2 * np.pi * 172 * tt)) * env(0.2, [(0, 0), (0.02, 1), (0.16, 0.9), (0.2, 0)]), 120, 1600)
    return norm(mix((x, 0, 1), (x, 0.32, 1), (np.zeros(int(0.05 * SR)), 0.52, 0)))


def felt(name, f, dec):
    """Through the gloves and bones, with no air to carry the rest. The Foot bus dulls it further."""
    return norm(band(mix((thud(name, f, dec, 0.5), 0, 1), (metal(name, f * 1.7, 700, 4, dec, 0.4), 0, 0.4)), 40, 900))


for kind, how in SHOTS.items():
    add("gun/" + kind, 4, (shot, *how), bus="World", radius=7, gain=-7)
add("gun/launcher", 3, (shot, 66, 0.055, 2600, 0.0, 0.22, 0.6, 0.2), bus="World", radius=6, gain=-7)
add("gun/beam", 4, (beam,), bus="World", radius=5, gain=-9)
add("gun/rail", 3, (rail,), bus="World", radius=7, gain=-7)
add("gun/torch", 3, (hiss, 0.18), bus="World", radius=4, gain=-8)
add("gun/far", 4, (far,), bus="World", radius=30, gain=-11)
add("gun/pass", 4, (goes_by,), bus="World", radius=3, gain=-9)
add("hit/mark", 3, (mark, 210, 0.022), bus="Foot", radius=2, peak=-2.5, gain=-13)
add("hit/mark_plate", 3, (click, 1700, 7600, 0.03), bus="Foot", radius=2, peak=-2.5, gain=-17)
add("hit/mark_fell", 1, (mark, 95, 0.06), bus="Foot", radius=2, peak=-2.5, gain=-8)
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
add("hit/wall", 5, (wall,), bus="World", radius=4, gain=-8)
add("melee/swing", 3, (swing,), bus="World", radius=2, gain=-9)
add("melee/throw", 2, (swing,), bus="World", radius=2, gain=-10)
add("melee/flare", 1, (shot, 120, 0.05, 2400, 0.0, 0.05, 0.9, 0.3), bus="World", radius=12, gain=-3)
add("blast/frag", 3, (boom,), bus="World", radius=30)
add("blast/flash", 2, (boom, 70, 0.07, 0.1), bus="World", radius=25)
add("blast/pulse", 1, (pulse,), bus="World", radius=15)
add("blast/smoke", 1, (hiss, 2.6), bus="World", radius=5)
add("hit/metal", 4, (hull,), bus="World", radius=5, peak=-2.5, gain=-8)
add("hit/dirt", 4, (dirt,), bus="World", radius=4, peak=-2.5, gain=-5)
add("throw/bounce", 4, (bounce,), bus="World", radius=3, peak=-2.5, gain=-8)
add("throw/stick", 2, (stuck,), bus="World", radius=3, peak=-2.5, gain=-8)
add("blast/foam", 1, (foam,), bus="World", radius=4, peak=-2.5, gain=-5)
add("care/wrap", 4, (wrap,), bus="Foot", radius=2, peak=-2.5, gain=-13)
add("care/tie", 2, (tie,), bus="Foot", radius=2, peak=-2.5, gain=-13)
add("care/rub", 3, (rub,), bus="Foot", radius=2, peak=-2.5, gain=-13)
add("mine/pick", 4, (pick,), bus="World", radius=5, peak=-2.5, gain=-9)
add("mine/pan", 3, (pan,), bus="World", radius=2, peak=-2.5, gain=-13)
add("body/heart", 2, (heart,), bus="Foot", radius=0, peak=-2.5, gain=-9)
add("body/ring", 1, (ringing,), bus="UI", radius=0, peak=-2.5, gain=-32)
add("body/wake", 1, (waking,), bus="Foot", radius=0, peak=-2.5, gain=-14)
add("body/breath_in", 2, (breath, 0.4, False, 0.6), bus="Foot", radius=0, peak=-2.5, gain=-18)
add("body/breath_out", 2, (breath, 0.7, True, 0.2), bus="Foot", radius=0, peak=-2.5, gain=-19)
add("body/gasp", 2, (gasp,), bus="Foot", radius=0, peak=-2.5, gain=-12)
add("gear/plate", 3, (buckles,), bus="Foot", radius=2, peak=-2.5, gain=-11)
add("gear/paint", 2, (spray,), bus="Foot", radius=2, peak=-2.5, gain=-17)
add("gear/pouch", 3, (pouch,), bus="Foot", radius=2, peak=-2.5, gain=-13)
add("gear/draw", 3, (handled, True), bus="Foot", radius=2, peak=-2.5, gain=-11)
add("gear/sling", 3, (handled, False), bus="Foot", radius=2, peak=-2.5, gain=-12)
add("law/hail", 1, (hail,), bus="World", radius=8, peak=-2.5, gain=-9)
add("law/notice", 1, (notice,), bus="UI", radius=0, peak=-2.5, gain=-17)
add("felt/shot", 3, (felt, 110, 0.05), bus="Foot", radius=2, peak=-2.5, gain=-5)
add("felt/touch", 3, (felt, 190, 0.02), bus="Foot", radius=2, peak=-2.5, gain=-12)


if __name__ == "__main__":
    with Pool(4) as pool:
        made = pool.map(make, JOBS)
    for sid, x in made:
        B.save(sid, x, **SAVE[sid])
    B.close()
