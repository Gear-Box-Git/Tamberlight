#!/usr/bin/env python3
"""Pictures of a finished ship from where people stand, in the game's own renderer, joined four to a sheet.

  closeup.py wren                       every room and all round the outside
  closeup.py wren --only cabin,out      rooms by name; "out" is the outside from the ground
  closeup.py wren --cam "3,1,2>0,1,2@50" --cam ...      your own views in the game's axes (x right, y up, -z nose)
  options: --dir /tmp/look  --pose gear:1,door_entry:1  --folder CLIENT   needs xvfb-run and a Vulkan driver

Each picture carries its camera, so any fault can be photographed again after it is fixed.
"""
import argparse
import json
import math
import os
import subprocess
import sys
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[2]
EYE = 1.65


def standing(d, r):
    """Up to three places far apart in a room where a person fits."""
    lo, hi = np.array(r["min"]), np.array(r["max"])
    y = lo[1]+EYE
    spots = []
    solids = [s for s in d["solids"] if np.all(np.abs(np.array(s["pos"])-(lo+hi)/2) < (hi-lo)/2+np.linalg.norm(s["half"])+.3)]
    step = max(.25, math.sqrt((hi-lo)[0]*(hi-lo)[2]/400))
    for x in np.arange(lo[0]+.3, hi[0]-.29, step):
        for z in np.arange(lo[2]+.3, hi[2]-.29, step):
            p, free = np.array([x, y, z]), True
            for s in solids:
                if s["kind"] in ("floor",) or s.get("when") == "open":
                    continue
                q = np.array(s["quat"])
                v = p-np.array(s["pos"])-(0, .5, 0)
                t = 2*np.cross(-q[:3], v)
                v = np.abs(v+q[3]*t+np.cross(-q[:3], t))
                if np.all(v < np.array(s["half"])+(.2, .75, .2)):
                    free = False
                    break
            if free:
                spots.append(p)
    if not spots:
        return [np.array([(lo[0]+hi[0])/2, y, (lo[2]+hi[2])/2])]
    spots = np.array(spots)
    got = [spots[np.argmin(np.linalg.norm(spots-(lo+hi)/2, axis=1))]]
    want = 1 if (hi-lo)[0]*(hi-lo)[2] < 7 else 2 if (hi-lo)[0]*(hi-lo)[2] < 40 else 3
    got = [] if want > 1 else got
    if want > 1:
        got.append(spots[np.argmax(np.linalg.norm(spots-(lo+hi)/2, axis=1))])
    while len(got) < want:
        got.append(spots[np.argmax(np.min([np.linalg.norm(spots-g, axis=1) for g in got], axis=0))])
    return got


def view(p, yaw, pitch, fov):
    a, b = math.radians(yaw), math.radians(pitch)
    t = p+np.array([math.sin(a)*math.cos(b), math.sin(b), -math.cos(a)*math.cos(b)])*2
    return ",".join(f"{c:.2f}" for c in p)+">"+",".join(f"{c:.2f}" for c in t)+f"@{fov}"


def inside(d, r):
    out = []
    for k, p in enumerate(standing(d, r)):
        out += [view(p, yaw+45*(k % 2), -22, 72) for yaw in (0, 90, 180, 270)]
    p = standing(d, r)[0]
    return out+[view(p, 0, 50, 80), view(p, 180, 50, 80), view(p-(0, 1, 0), 45, -5, 75), view(p-(0, 1, 0), 225, -5, 75)]


def outside(d):
    pts = np.array([p for s in d["shape"] for p in s["points"]])
    g, out = d["ground"], []
    z0, z1 = pts[:, 2].min(), pts[:, 2].max()
    n = max(3, min(8, round((z1-z0)/6)))
    for side in (1, -1):
        for z in np.linspace(z0+1, z1-1, n):
            near = pts[(np.abs(pts[:, 2]-z) < (z1-z0)/n) & (pts[:, 1] < g+6)]           # stand beside the body, under the wing if need be
            body = near[np.abs(near[:, 0]) < max(2.5, np.median(np.abs(near[:, 0]))*1.5)] if len(near) else near
            near = body if len(body) else near
            x = near[:, 0].max() if side > 0 and len(near) else -near[:, 0].min() if len(near) else 3
            out.append(view(np.array([side*(max(x, 1)+2.2), g+EYE, z]), -90*side, 12, 75))
    low = max(.35, min(1.2, (pts[:, 1].min()-g)*.6))
    out += [view(np.array([0, g+low, z]), yaw, 14, 80) for z in np.linspace(z0+1.5, z1-1.5, max(2, n//2)) for yaw in (0, 180)]
    top = pts[:, 1].max()+2.5
    out += [view(np.array([s*2, g+EYE, z]), yaw, 14, 60) for s, z, yaw in ((1, z0-3, 190), (-1, z0-3, 170), (1, z1+3, -10), (-1, z1+3, 10))]
    out += [view(np.array([s*4, top, z]), -90*s, -38, 75) for s in (1, -1) for z in np.linspace(z0+2, z1-2, max(2, n//2))]
    return out


def sheets(shots, out, name):
    made = []
    for i in range(0, len(shots), 4):
        page = Image.new("RGB", (1920, 1080), "#111")
        for k, (f, cam) in enumerate(shots[i:i+4]):
            im = Image.open(f).convert("RGB").resize((958, 539), Image.LANCZOS)
            ImageDraw.Draw(im).text((8, 6), cam, fill="yellow", stroke_fill="black", stroke_width=2, font_size=17)
            page.paste(im, ((k % 2)*962, (k//2)*541))
        f = out/f"{name}_{i//4+1}.jpg"
        page.save(f, quality=88)
        made.append(str(f))
    return made


def main():
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument("ship")
    a.add_argument("--only", default="")
    a.add_argument("--cam", action="append", default=[])
    a.add_argument("--dir", default="/tmp/look")
    a.add_argument("--pose", default=None)
    a.add_argument("--extra", default="", help="more words for preview.gd, such as dark=1")
    a.add_argument("--folder", default=str(ROOT/"client"))
    o = a.parse_args()
    engine = os.environ.get("GODOT") or next(map(str, (ROOT/"build/godot").glob("Godot*x86_64")), "godot")
    d = json.load(open(Path(o.folder)/f"assets/ships/{o.ship}/{o.ship}.json"))
    out = Path(o.dir)/o.ship
    (out/"one").mkdir(parents=True, exist_ok=True)
    only = [w for w in o.only.split(",") if w]
    want = {}
    if o.cam:
        want["cam"] = o.cam
    else:
        for r in d["rooms"]:
            if not only or r["name"] in only:
                want[r["name"]] = inside(d, r)
        if not only or "out" in only:
            want["out"] = outside(d)
    lines, shots = [], {}
    for name, cams in want.items():
        for k, c in enumerate(cams):
            f = out/"one"/f"{name}_{k}.png"
            f.unlink(missing_ok=True)
            lines.append(f"{f.resolve()}|{c}")
            shots.setdefault(name, []).append((f, c))
    (out/"tour.txt").write_text("\n".join(lines))
    pose = o.pose or ",".join(["gear:1"]+[m+":1" for m in sorted({e["group"] for e in d["entries"] if e.get("group")})])
    cmd = ["xvfb-run", "-a", engine, "--path", o.folder, "--resolution", "1280x720", "--audio-driver", "Dummy",
           "res://ships/preview.tscn", "--", f"ship={o.ship}", f"pose={pose}", f"tour={(out/'tour.txt').resolve()}", *o.extra.split()]
    done = subprocess.run(cmd, capture_output=True, text=True, timeout=1500)
    if "tour done" not in done.stdout:
        sys.exit("the tour did not finish:\n"+done.stdout[-3000:]+done.stderr[-2000:])
    for name, s in shots.items():
        for f in sheets(s, out, name):
            print(f)


if __name__ == "__main__":
    main()
