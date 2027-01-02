"""Bank `music`: original themes of places and ship makers, composed as note data and rendered by synthesis.

python art/audio/gen_music.py [name ...]    such as `sill maker_dray`; with no name, all of them

Corrin and Oru are written here, the others in music_themes.py. Both themes grow from one cell: up a step, up a fourth, down a step (D E A G in Corrin, G A D C in Oru).
In each piece it returns an octave higher at the single peak.

corrin  D major, 4/4, slow. Piano asks with three notes; solo cello sings the theme (3-10); violins carry it
        up in sequence over a falling bass C B A G (11-18), peak at bar 15; piano finishes the question (19-22).
oru     G mixolydian, 3/4, a walking pulse of skin drum and plucked strings. Low reed theme over a pedal
        (5-12); strings and horn (13-20), peak at bar 19; reed return with a minor subdominant, plagal end.

Parts are written per bar as "note:beats"; "-" ties to the note before, "r" rests, "+" stacks notes.
"""
import json, sys
from multiprocessing import Pool
import numpy as np
from scipy import signal
from scipy.ndimage import gaussian_filter1d
import music_themes
from tl_audio import OUT, SR, Bank, band, db, noise, rng

HOP = 64
CR = SR / HOP
STEP = {"C": 0, "D": 2, "E": 4, "F": 5, "G": 7, "A": 9, "B": 11}


# ---------------------------------------------------------------- score

def midi(n):
    return 12 * (int(n[-1]) + 1) + STEP[n[0]] + n.count("#") - n[1:].count("b")


def hz(m):
    return 440 * 2 ** ((np.asarray(m, float) - 69) / 12)


CORRIN = dict(
    meter=4, bars=22, bpm=62, tail=6.5,
    # (bar, tempo factor): the pulse leans into the peak and relaxes at phrase ends
    rubato=[(1, .94), (3, 1), (5.5, 1), (6.6, .92), (7, 1), (9.5, 1), (10.6, .9), (11, 1.02), (14, 1.06),
            (15, .95), (16, 1), (17.5, .95), (18.8, .84), (19, .96), (20.5, .9), (21, .84), (23, .74)],
    dyn=[(1, .5), (3, .5), (5, .58), (6.8, .46), (8, .64), (10, .5), (11, .58), (13, .76), (15, 1),
         (16, .9), (17, .72), (18.9, .46), (20, .46), (21, .38), (22, .24), (22.5, .02), (23, .02)],
    chords="D|G/D D|D|Bm7|Gmaj7|Asus4/E|D/F#|G|Em7|Asus4 A|Bm|F#m/A|Cadd9|G/B|D/A|Gmaj7|Em7|Asus4 A|D5|G/D|D|D",
    parts=dict(
        solo={2: "r:2 D4:1 E4:1", 3: "A4:3 G4:1", 4: "F#4:2 D4:1 E4:1", 5: "B3:3 D4:1", 6: "E4:2 D4:1 E4:1",
              7: "A4:2 D5:2", 8: "B4:3 A4:1", 9: "G4:2 E4:1 F#4:1", 10: "D4:2 C#4:2"},
        vln1={10: "r:2 E4:1 F#4:1", 11: "B4:3 A4:1", 12: "F#4:2 A4:1 B4:1", 13: "E5:3 D5:1",
              14: "B4:2 D5:1 E5:1", 15: "A5:3 G5:1", 16: "F#5:2 D5:1 C#5:1", 17: "B4:3 A4:1", 18: "-:4", 19: "-:3 r:1"},
        vln1b={14: "r:2 D4:1 E4:1", 15: "A4:3 G4:1", 16: "F#4:2 r:2"},
        vln2={7: "D4:4", 8: "-:4", 9: "-:4", 10: "E4:2 r:2", 11: "D4:4", 12: "C#4:4", 13: "D4:4", 14: "-:4",
              15: "F#4:3 D4:1", 16: "-:4", 17: "-:4", 18: "-:2 C#4:2", 19: "D4:4", 20: "-:4", 21: "-:4", 22: "-:2 r:2"},
        vla={3: "A3:4", 4: "-:4", 5: "F#3:4", 6: "A3:4", 7: "-:4", 8: "B3:4", 9: "-:4", 10: "A3:4", 11: "F#3:4",
             12: "A3:4", 13: "G3:4", 14: "-:4", 15: "A3:4", 16: "B3:4", 17: "G3:4", 18: "A3:4", 19: "-:4",
             20: "B3:4", 21: "A3:4", 22: "-:2 r:2"},
        vc={3: "F#3:3 D3:1", 4: "-:4", 5: "-:4", 6: "-:4", 7: "-:4", 8: "-:4", 9: "G3:4", 10: "E3:4", 11: "B2:4",
            12: "F#3:4", 13: "E3:4", 14: "D3:4", 15: "-:4", 16: "-:4", 17: "E3:4", 18: "-:4", 19: "D3:4",
            20: "-:4", 21: "-:4", 22: "-:2 r:2"},
        bass={3: "D2:4", 4: "B2:4", 5: "G2:4", 6: "E2:4", 7: "F#2:4", 8: "G2:4", 9: "E2:4", 10: "A2:4",
              11: "B1:4", 12: "A2:4", 13: "C3:4", 14: "B2:4", 15: "A2:4", 16: "G2:4", 17: "E2:4", 18: "A2:4",
              19: "D2:4", 20: "-:4", 21: "-:4", 22: "-:2 r:2"},
        horn={12: "r:2 C#4:2", 13: "r:2 G3:2", 14: "-:1 A3:1 B3:2", 15: "D4:4", 16: "-:3 r:1", 17: "G3:4", 18: "E3:3 r:1"},
        piano={1: "r:2 D5:1 E5:1", 2: "A5:4", 5: "r:2.5 F#5:.5 D5:1", 6: "E5:3 r:1", 9: "r:3 B5:.5 A5:.5",
               10: "E5:4", 19: "r:2 D5:1 E5:1", 20: "A5:3 G5:1", 21: "F#5:4"},
        piano_l={1: "D2+A2:2 r:2", 2: "r:1 D3:1 G3:2", 3: "D2:1 A2:1 D3:2", 4: "B1:1 F#2:1 D3:2",
                 5: "G2:1 D3:1 F#3:2", 6: "E2:1 A2:1 E3:2", 7: "F#2:1 D3:1 A3:2", 8: "G2:1 D3:1 B3:2",
                 9: "E2:1 B2:1 G3:2", 10: "A2:1 E3:3", 11: "B1:1 F#2:1 D3:2", 12: "A1:1 A2:1 F#3:2",
                 13: "C2:1 G2:1 E3:2", 14: "B1:1 G2:1 D3:2", 15: "A1:1 A2:1 D3:1 A3:1", 16: "G1:1 G2:1 D3:2",
                 17: "E2:1 B2:1 G3:2", 18: "A1:1 E2:1 A2:2", 19: "D2+A2:4", 20: "D3:1 G3:1 B3:2",
                 21: "r:1 D3:1 A3:2", 22: "D2:4"},
        metal={1: "D3:4", 2: "-:3 r:1", 14: "r:2 D3:2", 15: "-:4", 20: "D3:4", 21: "-:4"},
    ))

ORU = dict(
    meter=3, bars=30, bpm=69, tail=5.0, mix={"solo": -6},
    rubato=[(1, .97), (5, 1), (8.4, 1), (8.9, .95), (9, 1), (12, 1), (12.9, .92), (13, 1.02), (18, 1.04), (18.9, .92),
            (19, .95), (20, 1), (20.9, .9), (21, .98), (25, .96), (27, .9), (29, .8), (31, .72)],
    dyn=[(1, .42), (4, .52), (5, .6), (9, .68), (12, .58), (13, .7), (16, .78), (18, .86), (19, .94), (20, .8), (21, .64),
         (24, .68), (26, .54), (28, .42), (29, .32), (30, .1), (31, .1)],
    chords="G5|G5|F/G|G5|G|F/G|C/G|G|Em|F/A|C|Dm7/F|C|G/B|Am7|F|C/E|F|G/D|Dm7|G|F/G|C/G|Cm/Eb|G/D|G7sus/D Dm7|C/G|G|G|G",
    parts=dict(
        reed={4: "r:2 G3:.5 A3:.5", 5: "D4:2 C4:.5 B3:.5", 6: "C4:1.5 A3:.5 F3:1", 7: "G3:1.5 A3:.5 C4:1",
              8: "B3:2 G3:.5 A3:.5", 9: "E4:2 D4:.5 B3:.5", 10: "C4:1.5 D4:.5 A3:1", 11: "G3:1 A3:1 C4:1",
              12: "D4:2 r:1", 20: "r:2 G3:.5 A3:.5", 21: "D4:2 C4:.5 B3:.5", 22: "C4:1.5 A3:.5 F3:1",
              23: "G3:1 C4:1 E4:1", 24: "Eb4:2 D4:.5 C4:.5", 25: "B3:2 G3:.5 A3:.5", 26: "A3:1.5 C4:.5 A3:1",
              27: "G3:3", 28: "-:2.5 r:.5"},
        vln1={12: "r:2 C4:.5 D4:.5", 13: "G4:2 F4:.5 E4:.5", 14: "D4:2 D4:.5 E4:.5", 15: "A4:2 G4:.5 E4:.5",
              16: "F4:1.5 G4:.5 A4:1", 17: "C5:1.5 B4:.5 G4:1", 18: "A4:2 G4:.5 A4:.5", 19: "D5:2 C5:.5 B4:.5",
              20: "A4:2 F4:1"},
        solo={18: "r:2 G3:.5 A3:.5", 19: "D4:2 C4:.5 B3:.5", 20: "A3:2 r:1"},
        vln2={13: "C4:3", 14: "D4:3", 15: "C4:3", 16: "-:3", 17: "-:3", 18: "-:3", 19: "B3:3", 20: "C4:2 r:1"},
        vla={9: "G3:3", 10: "F3:3", 11: "E3:3", 12: "F3:3", 13: "G3:3", 14: "-:3", 15: "-:3", 16: "A3:3",
             17: "G3:3", 18: "F3:3", 19: "G3:3", 20: "F3:3", 21: "G3:3", 22: "F3:3", 23: "E3:3", 24: "G3:3",
             25: "-:3", 26: "-:1.5 F3:1.5", 27: "E3:3", 28: "G3:3", 29: "-:3"},
        vc={5: "D3:3", 6: "C3:3", 7: "E3:3", 8: "D3:3", 9: "E3:3", 10: "C3:3", 11: "-:3", 12: "-:3", 13: "E3:3",
            14: "G3:3", 15: "E3:3", 16: "C3:3", 17: "-:3", 18: "-:3", 19: "D3:3", 20: "C3:3", 21: "D3:3",
            22: "C3:3", 23: "-:3", 24: "-:3", 25: "D3:3", 26: "C3:3", 27: "-:3", 28: "D3:3", 29: "-:3"},
        bass={3: "G2:3", 4: "-:3", 5: "-:3", 6: "-:3", 7: "-:3", 8: "-:3", 9: "E2:3", 10: "A2:3", 11: "C2:3",
              12: "F2:3", 13: "C3:3", 14: "B2:3", 15: "A2:3", 16: "F2:3", 17: "E2:3", 18: "F2:3", 19: "D2:3",
              20: "-:3", 21: "G2:3", 22: "-:3", 23: "-:3", 24: "Eb2:3", 25: "D2:3", 26: "-:3", 27: "G2:3",
              28: "-:3", 29: "-:3"},
        horn={15: "r:1 E4:1 C4:1", 16: "A3:3", 17: "E4:3", 18: "A3:3", 19: "D4:3", 20: "-:2 C4:1", 21: "B3:2 r:1"},
        pluck={1: "G2:1.5 D3:1 G3:.5", 2: "D3:1.5 A3:.5 G3:1", 3: "G2:1.5 C3:1 A3:.5", 4: "D3:1.5 G3:1.5",
               5: "G2:1.5 D3:1 G3:.5", 6: "F3:1.5 C3:1.5", 7: "G2:1.5 E3:1 C4:.5", 8: "D3:1.5 G3:1.5",
               9: "E2:1 B2:.5 G3:1 E3:.5", 10: "A2:1.5 C3:.5 F3:1", 11: "C3:1.5 G3:1 E3:.5", 12: "F2:1 A3:.5 D3:1.5",
               13: "C3:1 G3:.5 C4:1 E3:.5", 14: "B2:1 D3:.5 G3:1.5", 15: "A2:1 E3:.5 C4:1 G3:.5",
               16: "F2:1 C3:.5 A3:1 F3:.5", 17: "E2:1 C3:.5 G3:1 C4:.5", 18: "F2:1 C3:.5 F3:1 A3:.5",
               19: "D2:1 G3:.5 B3:1 D4:.5", 20: "D3:1.5 A3:1.5", 21: "G2:1.5 D3:1 G3:.5", 22: "F3:1.5 C3:1.5",
               23: "G2:1.5 C3:1 G3:.5", 24: "Eb3:1.5 C3:1.5", 25: "D2:1.5 G3:1 D3:.5", 26: "D3:1.5 F3:1.5",
               27: "G2:1.5 C3:1 E3:.5", 28: "D3:1 r:1 G4:.5 A4:.5", 29: "D5:1.5 C5:.5 B4:1", 30: "G2+D3:3"},
        # low = open centre stroke, tap = fingers near the rim
        drum={1: "low:3", 2: "low:2 tap:1", 3: "low:3", 4: "low:1.5 tap:.5 tap:1", 5: "low:2 tap:1", 6: "low:3",
              7: "low:2 tap:1", 8: "low:1.5 tap:.5 tap:1", 9: "low:2 tap:1", 10: "low:1.5 tap:1.5", 11: "low:2 tap:1",
              12: "low:1.5 tap:.5 tap:1", 13: "low:1.5 tap:.5 low:1", 14: "low:2 tap:1", 15: "low:1.5 tap:.5 low:1",
              16: "low:2 tap:.5 tap:.5", 17: "low:1.5 tap:.5 low:1", 18: "low:1.5 low:.5 low:1", 19: "low:3",
              20: "low:2 tap:1", 21: "low:2 tap:1", 22: "low:3", 23: "low:2 tap:1", 24: "low:3", 25: "low:2 tap:1",
              26: "low:3", 27: "low:3", 28: "r:3", 30: "low:3"},
    ))

CORRIN_SHORT = dict(
    meter=4, bars=5, bpm=68, tail=2.7, start=2,   # start: beats skipped at the front (an upbeat)
    rubato=[(1, 1), (3, 1), (3.9, .88), (4, .92), (6, .85)],
    dyn=[(1, .62), (2, .84), (3, .8), (4, .62), (5, .5), (6, .3)],
    chords="r|D/F#|Gmaj7 Asus4|D|D",
    parts=dict(
        solo={1: "r:2 D4:1 E4:1", 2: "A4:3 G4:1", 3: "F#4:2 E4:2", 4: "D4:4"},
        vln2={2: "D4:4", 3: "-:3 C#4:1", 4: "D4:4", 5: "-:1 r:3"},
        vla={2: "A3:4", 3: "B3:2 A3:2", 4: "-:4", 5: "-:1 r:3"},
        vc={2: "D3:4", 3: "G3:2 E3:2", 4: "F#3:4", 5: "-:1 r:3"},
        bass={2: "F#2:4", 3: "G2:2 A2:2", 4: "D2:4", 5: "-:1 r:3"},
        piano={1: "r:2 D5:1 E5:1", 4: "r:1 A5:1.5 G5:.5 F#5:1", 5: "-:4"},
        piano_l={2: "F#2:1 D3:1 A3:2", 3: "G2:1 D3:1 A2:1 E3:1", 4: "D2:1 A2:3", 5: "D3:4"},
    ))

ORU_SHORT = dict(
    meter=3, bars=6, bpm=72, tail=3.6, start=2,
    rubato=[(1, 1), (4, 1), (5, .9), (7, .82)],
    dyn=[(1, .64), (2, .86), (4, .84), (5, .7), (6, .6), (7, .35)],
    chords="r|G|F/G|C/G|G7sus/D Dm7|G",
    parts=dict(
        reed={1: "r:2 G3:.5 A3:.5", 2: "D4:2 C4:.5 B3:.5", 3: "C4:1.5 A3:.5 F3:1", 4: "G3:1 C4:1 E4:1",
              5: "D4:1 C4:1 A3:1", 6: "B3:3"},
        vla={2: "G3:3", 3: "F3:3", 4: "E3:3", 5: "G3:1.5 F3:1.5", 6: "G3:3"},
        vc={2: "D3:3", 3: "C3:3", 4: "-:3", 5: "-:3", 6: "D3:3"},
        bass={2: "G2:3", 3: "-:3", 4: "-:3", 5: "D2:3", 6: "G2:3"},
        pluck={2: "G2:1.5 D3:1 G3:.5", 3: "F3:1.5 C3:1.5", 4: "G2:1.5 C3:1 G3:.5", 5: "D3:1.5 F3:1.5",
               6: "G2:1 D3:.5 G3:.5 D4:.5 B4:.5"},
        drum={2: "low:2 tap:1", 3: "low:1.5 tap:.5 tap:1", 4: "low:2 tap:1", 5: "low:3", 6: "low:3"},
    ))

PIECES = {"corrin": CORRIN, "oru": ORU, "corrin_short": CORRIN_SHORT, "oru_short": ORU_SHORT,
          **music_themes.PLACES, **music_themes.MAKERS}


def events(piece, part):
    """[(beat, beats, [names])] with ties merged; checks that every bar is full."""
    out, m = [], piece["meter"]
    for bar, text in sorted(piece["parts"][part].items()):
        b = (bar - 1) * m
        for tok in text.split():
            n, d = tok.split(":")
            d = float(d)
            if n == "-":
                p = out[-1]
                assert abs(p[0] + p[1] - b) < 1e-6, (part, bar)
                out[-1] = (p[0], p[1] + d, p[2])
            elif n != "r":
                out.append((b, d, n.split("+")))
            b += d
        assert abs(b - bar * m) < 1e-6, (part, bar, text)
    return out


def clock(piece):
    """Beat to seconds, through the rubato curve."""
    m = piece["meter"]
    beats = np.arange(0, (piece["bars"] + 1) * m + 1e-9, 1 / 32)
    x, y = zip(*piece["rubato"])
    spb = 60 / (piece["bpm"] * np.interp(beats / m + 1, x, y))
    secs = np.concatenate([[0], np.cumsum(spb[:-1] / 32)])
    secs = secs - np.interp(piece.get("start", 0), beats, secs) + 0.12
    return lambda b: np.interp(b, beats, secs)


def level(piece, beat):
    x, y = zip(*piece["dyn"])
    return float(np.interp(beat / piece["meter"] + 1, x, y))


# ---------------------------------------------------------------- sustained instruments

def body_curve(name, peaks, floor=0.25, ripple=0.35):
    """Fixed resonances of an instrument body, sampled on a log-frequency grid. Vibrato moves the partials
    across them, which is most of what makes a string sound alive."""
    lf = np.linspace(np.log2(30), np.log2(16000), 1200)
    f = 2 ** lf
    g = np.full_like(f, floor)
    for fc, width, a in peaks:
        g += a * np.exp(-0.5 * (np.log2(f / fc) / width) ** 2)
    rip = gaussian_filter1d(rng("body" + name).standard_normal(1200), 6)
    return lf, g * np.exp(ripple * rip / rip.std())


# tilt: roll-off exponent when soft; open: how much brighter when loud; air: bow or breath noise
INST = {
    "violin": dict(peaks=[(290, .22, .7), (470, .2, .9), (900, .4, .55), (2300, .35, .28)], tilt=1.55, open=.4,
                   air=.03, airband=(900, 6500), attack=.16, release=.3, vib=.17, vrate=5.6, glide=.035, top=8500),
    "viola": dict(peaks=[(220, .22, .8), (380, .25, .9), (800, .4, .5), (1900, .35, .22)], tilt=1.6, open=.38,
                  air=.03, airband=(600, 5000), attack=.18, release=.34, vib=.14, vrate=5.3, glide=.035, top=7500),
    "cello": dict(peaks=[(110, .25, .6), (195, .25, .9), (400, .35, .8), (950, .4, .4), (1700, .3, .2)], tilt=1.55,
                  open=.4, air=.034, airband=(400, 4200), attack=.18, release=.36, vib=.15, vrate=5.1, glide=.045, top=7000),
    "bass": dict(peaks=[(75, .3, .7), (130, .3, .9), (330, .5, .7), (800, .4, .25)], tilt=1.55, open=.3, air=.03,
                 airband=(250, 2500), attack=.22, release=.42, vib=.06, vrate=4.6, glide=.04, top=4000),
    "horn": dict(peaks=[(330, .5, 1.), (650, .4, .4)], floor=.1, ripple=.1, tilt=1.9, open=1.1, air=.018,
                 airband=(300, 2200), attack=.11, release=.22, vib=.035, vrate=4.7, glide=.022, top=4500),
    "reed": dict(peaks=[(260, .5, .6), (620, .35, .8), (1250, .3, .35)], floor=.15, ripple=.15, tilt=1.35, open=.5,
                 even=.42, air=.036, airband=(700, 5000), attack=.09, release=.18, vib=.11, vrate=4.9, glide=.025, top=6500),
}
BODY = {k: body_curve(k, v["peaks"], v.get("floor", .25), v.get("ripple", .35)) for k, v in INST.items()}


def wander(n, seed, rate, amount):
    """Slow random drift at control rate."""
    x = gaussian_filter1d(rng(seed).standard_normal(n + 400), CR / rate / 6)[200:200 + n]
    return amount * x / (x.std() + 1e-9)


def sustain(phrase, inst, seed, solo):
    """One player, one connected phrase: a continuous tone whose pitch, bow force and brightness move.
    phrase: [(t0, t1, midi, level at start, level at end)]. Returns (start seconds, mono audio)."""
    p, r = INST[inst], rng("player" + seed)
    pre, post = 0.15, p["release"] + 0.35
    t0 = phrase[0][0] - pre
    n = int((phrase[-1][1] + post - t0) * CR) + 1
    tc = t0 + np.arange(n) / CR
    late = 0 if solo else r.normal(0, .012)
    edges = [a + late + r.normal(0, .006 if solo else .014) for a, *_ in phrase]
    ends = edges[1:] + [phrase[-1][1] + late]
    pitch, amp, vib = np.full(n, float(phrase[0][2])), np.zeros(n), np.zeros(n)
    prev = None
    for (a, b, m, lv, lv1), s, e in zip(phrase, edges, ends):
        d = e - s
        pitch[tc >= s - (0.02 if prev is not None else .2)] = m
        w = (tc >= s) & (tc < e)
        u = (tc[w] - s) / d
        # each note swells and recedes; long notes more than short ones
        shape = 1 - min(.32, .07 * d) * (np.cos(np.pi * np.clip(u / .45, 0, 1)) * .5 + .5) \
            - min(.4, .08 * d) * np.clip((u - .55) / .45, 0, 1) ** 1.5
        swell = lv + (lv1 - lv) * u + r.normal(0, .012)
        amp[w] = db(-21 * (1 - np.clip(swell, 0, 1.05))) * shape
        if prev is not None:              # change of bow or tongue
            dip = .5 if prev == m else (.22 if solo else .16)
            amp *= 1 - dip * np.exp(-.5 * ((tc - s) / .028) ** 2)
        vib[w] = p["vib"] * np.clip((tc[w] - s - .22) / .7, 0, 1) * (.6 + .5 * lv) * min(1, d / .9)
        prev = m
    a_s, r_s = p["attack"] * r.uniform(.85, 1.2), p["release"]
    amp[tc >= ends[-1]] = amp[max(0, np.searchsorted(tc, ends[-1]) - 1)]
    on = np.clip((tc - edges[0] + .04) / a_s, 0, 1)
    off = np.clip((tc - ends[-1] + .06) / (r_s + .1), 0, 1)
    amp = gaussian_filter1d(amp, .02 * CR) * np.sin(on * np.pi / 2) ** 2 * np.cos(off * np.pi / 2) ** 2
    amp = amp * np.exp(wander(n, seed + "a", 3.5, .045))
    pitch = gaussian_filter1d(pitch, p["glide"] * CR * (1 if solo else .8))
    vib = gaussian_filter1d(vib, .08 * CR)
    rate = p["vrate"] * r.uniform(.94, 1.06) * np.exp(wander(n, seed + "r", 1, .05))
    pitch = pitch + vib * np.sin(2 * np.pi * np.cumsum(rate) / CR + r.uniform(0, 6.28))
    pitch = pitch + wander(n, seed + "d", 4, .022) + (0 if solo else r.normal(0, .032))
    if inst in ("horn", "reed"):          # settles up into the first note
        pitch -= .35 * np.exp(-np.clip(tc - edges[0], 0, None) / .045)
    f = hz(pitch)
    N = (n - 1) * HOP
    xa, xc = np.arange(N), np.arange(n) * HOP
    z = np.exp(1j * (2 * np.pi * np.cumsum(np.interp(xa, xc, f)) / SR + r.uniform(0, 6.28))).astype(np.complex64)
    force = np.clip(1 + np.log10(np.maximum(amp, 1e-4)) * 20 / 21, 0, 1)
    tilt = p["tilt"] - p["open"] * (force - .5) + wander(n, seed + "t", 2.5, .035)
    lf, g = BODY[inst]
    K = max(4, min(48, int(p["top"] / f.min())))
    A = []
    for k in range(1, K + 1):
        a = k ** -tilt * np.interp(np.log2(k * f), lf, g) / (1 + (k * f / p["top"]) ** 6)
        A.append(a * p.get("even", 1) if k % 2 == 0 and k < 8 else a)
    total = gaussian_filter1d(np.sqrt(np.sum(np.square(A), axis=0)), .25 * CR)
    y, zk = np.zeros(N, np.float32), np.ones(N, np.complex64)
    turn = r.uniform(-.5, .5, K)          # phases near a sawtooth but not locked, so peaks stay moderate
    for k, a in enumerate(A):
        zk = zk * z
        y += np.interp(xa, xc, a / total).astype(np.float32) * (zk * np.complex64(np.exp(1j * turn[k]))).imag
    # noise of hair or breath, pulsing with the string
    hiss = band(rng("air" + seed).standard_normal(N), *p["airband"], 1)
    hiss *= (1 + .7 * z.imag) / hiss.std()
    start = 1 + 2.2 * np.exp(-np.clip(tc - edges[0], 0, None) / .07)
    y = y * np.sqrt(2) + hiss * np.interp(xa, xc, start * (1.25 - .5 * force)) * p["air"]
    return t0, y * np.interp(xa, xc, amp)


# ---------------------------------------------------------------- struck and plucked

def thump(n, seed, lo, hi, decay):
    x = rng(seed).standard_normal(n + 2000)
    x = band(x, lo, hi, 2)[1000:1000 + n]
    return x / x.std() * np.exp(-np.arange(n) / SR / decay) * np.minimum(1, np.arange(n) / 60)


def string_hit(m, vel, seed, kind):
    """Felt piano or plucked string: stiff-string partials, strings slightly apart, two-stage decay."""
    r, f0 = rng("hit" + seed), float(hz(m))
    if kind == "piano":
        B, spot, strings = 1.6e-4 * 2 ** ((m - 48) / 13), .121, ([0] if m < 32 else [-.55, .5] if m < 45 else [-.6, .1, .7])
        life = 5.5 * 2 ** (-(m - 48) / 17)
        soft_at = 520 + 1500 * vel ** 1.6 + .8 * f0
    else:
        B, spot, strings = 7e-5 * 2 ** ((m - 48) / 14), .19, [-.7, .8]
        life = 2.6 * 2 ** (-(m - 48) / 22)
        soft_at = 900 + 1900 * vel
    dur = min(11, life * 2.2 + .6)
    tt = np.arange(int(dur * SR)) / SR
    y = np.zeros(len(tt))
    for k in range(1, 41):
        f = k * f0 * np.sqrt(1 + B * k * k)
        if f > 7500:
            break
        a = abs(np.sin(np.pi * k * spot)) / k ** (.75 if kind == "piano" else 1.15) * np.exp(-f / soft_at)
        a *= np.exp(r.normal(0, .18))
        tau = life / (1 + (f / (900 if kind == "piano" else 1300)) ** 1.1) / 1.6
        for i, c in enumerate(strings):
            fc = f * 2 ** ((c + r.normal(0, .15)) / 1200)
            quick, slow = np.exp(-tt / (tau * .4)), np.exp(-tt / (tau * 1.5))
            y += a / len(strings) * (.62 * quick + .38 * slow) * np.sin(2 * np.pi * fc * tt + r.uniform(-.5, .5))
    rise = .0045 if kind == "piano" else .0018
    y *= 1 - np.exp(-tt / rise)
    y /= np.sqrt(np.mean(y[: SR // 3] ** 2))
    n = SR // 3
    if kind == "piano":                   # felt on string, key bed
        y[:n] += .16 * thump(n, seed + "k", 70, 420, .03) + .035 * thump(n, seed + "f", 500, 2200, .012)
    else:                                 # finger leaving the string, wooden body
        y[:n] += .16 * thump(n, seed + "k", 90, 330, .035) + .07 * thump(n, seed + "f", 900, 3500, .006)
    y *= np.minimum(1, (tt[-1] - tt) / .3)
    return y * db(-24 * (1 - vel))


def skin(kind, vel, seed):
    """Frame drum: circular-membrane modes, tension easing after the stroke, a little skin noise."""
    r = rng("drum" + seed)
    ratio = np.array([1, 1.594, 2.136, 2.296, 2.653, 2.918, 3.156, 3.6])
    if kind == "low":
        f0, amps, taus = 82, [1, .38, .2, .22, .1, .08, .05, .04], .42 / ratio ** 1.3
        bend, slap, hi = .1, .1, 900
    else:
        f0, amps, taus = 172, [.35, .7, .55, .4, .4, .3, .2, .2], .12 / ratio ** .8
        bend, slap, hi = .03, .3, 2600
    n = int(1.6 * SR)
    tt = np.arange(n) / SR
    glide = 2 * np.pi * np.cumsum(1 + bend * vel * np.exp(-tt / .045)) / SR
    y = sum(a * np.exp(r.normal(0, .15)) * np.exp(-tt / d) * np.sin(glide * f0 * q * r.uniform(.99, 1.01))
            for a, d, q in zip(amps, taus, ratio))
    y = y + slap * thump(n, seed, 250, hi, .014)
    y *= (1 - np.exp(-tt / .003)) * np.minimum(1, (tt[-1] - tt) / .2)
    return y / np.sqrt(np.mean(y[: SR // 4] ** 2)) * db(-20 * (1 - vel)) * (1 if kind == "low" else .42)


def bowed_metal(m, seconds, lv, seed):
    """A tuned plate drawn with a bow: few partials, each blooming at its own speed, twin modes beating slowly."""
    r, f0 = rng("metal" + seed), float(hz(m))
    n = int((seconds + 5) * SR)
    tt = np.arange(n) / SR
    y = np.zeros(n)
    for q, a, rise in ((1, .5, .9), (3.002, 1, 1.5), (4.004, .35, 1.9), (6.01, .3, 2.4), (9.03, .1, 2.8)):
        e = np.clip(tt / (rise + r.uniform(0, .4)), 0, 1)
        e = np.sin(e * np.pi / 2) ** 2 * np.where(tt > seconds, np.exp(-(tt - seconds) / (1.8 / q ** .4)), 1)
        for s in (-1, 1):
            y += a * e * np.sin(2 * np.pi * (f0 * q + s * r.uniform(.12, .3)) * tt + r.uniform(0, 6.28))
    hiss = band(r.standard_normal(n), 1500, 5000, 1)
    y += .03 * hiss / hiss.std() * np.clip(tt / 1.5, 0, 1) * np.where(tt > seconds, np.exp(-(tt - seconds) / .15), 1)
    return y * np.minimum(1, (tt[-1] - tt) / .5) * db(-24 * (1 - lv))


# ---------------------------------------------------------------- room and mix

# part: (instrument, players, pan -1..1, spread, distance 0 near..1 far, gain dB)
DESK = {
    "solo": ("cello", 1, .12, 0, .25, 2), "vln1": ("violin", 7, -.45, .3, .55, -5.5), "vln1b": ("violin", 4, -.2, .3, .6, -9),
    "vln2": ("violin", 5, -.15, .3, .6, -7), "vla": ("viola", 6, .25, .25, .6, -6), "vc": ("cello", 5, .42, .2, .55, -6),
    "bass": ("bass", 1, .3, 0, .6, -7), "horn": ("horn", 2, -.3, .1, .8, -6), "reed": ("reed", 1, -.1, 0, .25, 1),
    "piano": ("piano", 0, -.18, .12, .35, 2), "piano_l": ("piano", 0, -.18, .12, .35, -5),
    "pluck": ("pluck", 0, .28, .06, .3, -4), "drum": ("drum", 0, -.05, .05, .5, -5), "metal": ("metal", 0, .35, .2, .9, -14),
    "fiddle": ("violin", 1, -.15, 0, .3, 0), "alto": ("viola", 1, .1, 0, .28, 1), "horn1": ("horn", 1, -.15, 0, .55, 0),
}


def gains(pan):
    a = (np.clip(pan, -1, 1) + 1) * np.pi / 4
    return np.array([np.cos(a), np.sin(a)])


def early(pan, far):
    """First reflections of a wooden hall about 24 x 16 x 9 m, by image sources, for one seat on the stage."""
    src, ear = np.array([12 + 6 * pan, 9 + 5 * far, 1.3]), np.array([12., 3., 1.8])
    direct = np.linalg.norm(src - ear)
    ir = np.zeros((int(.09 * SR), 2))
    for ax, size in enumerate((24, 16, 9)):
        for wall in (0, size):
            for hop in (0, 1):            # one wall, or that wall and then the floor
                img = src.copy()
                img[ax] = 2 * wall - img[ax]
                if hop:
                    if ax == 2:
                        continue
                    img[2] = -img[2]
                d = np.linalg.norm(img - ear)
                i = int((d - direct) / 343 * SR)
                if 0 < i < len(ir):
                    ir[i] += gains((img - ear)[0] / d) * direct / d * (.75 if hop == 0 else -.55)
    return band(np.vstack([ir, np.zeros((2400, 2))]), 90, 4200, 1)


def late(seconds=2.3):
    """The shared tail: low notes ring a little longer than high ones; lows are thinned to keep the bass clear."""
    n = int(seconds * 1.7 * SR)
    r, tt = rng("hall"), np.arange(n) / SR
    out = np.zeros((n, 2))
    for lo, hi, rt, g in ((120, 300, 1.05, .7), (300, 900, 1, 1), (900, 2500, .82, .8), (2500, 7000, .5, .42)):
        x = band(r.standard_normal((n, 2)), lo, hi, 2)
        out += g * x / x.std() * np.sqrt(np.log(hi / lo)) * np.exp(-6.9 * tt / (seconds * rt))[:, None]
    out *= np.clip((tt - .018) / .05, 0, 1)[:, None] ** .5
    h = np.abs(np.fft.rfft(out, axis=0)) ** 2          # unit gain on average where the music lives
    f = np.fft.rfftfreq(n, 1 / SR)
    return out / np.sqrt(h[(f > 200) & (f < 2000)].mean(axis=0))


def job(a):
    kind, args = a
    return {"sustain": sustain, "hit": string_hit, "skin": skin, "metal": bowed_metal}[kind](*args)


def render(name, pool, stems=False):
    piece = PIECES[name]
    at = clock(piece)
    total = float(at(piece["bars"] * piece["meter"])) + piece["tail"]
    tasks = []                            # (part, seconds or None, pan, job)
    for part in piece["parts"]:
        inst, players, pan, spread, far, _ = DESK[part]
        pan = piece.get("pan", {}).get(part, pan)      # few players may all sit on one side
        ev = events(piece, part)
        if inst in INST:
            notes = [(float(at(b)), float(at(b + d)), midi(n[0]), level(piece, b), level(piece, b + d), b, d) for b, d, n in ev]
            top, low = max(x[2] for x in notes), min(x[2] for x in notes)
            if part in ("solo", "vln1", "reed", "fiddle", "alto"):       # lines grow a little as they climb
                climb = lambda m: .06 * ((m - low) / max(1, top - low) - .5)
                notes = [(a, e, m, u + climb(m), v + climb(m), b, d) for a, e, m, u, v, b, d in notes]
            phrases, cur = [], [notes[0]]
            for x, y in zip(notes, notes[1:]):
                if y[5] - (x[5] + x[6]) > 1e-6:
                    phrases.append(cur)
                    cur = []
                cur.append(y)
            phrases.append(cur)
            for i, ph in enumerate(phrases):
                ph = [x[:5] for x in ph]
                for q in range(players):
                    where = pan + (spread * (2 * q / (players - 1) - 1) if players > 1 else 0)
                    tasks.append((part, None, where, players, ("sustain", (ph, inst, f"{name}{part}{i}.{q}", players == 1))))
        else:
            r = rng(name + part)
            for j, (b, d, ns) in enumerate(ev):
                lv = level(piece, b)
                for h, nn in enumerate(ns):
                    s = float(at(b)) + r.normal(0, .007) + h * .035
                    v = float(np.clip(lv * .8 + .12 + r.normal(0, .025) + (.03 if b % piece["meter"] == 0 else -.02), .1, 1))
                    seed = f"{name}{part}{j}.{h}"
                    if inst == "drum":
                        k = ("skin", (nn, v, seed))
                        where = pan
                    elif inst == "metal":
                        k, where = ("metal", (midi(nn), float(at(b + d) - at(b)), lv, seed)), pan
                    else:
                        k = ("hit", (midi(nn), v, seed, inst))
                        where = pan + spread * (midi(nn) - 57) / 24
                    tasks.append((part, max(0, s), where, 1, k))
    n = int(total * SR)
    buses = {p: np.zeros((n, 2)) for p in piece["parts"]}
    for (part, s, pan, players, _), res in zip(tasks, pool.imap(job, [x[-1] for x in tasks], chunksize=2)):
        s, y = (s, res) if s is not None else res
        i = int(round(s * SR))
        if i < 0:
            y, i = y[-i:], 0
        y = y[: n - i]
        buses[part][i:i + len(y)] += y[:, None] * gains(pan) / np.sqrt(players)
    dry, send = np.zeros((n, 2)), np.zeros((n, 2))
    out_stems = {}
    for part, x in buses.items():
        _, _, pan, _, far, g = DESK[part]
        pan = piece.get("pan", {}).get(part, pan)
        x = x * db(g + piece.get("mix", {}).get(part, 0))
        refl = signal.fftconvolve(x.sum(axis=1)[:, None], early(pan, far), axes=0)[:n]
        d = x * (1 - .35 * far) + refl * (.16 + .16 * far)
        w = x * (.26 + .4 * far)
        dry += d
        send += w
        out_stems[part] = d
    tail = late()
    wet = np.stack([signal.fftconvolve(.8 * send[:, c] + .2 * send[:, 1 - c], tail[:, c])[:n] for c in (0, 1)], 1)
    mix = band(dry + wet, 32, None, 2)
    m = int(2.6 * SR)
    mix[-m:] *= (np.cos(np.linspace(0, np.pi, m)) * .5 + .5)[:, None]
    return (mix, out_stems) if stems else mix


def lufs(x):
    """Integrated loudness, ITU-R BS.1770 with gating."""
    y = signal.lfilter([1.53512485958697, -2.69169618940638, 1.19839281085285], [1, -1.69065929318241, .73248077421585], x, axis=0)
    y = signal.lfilter([1, -2, 1], [1, -1.99004745483398, .99007225036621], y, axis=0)
    e = np.vstack([[0, 0], np.cumsum(y ** 2, axis=0)])
    w, h = int(.4 * SR), int(.1 * SR)
    i = np.arange(0, len(y) - w, h)
    p = ((e[i + w] - e[i]) / w).sum(axis=1) + 1e-12
    l = -.691 + 10 * np.log10(p)
    p = p[l > -70]
    l = l[l > -70]
    return -.691 + 10 * np.log10(p[l > -.691 + 10 * np.log10(p.mean()) - 10].mean())


if __name__ == "__main__":
    want = sys.argv[1:] or list(PIECES)
    if unknown := set(want) - set(PIECES):
        sys.exit(f"no piece called {', '.join(unknown)}. There are: {', '.join(PIECES)}")
    bank, index = Bank("music"), OUT / "music.json"
    if index.exists():                    # what is not rendered now stays as it is
        bank.items = {k: v for k, v in json.loads(index.read_text()).items() if k.split("/")[1] not in want}
    with Pool(2) as pool:
        for name in want:
            x = render(name, pool)
            x = x - x.mean(axis=0)
            peak = 20 * np.log10(np.abs(x).max()) - 20 - lufs(x)
            bank.save(f"music/{name}", x, bus="Music", peak=min(-1.5, peak), quality=6)
            print(f"{name}: {len(x) / SR:.1f} s, peak {peak:.1f} dBFS at -20 LUFS", flush=True)
    bank.close()
