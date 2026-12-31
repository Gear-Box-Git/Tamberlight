#!/usr/bin/env python3
"""Put game captures beside the artifact pictures and measure both (QAT-008).

The numbers catch broken frames. Whether a picture looks right is for a reviewer."""
import argparse, html, json, re, sys
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFont

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
EXTS = (".png", ".jpg", ".jpeg", ".webp")
ONE_COLOUR = 0.97    # share of pixels close to the middle colour
MAGENTA = 0.0005     # share of missing-texture pink
NEAR = 12            # Lab distance that counts as "this colour"


def read_palette(guide):
    """Colours from the guide's tables: the graded sample if there is one, else every hex in the row."""
    out = {}
    for line in guide.read_text(encoding="utf-8").splitlines():
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        hexes = re.findall(r"`#([0-9A-Fa-f]{6})`", line)
        if line.startswith("|") and hexes:
            keep = hexes[:1] if cells[1].startswith("`#") else hexes
            out[cells[0]] = [tuple(bytes.fromhex(h)) for h in keep]
    return out


def lab(rgb):
    c = np.asarray(rgb, dtype=float).reshape(-1, 3) / 255
    c = np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)
    xyz = c @ np.array([[.4124, .2126, .0193], [.3576, .7152, .1192], [.1805, .0722, .9505]]) / [.9505, 1, 1.089]
    f = np.where(xyz > 0.008856, np.cbrt(xyz), 7.787 * xyz + 16 / 116)
    return np.stack([116 * f[:, 1] - 16, 500 * (f[:, 0] - f[:, 1]), 200 * (f[:, 1] - f[:, 2])], 1)


def distances(a, b):
    return np.linalg.norm(lab(a)[:, None] - lab(b)[None], axis=2)


def small(img):
    return img.resize((160, max(1, round(160 * img.height / img.width))), Image.Resampling.BOX)


def dominant(img, n=6):
    q = small(img).quantize(n, method=Image.Quantize.MEDIANCUT, kmeans=3, dither=Image.Dither.NONE)
    pal, counts = q.getpalette(), sorted(q.getcolors(), reverse=True)
    return [(tuple(pal[i * 3:i * 3 + 3]), c / (q.width * q.height)) for c, i in counts]


def measure(img, palette, names):
    a = np.asarray(img).astype(np.int16)
    luma = a @ [0.2126, 0.7152, 0.0722]
    r, g, b = a[..., 0], a[..., 1], a[..., 2]
    pink = (np.minimum(r, b) > 60) & (np.minimum(r, b) > 2.5 * g) & (abs(r - b) < 0.3 * np.maximum(r, b))
    middle = np.median(a.reshape(-1, 3), axis=0)
    pixels = np.asarray(small(img)).reshape(-1, 3)
    return {
        "size": list(img.size),
        "near_black": float((a.max(2) <= 10).mean()),
        "blown_out": float((a.min(2) >= 250).mean()),
        "contrast": float(luma.std() / 255),
        "one_colour": float((abs(a - middle).max(2) <= 12).mean()),
        "magenta": float(pink.mean()),
        "dominant": [["#%02X%02X%02X" % c, round(s, 3)] for c, s in dominant(img)],
        "guide_distance": float(distances(pixels, sum(palette.values(), [])).min(1).mean()),
        "guide_colours": {n: float((distances(pixels, palette[n]).min(1) <= NEAR).mean()) for n in names},
    }


def colour_distance(a, b):
    """Average Lab distance from each picture's main colours to the nearest in the other."""
    ca, cb = dominant(a), dominant(b)
    d = distances([c for c, _ in ca], [c for c, _ in cb])
    return float((d.min(1) @ [s for _, s in ca] + d.min(0) @ [s for _, s in cb]) / 2)


def flags_for(m, size):
    out = []
    if m["size"] != list(size):
        out.append("wrong size: %dx%d, expected %dx%d" % (*m["size"], *size))
    if m["one_colour"] >= ONE_COLOUR:
        out.append(f"blank or one-colour frame ({m['one_colour']:.1%} is one colour)")
    if m["magenta"] >= MAGENTA:
        out.append(f"missing-texture magenta ({m['magenta']:.2%} of the frame)")
    return out


def find(folder, name):
    return next((p for e in EXTS for p in sorted(folder.iterdir())
                 if p.stem == name and p.suffix.lower() == e), None)


def load(path):
    with Image.open(path) as im:
        clear = "A" in im.getbands() and im.getchannel("A").getextrema()[0] < 255
        return im.convert("RGB"), clear


def side_by_side(panels, path, height=720):
    """panels: (label, image or None)."""
    font, gap, top = ImageFont.load_default(24), 12, 44
    pics = [p.resize((max(1, round(p.width * height / p.height)), height)) if p else
            Image.new("RGB", (height * 16 // 9, height), "#444444") for _, p in panels]
    sheet = Image.new("RGB", (sum(p.width + gap for p in pics) + gap, height + top + gap), "#111111")
    draw, x = ImageDraw.Draw(sheet), gap
    for (label, _), pic in zip(panels, pics):
        sheet.paste(pic, (x, top))
        draw.text((x, 8), label, fill="white", font=font)
        x += pic.width + gap
    sheet.save(path)


def check(shot, args, size, palette, seen):
    res = {k: shot.get(k, "") for k in ("id", "title", "guide", "note", "look_for")}
    res.update(flags=[], missing_references=[], pairs=[], capture=None, verdict="", fixes=[])
    path, img = find(args.captures, shot["id"]), None
    if not path:
        res["flags"].append("MISSING CAPTURE")
    else:
        try:
            img, clear = load(path)
        except Exception as e:
            res["flags"].append(f"unreadable capture: {e}")
        else:
            res["capture"] = measure(img, palette, shot["palette"])
            res["flags"] += flags_for(res["capture"], size)
            if clear:
                res["flags"].append("capture has see-through pixels")
            key = img.tobytes()
            if key in seen:
                res["flags"].append(f"same frame as shot '{seen[key]}'")
            seen.setdefault(key, shot["id"])
    panels = [("CAPTURE " + shot["id"] if img else res["flags"][0][:60], img)]
    for name in shot["references"]:
        rpath, ref = find(args.reference, name), None
        try:
            ref = load(rpath)[0] if rpath else None
        except Exception as e:
            print(f"  cannot read reference {name}: {e}")
        panels.append((("REFERENCE " if ref else "MISSING REFERENCE ") + name, ref))
        if ref is None:
            res["missing_references"].append(name)
            continue
        pair = {"reference": name, "measures": measure(ref, palette, shot["palette"])}
        if img:
            pair["colour_distance"] = colour_distance(img, ref)
            thumbs = [np.asarray(i.resize((64, 36))).astype(float) for i in (img, ref)]
            if res["capture"]["one_colour"] < ONE_COLOUR and abs(thumbs[0] - thumbs[1]).mean() < 2:
                res["flags"].append(f"capture appears to be the reference picture {name} itself")
        res["pairs"].append(pair)
    res["sheet"] = shot["id"] + "_compare.png"
    side_by_side(panels, args.out / res["sheet"])
    return res


SCRIPT = """
document.getElementById('save').onclick = () => {
  const data = JSON.parse(document.getElementById('data').textContent);
  for (const s of data.shots) {
    s.verdict = document.getElementById('v_' + s.id).value;
    s.fixes = document.getElementById('f_' + s.id).value.split('\\n').filter(x => x.trim());
  }
  const a = document.createElement('a');
  a.href = URL.createObjectURL(new Blob([JSON.stringify(data, null, 1)]));
  a.download = 'review.json'; a.click();
};"""


def page(review):
    e = html.escape
    rows = [("Size", lambda m: "%d x %d" % tuple(m["size"])),
            ("Near-black", lambda m: f"{m['near_black']:.1%}"), ("Blown out", lambda m: f"{m['blown_out']:.1%}"),
            ("Contrast (0 to 0.5)", lambda m: f"{m['contrast']:.3f}"),
            ("Average distance to guide colours", lambda m: f"{m['guide_distance']:.1f}"),
            ("Main colours", lambda m: " ".join(
                f"<span class=sw style='background:{c}'></span>{c} {s:.0%}" for c, s in m["dominant"]))]
    out = ["<!doctype html><html lang=en><meta charset=utf-8><title>Tamberlight captures</title><style>"
           "body{font:16px sans-serif;margin:2em;max-width:1500px}img{max-width:100%}td,th{border:1px solid #bbb;"
           "padding:4px 8px;text-align:left}table{border-collapse:collapse}.sw{display:inline-block;width:1em;height:1em;"
           "margin:0 4px 0 10px;border:1px solid #888}.bad{color:#a00;font-weight:bold}textarea{width:100%;height:5em}"
           "</style><h1>Captures beside the artifact pictures</h1><p>The numbers only find broken frames. "
           "Looks are for a reviewer to judge: fill in the boxes, then save. Colour distances are in Lab units: "
           "about 2 is just visible, over 20 is a different colour.</p><button id=save>Save review.json</button>"]
    for s in review["shots"]:
        out.append(f"<h2>{e(s['title'])}</h2><p>Style guide: {e(s['guide'])}. {e(s['note'])}</p>")
        out += [f"<p class=bad>{e(f)}</p>" for f in s["flags"]]
        out += [f"<p class=bad>Missing reference: {e(n)}. Not compared with it.</p>" for n in s["missing_references"]]
        out.append(f"<img src='{e(s['sheet'])}' alt='{e(s['title'])}: capture, then references'>")
        cols = ([("Capture", s["capture"], None)] if s["capture"] else []) + [
            (p["reference"], p["measures"], p.get("colour_distance")) for p in s["pairs"]]
        if cols:
            table = [("Measure", [e(c[0]) for c in cols])] + [(k, [f(m) for _, m, _ in cols]) for k, f in rows]
            table += [(f"Share near {e(n)}", [f"{m['guide_colours'][n]:.1%}" for _, m, _ in cols])
                      for n in cols[0][1]["guide_colours"]]
            table.append(("Colour distance to capture", ["-" if d is None else f"{d:.1f}" for *_, d in cols]))
            out.append("<table>" + "".join(f"<tr><th>{k}<td>" + "<td>".join(v) for k, v in table) + "</table>")
        out.append("<p>Look for:</p><ul>" + "".join(f"<li>{e(x)}" for x in s["look_for"]) + "</ul>")
        out.append(f"<label>Verdict<textarea id='v_{e(s['id'])}'></textarea></label>"
                   f"<label>Fix list, one per line<textarea id='f_{e(s['id'])}'></textarea></label>")
    data = json.dumps(review).replace("<", "\\u003c")
    return "\n".join(out) + f"<script type='application/json' id=data>{data}</script><script>{SCRIPT}</script></html>"


def in_checkout(path):
    return any((p / ".git").exists() for p in (path, *path.parents))


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    for name in ("captures", "reference", "out"):
        ap.add_argument("--" + name, required=True, type=lambda s: Path(s).resolve())
    ap.add_argument("--shots", type=Path, default=HERE / "shots.json")
    ap.add_argument("--guide", type=Path, default=REPO / "docs/STYLE_GUIDE.md")
    ap.add_argument("--only", help="comma-separated shot ids, for a partial run")
    args = ap.parse_args(argv)
    for d in (args.captures, args.reference):
        if not d.is_dir():
            ap.error(f"no such folder: {d}")
    if in_checkout(args.out) or args.out in (args.captures, args.reference):
        ap.error("--out holds copies of the reference pictures, so it must be its own folder outside any git checkout")
    old = args.out / "review.json"
    if old.exists() and any(s["verdict"] or s["fixes"] for s in json.loads(old.read_text())["shots"]):
        ap.error(f"{old} already has a review in it; use a new --out folder")
    conf, palette = json.loads(args.shots.read_text(encoding="utf-8")), read_palette(args.guide)
    shots = conf["shots"]
    if args.only:
        want = args.only.split(",")
        if unknown := set(want) - {s["id"] for s in shots}:
            ap.error(f"unknown shots: {', '.join(sorted(unknown))}")
        shots = [s for s in shots if s["id"] in want]
    if lost := {n for s in shots for n in s["palette"]} - palette.keys():
        ap.error(f"colours not found in the style guide: {', '.join(sorted(lost))}")
    args.out.mkdir(parents=True, exist_ok=True)
    seen, results = {}, []
    for shot in shots:
        res = check(shot, args, conf["size"], palette, seen)
        results.append(res)
        print(f"{'FAIL ' if res['flags'] else 'ready'} {res['id']}: " + ("; ".join(res["flags"]) or "needs a reviewer"))
        for n in res["missing_references"]:
            print(f"      MISSING REFERENCE {n}: not compared with it")
    review = {"shots": results}
    old.write_text(json.dumps(review, indent=1), encoding="utf-8")
    (args.out / "index.html").write_text(page(review), encoding="utf-8")
    bad, alone = sum(bool(r["flags"]) for r in results), sum(not r["pairs"] for r in results)
    print(f"{len(results)} of {len(conf['shots'])} shots in this run, {bad} failed, {alone} with no reference. "
          f"No looks judged. Open {args.out / 'index.html'}")
    return bool(bad)


if __name__ == "__main__":
    sys.exit(main())
