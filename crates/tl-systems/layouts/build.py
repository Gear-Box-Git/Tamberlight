#!/usr/bin/env python3
"""Writes data/systems/<ship>.ron from the ship's finished model and its flight data.

    python crates/tl-systems/layouts/build.py                 every ship below
    python crates/tl-systems/layouts/build.py conger fry      only these
    python crates/tl-systems/layouts/build.py --check         say which files are out of date
    ... --models DIR                                          also look for <ship>.json in DIR

Rooms, doors, seats and where each part sits come from client/assets/ships/<ship>/<ship>.json, so
the engineer's screen, the fires and the places people walk to agree with what is drawn. Room names
are the model's. Until a ship has a model, its rooms come from PLANNED below.
The Ostrell Stoats and Mastiff are balanced by hand against each other and are not written here.
"""
import json, pathlib, re, sys

ROOT = pathlib.Path(__file__).resolve().parents[3]
KINDS = ["Reactor", "Cooler", "Shield", "LongDrive", "AirPlant", "Scanner", "Engines", "Tanks"]
USES = dict(reactor="Reactor", cooler="Cooler", shield="Shield", drive="LongDrive", long_drive="LongDrive",
            air="AirPlant", air_plant="AirPlant", scanner="Scanner", engines="Engines", tanks="Tanks")
ROLES = dict(pilot="Pilot", copilot="Scanner", navigator="Scanner", scanner="Scanner", engineer="Engineer",
             medic="Loader", crew="Loader", gunner="Gunner")

# maker: (toughness of hull, gun it fits)
MAKERS = dict(Harrow=(1.4, "Gravel"), Ostrell=(1.9, "Pattern 60"), Reefwright=(.95, "Quill"), Dray=(1.0, "Pike Single"),
              Calloway=(.85, "Fine Line"), Halloran=(.7, "Lash"), Patchwork=(.95, "Mender"))

# maker, reactor blocks, fixed forward guns (mount size), turrets (mount, mount size), point defence, scan range.
# Gun size follows from the mount. Changes to seat roles by name.
SHIPS = dict(
    pick=("Harrow", 12, [(1, "Torch")], [], 0, 7000, {}),
    drudge=("Harrow", 24, [(3, "Torch")], [("seat_arm", 4)], 0, 9000, dict(seat_arm="Gunner")),
    slow_lorry=("Harrow", 96, [], [("Remote", 6)]*3, 2, 14000, {}),
    fry=("Reefwright", 12, [(2, None)], [], 0, 14000, {}),
    conger=("Reefwright", 24, [(2, None)], [("Remote", 4)], 0, 18000, {}),
    shoal=("Reefwright", 72, [], [("Remote", 6)]*3, 2, 30000, {}),
    wren=("Dray", 12, [(1, None)], [], 0, 8000, {}),
    tern=("Dray", 24, [(2, None)], [("seat_copilot", 4)], 0, 10000, dict(seat_copilot="Gunner")),
    gannet=("Dray", 72, [], [], 4, 18000, {}),
    linnet=("Calloway", 12, [(2, None)], [], 0, 9000, {}),
    evensong=("Calloway", 24, [], [("Remote", 5)], 0, 12000, {}),
    nocturne=("Calloway", 96, [], [("Remote", 6)]*2, 4, 18000, {}),
    arc_44=("Halloran", 12, [(1, None)], [], 0, 7000, {}),
    relay=("Halloran", 24, [(2, None), (2, None)], [("Remote", 4)], 0, 11000, {}),
    meridian=("Halloran", 48, [], [("Remote", 5)]*2, 1, 14000, {}),
    stray=("Patchwork", 12, [(1, None)], [], 0, 7000, {}),
    magpie=("Patchwork", 24, [(3, "Torch")], [("Remote", 4)], 0, 11000, {}),
    commons=("Patchwork", 96, [], [("Remote", 6)]*3, 2, 14000, {}),
    patience=("Ostrell", 120, [], [("seat_gunner_%d" % i, 8) for i in range(1, 5)] + [("Remote", 7)]*3, 6, 30000, {}),
)
# Stairs and arches the model does not list as doors, where the nearest rooms would be a wrong guess.
STAIRS = dict(tern=[("dockside", "lobby")], meridian=[("lobby", "hall")], drudge=[("ramp_bay", "lobby")])
# The free starter ship has the mount and the seat. The gun is for its owner to buy.
UNFITTED = {("tern", "turret 1")}
RACKS = dict(relay=("Ember", 2, 1), evensong=("Likeness", 2, 3), patience=("Long Tally", 24, 4))
TUBES = dict(patience=[("Last Word", 9, "tubes", 4), ("Last Word", 9, "tubes", 4)])

# Ships without a model yet. name: (y of floor, z front, z back, half width, height), joins, passages,
# seats (name, role, room), parts (kind: room)
def planned(rooms, doors, passages, seats, parts):
    return dict(rooms=rooms, doors=doors, passages=passages, seats=seats, parts=parts)

PLANNED = dict(
    linnet=planned(
        dict(cockpit=(-.7, -5, -2.4, .8, 1.9), saloon=(-.8, -2.4, 1.6, 1.0, 2.1), engine_bay=(-.8, 1.6, 4.6, .9, 2.1)),
        [("cockpit", "saloon"), ("saloon", "engine_bay")], [], [("seat_pilot", "Pilot", "cockpit")],
        dict(Scanner="cockpit", AirPlant="saloon")),
    evensong=planned(
        dict(cockpit=(.6, -16, -12.5, 1.5, 2.2), saloon=(.4, -12.5, -5, 2.4, 2.3), galley=(.4, -5, -2, 2.4, 2.3),
             cabin_a=(.4, -2, 2, 2.4, 2.3), cabin_b=(.4, 2, 6, 2.4, 2.3), washroom=(.4, 6, 8, 2.2, 2.3),
             lobby=(-2.2, -9, -4, 2.2, 2.2), hold=(-2.2, -4, 3, 2.2, 2.2), engine_room=(-2.2, 3, 10, 2.2, 2.4)),
        [("cockpit", "saloon"), ("saloon", "galley"), ("galley", "cabin_a"), ("cabin_a", "cabin_b"), ("cabin_b", "washroom"),
         ("lobby", "hold"), ("hold", "engine_room")], [("saloon", "lobby")],
        [("seat_pilot", "Pilot", "cockpit"), ("seat_scanner", "Scanner", "cockpit"), ("seat_engineer", "Engineer", "engine_room")],
        dict(Scanner="lobby", AirPlant="hold")),
    nocturne=planned(
        dict(bridge=(9, -78, -70, 6, 3), officers=(9, -70, -56, 6, 3), grand_hall=(3, -60, -30, 12, 6), dining=(3, -30, -8, 12, 5),
             theatre=(3, -8, 14, 12, 5), cabins_fore=(-3, -56, -22, 13, 3), cabins_mid=(-3, -22, 12, 13, 3), cabins_aft=(-3, 12, 40, 13, 3),
             galley=(3, 14, 28, 11, 4), clinic=(3, 28, 38, 11, 3), crew=(-8, -40, -10, 9, 3), stores=(-8, -10, 25, 9, 4),
             engine_control=(-2, 42, 50, 9, 3), engine_hall=(-8, 50, 76, 10, 10)),
        [("bridge", "officers"), ("grand_hall", "dining"), ("dining", "theatre"), ("theatre", "galley"), ("galley", "clinic"),
         ("cabins_fore", "cabins_mid"), ("cabins_mid", "cabins_aft"), ("crew", "stores"), ("cabins_aft", "engine_control"),
         ("engine_control", "engine_hall")],
        [("officers", "grand_hall"), ("grand_hall", "cabins_fore"), ("cabins_fore", "crew")],
        [("seat_pilot", "Pilot", "bridge"), ("seat_scanner", "Scanner", "bridge"), ("seat_navigator", "Scanner", "bridge"),
         ("seat_engineer", "Engineer", "engine_control"), ("seat_medic", "Loader", "clinic")],
        dict(Scanner="officers", AirPlant="stores", Shield="engine_control")),
    stray=planned(
        dict(cab=(-.6, -4, -1.2, 1.0, 2.1), engine_bay=(-.6, -1.2, 3.2, 1.1, 2.1)), [("cab", "engine_bay")], [],
        [("seat_pilot", "Pilot", "cab")], dict(Scanner="cab")),
    magpie=planned(
        dict(cab=(1.6, -13, -9.5, 1.6, 2.2), mess=(.2, -9.5, -5, 2.2, 2.2), bunks=(.2, -5, -1.5, 2.2, 2.2),
             hold=(-2.6, -9, 3, 2.6, 2.6), workshop=(.2, -1.5, 4, 2.2, 2.2), engine_room=(-2.4, 3, 10, 2.4, 2.8)),
        [("cab", "mess"), ("mess", "bunks"), ("bunks", "workshop"), ("hold", "engine_room")], [("workshop", "hold")],
        [("seat_pilot", "Pilot", "cab"), ("seat_scanner", "Scanner", "cab"), ("seat_engineer", "Engineer", "engine_room")],
        dict(Scanner="mess", AirPlant="workshop")),
    commons=planned(
        dict(bridge=(8, -70, -60, 7, 3), quarters=(8, -60, -40, 8, 3), mess=(3, -58, -40, 10, 4), market=(3, -40, -10, 12, 6),
             clinic=(3, -10, 2, 10, 3), dry_dock=(-10, -45, 15, 15, 12), machine_shop=(3, 2, 24, 12, 5), stores=(-10, 15, 32, 14, 8),
             plant_room=(3, 24, 36, 10, 4), engine_hall=(-8, 36, 66, 12, 12)),
        [("bridge", "quarters"), ("mess", "market"), ("market", "clinic"), ("clinic", "machine_shop"), ("dry_dock", "stores"),
         ("machine_shop", "plant_room"), ("stores", "engine_hall"), ("plant_room", "engine_hall")],
        [("quarters", "mess"), ("market", "dry_dock")],
        [("seat_pilot", "Pilot", "bridge"), ("seat_scanner", "Scanner", "bridge"), ("seat_engineer", "Engineer", "plant_room"),
         ("seat_crane", "Loader", "dry_dock")],
        dict(Scanner="quarters", AirPlant="plant_room", Shield="plant_room", Cooler="plant_room")),
    patience=planned(
        dict(bridge=(18, -30, -18, 9, 4), flag_room=(18, -18, -6, 9, 4), sensor_room=(18, -6, 6, 9, 4), gun_control=(8, -60, -44, 10, 4),
             tubes=(-8, -120, -95, 12, 6), fore_magazine=(-8, -95, -75, 12, 6), hangar_fore=(-16, -75, 0, 30, 16), hangar_aft=(-16, 0, 60, 30, 16),
             mess=(8, -44, -14, 14, 4), bunks_fore=(8, -14, 14, 14, 4), bunks_aft=(8, 14, 40, 14, 4), hospital=(8, 40, 58, 12, 4),
             stores=(0, 60, 80, 20, 6), damage_control=(8, 58, 72, 12, 4), generator_hall=(-14, 80, 104, 20, 14),
             engine_hall=(-14, 104, 134, 24, 18)),
        [("bridge", "flag_room"), ("flag_room", "sensor_room"), ("gun_control", "mess"), ("mess", "bunks_fore"), ("bunks_fore", "bunks_aft"),
         ("bunks_aft", "hospital"), ("hospital", "damage_control"), ("tubes", "fore_magazine"), ("fore_magazine", "hangar_fore"),
         ("hangar_fore", "hangar_aft"), ("hangar_aft", "stores"), ("stores", "generator_hall"), ("generator_hall", "engine_hall")],
        [("sensor_room", "bunks_fore"), ("mess", "hangar_fore"), ("damage_control", "stores")],
        [("seat_pilot", "Pilot", "bridge")] + [("seat_gunner_%d" % i, "Gunner", "gun_control") for i in range(1, 5)] +
        [("seat_engineer_1", "Engineer", "damage_control"), ("seat_engineer_2", "Engineer", "generator_hall"),
         ("seat_scanner_1", "Scanner", "sensor_room"), ("seat_scanner_2", "Scanner", "sensor_room"), ("seat_loader", "Loader", "tubes")],
        dict(Reactor="generator_hall", Cooler="generator_hall", Shield="damage_control", AirPlant="stores", Scanner="sensor_room")),
)


def fail(ship, what):
    raise SystemExit(f"{ship}: {what}")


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
    seats = [(s["name"], SHIPS[ship][6].get(s["name"]) or ROLES[s["role"]], at(s["pos"]))
             for s in m["seats"] if s["role"] != "passenger"]
    # With nowhere to sit, the engineer stands at the power board. A one-seater leaves that to the pilot.
    if len(seats) > 1 and not any(r == "Engineer" for _, r, _ in seats):
        board = next((t for t in m["terms"] if t["use"] in ("power", "fuses")), None)
        if board:
            seats.append((board["name"], "Engineer", at(board["pos"])))
    return names, boxes, doors, passages, seats, parts


def from_plan(ship):
    p = PLANNED[ship]
    names = list(p["rooms"])
    boxes = [([-w, y, a], [w, y+h, b]) for y, a, b, w, h in p["rooms"].values()]
    i = names.index
    pairs = lambda k: [(i(a), i(b)) for a, b in p[k]]
    parts = {k: (i(r), None) for k, r in p["parts"].items()}
    return names, boxes, pairs("doors"), pairs("passages"), [(n, r, i(at)) for n, r, at in p["seats"]], parts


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


def write(ship, model):
    maker, blocks, front, turrets, guards, scan, _ = SHIPS[ship]
    fly = flight(ship)
    tough, gun = MAKERS[maker]
    names, boxes, doors, passages, seats, parts = from_model(ship, model) if model else from_plan(ship)
    pilot = next(r for _, role, r in seats if role == "Pilot")
    bays = place(names, boxes, parts, pilot)
    L, H, W, tonnes = fly["length"], fly["height"], fly["width"], fly["mass"]/1000
    x, y, z = W/2, H/2, L/2
    base, sets = BASE["small" if blocks == 12 else "big"]
    times = blocks//base
    size = 1 if L < 20 else 2 if L < 50 else 3 if L < 100 else 4
    hull = round(800*tough*(tonnes/62)**.5, -1)
    strength = round(300*(tonnes/62)**.42, -1)
    o = []
    o.append(f"// {fly['maker']} {fly['name']}, {L:.0f} m. Written by crates/tl-systems/layouts/build.py; change that, not this.")
    o.append(f"// Rooms from {'the finished model' if model else 'a plan: this ship has no model yet'}.")
    o += ["(", f'    name: "{fly["name"]}",', f"    half: {vec((x, y, z))},", f"    hull: {f(hull)},", f"    structure: {f(round(hull*.8, -1))},",
          "    // Columns: guns, shield, engines, long drive, air, cooling.", "    power: (", f"        blocks: {blocks},"]
    for k, v in sets.items():
        o.append(f"        {k}: ({', '.join(str(b*times) for b in v)}),")
    o += ["    ),", f"    shield: (sides: {2 if L < 50 else 4}, strength: {f(strength)}, regen: {f(round(strength*.085, 1))}),", "    rooms: ["]
    for i, (n, (lo, hi)) in enumerate(zip(names, boxes)):
        o.append(f'        (name: "{n}", at: {vec([(a+b)/2 for a, b in zip(lo, hi)])}, half: {vec([(b-a)/2 for a, b in zip(lo, hi)])}), // {i}')
    o.append("    ],")
    for k, pairs in (("doors", doors), ("passages", passages)):
        o.append(f"    {k}: [{', '.join(f'({a}, {b})' for a, b in pairs)}],")
    o.append("    bays: [")
    for kind, room, pos in bays:
        o.append(f"        (part: {kind}, room: {room}, at: {vec(pos)}, size: {size}, fitted: (maker: {maker}, grade: C, size: {size})),")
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
        fitted = "None" if (ship, n) in UNFITTED else f'Some((model: "{model}", size: {g}))'
        o.append(f'        (name: "{n}", mount: {mount}, size: {s}, at: {vec(at)}, facing: {vec(facing)}, arc: {arc}, fitted: {fitted}),')
    for i, (s, own) in enumerate(front):
        side = 0 if len(front) == 1 else (i*2-1)*x*.3
        # Fine Line starts at size 2, so it goes on a fixed mount. Others swivel where there is room to.
        swivel = s >= 2 and (own or gun) != "Fine Line"
        point(f"nose gun {i+1}" if len(front) > 1 else "nose gun", "Swivel" if swivel else "Fixed", s, (side, -y*.35, -z*.9),
              (0, 0, -1), .12 if swivel else .03, own or gun, s-swivel)
    for i, (who, s) in enumerate(turrets):
        up = 1 if i % 2 == 0 else -1
        at = -z*.5+(i+.5)*L*.5/len(turrets) if len(turrets) > 1 else -z*.1
        mount = who if who == "Remote" else f"Crewed({[n for n, _, _ in seats].index(who)})"
        point(f"turret {i+1}", mount, s, (0, up*y, at), (0, up, 0), 1.7, gun, s-2)
    for i in range(guards):
        side = 1 if i % 2 == 0 else -1
        point(f"guard {i+1}", "PointDefence", 4, (side*x*.9, 0, -z*.7+(i+.5)*L*.7/guards), (side, 0, 0), 1.6, "Lash", 2)
    rack = RACKS.get(ship)
    racks = f'(missile: "{rack[0]}", count: {rack[1]}, size: {rack[2]}, at: {vec((0, -y*.8, 0))})' if rack else ""
    tubes = ", ".join(f'(torpedo: "{n}", size: {s}, room: {names.index(r)}, spares: {c})' for n, s, r, c in TUBES.get(ship, []))
    push = min(45, fly["thrust"]/fly["mass"]*1.1)
    turn, speed = (1.0, 180) if L < 20 else (.5, 150) if L < 50 else (.2, 110) if L < 130 else (.08, 80)
    o += ["    ],", f"    racks: [{racks}],", f"    tubes: [{tubes}],", f"    scan_range: {f(scan)},",
          f"    decoys: {6 if L < 50 else 20},", "    // Only for simulated battles. Real flight is tl-flight's.",
          f"    handling: (push: {f(push)}, turn: {turn}, speed: {f(speed)}),", ")", ""]
    return "\n".join(o)


def main(args):
    extra = None
    if "--models" in args:
        i = args.index("--models")
        extra = pathlib.Path(args[i+1])
        del args[i:i+2]
    check = "--check" in args
    ships = [a for a in args if a != "--check"] or list(SHIPS)
    stale = []
    for ship in ships:
        files = [ROOT/f"client/assets/ships/{ship}/{ship}.json"] + ([extra/f"{ship}.json"] if extra else [])
        model = next((json.loads(p.read_text()) for p in files if p.exists()), None)
        path = ROOT/"data/systems"/f"{ship}.ron"
        if model is None and path.exists() and "finished model" in path.read_text():
            print(ship, "left alone: made from a model that is not here")
            continue
        text = write(ship, model)
        if check:
            if path.read_text() != text:
                stale.append(ship)
        else:
            path.write_text(text)
            print(ship, "from its model" if model else "from the plan")
    if stale:
        raise SystemExit("out of date: "+", ".join(stale)+". Run crates/tl-systems/layouts/build.py")


main(sys.argv[1:])
