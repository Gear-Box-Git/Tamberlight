"""Ship fights: python art/audio/gen_combat.py

Heard through the structure of your own ship, so everything is heavy, dull and dry. Rounds in space
make no sound. The guns are machines: breech, recoil, spent case. The beam is switchgear, not a zap."""
from multiprocessing import Pool
import numpy as np
import gen_ship as g
from gen_ship import alarm, decay, filt, norm, put, rattle, scatter, sound, strike, thump, white
from tl_audio import SR, Bank, noise, soft, t

g.MAKERS.clear()  # keep the tools, not the ship's sounds


@sound("combat/gun.1-4", peak=-4, radius=20, gain=-8)
def _(n, i):
    x = np.zeros(int(.75 * SR))
    put(x, thump(f"{n}{i}", 74 + 3 * i, .5, .075, .7, .7), 0, 1)
    put(x, filt(white(.12, f"{n}c{i}") * decay(.12, .0006, .014), 180, 2600), 0, .5)
    put(x, strike(f"{n}b{i}", 240 + 14 * i, .3, .035, 2200), .085, .3)          # breech home
    put(x, strike(f"{n}s{i}", 830 + 60 * i, .2, .03, 3500), .19 + .02 * i, .09)  # the case, out
    return soft(x, 1.7)


@sound("combat/beam.1-3", peak=-5, radius=15, gain=-7)
def _(n, i):
    T = .62
    x = np.zeros(int(T * SR))
    put(x, strike(f"{n}{i}", 150 + 9 * i, .35, .05, 1300), 0, .8)
    hum = sum(np.sin(2 * np.pi * 50 * k * t(.4) + k * i) / k for k in (2, 3, 4, 6, 9)) * decay(.4, .004, .1)
    fry = filt(scatter(.4, f"{n}f{i}", 900, .9, .8), 900, 5200) * decay(.4, .003, .07)
    put(x, hum, .015, .35)
    put(x, fry / np.abs(fry).max(), .015, .4)
    return soft(x, 1.4)


@sound("combat/shield_hit.1-4", peak=-4, radius=12, gain=-7)
def _(n, i):
    x = np.zeros(int(.9 * SR))
    put(x, thump(f"{n}{i}", 52 + 2 * i, .8, .14, .5, .35), 0, .5)
    spit = filt(scatter(.7, f"{n}s{i}", 420, 1.0, 1.0), 700, 4200) * decay(.7, .004, .13)
    put(x, spit / np.abs(spit).max(), .01, .45)
    return soft(x, 1.4)


@sound("combat/hull_hit.1-5", peak=-2.6, radius=15, gain=-6)
def _(n, i):
    x = np.zeros(int(1.3 * SR))
    put(x, thump(f"{n}{i}", 61 + 4 * i, .8, .11, .8, .9), 0, 1)
    put(x, strike(f"{n}p{i}", 118 + 17 * i, 1.1, .2, 2400, n=18), .002, .75)
    put(x, filt(white(.1, f"{n}k{i}") * decay(.1, .0004, .011), 500, 7000), 0, .45)
    put(x, rattle(f"{n}r{i}", .8, 640 + 70 * i, 24, .22), .12, .2)
    return soft(x, 2.0)


@sound("combat/missile_launch", peak=-3, radius=30, gain=-7)
def _(n):
    x = np.zeros(int(2.2 * SR))
    put(x, strike(n + "clamp", 190, .4, .05, 2000), 0, .5)
    put(x, thump(n, 58, .7, .12, .5, .6), .07, .9)
    rush = filt(noise(2.0, n + "r", -3), 90, 2600) * decay(2.0, .03, .42)
    put(x, norm(rush), .1, .2)
    return soft(x, 1.5)


@sound("combat/blast.1-2", peak=-2.5, radius=80, gain=-6)
def _(n, i):
    x = np.zeros(int(3.2 * SR))
    put(x, thump(f"{n}{i}", 38 + 3 * i, 2.0, .34, .9, .9), 0, 1)
    put(x, filt(white(.2, f"{n}c{i}") * decay(.2, .0006, .03), 150, 5000), 0, .7)
    put(x, norm(filt(noise(3.0, f"{n}t{i}", -5), 28, 700) * decay(3.0, .02, .7)), .02, .17)
    put(x, rattle(f"{n}r{i}", 1.6, 430, 17, .5, 16), .2, .16)
    return soft(x, 1.9)


@sound("combat/decoy", peak=-5, radius=10, gain=-3)
def _(n):
    x = np.zeros(int(.95 * SR))
    for k in range(3):
        put(x, thump(f"{n}{k}", 96 + 6 * k, .3, .04, .5, .8), .11 * k, .7)
        puff = filt(white(.35, f"{n}p{k}") * decay(.35, .004, .07), 300, 3400)
        put(x, puff / np.abs(puff).max(), .11 * k, .3)
    return soft(x, 1.3)


@sound("combat/fuse", peak=-6)
def _(n):
    x = np.zeros(int(.4 * SR))
    put(x, strike(n, 1450, .3, .05, 5200), 0, .7)
    put(x, filt(white(.06, n + "a") * decay(.06, .0004, .008), 1500, 7000), 0, .5)
    return x


# Fast and high, unlike every other warning: five quick pairs.
sound("alarm/missile", "UI", peak=-5, gain=-3, caption="alarm.missile")(
    lambda n: alarm(1.3, [(i * .24 + d, .07, f, 1) for i in range(5) for d, f in ((0, 740), (.1, 880))], reed=.45))


if __name__ == "__main__":
    bank = Bank("combat")
    with Pool() as pool:
        for (sid, _, _, kw), x in zip(g.MAKERS, pool.imap(g.make, range(len(g.MAKERS)))):
            bank.save(sid, x, **kw)
    bank.close()
