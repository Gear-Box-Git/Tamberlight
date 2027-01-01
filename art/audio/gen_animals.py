"""Bank `animals`: what the six wild animals say and do. Throats are built, not sampled: a flapping pair of folds,
the breath through them, and the hollow of the neck and mouth, which changes shape as the mouth opens.

Run: python art/audio/gen_animals.py              whole bank and animals.json
     python art/audio/gen_animals.py hunter crab  only those groups, other sounds left as they are
"""
import json, sys
from multiprocessing import Pool
import numpy as np
from scipy import signal
import gen_world as W
from gen_world import air, burst, grit, mix, norm, slow, takes, thud
from tl_audio import OUT, SR, Bank, band, env, noise, rng, t

B = W.B = Bank("animals")


def hollow(x, shape):
    """The resonances of a throat: (Hz, width in Hz, level)."""
    y = 0
    for f, wide, level in shape:
        b, a = signal.iirpeak(f, f / wide, SR)
        y = y + level * signal.lfilter(b, a, x)
    return y


def throat(n, pitch, loud, shut, wide=None, opens=None, breath=0.2, rough=0.0, shake=0.012, bite=0.35):
    """pitch and loud are points over time. The neck goes from `shut` to `wide` as `opens` goes from 0 to 1.
    rough: how much every second beat of the folds differs, which makes a growl. bite: how hard the folds close."""
    secs = loud[-1][0]
    f = env(secs, pitch) * (1 + shake * slow(secs, n, 6) + shake * 0.6 * slow(secs, n + "j", 45))
    ph = np.cumsum(f) / SR
    p = ph % 1
    flow = np.where(p < 0.6, np.sin(np.pi * p / 0.6) ** 2 * (1 + bite * (p / 0.6)), 0.0)
    beat = 1 + rough * (0.6 * np.sin(np.pi * ph) + 0.4 * slow(secs, n + "r", 38))
    folds = np.gradient(flow) * SR / np.maximum(f, 1) / 6 * beat
    wind = noise(secs, n + "b", -3) * (0.3 + flow) * breath
    x = (folds + wind) * env(secs, loud) ** 1.4 * (1 + 0.12 * slow(secs, n + "l", 5))
    y = hollow(x, shut)
    if wide:
        o = env(secs, opens)
        y = y * (1 - o) + hollow(x, wide) * o
    return norm(y)


def far(x, secs, n, bright, wet):
    """Open country answering: a soft tail, in one channel, because the sound has a place."""
    k = int(secs * SR)
    ir = band(rng("far" + n).standard_normal(k * 2) * np.r_[np.exp(-5 * np.arange(k) / k) * np.minimum(1, np.arange(k) / (0.05 * SR)), np.zeros(k)], 40, bright, 1)[:k]
    ir *= np.linspace(1, 0, k)
    tail = signal.fftconvolve(x, ir / np.sqrt((ir ** 2).sum()))
    return norm(mix((x, 0, 1), (tail, 0, wet)))


def crab():
    # Hard plates knocking on each other: dry, hollow, no voice at all.
    def clack(n, f, dec=0.006):
        r = rng("clack" + n)
        return norm(hollow(burst(n, dec, 300, 6000), [(f * r.uniform(.93, 1.07) * k, f * k / 6, g) for k, g in ((1, 1), (2.3, .6), (3.9, .3))]))

    def row(n, count, first, last):
        r, at, parts = rng("row" + n), 0.0, []
        for i in range(count):
            parts.append((clack(f"{n}{i}", 620 if i % 2 else 760), at, r.uniform(0.5, 1)))
            at += (first + (last - first) * i / count) * r.uniform(0.75, 1.3)
        return mix(*parts, (np.zeros(SR // 8), at, 0))
    takes("animal/crab_click", [row(f"cc{i}", 13 + 2 * i, 0.12, 0.045) for i in range(3)], radius=2.5, gain=-6)
    takes("animal/crab_pinch", [mix((clack(f"cp{i}", 410, 0.009), 0, 1), (thud(f"cp{i}", 120, 0.03, 0.7), 0, 0.7), (grit(f"cp{i}", [(0, 1), (0.09, 0)], 500, 900, 4000), 0.01, 0.2)) for i in range(3)], radius=2.5, gain=-2)
    takes("animal/crab_tuck", [mix((thud(f"ct{i}", 105, 0.035, 0.9), 0, 1), (clack(f"ct{i}", 480), 0.004, 0.5), (grit(f"ct{i}", [(0, 1), (0.25, 0)], 260, 700, 3000), 0, 0.25)) for i in range(2)], radius=2.5, gain=-5)
    takes("animal/crab_hurt", [mix((row(f"ch{i}", 6, 0.03, 0.05), 0, 0.9), (air(f"ch{i}", [(0, 0), (0.03, 1), (0.3, 0)], 500, 2600), 0, 0.35)) for i in range(2)], radius=2.5, gain=-4)


def grazer():
    # 620 kg with a throat sac: a long hollow boom, breath first, and the neck closing at the end.
    shut = [(135, 60, 1), (330, 110, .5), (820, 260, .1)]
    wide = [(190, 80, 1), (460, 130, .7), (980, 260, .28), (2100, 600, .05)]
    calls = []
    for i, p in enumerate((78, 86, 71)):
        d = 1.75 + 0.12 * i
        x = throat(f"gc{i}", [(0, p * .8), (.25, p), (1.0, p * 1.13), (d, p * .72)], [(0, 0), (.12, .7), (.5, 1), (1.2, .85), (d, 0)], shut, wide, [(0, 0), (.4, 1), (1.1, .9), (d, 0)], 0.12, 0.12)
        calls.append(far(x, 1.3, f"gc{i}", 1200, 0.3))
    takes("animal/grazer_call", calls, radius=22, gain=0)
    takes("animal/grazer_snort", [mix((air(f"gs{i}", [(0, 0), (.03, 1), (.16, .5), (.42 + .05 * i, 0)], 170, 1900, 0.5, -4), 0, 1), (throat(f"gs{i}", [(0, 70), (.4, 52)], [(0, .6), (.4, 0)], shut, breath=.6, rough=.5), 0, .5)) for i in range(3)], radius=8, gain=-5)
    takes("animal/grazer_hurt", [throat(f"gh{i}", [(0, 105 + 9 * i), (.1, 150 + 9 * i), (.55, 82)], [(0, 0), (.04, 1), (.25, .8), (.6, 0)], shut, wide, [(0, .3), (.1, 1), (.6, .2)], .35, .55) for i in range(2)], radius=12, gain=-1)
    takes("animal/grazer_down", [mix((thud(f"gd{i}", 62, 0.1, 0.8), 0, 1), (grit(f"gd{i}", [(0, 1), (.5, 0)], 700, 300, 2200), 0, .3), (air(f"gd{i}", [(0, 0), (.08, 1), (.6, 0)], 150, 1000, .4, -5), .05, .3)) for i in range(2)], radius=8, gain=-4)


def drifter():
    # A bag of light gas, sixteen metres long: slow, hollow, and higher than its size, because light gas carries sound fast.
    bag = [(142, 26, 1), (229, 34, .7), (367, 52, .45), (610, 90, .16)]
    slack = [(118, 26, 1), (201, 34, .7), (322, 52, .35), (540, 90, .1)]
    calls = []
    for i, p in enumerate((112, 98, 126)):
        d = 2.6 + 0.25 * i
        a = throat(f"dc{i}", [(0, p * .75), (.7, p), (1.5, p * 1.34), (d, p * .9)], [(0, 0), (.6, .8), (1.4, 1), (d, 0)], slack, bag, [(0, 0), (1.2, 1), (d, .2)], .1, 0, .008, .05)
        b = throat(f"dd{i}", [(0, p * .5), (.9, p * .67), (d, p * .45)], [(0, 0), (.9, .9), (d, 0)], slack, breath=.15, shake=.01, bite=.05)
        calls.append(far(mix((a, 0, 1), (b, .1, .45)), 3.0, f"dc{i}", 900, 0.6))
    takes("animal/drifter_call", calls, radius=90, gain=0, drive=1.1)
    takes("animal/drifter_gas", [mix((air(f"dg{i}", [(0, 0), (.12, 1), (.9, .7), (2.3, .25), (3.1, 0)], 110, 1500, .45, -4), 0, 1), (throat(f"dg{i}", [(0, 44), (1.0, 38), (2.4, 24)], [(0, 0), (.1, 1), (1.2, .5), (2.4, 0)], slack, breath=.8, rough=.6, shake=.05), 0, .7)) for i in range(2)], radius=45, gain=-2)
    takes("animal/drifter_hurt", [far(throat(f"dh{i}", [(0, 150), (.25, 205 + 14 * i), (1.3, 84)], [(0, 0), (.1, 1), (.6, .7), (1.35, 0)], bag, slack, [(0, 0), (1.3, 1)], .25, .15, .02), 2.2, f"dh{i}", 900, .45) for i in range(2)], radius=70, gain=0)


def eel():
    # Heard through water: quick, close, and with the top gone. It has no voice, only teeth, gills and muscle.
    def water(x):
        return band(x, 90, 1700, 1)
    rattles = []
    for i in range(2):
        r, at, parts = rng(f"er{i}"), 0.0, []
        for k in range(26):
            parts.append((hollow(burst(f"er{i}{k}", .004, 200, 4000), [(390 * r.uniform(.95, 1.05), 70, 1), (910, 150, .6)]), at, .4 + .6 * np.sin(np.pi * (k + 1) / 27)))
            at += (.075 - .045 * k / 26) * r.uniform(.8, 1.2)
        rattles.append(water(mix(*parts, (air(f"er{i}", [(0, 0), (.9, 1), (1.7, 0)], 120, 800, .6, -5), 0, .004))))
    takes("animal/eel_threat", rattles, radius=5, gain=-3)
    takes("animal/eel_bite", [water(mix((air(f"eb{i}", [(0, 0), (.09, 1), (.35, 0)], 90, 900, .4, -5), 0, .7), (thud(f"eb{i}", 88, .05, .9), .09, 1), (grit(f"eb{i}", [(0, 1), (.12, 0)], 700, 500, 2400), .095, .35))) for i in range(3)], radius=5, gain=0)
    takes("animal/eel_hurt", [water(mix((throat(f"eh{i}", [(0, 170), (.45, 90)], [(0, 0), (.04, 1), (.45, 0)], [(290, 90, 1), (760, 200, .5)], breath=.8, rough=.8, shake=.05), 0, .8), (thud(f"eh{i}", 95, .06, .8), 0, .6))) for i in range(2)], radius=5, gain=-2)


def hunter():
    # 78 kg, long neck. The call climbs and breaks so the pack can tell where it came from; the warning is a growl.
    shut = [(310, 110, 1), (760, 190, .6), (1500, 420, .15)]
    wide = [(520, 150, 1), (1180, 240, .75), (2350, 520, .22)]
    calls = []
    for i, p in enumerate((255, 288, 232)):
        d = 1.5 + .15 * i
        x = throat(f"hc{i}", [(0, p * .62), (.28, p), (.34, p * 1.22), (1.0, p * 1.3), (d, p * .8)], [(0, 0), (.15, .7), (.4, 1), (1.05, .9), (d, 0)], shut, wide, [(0, 0), (.4, 1), (1.0, .7), (d, 0)], .3, .1, .014)
        calls.append(far(x, 1.5, f"hc{i}", 2000, .3))
    takes("animal/hunter_call", calls, radius=24, gain=-1)
    takes("animal/hunter_growl", [throat(f"hg{i}", [(0, 62), (.4, 74 + 6 * i), (1.0, 88), (1.65, 58)], [(0, 0), (.3, .7), (.9, 1), (1.65, 0)], shut, wide, [(0, 0), (.9, .7), (1.65, 0)], .7, .9, .035, .8) for i in range(3)], radius=9, gain=-2)
    takes("animal/hunter_bite", [mix((throat(f"hb{i}", [(0, 120), (.2, 80)], [(0, 1), (.2, 0)], wide, breath=.9, rough=.9, shake=.05), 0, .5), (burst(f"hbj{i}", .005, 400, 3200), .1, .8), (thud(f"hb{i}", 150, .025, .9), .1, .8)) for i in range(3)], radius=5, gain=-1)
    takes("animal/hunter_hurt", [throat(f"hh{i}", [(0, 330), (.06, 520 + 40 * i), (.35, 260)], [(0, 0), (.02, 1), (.15, .8), (.38, 0)], shut, wide, [(0, .5), (.06, 1), (.38, 0)], .4, .4, .025) for i in range(3)], radius=10, gain=-3)
    takes("animal/hunter_down", [mix((thud(f"hd{i}", 92, .05, .8), 0, 1), (grit(f"hd{i}", [(0, 1), (.3, 0)], 500, 400, 2600), 0, .3)) for i in range(2)], radius=5, gain=-5)


def giant():
    # Nine hundred tonnes under old ice. Most of it reaches you through the ground, so it goes through the feet.
    neck = [(58, 14, .75), (97, 20, .8), (163, 30, .9), (251, 48, .7), (420, 90, .4)]
    raised = [(66, 14, .55), (118, 20, .85), (196, 32, 1), (305, 52, .8), (510, 100, .45)]
    calls = []
    for i, p in enumerate((32, 29)):
        x = throat(f"sg{i}", [(0, p * .8), (1.4, p), (3.6, p * 1.45), (4.6, p * 1.4), (6.8, p * .7)], [(0, 0), (1.2, .7), (3.4, 1), (4.8, .8), (6.8, 0)], neck, raised, [(0, 0), (3.2, 1), (4.8, .9), (6.8, 0)], .25, .25, .02, .5)
        ice = grit(f"sg{i}", [(0, 0), (2.5, .4), (4, 1), (6.8, 0)], 16, 180, 900, .006, 1.2)
        calls.append(far(mix((x, 0, 1), (ice, 0, .16)), 4.5, f"sg{i}", 700, .7))
    takes("animal/giant_call", calls, "Foot", radius=160, gain=4, drive=1.4)
    # Plates of ice let go of its back, one after another, and break where they land.
    falls = []
    for i in range(2):
        r, parts = rng(f"gi{i}"), []
        for k in range(7):
            at, big = r.uniform(0, 1.1), r.uniform(.5, 1)
            parts += [(burst(f"gi{i}{k}", .012, 160, 2200), at, .5 * big), (thud(f"gi{i}{k}", 50 + 30 * r.random(), .13, .9), at + r.uniform(.7, 1.2), big),
                      (grit(f"gi{i}{k}", [(0, 1), (.2, .5), (1.1, 0)], 300, 250, 2600, .003), at + 1.0, .3 * big)]
        falls.append(far(mix(*parts), 2.5, f"gi{i}", 1000, .35))
    takes("animal/giant_ice", falls, "Foot", radius=70, gain=2)


GROUPS = {f.__name__: f for f in (crab, grazer, drifter, eel, hunter, giant)}


def run(name):
    B.items = {}
    GROUPS[name]()
    return B.items


if __name__ == "__main__":
    want, index = sys.argv[1:] or list(GROUPS), OUT / "animals.json"
    if sys.argv[1:] and index.exists():
        B.items = json.loads(index.read_text())
    with Pool(4) as pool:
        for items in pool.imap(run, want, chunksize=1):
            B.items.update(items)
    B.close()
