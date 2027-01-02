"""The themes of the other places and of the ship makers, as note data. gen_music.py renders them.

All grow from the cell of Corrin and Oru: up a step, up a fourth, down a step. What sets each apart is where in
its mode the cell stands, the metre, who plays, and where the tune goes next.

place       mode, metre, lead                       cell          what it is after
sill        E flat lydian, 6/4, solo violin         Eb F Bb A     ice: few notes, a raised fourth, one geyser at the peak
hale        F sharp aeolian, 4/4, solo viola        F# G# C# B    a work song: one voice calls, the low strings answer
ondra       A flat major, 6/8, horns then violins   Eb F Bb Ab    a slow swell under rolling strings; G flat as the light goes
grindstone  B phrygian, 7/8, solo violin            B C F E       a wary dance on plucked strings; the fifth is bent flat
patience    C minor, 4/4, one horn                  C D G F       Ostrell's march as one player remembers it, and never ends it

maker       mode, metre, lead                       cell          what it is after
dray        F major, 4/4, piano                     C D G F       lands on the keynote: a job done properly
harrow      E minor, 4/4 as 3+3+2, cellos, basses   E F# B A      a press, at the bottom of the orchestra
ostrell     C minor, 4/4, two horns                 C D G F       a march with every phrase the same length
reef        B flat lydian with a flat seventh, 5/4, reed   C D G F   one breath a bar, and no bar resolved
finch       E major, 3/4, solo violin               A B E D#      a waltz that leans on its leading note
volt        B dorian, 5/8, violins                  E F# B A      long notes over a motor
patch       A with both thirds, 9/8 as 2+2+2+3      G A D C       reed says C, fiddle says C sharp
"""


def roll(text):
    """Six quavers up and down four notes."""
    a, b, c, d = text.split()
    return " ".join(n + ":.5" for n in (a, b, c, d, c, b))


def run(text, each=".5"):
    return " ".join(f"{n}:{each}" for n in text.split())


# ---------------------------------------------------------------- places

SILL = dict(
    meter=6, bars=10, bpm=71, tail=5.5, mix={"metal": 3, "fiddle": -1},
    rubato=[(1, .95), (3, 1), (4.7, .95), (5, 1), (6.8, .96), (7, .94), (7.6, 1.04), (8.8, .92), (9, .94), (10, .88), (11, .8)],
    dyn=[(1, .4), (3, .5), (4, .44), (5, .56), (6, .68), (7, .96), (7.7, .88), (8.5, .66), (9, .5), (10, .34), (10.8, .12), (11, .1)],
    chords="Eb5|Eb5|Ebmaj7|F/Eb|Cm7|Gm/Bb F/A|Eb|Bb/D F/C|Eb|Eb",
    parts=dict(
        fiddle={2: "r:4 Eb4:1 F4:1", 3: "Bb4:4 A4:2", 4: "F4:3 G4:1.5 A4:1.5", 5: "C5:3 Bb4:1.5 G4:1.5",
                6: "D5:4 Eb5:1 F5:1", 7: "Bb5:3 A5:1 G5:2", 8: "F5:2 D5:1 C5:3", 9: "Bb4:3 G4:1 F4:2", 10: "-:4 r:2"},
        vln1b={6: "r:4 Eb4:1 F4:1", 7: "Bb4:3 A4:1 G4:2", 8: "F4:2 r:4"},
        vln2={5: "Eb4:6", 6: "D4:3 C4:3", 7: "Eb4:6", 8: "D4:3 C4:3", 9: "Bb3:6", 10: "-:3 r:3"},
        vla={3: "G3:6", 4: "A3:6", 5: "G3:6", 6: "Bb3:3 A3:3", 7: "G3:6", 8: "Bb3:3 A3:3", 9: "G3:6", 10: "-:3 r:3"},
        vc={3: "Eb3:6", 4: "-:6", 5: "C3:6", 6: "G3:3 F3:3", 7: "Eb3:6", 8: "F3:6", 9: "Eb3:6", 10: "-:3 r:3"},
        bass={5: "C2:6", 6: "Bb1:3 A1:3", 7: "Eb2:6", 8: "D2:3 C2:3", 9: "Eb2:6", 10: "-:3 r:3"},
        # drops of meltwater; at bar 7 the geyser goes up
        piano={1: "r:2 Bb5:1 A5:3", 4: "r:4 C6:.5 A5:1.5", 7: "r:2.5 G5:.25 A5:.25 D6:3", 10: "r:2 Bb5:1 A5:3"},
        piano_l={2: "Eb2+Bb2:6", 3: "Eb3:2 G3:1 D4:3", 5: "C3:2 G3:1 Eb4:3", 7: "Eb2:.5 Bb2:.5 Eb3:.5 G3:.5 Bb3:.5 F4:3.5",
                 9: "Eb3:2 Bb3:1 G4:3"},
        metal={1: "Eb3:6", 2: "-:5 r:1", 6: "r:3 F3:3", 9: "Eb3:6", 10: "-:4 r:2"},
    ))

HALE = dict(
    meter=4, bars=15, bpm=70, tail=4.5, mix={"drum": -1, "piano_l": 2},
    rubato=[(1, .97), (4, 1), (4.8, .94), (5, 1), (8.8, .96), (9, 1), (11, .98), (12.8, .92), (13, .96), (14, .9), (15, .8), (16, .74)],
    dyn=[(1, .5), (3, .54), (5, .6), (7, .62), (9, .7), (11, .96), (12, .9), (13, .64), (14, .5), (15, .36), (15.8, .1), (16, .1)],
    chords="F#5|F#5|F#m|F#m|A|F#m|D|E|C#m|C#m|F#m/A|Bm|D C#m|F#m|F#5",
    parts=dict(
        alto={3: "F#3:1 G#3:1 C#4:2", 4: "B3:1.5 A3:.5 F#3:2", 7: "D4:1 E4:1 A4:2", 8: "G#4:1.5 F#4:.5 E4:2",
              11: "F#4:1 G#4:1 C#5:2", 12: "B4:1.5 A4:.5 F#4:2", 13: "F#4:2 E4:1 C#4:1", 14: "A3:1 G#3:1 F#3:2", 15: "-:3 r:1"},
        horn={11: "F#3:1 G#3:1 C#4:2", 12: "B3:1.5 A3:.5 F#3:2"},
        vla={5: "E3:4", 6: "C#3:3 r:1", 7: "F#3:4", 8: "E3:4", 9: "E3:4", 10: "-:3 r:1", 11: "F#3:4", 12: "-:4",
             13: "-:2 E3:2", 14: "C#3:4", 15: "-:2 r:2"},
        vc={5: "A2:1 B2:1 C#3:2", 6: "F#2:3 r:1", 7: "D3:4", 8: "B2:4", 9: "G#2:1 B2:1 C#3:2", 10: "-:3 r:1",
            11: "A2:4", 12: "B2:4", 13: "D3:2 C#3:2", 14: "F#2:4", 15: "-:2 r:2"},
        bass={3: "F#1:4", 4: "-:4", 5: "A1:1 B1:1 C#2:2", 6: "F#1:3 r:1", 7: "D2:4", 8: "E2:4", 9: "G#1:1 B1:1 C#2:2", 10: "-:3 r:1",
              11: "A1:4", 12: "B1:4", 13: "D2:2 C#2:2", 14: "F#1:4", 15: "-:2 r:2"},
        piano_l={1: "F#2+C#3:3 C#3:1", 2: "F#2+C#3:4", 3: "F#2:4", 4: "F#2:3 C#3:1", 5: "r:2 C#3+E3:2", 6: "F#2+C#3:4", 7: "D2+A2:4",
                 8: "E2+B2:4", 9: "r:2 C#3+G#3:2", 10: "C#2+G#2:4", 11: "A1+A2:4", 12: "B1+B2:4", 13: "D2+A2:2 C#2+G#2:2",
                 14: "F#2+C#3:4", 15: "F#1+F#2:4"},
        # a pick, somewhere below
        drum={1: "low:3 tap:1", 2: "low:3 tap:1", 3: "low:4", 4: "low:3 tap:1", 5: "low:4", 6: "low:3 tap:1", 7: "low:4", 8: "low:3 tap:1",
              9: "low:4", 10: "low:3 tap:1", 11: "low:2 low:2", 12: "low:2 low:1 tap:1", 13: "low:4", 14: "low:4", 15: "low:4"},
    ))

ONDRA = dict(
    meter=3, bars=23, bpm=89, tail=5.0, mix={"pluck": -3, "horn": 2, "vln1": 2},
    rubato=[(1, .95), (3, 1), (6.8, .97), (7, 1), (10.5, .92), (11, 1), (14, 1.03), (17, .95), (18, 1), (20, .92), (21, .9), (23, .8), (24, .75)],
    dyn=[(1, .42), (2, .5), (5, .6), (7.5, .7), (10, .52), (11, .68), (13, .78), (15, .86), (17, 1), (18, .84), (20, .68), (21, .52), (22, .4), (23.5, .12), (24, .1)],
    chords="Ab|Ab|Ab|Cm|Fm7|Db|Bbm|Ab/C|Bbm7/Db|Eb7sus|Ab|Cm|Fm7|Db|Gb|Fm|Db|Eb7sus|Ab/C|Eb|Ab|Ab|Ab",
    parts=dict(
        horn={2: "r:2 Eb3:.5 F3:.5", 3: "Bb3:1.5 Ab3:1.5", 4: "Eb3:2 F3:.5 Ab3:.5", 5: "C4:1.5 Bb3:1 Ab3:.5", 6: "F3:2 Ab3:.5 Bb3:.5",
              7: "Bb3:1.5 Db4:1 C4:.5", 8: "Eb4:2 Db4:.5 C4:.5", 9: "Bb3:1.5 Ab3:1 F3:.5", 10: "Eb3:2 r:1",
              15: "Gb3:3", 16: "F3:3", 17: "Ab3:3", 18: "Bb3:2 r:1", 21: "r:2 Eb3:.5 F3:.5", 22: "Bb3:1.5 Ab3:1.5", 23: "-:2 r:1"},
        vln1={10: "r:2 Eb4:.5 F4:.5", 11: "Bb4:1.5 Ab4:1.5", 12: "Eb4:2 F4:.5 Ab4:.5", 13: "C5:1.5 Bb4:1 Ab4:.5", 14: "F4:2 Ab4:.5 Bb4:.5",
              15: "Eb5:1.5 Db5:1.5", 16: "C5:2 Bb4:.5 C5:.5", 17: "F5:1.5 Eb5:1 Db5:.5", 18: "Bb4:2 C5:.5 Db5:.5", 19: "C5:1.5 Ab4:1.5",
              20: "Bb4:1.5 G4:1.5", 21: "Ab4:3", 22: "-:3", 23: "-:1 r:2"},
        vln2={11: "Eb4:3", 12: "-:3", 13: "F4:3", 14: "-:3", 15: "Gb4:3", 16: "F4:3", 17: "-:3", 18: "Eb4:3", 19: "-:3", 20: "-:3",
              21: "-:3", 22: "-:3", 23: "-:1 r:2"},
        vla={5: "Ab3:3", 6: "-:3", 7: "F3:3", 8: "Ab3:3", 9: "-:3", 10: "-:3", 11: "-:3", 12: "G3:3", 13: "Ab3:3", 14: "-:3", 15: "Bb3:3",
             16: "Ab3:3", 17: "-:3", 18: "-:3", 19: "-:3", 20: "G3:3", 21: "Ab3:3", 22: "-:3", 23: "-:1 r:2"},
        vc={3: "Ab2:3", 4: "G2:3", 5: "F2:3", 6: "Db3:3", 7: "-:3", 8: "C3:3", 9: "Db3:3", 10: "Bb2:3", 11: "C3:3", 12: "-:3", 13: "-:3", 14: "Db3:3",
            15: "-:3", 16: "C3:3", 17: "Db3:3", 18: "-:3", 19: "Eb3:3", 20: "Db3:3", 21: "C3:3", 22: "-:3", 23: "-:1 r:2"},
        bass={6: "Db2:3", 7: "Bb1:3", 8: "C2:3", 9: "Db2:3", 10: "Eb2:3", 11: "Ab1:3", 12: "C2:3", 13: "F2:3", 14: "Db2:3", 15: "Gb1:3", 16: "F2:3",
              17: "Db2:3", 18: "Eb2:3", 19: "C2:3", 20: "Eb2:3", 21: "Ab1:3", 22: "-:3", 23: "-:1 r:2"},
        pluck={1: roll("Ab2 Eb3 Ab3 Eb4"), 2: roll("Ab2 Eb3 Ab3 Eb4"), 3: roll("Ab2 Eb3 Ab3 Eb4"), 4: roll("G2 Eb3 G3 C4"), 5: roll("F2 C3 F3 C4"),
               6: roll("Db3 F3 Ab3 Db4"), 7: roll("Bb2 F3 Bb3 Db4"), 8: roll("C3 Eb3 Ab3 Eb4"), 9: roll("Db3 F3 Bb3 F4"), 10: roll("Eb3 Ab3 Bb3 Eb4"),
               11: roll("Ab2 Eb3 Ab3 Eb4"), 12: roll("C3 Eb3 G3 Eb4"), 13: roll("F2 C3 F3 C4"), 14: roll("Db3 F3 Ab3 Db4"), 15: roll("Gb2 Db3 Gb3 Db4"),
               16: roll("F2 C3 F3 C4"), 17: roll("Db3 F3 Ab3 F4"), 18: roll("Eb3 Ab3 Bb3 Eb4"), 19: roll("C3 Eb3 Ab3 Eb4"), 20: roll("Eb3 G3 Bb3 Eb4"),
               21: roll("Ab2 Eb3 Ab3 Eb4"), 22: roll("Ab2 Eb3 Ab3 Eb4"), 23: "Ab2+Eb3:3"},
        piano_l={1: "Ab1+Ab2:3", 11: "Ab1+Ab2:3", 13: "F1+F2:3", 15: "Gb1+Gb2:3", 17: "Db2+Ab2:3", 21: "Ab1+Ab2:3"},
        metal={1: "Ab3:3", 2: "-:3", 15: "Gb3:3", 16: "r:3", 22: "Ab3:3", 23: "-:2 r:1"},
    ))

_B, _A, _E, _C = run("B2 F#3 B2 B2 F#3 A3 F#3"), run("A2 E3 A3 A2 E3 G3 E3"), run("E3 B3 E3 E2 B2 G3 B2"), run("C3 G3 C3 C3 G3 E3 G3")
_G = run("G2 D3 G3 G2 D3 B3 D3")
GRINDSTONE = dict(
    meter=3.5, bars=24, bpm=112, tail=3.6, mix={"pluck": 1, "drum": 2, "reed": -3, "fiddle": -1},
    rubato=[(1, 1), (8.5, 1), (9, .99), (12.6, .97), (13, 1), (17, 1.02), (20.6, .97), (21, 1), (23, .97), (25, .92)],
    dyn=[(1, .48), (5, .58), (9, .68), (12, .6), (13, .6), (16, .74), (17, .94), (20, .86), (21, .56), (23, .42), (24, .6), (25, .5)],
    chords="B5|B5|B5|B5|B5|Am|Em|B5|Em|C|Am|B5|Em|Am|Am|B5|B5|G|Am|B5|B5|B5|B5|B5",
    parts=dict(
        fiddle={5: "B3:1 C4:.5 F4:.5 E4:1.5", 6: "D4:.5 C4:.5 B3:1 A3:1.5", 7: "B3:1 C4:.5 F4:.5 G4:1.5", 8: "F#4:2 r:1.5",
                9: "E4:1 F#4:.5 B4:.5 A4:1.5", 10: "G4:.5 F#4:.5 E4:1 D4:1.5", 11: "C4:1 D4:.5 E4:.5 C4:1.5", 12: "B3:2 r:1.5",
                17: "B4:1 C5:.5 F5:.5 E5:1.5", 18: "D5:.5 C5:.5 B4:1 G4:1.5", 19: "A4:.5 B4:.5 C5:1 D5:1.5", 20: "B4:2.5 r:1", 24: "B3:.5 r:3"},
        vln1b={17: "B3:1 C4:.5 F4:.5 E4:1.5", 18: "D4:.5 C4:.5 B3:1 G3:1.5", 19: "A3:.5 B3:.5 C4:1 D4:1.5", 20: "B3:2.5 r:1"},
        reed={13: "G4:1 F#4:.5 E4:.5 B3:1.5", 14: "C4:1 E4:.5 D4:.5 C4:1.5", 15: "A3:1 B3:.5 C4:.5 E4:1.5", 16: "F#4:2 r:1.5",
              21: "B3:1 C4:.5 F4:.5 E4:1.5", 22: "-:1.5 r:2"},
        vla={9: "B3:3.5", 10: "G3:3.5", 11: "A3:3.5", 12: "F#3:2.5 r:1", 17: "F#3:3.5", 18: "G3:3.5", 19: "A3:3.5", 20: "F#3:2.5 r:1"},
        vc={9: "E3:3.5", 10: "C3:3.5", 11: "-:3.5", 12: "B2:2.5 r:1", 13: "E3:3.5", 14: "C3:3.5", 15: "A2:3.5", 16: "B2:2.5 r:1", 17: "B2:3.5", 18: "-:3.5",
            19: "C3:3.5", 20: "B2:2.5 r:1"},
        bass={5: "B1:3.5", 6: "A1:3.5", 7: "E2:3.5", 8: "B1:2.5 r:1", 9: "E2:3.5", 10: "C2:3.5", 11: "A1:3.5", 12: "B1:2.5 r:1", 17: "B1:3.5", 18: "G1:3.5",
              19: "A1:3.5", 20: "B1:2.5 r:1"},
        pluck={1: _B, 2: _B, 3: _B, 4: _B, 5: _B, 6: _A, 7: _E, 8: _B, 9: _E, 10: _C, 11: _A, 12: _B, 13: _E, 14: _A, 15: _A, 16: _B, 17: _B, 18: _G, 19: _A,
               20: _B, 21: _B, 22: _B, 23: "B2:1 F#3:1 B2:1.5", 24: "B2+F#3+B3:3.5"},
        drum={3: "low:2 tap:1.5", 4: "low:1 tap:1 low:.5 tap:.5 tap:.5", **{b: "low:1 tap:1 low:.5 tap:.5 tap:.5" for b in (5, 7, 9, 11, 17, 18, 19)},
              **{b: "low:1 tap:1 low:1.5" for b in (6, 8, 10, 12, 20, 21)}, 13: "low:2 tap:1.5", 14: "low:2 tap:1.5", 15: "low:1 tap:1 low:.5 tap:.5 tap:.5",
              16: "low:1 tap:.5 tap:.5 low:.5 low:.5 low:.5", 24: "low:3.5"},
    ))

PATIENCE = dict(
    meter=4, bars=12, bpm=58, tail=5.5, mix={"metal": 2, "horn1": -2},
    rubato=[(1, .95), (2, 1), (3.5, .95), (4, 1), (5.5, .95), (6, 1), (9, .96), (10, .92), (11, .88), (12, .82), (13, .75)],
    dyn=[(1, .44), (2, .5), (4, .56), (5.5, .5), (6, .66), (7, .84), (8, .76), (9, .6), (10, .5), (11, .4), (12, .24), (12.6, .1), (13, .1)],
    chords="C5|Cm|Bb|Eb|Fm|Eb|Ab|Eb/G|Fm7 G7sus|Cm|C5|C5",
    parts=dict(
        horn1={2: "C3:1.5 D3:.5 G3:2", 3: "F3:3 r:1", 4: "Eb3:1.5 F3:.5 Bb3:2", 5: "Ab3:3 r:1", 10: "r:2 C3:1.5 D3:.5", 11: "G3:1.5 F3:.5 D3:2", 12: "-:2.5 r:1.5"},
        alto={5: "r:2 C4:1 D4:1", 6: "G4:3 F4:1", 7: "Eb4:1.5 F4:.5 Bb4:1 Ab4:1", 8: "G4:2 Eb4:2", 9: "F4:2 D4:2", 10: "C4:3 r:1"},
        vln2={6: "Bb3:4", 7: "C4:4", 8: "Bb3:4", 9: "C4:4", 10: "G3:4", 11: "-:2 r:2"},
        vla={6: "G3:4", 7: "Ab3:4", 8: "G3:4", 9: "Ab3:2 G3:2", 10: "Eb3:4", 11: "D3:2 r:2"},
        vc={3: "D3:4", 4: "Bb2:4", 5: "C3:4", 6: "Eb3:4", 7: "-:4", 8: "-:4", 9: "F3:2 D3:2", 10: "C3:4", 11: "-:2 r:2"},
        bass={5: "F2:4", 6: "Eb2:4", 7: "Ab1:4", 8: "G1:4", 9: "F2:2 G2:2", 10: "C2:4", 11: "-:2 r:2"},
        # the ship's bell
        piano_l={1: "C2+G2+C3:4", 2: "C3:4", 3: "Bb1+F2:4", 4: "Eb2+Bb2:4", 5: "F2+C3:4", 7: "Ab1+Ab2:4", 8: "G2+Bb2:4", 10: "C2+G2:4", 12: "C2+G2+C3:4"},
        metal={1: "C3:4", 2: "-:2 r:2", 11: "r:2 C3:2", 12: "-:4"},
    ))

SILL_SHORT = dict(
    meter=6, bars=3, bpm=74, tail=4.2, start=4, mix={"fiddle": -1},
    rubato=[(1, 1), (2, 1), (2.8, .95), (3, .94), (4, .82)],
    dyn=[(1, .6), (2, .84), (2.8, .74), (3, .66), (3.6, .5), (4, .3)],
    chords="r|Eb Eb|F/Eb Eb",
    parts=dict(
        fiddle={1: "r:4 Eb4:1 F4:1", 2: "Bb4:3 A4:1 G4:2", 3: "F4:2 D4:1 Eb4:3"},
        vln2={2: "Eb4:6", 3: "C4:3 Bb3:3"}, vla={2: "G3:6", 3: "A3:3 G3:3"}, vc={2: "Eb3:6", 3: "-:6"}, bass={2: "Eb2:6", 3: "-:6"},
        piano={3: "r:3.5 Bb5:.5 A5:.5 D6:1.5"}, piano_l={2: "Eb2:1 Bb2:1 G3:4", 3: "r:3 Eb2+Bb2:3"}, metal={2: "Eb3:6", 3: "-:5 r:1"},
    ))

HALE_SHORT = dict(
    meter=4, bars=4, bpm=72, tail=3.6, pan={"alto": -.2, "vc": .25, "vla": .1},
    rubato=[(1, 1), (2.8, .97), (3, .98), (4, .88), (5, .8)],
    dyn=[(1, .66), (2, .84), (3, .74), (4, .56), (5, .3)],
    chords="F#m|Bm|A E|F#5",
    parts=dict(
        alto={1: "F#3:1 G#3:1 C#4:2", 2: "B3:1.5 A3:.5 F#3:2", 3: "E4:1 C#4:1 B3:1 G#3:1", 4: "F#3:4"},
        vla={2: "D3:4", 3: "E3:4", 4: "C#3:4"}, vc={1: "F#2:4", 2: "B2:4", 3: "A2:2 B2:2", 4: "F#2:4"}, bass={1: "F#1:4", 2: "B1:4", 3: "A1:2 E2:2", 4: "F#1:4"},
        piano_l={1: "F#2+C#3:4", 2: "B1+B2:4", 3: "A2:2 E2+B2:2", 4: "F#2+C#3:4"}, drum={1: "low:3 tap:1", 2: "low:3 tap:1", 3: "low:2 low:2", 4: "low:4"},
    ))

ONDRA_SHORT = dict(
    meter=3, bars=7, bpm=90, tail=3.8, start=2, mix={"pluck": -2, "horn": 1},
    rubato=[(1, 1), (4, 1), (5.8, .9), (6, .93), (8, .8)],
    dyn=[(1, .64), (2, .78), (4, .9), (5, .8), (6, .62), (7, .44), (8, .25)],
    chords="r|Ab|Fm|Gb|Eb7sus|Ab|Ab",
    parts=dict(
        vln1={1: "r:2 Eb4:.5 F4:.5", 2: "Bb4:1.5 Ab4:1.5", 3: "C5:1.5 Bb4:1 Ab4:.5", 4: "Db5:1.5 Bb4:1.5", 5: "Bb4:1.5 C5:1 Bb4:.5", 6: "Ab4:3", 7: "-:2 r:1"},
        horn={2: "Eb3:3", 3: "F3:3", 4: "Gb3:3", 5: "Ab3:3", 6: "r:2 Eb3:.5 F3:.5", 7: "Ab3:2 r:1"},
        vla={2: "Ab3:3", 3: "-:3", 4: "Bb3:3", 5: "Ab3:3", 6: "-:3", 7: "-:2 r:1"}, vc={2: "C3:3", 3: "-:3", 4: "Db3:3", 5: "Eb3:3", 6: "C3:3", 7: "-:2 r:1"},
        bass={2: "Ab1:3", 3: "F2:3", 4: "Gb1:3", 5: "Eb2:3", 6: "Ab1:3", 7: "-:2 r:1"},
        pluck={2: roll("Ab2 Eb3 Ab3 Eb4"), 3: roll("F2 C3 F3 C4"), 4: roll("Gb2 Db3 Gb3 Db4"), 5: roll("Eb3 Ab3 Bb3 Eb4"), 6: roll("Ab2 Eb3 Ab3 Eb4"), 7: "Ab2+Eb3:3"},
    ))

GRINDSTONE_SHORT = dict(
    meter=3.5, bars=6, bpm=112, tail=3.0, mix={"pluck": 3, "drum": 2, "fiddle": -1},
    rubato=[(1, 1), (5, 1), (5.9, .92), (7, .9)],
    dyn=[(1, .62), (2, .74), (4, .88), (5, .84), (6, .8), (7, .6)],
    chords="B5|B5|Am|Em|Am|B5",
    parts=dict(
        fiddle={2: "B3:1 C4:.5 F4:.5 E4:1.5", 3: "D4:.5 C4:.5 B3:1 A3:1.5", 4: "B3:1 E4:.5 F#4:.5 G4:1.5", 5: "E4:.5 D4:.5 C4:1 A3:1.5", 6: "B3:2.5 r:1"},
        vla={4: "G3:3.5", 5: "A3:3.5", 6: "F#3:2.5 r:1"}, vc={4: "E3:3.5", 5: "C3:3.5", 6: "B2:2.5 r:1"}, bass={2: "B1:3.5", 3: "A1:3.5", 4: "E2:3.5", 5: "A1:3.5", 6: "B1:2.5 r:1"},
        pluck={1: _B, 2: _B, 3: _A, 4: _E, 5: _A, 6: "B2+F#3+B3:3.5"},
        drum={1: "low:2 tap:1.5", **{b: "low:1 tap:1 low:.5 tap:.5 tap:.5" for b in (2, 3, 4)}, 5: "low:1 tap:1 low:.5 low:.5 low:.5", 6: "low:3.5"},
    ))

# ---------------------------------------------------------------- makers

DRAY = dict(
    meter=4, bars=7, bpm=94, tail=3.2, start=2.5, mix={"pluck": 1},
    rubato=[(1, 1), (5, 1), (5.9, .93), (6, .96), (8, .85)],
    dyn=[(1, .6), (2, .7), (4, .82), (5, .84), (6, .68), (7, .5), (8, .3)],
    chords="r|F|Bb C|Gm7|C7|F|F",
    parts=dict(
        piano={1: "r:3 C5:.5 D5:.5", 2: "G5:1.5 F5:.5 C5:1 A4:1", 3: "Bb4:1 D5:1 C5:1 C5:.5 D5:.5", 4: "G5:1.5 A5:.5 F5:1 D5:1", 5: "C5:1.5 D5:.5 E5:1 G5:1", 6: "F5:3 r:1",
               7: "r:1 C5:.5 D5:.5 F5:2"},
        alto={4: "D4:3 F4:1", 5: "E4:2 C4:2", 6: "A3:2 C4:2", 7: "-:2 r:2"},
        vc={2: "F2:4", 3: "D3:2 C3:2", 4: "Bb2:4", 5: "C3:4", 6: "-:4", 7: "-:2 r:2"},
        pluck={2: "F2:1 C3:.5 F3:.5 A2:1 C3:1", 3: "Bb2:1 F3:1 C3:1 G3:1", 4: "G2:1 D3:.5 G3:.5 Bb2:1 D3:1", 5: "C3:1 G3:.5 Bb3:.5 C3:1 G2:1", 6: "F2:1 C3:.5 F3:.5 A3:2", 7: "F2+C3:4"},
    ))

HARROW = dict(
    meter=4, bars=8, bpm=92, tail=3.2, mix={"vc": 6, "drum": 3, "piano_l": -2, "horn": 3, "bass": -3},
    rubato=[(1, 1), (7, 1), (7.8, .9), (8, .92), (9, .85)],
    dyn=[(1, .7), (2, .74), (4, .84), (6, .96), (7.5, .96), (8, .84), (8.7, .5), (9, .3)],
    chords="E5|Em|Am/E|C/E|Bm/E|G|Am B|E5",
    parts=dict(
        vc={2: "E2:1.5 F#2:1.5 B2:1", 3: "A2:3 G2:1", 4: "E2:1.5 F#2:1.5 C3:1", 5: "B2:3 A2:1", 6: "G2:1.5 A2:1.5 D3:1", 7: "C3:1.5 B2:1.5 F#2:1", 8: "E2:3 r:1"},
        bass={2: "E1:4", 3: "-:4", 4: "-:4", 5: "-:4", 6: "G1:4", 7: "A1:3 B1:1", 8: "E1:3 r:1"},
        horn={4: "E3:1.5 F#3:1.5 C4:1", 5: "B3:3 A3:1", 6: "G3:1.5 A3:1.5 D4:1", 7: "C4:1.5 B3:1.5 F#3:1", 8: "E3:3 r:1"},
        vla={4: "G3:4", 5: "F#3:4", 6: "B3:4", 7: "A3:3 D#3:1", 8: "E3:3 r:1"}, vln2={6: "D4:4", 7: "E4:3 D#4:1", 8: "B3:3 r:1"},
        piano_l={b: n for b, n in enumerate(("E1+E2:1.5 E2:1.5 B1+B2:1", "E1+E2:1.5 E2:1.5 B1+B2:1", "E1+E2:1.5 E2:1.5 E2:1", "E1+E2:1.5 E2:1.5 C2+C3:1", "E1+E2:1.5 E2:1.5 E2:1",
                                             "G1+G2:1.5 G2:1.5 D2+D3:1", "A1+A2:1.5 A2:1.5 B1+B2:1", "E1+E2+B2:4"), 1)},
        drum={**{b: "low:1.5 low:1.5 low:1" for b in range(1, 7)}, 7: "low:1.5 low:1.5 low:.5 low:.5", 8: "low:4"},
    ))

OSTRELL = dict(
    meter=4, bars=9, bpm=108, tail=2.8, mix={"horn": 6, "drum": 3, "vc": 1},
    rubato=[(1, 1), (8.7, 1), (9, .97), (10, .95)],
    dyn=[(1, .6), (2, .7), (4, .76), (6, .92), (7, .9), (8, .84), (9, .78), (9.8, .5), (10, .4)],
    chords="C5|Cm|Bb/D|Eb|Fm|Cm/Eb|Cm7|Gm|C5",
    parts=dict(
        horn={2: "C3:1.5 D3:.5 G3:2", 3: "F3:1.5 Eb3:.5 D3:2", 4: "Eb3:1.5 F3:.5 Bb3:2", 5: "Ab3:1.5 G3:.5 F3:2", 6: "C4:1.5 D4:.5 Eb4:2", 7: "C4:1.5 Bb3:.5 G3:2", 8: "F3:1.5 D3:.5 G3:2", 9: "C3:3 r:1"},
        # clipped chords on the beat
        vla={b: f"{a}:.6 r:.4 {a}:.6 r:.4 {a}:.6 r:.4 {c}:.6 r:.4" for b, a, c in ((4, "G3", "G3"), (5, "Ab3", "Ab3"), (6, "G3", "G3"), (7, "Eb3", "Eb3"), (8, "D3", "D3"))} | {9: "G3:2 r:2"},
        vc={b: f"{a}:.6 r:.4 {c}:.6 r:.4 {a}:.6 r:.4 {c}:.6 r:.4" for b, a, c in
            ((1, "C2", "G2"), (2, "C2", "G2"), (3, "D2", "Bb2"), (4, "Eb2", "Bb2"), (5, "F2", "C3"), (6, "Eb2", "G2"), (7, "C2", "G2"), (8, "G2", "D3"))} | {9: "C2:2 r:2"},
        vln2={6: "Eb4:2 C4:2", 7: "G4:2 Eb4:2", 8: "D4:4", 9: "C4:2 r:2"},
        drum={**{b: "low:1 tap:.5 tap:.5 low:1 tap:1" for b in (1, 2, 4, 6)}, **{b: "low:1 tap:.5 tap:.5 low:1 tap:.5 tap:.5" for b in (3, 5, 7)}, 8: "low:1 tap:1 low:1 tap:.25 tap:.25 tap:.25 tap:.25", 9: "low:4"},
    ))

REEF = dict(
    meter=5, bars=6, bpm=84, tail=3.6, start=2, mix={"metal": 4},
    rubato=[(1, 1), (2, .97), (3, 1), (4, .97), (5, 1), (6, .92), (7, .85)],
    # in and out with every bar
    dyn=[(1, .4), (2.2, .84), (2.95, .42), (3.3, .62), (3.7, .46), (4.25, .96), (4.95, .5), (5.3, .72), (6, .44), (6.6, .2), (7, .15)],
    chords="Bb5|C/Bb|Bb|Bb7|Gm7|Bb5",
    parts=dict(
        reed={1: "r:3 C4:1 D4:1", 2: "G4:3 F4:1 E4:1", 3: "D4:2 r:1 D4:1 E4:1", 4: "Ab4:2.5 G4:1.5 E4:1", 5: "F4:1 D4:1 C4:3", 6: "-:2.5 r:2.5"},
        vla={2: "G3:5", 3: "F3:5", 4: "D3:5", 5: "F3:5", 6: "-:3 r:2"}, vc={1: "r:2 Bb2:3", 2: "-:5", 3: "-:5", 4: "-:5", 5: "G2:5", 6: "Bb2:3 r:2"},
        vln2={2: "C4:5", 3: "Bb3:5", 4: "-:5", 5: "-:5", 6: "-:3 r:2"},
        pluck={3: "r:2.5 F4:.5 D5:2", 5: "r:3.5 F4:.5 D5:1", 6: "r:3 Bb4:.5 E5:1.5"},
        metal={2: "Bb3:5", 3: "-:3 r:2", 4: "Bb3:5", 5: "-:2 r:3", 6: "Bb3:3 r:2"},
    ))

FINCH = dict(
    meter=3, bars=12, bpm=116, tail=3.2, mix={"fiddle": 0, "piano_l": -1},
    rubato=[(1, .95), (2, .97), (3, 1.03), (5.6, .95), (6, 1), (8, .93), (9, 1.02), (10.8, .88), (11, .95), (13, .82)],
    dyn=[(1, .5), (2, .64), (4, .62), (6, .78), (8, .94), (9, .8), (10, .66), (11, .58), (12, .4), (13, .25)],
    chords="A|A|C#m7|A|B|F#m7|A|E/G#|F#m6|B7|E|E",
    parts=dict(
        fiddle={1: "r:2 A4:.5 B4:.5", 2: "E5:2 D#5:1", 3: "C#5:1.5 B4:.5 G#4:1", 4: "A4:1 C#5:1 E5:1", 5: "D#5:2 B4:.5 C#5:.5", 6: "F#5:2 E5:1", 7: "C#5:1.5 D#5:.5 E5:1",
                8: "G#5:1.5 F#5:.5 E5:1", 9: "D#5:1 C#5:1 A4:1", 10: "B4:1.5 C#5:.5 D#5:1", 11: "E5:3", 12: "-:1.5 r:1.5"},
        piano_l={1: "A2:1 E3+C#4:2", 2: "A2:1 E3+C#4:2", 3: "C#3:1 G#3+E4:2", 4: "A2:1 E3+C#4:2", 5: "B2:1 F#3+D#4:2", 6: "F#2:1 E3+A3:2", 7: "A2:1 E3+C#4:2", 8: "G#2:1 E3+B3:2",
                 9: "F#2:1 C#3+A3:2", 10: "B2:1 F#3+A3:2", 11: "E2:1 B2+G#3:2", 12: "E2+B2:3"},
        piano={5: "r:1 F#5:.5 B5:1.5", 11: "r:1.5 B5:.5 G#5:.5 B5:.5", 12: "E6:3"},
        alto={6: "A3:3", 7: "C#4:3", 8: "B3:3", 9: "A3:3", 10: "F#4:2 A3:1", 11: "G#3:3", 12: "-:1.5 r:1.5"}, vc={6: "F#3:3", 7: "E3:3", 8: "G#2:3", 9: "F#2:3", 10: "B2:3", 11: "E3:3", 12: "-:1.5 r:1.5"},
    ))

_MOTOR = {"Bm": "B2 F#3 B3 A3 F#3", "D": "D3 A3 D3 F#3 A3", "E": "E2 B2 E3 G#3 B3", "A": "A2 E3 A3 C#4 E3", "F#m": "F#2 C#3 F#3 A3 C#3"}
_WAY = ("Bm Bm Bm Bm Bm Bm D E Bm Bm D A F#m F#m E A Bm Bm Bm").split()
VOLT = dict(
    meter=2.5, bars=21, bpm=178, tail=2.6, mix={"pluck": 1, "drum": 4, "vln1b": 10, "fiddle": -1, "vc": 2}, pan={"vln1b": .05, "fiddle": .1},
    rubato=[(1, 1), (22, 1)],
    dyn=[(1, .56), (5, .68), (9, .76), (13, .88), (14, 1), (17, .9), (20, .84), (21, .84), (22, .6)],
    chords="|".join(_WAY) + "|Bm|B5",
    parts=dict(
        vln1b={5: "E4:1.5 F#4:1", 6: "B4:2.5", 7: "A4:1.5 F#4:1", 8: "G#4:2.5", 9: "E4:1.5 F#4:1", 10: "B4:1.5 C#5:1", 11: "D5:1.5 C#5:1", 12: "A4:2.5", 13: "A4:1.5 C#5:1", 14: "F#5:2.5",
               15: "E5:1.5 D5:1", 16: "C#5:1.5 A4:1", 17: "B4:2.5", 18: "-:2.5", 19: "-:1.5 r:1"},
        fiddle={13: "A4:1.5 C#5:1", 14: "F#5:2.5", 15: "E5:1.5 D5:1", 16: "C#5:1.5 A4:1", 17: "B4:2.5", 18: "-:2.5", 19: "-:1.5 r:1"},
        vla={9: "D4:2.5", 10: "-:2.5", 11: "F#3:2.5", 12: "E3:2.5", 13: "C#4:2.5", 14: "-:2.5", 15: "B3:2.5", 16: "A3:2.5", 17: "D4:2.5", 18: "-:2.5", 19: "-:1.5 r:1"},
        vc={b: f"{n}:1 r:.5 {n}:.6 r:.4" for b, n in enumerate("B2 B2 D3 E3 B2 B2 D3 A2 F#2 F#2 E2 A2 B2 B2 B2".split(), 5)} | {21: "B2:1 r:1.5"},
        pluck={**{b: run(_MOTOR[c]) for b, c in enumerate(_WAY, 1)}, 20: run("B2 F#3 B3 F#3 A3"), 21: "B2+F#3+B3:2.5"},
        drum={**{b: "low:.5 tap:.5 tap:.5 low:.5 tap:.5" for b in range(3, 20)}, 20: "low:.5 tap:.5 low:.5 low:.5 low:.5", 21: "low:2.5"},
    ))

PATCH = dict(
    meter=4.5, bars=9, bpm=132, tail=2.8, mix={"pluck": 3, "drum": 1, "reed": -3, "fiddle": -2},
    rubato=[(1, .97), (2, 1), (4.7, .98), (5, 1.02), (7.8, .93), (8, .96), (10, .84)],
    dyn=[(1, .6), (3, .7), (5, .8), (7, .92), (8, .74), (9, .56), (10, .4)],
    chords="A|A|A|G|D|Em|A|A|A",
    parts=dict(
        reed={2: "r:3.5 G3:.5 A3:.5", 3: "D4:2 C4:1 A3:1.5", 4: "B3:1 G3:1 D4:1 B3:1.5", 5: "A3:2 r:2.5", 6: "r:2 B3:1 E4:1.5", 7: "D4:1 C4:1 A3:1 G3:1.5", 8: "A3:4.5", 9: "-:2 r:2.5"},
        # comes in late with the same tune, and has the other third
        fiddle={4: "r:3.5 G4:.5 A4:.5", 5: "D5:2 C#5:1 A4:1.5", 6: "B4:1 G4:1 E4:1 G4:1.5", 7: "D5:1 C#5:1 B4:1 G4:1.5", 8: "F#4:1 G4:.5 E4:3", 9: "-:2 r:2.5"},
        vc={5: "D3:4.5", 6: "E3:3 G2:1.5", 7: "A2:4.5", 8: "-:4.5", 9: "-:2 r:2.5"},
        pluck={1: "A2:1 E3:1 C#4:1 A2:1 G3:.5", 2: "A2:1 E3:1 C#4:1 A2:1 G3:.5", 3: "A2:1 E3:1 A3:1 A2:1 E3:.5", 4: "G2:1 D3:1 B3:1 G2:1 D3:.5", 5: "D3:1 A3:1 F#3:1 D3:1 A3:.5",
               6: "E3:1 B3:1 G3:1 G2:1 B2:.5", 7: "A2:1 E3:1 A3:1 A2:1 E3:.5", 8: "A2:1 E3:1 C#4:1 A2:1.5", 9: "A2+E3:2.5 G3:2"},
        drum={1: "low:1 tap:1 tap:1 low:1.5", **{b: "low:1 tap:1 low:1 tap:.5 tap:.5 tap:.5" for b in (2, 3, 4, 5, 6)}, 7: "low:1 low:1 low:1 tap:.5 tap:.5 tap:.5", 8: "low:3 tap:1.5", 9: "r:2.5 tap:2"},
    ))

PLACES = {"sill": SILL, "hale": HALE, "ondra": ONDRA, "grindstone": GRINDSTONE, "patience": PATIENCE,
          "sill_short": SILL_SHORT, "hale_short": HALE_SHORT, "ondra_short": ONDRA_SHORT, "grindstone_short": GRINDSTONE_SHORT}
MAKERS = {"maker_dray": DRAY, "maker_harrow": HARROW, "maker_ostrell": OSTRELL, "maker_reef": REEF, "maker_finch": FINCH,
          "maker_volt": VOLT, "maker_patch": PATCH}
