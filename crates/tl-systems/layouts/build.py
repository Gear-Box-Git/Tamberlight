#!/usr/bin/env python3
"""Writes data/systems/<ship>.ron from the ship's finished model and its flight data.

    python crates/tl-systems/layouts/build.py                 every ship below
    python crates/tl-systems/layouts/build.py conger fry      only these
    python crates/tl-systems/layouts/build.py --check         say which files are out of date, and which hatches are in a bad place
    python crates/tl-systems/layouts/build.py --housing       leave every hatch where it is, and only work out its box again: seconds
    ... --models DIR                                          also look for <ship>.json in DIR

Rooms, doors, seats and where each part sits come from client/assets/ships/<ship>/<ship>.json, so
the engineer's screen, the fires and the places people walk to agree with what is drawn. Room names
are the model's. A ship whose model is not here is left alone.
The Ostrell Stoats and Mastiff are balanced by hand against each other. For those only the rooms,
doors, seats and the places of the parts and their hatches are written, and the rest of the file is kept.

`hatches.py` beside this finds the service hatch of every bay; it needs `pip install numpy embreex` and about half a
minute a ship. `look_hatches.py` draws them all. After a ship is rebuilt: run this, mend STAND in tests/reach.rs where
people now stand elsewhere, run this again, and look at the pictures.
"""
import itertools, json, pathlib, re, struct, sys

import hatches

ROOT = pathlib.Path(__file__).resolve().parents[3]
KINDS = ["Reactor", "Cooler", "Shield", "LongDrive", "AirPlant", "Scanner", "Engines", "Tanks"]
USES = dict(reactor="Reactor", cooler="Cooler", shield="Shield", drive="LongDrive", long_drive="LongDrive",
            air="AirPlant", air_plant="AirPlant", scanner="Scanner", engines="Engines", tanks="Tanks")
ROLES = dict(pilot="Pilot", copilot="Scanner", navigator="Scanner", scanner="Scanner", engineer="Engineer",
             medic="Loader", crew="Loader", loader="Loader", gunner="Gunner")
# Seats are listed in the order a crew fills them.
ORDER = ["Pilot", "Gunner", "Engineer", "Scanner", "Loader"]

# maker: (toughness of hull, gun it fits)
MAKERS = dict(Harrow=(1.4, "Gravel"), Ostrell=(1.9, "Pattern 60"), Reefwright=(.95, "Quill"), Dray=(1.0, "Pike Single"),
              Calloway=(.85, "Fine Line"), Halloran=(.7, "Lash"), Patchwork=(.95, "Mender"))

# maker, reactor blocks, fixed forward guns (mount size), turrets (mount, mount size), point defence, scan range.
# Gun size follows from the mount. Changes to seat roles by name. A turret may add where it is and what it fires.
SHIPS = dict(
    pick=("Harrow", 12, [(1, "Torch")], [], 0, 7000, {}),
    drudge=("Harrow", 24, [(3, "Torch")], [("seat_arm", 5, dict(gun="Bolt Driver"))], 0, 9000, dict(seat_arm="Gunner")),
    slow_lorry=("Harrow", 96, [], [("Remote", 6, dict(gun="Bolt Driver"))]*3, 2, 14000, {}),
    fry=("Reefwright", 12, [(2, None)], [], 0, 14000, {}),
    conger=("Reefwright", 24, [(2, None)], [("Remote", 4)], 0, 18000, {}),
    shoal=("Reefwright", 72, [], [("Remote", 6)]*3, 2, 30000, {}),
    wren=("Dray", 12, [(2, None)], [], 0, 8000, {}),
    tern=("Dray", 24, [(2, None)], [("seat_copilot", 5, dict(y=3.26))], 0, 10000, dict(seat_copilot="Gunner")),
    gannet=("Dray", 72, [], [("Remote", 7)]*2, 2, 18000, {}),
    linnet=("Calloway", 12, [(2, None)], [], 0, 9000, {}),
    evensong=("Calloway", 24, [], [("Remote", 5)], 0, 12000, {}),
    nocturne=("Calloway", 96, [], [("Remote", 6)]*2, 4, 18000, {}),
    arc_44=("Halloran", 12, [(1, None)], [], 0, 7000, {}),
    relay=("Halloran", 24, [(2, None), (2, None)], [("Remote", 4)], 0, 11000, {}),
    meridian=("Halloran", 48, [], [("Remote", 6)]*2, 1, 14000, {}),
    stray=("Patchwork", 12, [(2, "Pike Single")], [], 0, 7000, {}),
    magpie=("Patchwork", 24, [(3, "Torch")], [("Remote", 6, dict(gun="Pike Single"))], 0, 11000, {}),
    commons=("Patchwork", 96, [], [("Remote", 7)]*3, 2, 14000, {}),
    patience=("Ostrell", 120, [], [
        ("seat_gunner_1", 8, dict(name="turret fore left", x=-10, z=-88)), ("seat_gunner_3", 8, dict(name="turret fore right", x=10, z=-88, up=1)),
        ("seat_gunner_2", 8, dict(name="turret mid", z=30)), ("seat_gunner_4", 8, dict(name="turret stern", z=116, up=1)),
        ("Remote", 7, dict(name="turret belly fore", z=-72, up=-1)), ("Remote", 7, dict(name="turret belly aft", z=122, up=-1))], 6, 30000, {}),
)
# Stairs and arches the model does not list as doors, where the nearest rooms would be a wrong guess.
STAIRS = dict(tern=[("dockside", "lobby")], meridian=[("lobby", "hall")], drudge=[("ramp_bay", "lobby")])
# Multiplies shield, hull and armour, to bring a full crew to the strength in crates/tl-combat/tests/strength.rs.
TOUGH = dict(arc_44=0.85, fry=0.55, pick=0.62, stray=1.05, wren=1.35, tern=1.35, conger=1.02, magpie=1.1, evensong=0.75, shoal=0.58, relay=1.45, drudge=0.75, meridian=1.05, gannet=2.3, commons=1.7, nocturne=0.42, slow_lorry=0.65, patience=2.8)
RACKS = dict(relay=("Ember", 2, 1), evensong=("Likeness", 2, 3), patience=("Long Tally", 24, 4))
TUBES = dict(patience=[("Last Word", 9, "magazine", 4), ("Last Word", 9, "magazine", 4)])


def flight(ship):
    text = (ROOT/"data/ships"/f"{ship}.ron").read_text()
    num = lambda pat: float(re.search(pat, text).group(1))
    size = [float(x) for x in re.search(r"size: \(([^)]*)\)", text).group(1).split(",")]
    name = re.search(r'name: "([^"]*)"', text).group(1)
    maker = re.search(r'maker: "([^"]*)"', text).group(1)
    return dict(name=name, maker=maker, length=size[0], height=size[1], width=size[2], mass=num(r"dry_mass: ([\d.]+)"),
                thrust=num(r"main: \(thrust: ([\d.]+)"))


def inside(box, p, slack=0.0):
    return all(a-slack <= x <= b+slack for a, x, b in zip(box[0], p, box[1]))


def gap(a, b):
    """Distance between two boxes, 0 if they touch."""
    return sum(max(a[0][i]-b[1][i], b[0][i]-a[1][i], 0)**2 for i in range(3))**.5


def miss(box, p):
    return sum(max(box[0][i]-p[i], p[i]-box[1][i], 0)**2 for i in range(3))**.5


def from_model(ship, m):
    names = [r["name"] for r in m["rooms"]]
    boxes = [(r["min"], r["max"]) for r in m["rooms"]]
    at = lambda p: min(range(len(boxes)), key=lambda i: (miss(boxes[i], p), sum(b-a for a, b in zip(*boxes[i]))))
    doors = []
    for d in m["doors"]:
        if "outside" in d["joins"] or d["joins"][0] == d["joins"][1]:
            continue
        pair = tuple(sorted(names.index(j) for j in d["joins"]))
        if pair not in doors:
            doors.append(pair)
    # Two decks a stair apart, or a cockpit without a door: join what is left by its nearest rooms.
    passages, group = [], list(range(len(names)))
    def join(a, b):
        old, new = group[a], group[b]
        for i, g in enumerate(group):
            if g == old:
                group[i] = new
    for a, b in doors:
        join(a, b)
    for a, b in STAIRS.get(ship, []):
        passages.append((names.index(a), names.index(b)))
        join(*passages[-1])
    while len(set(group)) > 1:
        a, b = min(((a, b) for a in range(len(names)) for b in range(a) if group[a] != group[b]),
                   key=lambda ab: (round(gap(boxes[ab[0]], boxes[ab[1]]), 2), ab))
        passages.append((b, a))
        join(a, b)
    pilot = next(at(s["pos"]) for s in m["seats"] if s["role"] == "pilot")
    parts = {}
    for t in m["terms"]:
        kind = USES.get(t["use"])
        # A switch marked "engines" at the pilot's seat starts them. The part itself is aft.
        if kind and kind not in parts and not (kind in ("Engines", "Tanks", "LongDrive") and at(t["pos"]) == pilot):
            parts[kind] = (at(t["pos"]), t["pos"])
    seats = [(s["name"], (SHIPS[ship][6] if ship in SHIPS else {}).get(s["name"]) or ROLES[s["role"]], at(s["pos"]))
             for s in m["seats"] if s["role"] != "passenger"]
    # With nowhere to sit, the engineer stands at the power board. A one-seater leaves that to the pilot.
    if len(seats) > 1 and not any(r == "Engineer" for _, r, _ in seats):
        board = next((t for t in m["terms"] if t["use"] in ("power", "fuses")), None)
        if board:
            seats.append((board["name"], "Engineer", at(board["pos"])))
    seats.sort(key=lambda s: ORDER.index(s[1]))
    return names, boxes, doors, passages, seats, parts


def place(names, boxes, parts, pilot):
    """Fills in parts the model has no switch for, then spreads them so that no two share a spot."""
    aft = max(range(len(boxes)), key=lambda i: boxes[i][1][2])
    home = parts["Reactor"][0] if "Reactor" in parts else aft
    out = []
    for n, kind in enumerate(KINDS):
        room, pos = parts.get(kind, (pilot if kind == "Scanner" else home, None))
        lo, hi = boxes[room]
        if pos is None:
            f = [(.3, .5), (.75, .3), (.25, .3), (.5, .7), (.8, .6), (.5, .4), (.5, .9), (.2, .85)][n]
            pos = [lo[0]+(hi[0]-lo[0])*f[0], lo[1]+(hi[1]-lo[1])*.35, lo[2]+(hi[2]-lo[2])*f[1]]
        out.append((kind, room, [min(max(p, a), b) for p, a, b in zip(pos, lo, hi)]))
    return out


def f(x):
    return repr(round(float(x), 2)+0.0)


def vec(v):
    return "("+", ".join(f(x) for x in v)+")"


BASE = dict(  # columns: guns, shield, engines, long drive, air, cooling
    small=(12, dict(normal=(2, 2, 3, 2, 1, 2), most=(4, 4, 5, 3, 2, 4), fight=(3, 2, 3, 0, 1, 3), run=(0, 2, 4, 2, 1, 3),
                    work=(1, 2, 3, 2, 1, 3), hide=(0, 0, 2, 0, 1, 2))),
    big=(24, dict(normal=(4, 5, 6, 4, 2, 5), most=(6, 8, 10, 6, 3, 8), fight=(5, 6, 6, 0, 2, 5), run=(0, 4, 8, 4, 2, 6),
                  work=(2, 3, 6, 4, 2, 6), hide=(0, 0, 4, 0, 2, 4))),
)


def hatch(ship, places, kind, scene):
    """What a bay's row says of its hatch."""
    if kind not in places:
        return ""
    deep, foot = hatches.housing(scene, *places[kind])
    at, faces, wide = places[kind]
    up = ""
    if faces[1] > .9:
        x, z = hatches.stands()[ship, kind]
        up = f", up: {vec(hatches.frame(faces, (x, 0, z), at)[1])}"
    three = lambda v, n: "("+", ".join(repr(round(float(x), n)+0.0) for x in v)+")"
    return f", hatch: Some((at: {three(at, 3)}, faces: {three(faces, 4)}, wide: {f(wide)}{f', deep: {f(deep)}' if deep else ''}{f', foot: {foot}' if foot else ''}{up}))"


def write(ship, model, scene):
    maker, blocks, front, turrets, guards, scan, _ = SHIPS[ship]
    fly = flight(ship)
    tough, gun = MAKERS[maker]
    names, boxes, doors, passages, seats, parts = from_model(ship, model)
    pilot = next(r for _, role, r in seats if role == "Pilot")
    bays = place(names, boxes, parts, pilot)
    L, H, W, tonnes = fly["length"], fly["height"], fly["width"], fly["mass"]/1000
    x, y, z = W/2, H/2, L/2
    base, sets = BASE["small" if blocks == 12 else "big"]
    times = blocks//base
    size = 1 if L < 20 else 2 if L < 50 else 3 if L < 100 else 4
    own = TOUGH.get(ship, 1)
    hull = round(800*own*tough*(tonnes/62)**.5, -1)
    strength = round(300*own*(tonnes/62)**.42, -1)
    o = []
    o.append(f"// {fly['maker']} {fly['name']}, {L:.0f} m. Written by crates/tl-systems/layouts/build.py; change that, not this.")
    o.append(f"// Rooms from the finished model.")
    o += ["(", f'    name: "{fly["name"]}",', f"    half: {vec((x, y, z))},", *flap_row(ship, model).splitlines(), f"    hull: {f(hull)},", f"    structure: {f(round(hull*.8, -1))},",
          "    // Columns: guns, shield, engines, long drive, air, cooling.", "    power: (", f"        blocks: {blocks},"]
    for k, v in sets.items():
        o.append(f"        {k}: ({', '.join(str(b*times) for b in v)}),")
    o += ["    ),", f"    shield: (sides: {2 if L < 50 else 4}, strength: {f(strength)}, regen: {f(round(strength*.085, 1))}),", "    rooms: ["]
    o += [f"        {r}, // {i}" for i, r in enumerate(room_rows(names, boxes))]
    o.append("    ],")
    for k, pairs in (("doors", doors), ("passages", passages)):
        o.append(f"    {k}: [{', '.join(f'({a}, {b})' for a, b in pairs)}],")
    o.append("    bays: [")
    places = hatches.hatches(ship, model, [(*b, size, 1.6) for b in bays], scene)
    for kind, room, pos in bays:
        o.append(f"        (part: {kind}, room: {room}, at: {vec(pos)}, size: {size}, fitted: (maker: {maker}, grade: C, size: {size}){hatch(ship, places, kind, scene)}),")
    o += ["    ],", "    plates: ["]
    rows = max(2, round(L/25))
    hp, stops = round(hull*.115, -1), min(.45, .22*tough)
    plates = [("nose", (0, 0, -z)), ("tail", (0, 0, z))]
    for r in range(rows):
        at = -z+(r+.5)*L/rows
        plates += [(f"left {r+1}", (-x, 0, at)), (f"right {r+1}", (x, 0, at))]
    for r in range(max(1, rows//2)):
        at = -z+(r+.5)*L/max(1, rows//2)
        plates += [(f"back {r+1}", (0, y, at)), (f"belly {r+1}", (0, -y, at))]
    # Plates are about a fiftieth of the ship's mass.
    mass, drag = fly["mass"]*.03*tough/len(plates), L*H*.075/rows
    for n, at in plates:
        o.append(f'        (name: "{n}", at: {vec(at)}, hp: {f(hp)}, stops: {f(stops)}, mass: {f(round(mass))}, drag: {f(round(drag, 1))}),')
    o += ["    ],", "    seats: ["]
    for n, role, room in seats:
        o.append(f'        (name: "{n}", role: {role}, room: {room}),')
    o += ["    ],", "    hardpoints: ["]
    def point(n, mount, s, at, facing, arc, model, g):
        fitted = f'Some((model: "{model}", size: {g}))'
        o.append(f'        (name: "{n}", mount: {mount}, size: {s}, at: {vec(at)}, facing: {vec(facing)}, arc: {arc}, fitted: {fitted}),')
    for i, (s, own) in enumerate(front):
        side = 0 if len(front) == 1 else (i*2-1)*x*.3
        # Fine Line starts at size 2, so it goes on a fixed mount. Others swivel where there is room to.
        swivel = s >= 2 and (own or gun) != "Fine Line"
        point(f"nose gun {i+1}" if len(front) > 1 else "nose gun", "Swivel" if swivel else "Fixed", s, (side, -y*.35, -z*.9),
              (0, 0, -1), .12 if swivel else .03, own or gun, s-swivel)
    for i, (who, s, *more) in enumerate(turrets):
        more = more[0] if more else {}
        up = more.get("up", 1 if i % 2 == 0 else -1)
        at = more["z"] if "z" in more else -z*.5+(i+.5)*L*.5/len(turrets) if len(turrets) > 1 else -z*.1
        mount = who if who == "Remote" else f"Crewed({[n for n, _, _ in seats].index(who)})"
        point(more.get("name", f"turret {i+1}"), mount, s, (more.get("x", 0), more.get("y", up*y), at), (0, up, 0), 1.7, more.get("gun", gun), s-2)
    for i in range(guards):
        side = 1 if i % 2 == 0 else -1
        point(f"guard {i+1}", "PointDefence", 4, (side*x*.9, 0, -z*.7+(i+.5)*L*.7/guards), (side, 0, 0), 1.6, "Lash", 2)
    rack = RACKS.get(ship)
    racks = f'(missile: "{rack[0]}", count: {rack[1]}, size: {rack[2]}, at: {vec((0, -y*.8, 0))})' if rack else ""
    tubes = ", ".join(f'(torpedo: "{n}", size: {s}, room: {names.index(r)}, spares: {c})' for n, s, r, c in TUBES.get(ship, []))
    o += ["    ],", f"    racks: [{racks}],", f"    tubes: [{tubes}],", f"    scan_range: {f(scan)},",
          f"    decoys: {6 if L < 50 else 20},", ")", ""]
    return "\n".join(o)


BY_HAND = dict(stoat=None, stoat_crew=None, mastiff="missile_room")  # and where the torpedo tubes are loaded


def refit(ship, model, text, scene):
    """Puts the model's rooms into a file balanced by hand."""
    names, boxes, doors, passages, seats, parts = from_model(ship, model)
    bays = place(names, boxes, parts, seats[0][2])
    def lines(key, rows):
        nonlocal text
        body = "".join(f"        {r},\n" for r in rows)
        text, n = re.subn(rf"    {key}: \[\n.*?\n    \],\n", lambda _: f"    {key}: [\n{body}    ],\n", text, flags=re.S)
        assert n == 1, (ship, key)
    fitted = [re.sub(r", hatch: .*", "", x) for x in re.findall(r"(size: \d, fitted: \(maker: [^\n]*)\),\n", text)[:len(KINDS)]]
    places = hatches.hatches(ship, model, [(*b, *sizes(own)) for b, own in zip(bays, fitted)], scene)
    lines("rooms", room_rows(names, boxes))
    lines("bays", [f"(part: {k}, room: {r}, at: {vec(p)}, {own}{hatch(ship, places, k, scene)})" for (k, r, p), own in zip(bays, fitted)])
    lines("seats", [f'(name: "{n}", role: {role}, room: {r})' for n, role, r in seats])
    for key, pairs in (("doors", doors), ("passages", passages)):
        text = re.sub(rf"    {key}: \[.*\],", f"    {key}: [{', '.join(f'({a}, {b})' for a, b in pairs)}],", text)
    text = re.sub(r"    flaps: .*\n", "", text)
    text = re.sub(r"(    half: .*\n)", lambda m: m[1]+flap_row(ship, model), text, count=1)
    if BY_HAND[ship]:
        text = re.sub(r"(torpedo: .*?room: )\d+", rf"\g<1>{names.index(BY_HAND[ship])}", text)
    return text


def sizes(row):
    """Size and reach in a bay's row."""
    far = re.search(r"reach: ([\d.]+)", row)
    return int(re.search(r"size: (\d)", row)[1]), float(far[1]) if far else 1.6


def read(text):
    """The bays and hatches in a file, as hatches.py takes them."""
    rows, have = [], {}
    nums = lambda s: [float(x) for x in s.split(",")]
    for b in re.findall(r"\(part: .*", text):
        kind, room, at = re.search(r"part: (\w+), room: (\d+), at: \(([^)]*)\)", b).groups()
        rows.append((kind, int(room), nums(at), *sizes(b)))
        h = re.search(r"hatch: Some\(\(at: \(([^)]*)\), faces: \(([^)]*)\), wide: ([\d.]+)", b)
        if h:
            have[kind] = (nums(h[1]), nums(h[2]), float(h[3]))
    return rows, have


def flaps(ship, model):
    """Middle and half size of the box round the right-hand flap as it is drawn, or None."""
    parts = [m["part"] for m in model.get("motions", []) if m["group"] == "flap_right"]
    path = ROOT/f"client/assets/ships/{ship}/{ship}_out_lod0.glb"
    if not parts or not path.exists():
        return None
    raw = path.read_bytes()
    nodes = json.loads(raw[20:20+struct.unpack("<I", raw[12:16])[0]])
    lo, hi = [1e9]*3, [-1e9]*3
    def walk(i, chain, inside):
        n = nodes["nodes"][i]
        chain, inside = [n, *chain], inside or n.get("name") in parts
        if inside and "mesh" in n:
            for p in nodes["meshes"][n["mesh"]]["primitives"]:
                box = nodes["accessors"][p["attributes"]["POSITION"]]
                for corner in itertools.product(*zip(box["min"], box["max"])):
                    at = corner
                    for up in chain:
                        at = moved(up, at)
                    for k in range(3):
                        lo[k], hi[k] = min(lo[k], at[k]), max(hi[k], at[k])
        for c in n.get("children", []):
            walk(c, chain, inside)
    for i in nodes["scenes"][0]["nodes"]:
        walk(i, [], False)
    return [(a+b)/2 for a, b in zip(lo, hi)], [(b-a)/2 for a, b in zip(lo, hi)]


def moved(node, p):
    """A point out of a node's own axes."""
    p = [a*b for a, b in zip(p, node.get("scale", (1, 1, 1)))]
    x, y, z, w = node.get("rotation", (0, 0, 0, 1))
    cross = lambda a, b: (a[1]*b[2]-a[2]*b[1], a[2]*b[0]-a[0]*b[2], a[0]*b[1]-a[1]*b[0])
    t = [2*c for c in cross((x, y, z), p)]
    turn = cross((x, y, z), t)
    return [a+w*b+c+d for a, b, c, d in zip(p, t, turn, node.get("translation", (0, 0, 0)))]


def flap_row(ship, model):
    box = flaps(ship, model)
    return f"    flaps: Some(({vec(box[0])}, {vec(box[1])})), // the right one: middle and half size\n" if box else ""


def room_rows(names, boxes):
    mid = lambda lo, hi: vec([(a+b)/2 for a, b in zip(lo, hi)])
    half = lambda lo, hi: vec([(b-a)/2 for a, b in zip(lo, hi)])
    return [f'(name: "{n}", at: {mid(*b)}, half: {half(*b)})' for n, b in zip(names, boxes)]


def rehouse(ship, text, scene):
    """The same file with the box behind each hatch measured again."""
    _, have = read(text)
    return re.sub(r"(part: (\w+), .*?), hatch: Some\(\(.*\)\)(\),)", lambda m: m[1]+hatch(ship, have, m[2], scene)+m[3], text)


def main(args):
    extra = None
    if "--models" in args:
        i = args.index("--models")
        extra = pathlib.Path(args[i+1])
        del args[i:i+2]
    check, only = "--check" in args, "--housing" in args
    ships = [a for a in args if a not in ("--check", "--housing")] or [*SHIPS, *BY_HAND]
    stale, wrong, proud = [], [], []
    for ship in ships:
        files = [ROOT/f"client/assets/ships/{ship}/{ship}.json"] + ([extra/f"{ship}.json"] if extra else [])
        model = next((json.loads(p.read_text()) for p in files if p.exists()), None)
        path = ROOT/"data/systems"/f"{ship}.ron"
        if model is None:
            print(ship, "left alone: its model is not here")
            continue
        scene, old = hatches.Ship(ship, model), path.read_text()
        if only:
            path.write_text(rehouse(ship, old, scene))
            print(ship, "housed")
            continue
        text = refit(ship, model, old, scene) if ship in BY_HAND else write(ship, model, scene)
        if check:
            if old != text:
                stale.append(ship)
            text = old
        else:
            path.write_text(text)
            print(ship, "written")
        try:
            bad, out = hatches.check(ship, model, *read(text), scene)
        except IndexError:
            bad, out = [f"{ship}: its rooms are not the model's"], []
        wrong, proud = wrong+bad, proud+out
    if proud:
        print("No flat side to sit on, so these hatches stand out from the machine on a box:", *proud, sep="\n  ")
    if wrong:
        print("Hatches in a bad place:", *wrong, sep="\n  ")
    if stale:
        raise SystemExit("out of date: "+", ".join(stale)+". Run crates/tl-systems/layouts/build.py")
    if wrong:
        raise SystemExit(1)


if __name__ == "__main__":
    main(sys.argv[1:])
