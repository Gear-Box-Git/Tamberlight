"""Bank `cabin`: what goes on inside a ship besides flying her: fire, leaks, repairs by hand, turrets, power and drawers.

Run: python art/audio/gen_cabin.py             whole bank and cabin.json
     python art/audio/gen_cabin.py fire power  only those groups, other sounds left as they are
"""
import json, sys
from multiprocessing import Pool
import numpy as np
import gen_more as M
import gen_ship as S
import gen_world as W
from gen_more import buzz_motor, loop, unit
from gen_world import air, burst, grit, metal, mix, motor, norm, rattle, rustle, slam, slow, snap, takes, thud
from tl_audio import OUT, SR, Bank, band, env, noise, rng, soft

B = M.B = W.B = Bank("cabin")


def fire():
    """Burning cable and paint: a low flutter, air drawn in, and brittle snaps that come in flurries."""
    T = 18
    flutter = unit(band(noise(T, "firel", -5), 45, 260)) * np.exp(0.45 * slow(T, "firel", 9))
    draught = unit(band(noise(T, "fired", -4), 180, 1500)) * np.exp(0.35 * slow(T, "fired", 4))
    crackle = unit(S.ring(band(S.scatter(T, "firec", 22, 0.7, 1.2), None, 1300), [520, 880, 1400, 2300], 7, [.9, 1, .7, .35]))
    small = unit(S.ring(band(S.scatter(T, "fires", 160, 0.6, 1.2), None, 1300), [760, 1250, 2100], 9, [1, .8, .5]))
    loop("cabin/fire", band(soft((0.9 * flutter + 0.5 * draught + 0.4 * crackle + 0.2 * small) * 0.3, 1.2), 45, 6500), -21, radius=4)


def leak():
    """Air going out through torn plate. The edge sings a little, never on one note."""
    T = 14
    rush = unit(band(noise(T, "leak", -4), 300, 5000)) * np.exp(0.12 * slow(T, "leak", 12))
    edge = unit(sum(M.narrow(T, f"leak{f}", f, w) * g for f, w, g in ((940, 60, 1), (1510, 110, .7), (2350, 200, .2)))) * np.exp(0.4 * slow(T, "leake", 3))
    low = unit(band(noise(T, "leakl", -4), 70, 320))
    loop("cabin/leak", band(0.8 * rush + 0.4 * edge + 0.45 * low, 70, 6500), -22, radius=4)


def work():
    """A ratchet on a stiff thread, for jacks, valves and the torpedo hoist. No two strokes alike."""
    T, r, at, p = 13.0, rng("crank"), 0.05, []
    while at < T - 0.9:
        d = r.uniform(0.55, 0.75)
        for k in range(int(r.integers(5, 8))):
            p.append((snap(f"cr{at:.2f}{k}", 620 * r.uniform(0.94, 1.06), 150, 0.6), at + d * (k / 7) ** 0.9, r.uniform(0.35, 0.6)))
        p.append((band(noise(d, f"crs{at:.2f}", -4), 90, 700) * np.sin(np.pi * np.linspace(0, 1, int(round(d * SR)))) * 0.12, at, 1))
        p.append((thud(f"cr{at:.2f}", 96, 0.03, 0.7), at + d, r.uniform(0.35, 0.55)))
        p.append((rustle(f"cr{at:.2f}", 0.3, 1), at + d, 0.08))
        at += d + r.uniform(0.32, 0.55)
    loop("cabin/crank", mix(*p, loop=T), -25, radius=3)
    # dry powder: a hard coarse rush with a cold, ragged edge
    T = 9
    x = unit(band(noise(T, "ext", -5), 160, 3800)) * np.exp(0.16 * slow(T, "ext", 14)) + 0.4 * unit(S.ring(band(S.scatter(T, "extp", 600, 0.4, 0.6), None, 900), [450, 800, 1400], 5, [1, .8, .5]))
    loop("cabin/extinguish", x, -21, radius=3)
    takes("cabin/fuse_out", [mix((snap("fo1", 1250, 240), 0, 0.6), (metal("fo", 2400, 7200, 6, 0.03, 1, 0.4), 0.02, 0.22), (rustle("fo", 0.3, 1), 0.04, 0.12), (thud("fo", 170, 0.016, 0.6), 0.003, 0.4))], peak=-8, radius=2, gain=-3)
    takes("cabin/fuse_in", [mix((metal("fi", 2300, 7000, 6, 0.028, 1, 0.4), 0, 0.2), (snap("fi1", 900, 200), 0.13, 0.5), (snap("fi2", 1350, 260), 0.21, 0.7), (thud("fi", 150, 0.02, 0.6), 0.212, 0.5))], peak=-7, radius=2, gain=-3)
    # a torpedo pushed home, the breech swung shut and locked
    x = mix((band(noise(0.7, "brs", -5), 60, 900) * env(0.7, [(0, 0), (0.15, 1), (0.6, 0.7), (0.7, 0)]) * 0.25, 0, 1), (slam("br1", 58, 0.09, 120, 0.12), 0.68, 0.8),
            (slam("br2", 46, 0.12, 92, 0.18), 1.35, 1), (rattle("br", 5, 0.3, 420, 2200, 0.02), 1.4, 0.12), (snap("br3", 420, 110), 1.75, 0.5))
    takes("cabin/breech", [0.55 * x + 0.45 * S.hull(x, 1400, 0.6, 3)], "Ship", -4, 1.3, 6, -4)


def turret():
    T = 10
    x, _ = buzz_motor("turret", T, 58, 330, 0.5, 0.35 * unit(band(noise(T, "turretr", -5), 60, 500)), 1500)
    loop("cabin/turret", S.hull(x, 1300, 0.45), -23, "Ship", 6, -4)
    x = mix((motor("tl", 0.5, 70, 8, 0.012, 0.4, [(0, 0.4), (0.15, 1), (0.42, 1), (0.5, 0.6)], 1500) * env(0.5, [(0, 0), (0.06, 0.8), (0.42, 0.8), (0.5, 0)]), 0, 0.4),
            (slam("tl", 62, 0.05, 150, 0.07), 0.48, 1), (snap("tl", 560, 140), 0.6, 0.35))
    takes("cabin/turret_lock", [0.5 * x + 0.5 * S.hull(x, 1400, 0.6, 3)], "Ship", -6, 1.3, 5, -5)


def power():
    takes("cabin/relay", [mix((snap(f"re{i}", f, 130), 0, 0.5), (slam(f"re{i}", 98 + 9 * i, 0.028, 210, 0.04), 0.004, 0.9), (rattle(f"re{i}", 3, 0.07, 900, 3200, 0.01), 0.03, 0.1))
                          for i, f in enumerate((520, 610, 470), 1)], "Ship", -8, 1.3, 3, -5)
    # the shield's coils letting go: contactors, and the hum that dies in them
    hum = S.buzz(2.4, 54, "shd", [1, .8, .6, .4, .3, .2, .1], 1.2)
    x = mix((slam("sd", 52, 0.09, 105, 0.12), 0, 1), (snap("sd", 480, 120), 0.07, 0.4), (norm(hum * env(2.4, [(0, 0), (0.03, 1), (0.5, 0.35), (2.4, 0)])), 0.01, 0.45),
            (grit("sd", [(0, 1), (0.25, 0.4), (0.9, 0)], 260, 700, 4200, 0.0012), 0.01, 0.25))
    takes("cabin/shield_down", [0.6 * x + 0.4 * S.hull(x, 1500, 0.6, 3)], "Ship", -4, 1.4, 5, -5)
    x = mix((slam("su", 66, 0.05, 140, 0.07), 0, 0.8), (norm(hum * env(2.4, [(0, 0), (1.3, 0.8), (1.7, 0.7), (2.4, 0)])), 0.05, 0.5), (snap("su", 540, 130), 1.45, 0.3))
    takes("cabin/shield_up", [0.6 * x + 0.4 * S.hull(x, 1500, 0.6, 3)], "Ship", -8, 1.2, 5, -6)
    # a reactor nobody is holding back: coolant boiling in its pipes and the vessel groaning
    T = 16
    boil = unit(S.ring(S.scatter(T, "run", 70, 0.4, 1.0), [68, 104, 163, 251, 377], 6, [1, 1, .8, .5, .3]))
    surge = unit(S.flow(T, "runf", [(60, 0), (120, -1), (240, -4), (500, -10), (1000, -18)], .4, 3)) * np.exp(0.35 * slow(T, "runs", 1.2))
    whine = unit(S.buzz(T, 131, "runw", [1, .5, .25], 2.5)) * np.exp(0.4 * slow(T, "runw", 1.5))
    loop("cabin/runaway", S.hull(0.9 * surge + 0.45 * boil + 0.12 * whine, 1400, 0.45), -19, "Ship", 8, -3)
    takes("cabin/lock", [mix((snap("lk1", 760, 170), 0, 0.6), (snap("lk2", 1020, 210), 0.09, 0.6), (thud("lk", 150, 0.018, 0.5), 0.092, 0.5))], "UI", -10, 1.2, 0, -4)


def drawer():
    """A steel drawer on ball runners."""
    def slide(n, d):
        roll = band(noise(d, n, -3), 160, 2200) * (1 + 0.45 * slow(d, n, 40)) * env(d, [(0, 0), (d * 0.25, 1), (d * 0.8, 0.8), (d, 0)])
        return mix((norm(roll), 0, 0.35), (grit(n, [(0, 0), (d * 0.3, 1), (d, 0.3)], 140, 700, 2800, 0.002), 0, 0.12))
    takes("cabin/drawer_open", [mix((snap(f"do{i}", 640, 150), 0, 0.4), (slide(f"do{i}", 0.4), 0.03, 1), (thud(f"do{i}", 128, 0.022, 0.7), 0.42, 0.45), (rattle(f"do{i}", 5, 0.16, 800, 3600, 0.012), 0.4, 0.14)) for i in (1, 2)], peak=-7, radius=2, gain=-5)
    takes("cabin/drawer_shut", [mix((slide(f"ds{i}", 0.4), 0, 1), (slam(f"ds{i}", 110, 0.03, 240, 0.04), 0.41, 0.8), (rattle(f"ds{i}", 6, 0.16, 800, 3600, 0.012), 0.41, 0.18), (snap(f"ds{i}", 700, 160), 0.43, 0.35)) for i in (1, 2)], peak=-6, radius=2, gain=-5)


GROUPS = {f.__name__: f for f in (fire, leak, work, turret, power, drawer)}


def run(name):
    B.items = {}
    GROUPS[name]()
    return B.items


if __name__ == "__main__":
    want, index = sys.argv[1:] or list(GROUPS), OUT / "cabin.json"
    if sys.argv[1:] and index.exists():
        B.items = json.loads(index.read_text())
    with Pool(2) as pool:
        for items in pool.imap(run, want, chunksize=1):
            B.items.update(items)
    B.close()
