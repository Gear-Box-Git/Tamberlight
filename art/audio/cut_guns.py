"""Cut the pieces that gen_guns.py uses out of the recordings and keep them in art/audio/source/guns.

Run: python art/audio/cut_guns.py FOLDER

Only needed to choose other pieces. FOLDER holds the recordings as they were downloaded: `library` with the wav files of
the Free Firearm Sound Library, and `freesound` with <number>.ogg. Where each came from is in source/guns/README.md.
"""
import subprocess, sys
from pathlib import Path
import numpy as np

SR = 48000
OUT = Path(__file__).parent / "source" / "guns"
# name: (recording, channel, seconds in, seconds long). `None` for the length of a shot: until it has died away.
SHOTS = {
    "pistol": [("X_39P", 0, 1.40), ("X_39P", 0, 6.44), ("X_39P", 0, 10.66), ("X_39P", 1, 1.40)],
    "revolver": [("V_27P", 0, 0.80), ("V_27P", 0, 6.21), ("V_27P", 1, 0.80), ("V_27P", 1, 6.21)],
    "short": [("G_31P", 0, 0.29), ("G_31P", 0, 3.50), ("G_31P", 0, 6.72), ("G_31P", 1, 3.50)],
    "rifle": [("C_28P", 0, 0.61), ("C_28P", 0, 3.25), ("C_28P", 0, 6.02), ("C_28P", 0, 9.15)],
    "lever_rifle": [("I_22P", 0, 0.73), ("I_22P", 0, 7.00), ("I_22P", 1, 0.73), ("I_22P", 1, 7.00)],
    "support": [("U_14P", 0, 3.57), ("U_14P", 0, 6.75), ("U_14P", 0, 10.21), ("U_14P", 0, 13.29)],
    "long": [("M_21P", 0, 1.03), ("M_21P", 0, 5.01), ("M_21P", 0, 9.15), ("M_21P", 0, 14.13)],
    "shotgun": [("K_22P", 0, 0.84), ("K_22P", 0, 7.44), ("K_22P", 1, 0.84), ("K_22P", 1, 7.44)],
    "launcher": [("H_21P", 0, 0.46), ("H_21P", 0, 3.07), ("K_17P", 0, 0.90)],
    "far": [("M_26P", 0, 1.13), ("M_26P", 0, 6.10), ("M_26P", 0, 10.74), ("B_16P", 0, 0.60)],
}
HANDS = {
    "pistol_out": [(842729, 3.98, 0.75), (842729, 12.13, 0.85), (842729, 16.10, 0.75)],
    "pistol_in": [(842729, 26.95, 0.6), (842729, 31.0, 0.65), (842729, 39.75, 0.6)],
    "slide": [(842731, 6.40, 0.45), (842731, 11.66, 0.55), (842731, 16.52, 0.5)],
    "rifle_out": [(263513, 0.18, 0.34), (263513, 2.15, 0.38)],
    "rifle_in": [(263513, 1.48, 0.44), (263513, 2.80, 0.42)],
    "bolt": [(263513, 3.40, 0.66), (142892, 2.22, 0.75)],
    "turnbolt": [(370345, 0.0, 1.5), (370345, 5.55, 1.5), (370345, 7.45, 1.45)],
    "pump": [(755495, 2.28, 0.65), (755495, 3.65, 0.6), (755495, 6.95, 0.65), (755495, 9.10, 0.65)],
    "work_lever": [(218319, 1.53, 0.7), (218319, 5.48, 0.62), (218319, 12.05, 0.6)],
    "shell_in": [(673317, 1.05, 0.9), (673317, 6.90, 0.6)],
    "round_in": [(706980, 0.62, 0.75), (706980, 1.86, 0.64), (706980, 3.22, 0.7)],
    "open": [(52202, 8.22, 0.6), (52202, 0.33, 0.35)],
    "close": [(52202, 2.40, 0.62), (52202, 11.65, 0.55)],
    "empty": [(460852, 0.30, 0.2), (460852, 1.55, 0.2), (460852, 2.47, 0.2)],
    "jam": [(263513, 1.0, 0.32), (589848, 5.04, 0.45)],
}


def read(path, ch=None):
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(path), "-f", "f32le", "-ar", str(SR), "-ac", "2", "-"], capture_output=True, check=True).stdout
    x = np.frombuffer(raw, "<f4").reshape(-1, 2)
    return x.mean(1) if ch is None else x[:, ch]


def save(name, x):
    fade = int(0.012 * SR)
    x = x.copy()
    x[-fade:] *= np.linspace(1, 0, fade)
    x *= 0.98 / np.abs(x).max()
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "f32le", "-ar", str(SR), "-ac", "1", "-i", "-", "-map_metadata", "-1", "-fflags", "+bitexact",
                    "-c:a", "libvorbis", "-flags:a", "+bitexact", "-serial_offset", "1", "-q:a", "8", str(OUT / f"{name}.ogg")], input=x.astype("<f4").tobytes(), check=True)


def main(folder):
    OUT.mkdir(parents=True, exist_ok=True)
    wavs = {p.stem: p for p in Path(folder, "library").resolve().rglob("*.wav")}
    for kind, takes in SHOTS.items():
        for i, (rec, ch, at) in enumerate(takes, 1):
            x = read(wavs[rec], ch)
            near = x[int((at - 0.05) * SR):int((at + 0.05) * SR)]
            first = int((at - 0.05) * SR) + int(np.argmax(np.abs(near) > 0.08 * np.abs(near).max()))
            save(f"{kind}.{i}", x[first - int(0.002 * SR):first + int((3.4 if kind == "far" else 2.2) * SR)])
    for kind, takes in HANDS.items():
        for i, (rec, at, secs) in enumerate(takes, 1):
            save(f"{kind}.{i}", read(Path(folder, "freesound", f"{rec}.ogg"))[int(at * SR):int((at + secs) * SR)])


if __name__ == "__main__":
    main(sys.argv[1])
