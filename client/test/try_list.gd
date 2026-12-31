class_name TryList
extends RefCounted
## Every way to play that the test menu can put you at the start of.
##
## To add one, add a row: "title", "about" (what it is), "asks" (what the server does, in order; see
## `TestAsk` in crates/tl-core/src/test.rs) and "then" (what to do once there). `needs` is a
## `--preview` name, and `file` a script that comes with the feature. Until both are there, the row
## says that it is not in this version yet.

const ALL: Array[Dictionary] = [
	{"title": "First delivery", "about": "The whole guided start, from your flat.", "asks": [["ship", "pad/5/0"], ["foot", "corrin_hangar/flat_1"]],
		"then": "Take the job at the board in your hangar, then follow the guide. Begin a new test world to do it a second time."},
	{"title": "Landing at Vantry", "about": "In the air over Vantry, with six crates aboard.", "asks": [["mend"], ["empty"], ["crates", "tea_and_coffee", 6], ["ship", "flight/vantry"]],
		"then": "Call the tower, then land on the pad it gives you."},
	{"title": "Coming down through the air", "about": "Above Oru's air at 900 metres a second.", "asks": [["mend"], ["ship", "flight/entry"]],
		"then": "Shut the heat panels, keep the belly forward and slow down before the thick air."},
	{"title": "Flying in a dust storm", "about": "Over the middle of Oru's storm.", "asks": [["mend"], ["ship", "flight/storm"]],
		"then": "Go down into the dust and see how she handles."},
	{"title": "A long burn", "about": "Outside Corrin Ring with full tanks.", "asks": [["mend"], ["ship", "flight/near"]],
		"then": "Open the map, set a course for Oru, open the heat panels and line up."},
	{"title": "Trading", "about": "At Vantry's port desk with 50,000 credits and six crates in the hold.", "needs": "trade",
		"asks": [["mend"], ["empty"], ["ship", "pad/7/0"], ["crates", "tea_and_coffee", 6], ["money", 50000], ["foot", "vantry/term_port"]],
		"then": "Use the desk to sell the crates, buy something else, refine or order."},
	{"title": "Contracts", "about": "At Vantry's job board with money to post one.", "needs": "trade",
		"asks": [["ship", "pad/7/0"], ["money", 50000], ["foot", "vantry/term_jobs_vantry"]],
		"then": "Take work from the board, or post a contract of your own."},
	{"title": "Mining", "about": "In the cutting beside Vantry's pad 2.", "needs": "trade", "file": "res://boot/tool_choice.gd",
		"asks": [["ship", "pad/7/1"], ["foot", "vantry/seam_1"]],
		"then": "Take out the drill to test a seam, warm it with the cutter until it glows, then crack it with the drill."},
	{"title": "Outposts", "about": "The gate of Rimwatch, a fort in Oru's canyon.", "needs": "outposts",
		"asks": [["ship", "ostrell_canyon_fort"], ["foot", "ostrell_canyon_fort"]],
		"then": "Walk round it. The other outposts are listed by moon in this menu."},
	{"title": "Ship combat", "about": "Ten kilometres from a raiders' lair, whole and loaded.", "needs": "combat", "asks": [["mend"], ["ship", "flight/raiders"]],
		"then": "Fly at Cutter's Shelf, straight ahead. They show themselves within a few seconds."},
	{"title": "Foot combat and the law", "about": "In the street at Vantry.", "needs": "fight", "asks": [["foot", "vantry/npc_street_1"]],
		"then": "Take out a gun and see who minds."},
	{"title": "Crafting", "about": "At Vantry's port with money and crates.", "needs": "craft",
		"asks": [["empty"], ["ship", "pad/7/0"], ["crates", "tea_and_coffee", 6], ["money", 50000], ["foot", "vantry/term_jobs_vantry"]],
		"then": "Open the workshop from the job board."},
	{"title": "Building a base", "about": "At Vantry with money to claim land.", "needs": "bases",
		"asks": [["ship", "pad/7/0"], ["money", 1000000], ["foot", "vantry/arrive_1"]],
		"then": "Fly somewhere level, survey it and claim it from the menu."},
	{"title": "The Wick drive", "about": "In open space, far enough from Corrin Ring, with a full rack of glass.", "needs": "wick", "asks": [["mend"], ["ship", "flight/far"]],
		"then": "Plot a crossing, keep the nose on it while the drive warms, and go."},
]


## Whether it can be tried in this world. `on` says whether a preview is switched on.
static func ready(row: Dictionary, on: Callable) -> bool:
	return (not row.has("needs") or on.call(row["needs"])) and (not row.has("file") or ResourceLoader.exists(row["file"]))


## The start of one of `Game.test_jobs()`: its port, money for goods, and at the controls or on foot.
static func job(j: Dictionary) -> Array:
	var ring: bool = j["station"] == "corrin"
	var out := [["mend"], ["empty"], ["ship", "pad/5/0" if ring else "pad/7/0"], ["money", 50000], ["job", j["key"]]]
	if not j["seated"]:
		out.append(["foot", "corrin_hangar/term_jobs" if ring else "vantry/term_jobs_vantry"])
	return out


## A row's short form as the `TestAsk` that Game.request takes.
static func ask(a: Array) -> Dictionary:
	var value: Variant
	match a[0]:
		"foot", "ship": value = {"type": "Go", "to": a[1], "ship": a[0] == "ship"}
		"model": value = {"type": "Ship", "model": a[1]}
		"mend": value = "Mend"
		"upright": value = "Upright"
		"empty": value = "EmptyHold"
		"money": value = {"type": "Money", "amount": a[1]}
		"crates": value = {"type": "Crates", "good": a[1], "count": a[2]}
		"hour": value = {"type": "Hour", "value": a[1]}
		"job": value = {"type": "Job", "key": a[1]}
		"skip": value = "Skip"
		"safe": value = {"type": "Safe", "on": a[1]}
	return {"type": "Test", "value": value}
