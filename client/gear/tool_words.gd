class_name ToolWords
extends RefCounted
## What the hand tool has to say, in plain words. The shapes are those of crates/tl-core/src/tool.rs.

const NO := {
	"TooFar": "a little too far away",
	"TooHeavy": "too heavy for the beam",
	"Strapped": "strapped down, pick it up by hand",
	"NotYours": "it belongs to somebody else",
	"InUse": "somebody has hold of it",
	"NoCharge": "no charge, it fills aboard a ship or indoors",
	"NoFiller": "no sealant, it fills aboard a ship or indoors",
	"NotOpen": "this head comes with its own jobs",
	"NeedsBed": "the rest takes a bed",
}
const LIMBS := {"Head": "Head", "Chest": "Chest", "LeftArm": "Left arm", "RightArm": "Right arm", "LeftLeg": "Left leg", "RightLeg": "Right leg"}
const PARTS := {"Reactor": "Reactor", "Cooler": "Cooler", "Shield": "Shield", "LongDrive": "Long drive", "AirPlant": "Air plant", "Scanner": "Scanner", "Engines": "Engines", "Tanks": "Fuel tanks"}
## While the work goes on.
const DOING := {"Patch": "Sealing", "Scan": "Scanning", "Cutter": "Cutting", "Drill": "Drilling", "Med": "Treating"}
## What each head does where there is nothing for it, and why not.
const NOTHING := {
	"Beam": ["Lift a crate", "point it at one close by"],
	"Patch": ["Seal a tear or a hole", "nothing to seal here"],
	"Scan": ["Scan it", "nothing in reach"],
	"Med": ["Treat a wound", "nobody here is hurt"],
}


## The same, with what it is done to.
static func doing(head: String, aim: Dictionary, me: int) -> String:
	var on: Variant = aim.get("on")
	var kind: String = "" if on == null else on["type"] if on is Dictionary else on
	var mine: bool = kind == "Person" and on["value"] == me
	var what: String = {"Hole": "the hole", "Person": "yourself" if mine else "them", "Crate": "the crate", "Ship": "the ship", "Part": "the " + str(PARTS.get(on["value"], on["value"])).to_lower() if kind == "Part" else "", "Rock": "the rock"}.get(kind, "")
	if head == "Patch" and kind == "Person":
		what = "your suit" if mine else "their suit"
	return (DOING[head] + " " + what).strip_edges()


## What the trigger would do with `head`: the words, and why not or "". `aim` is {"on", "no"} as the server told it.
static func deed(head: String, aim: Dictionary, me: int) -> Array:
	var on: Variant = aim.get("on")
	if on == null:
		return NOTHING[head]
	var kind: String = on["type"] if on is Dictionary else on
	var mine: bool = kind == "Person" and on["value"] == me
	var text: String = NOTHING[head][0]
	match head:
		"Beam":
			text = "Lift the crate"
		"Patch":
			text = "Seal the hole" if kind == "Hole" else "Seal your suit" if mine else "Seal their suit"
		"Med":
			text = "Treat your wounds" if mine else "Treat their wounds"
	return [text, NO.get(aim.get("no"), "") if aim.get("no") != null else ""]


## A heading and lines, each [words, tone].
static func reading(r: Dictionary) -> Dictionary:
	var v: Variant = r.get("value", r)
	match r["type"]:
		"Crate":
			var lines := [[UiWords.weight(v["kg"]), ""], [_whose(v["whose"]), ""]]
			lines.append(["In good condition", "good"] if v["condition"] > 0.95 else ["Knocked about, %d%% of its worth left" % roundi(v["condition"] * 100.0), "attention"])
			if v["strapped"]:
				lines.append(["Strapped down", ""])
			return {"title": BaseBook.good(v["good"]), "lines": lines}
		"Person":
			return {"title": "You" if v["you"] else v["name"], "lines": _person(v)}
		"Ship":
			var lines := [["Hull at %d%%" % floori(v["hull"] * 100.0), _tone(v["hull"])]]
			if v["holes"] > 0:
				lines.append(["A hole in the hull" if v["holes"] == 1 else "%d holes in the hull" % v["holes"], "danger"])
			if v["flaps_jammed"]:
				lines.append(["A flap is jammed", "attention"])
			if v["tiles_gone"]:
				lines.append(["Heat tiles are missing", "attention"])
			if lines.size() == 1 and v["hull"] > 0.99:
				lines.append(["Nothing wrong with it", "good"])
			return {"title": v["name"], "lines": lines}
		"Part":
			return {"title": PARTS.get(v["name"], v["name"]), "lines": _part(v)}
	# A rock shows how warm it is by itself.
	var ore: Variant = v["tested"]
	var lines := [["Nothing left in it", "attention"]] if v["gone"] else [["Not tested yet. The drill does that" if ore == null else "Holds " + BaseBook.good(ore).to_lower(), ""]]
	if v["ready"] and not v["gone"]:
		lines.append(["Warm enough to crack", "good"])
	return {"title": "Seam of ore", "lines": lines}


static func _whose(w: Variant) -> String:
	if w is Dictionary:
		return ("For your job: %s" if w["type"] == "YourJob" else "Belongs to %s") % w["value"]
	return {"Yours": "Yours", "AJob": "Cargo of somebody's job", "Somebody": "Belongs to somebody else"}[w]


static func _person(v: Dictionary) -> Array:
	if v["life"] == "Dead":
		return [["Dead", "danger"]]
	var lines := []
	if v["life"] == "Down":
		lines.append(["Cannot stand", "danger"])
	if v["bleeding"]:
		lines.append(["Bleeding", "danger"])
	if v["worst"] != null:
		lines.append(["%s at %d%%" % [LIMBS[v["worst"][0]], floori(v["worst"][1] * 100.0)], _tone(v["worst"][1])])
	if v["torn"]:
		lines.append(["The suit is torn", "danger"])
	return lines if not lines.is_empty() else [["Not hurt", "good"]]


static func _part(v: Dictionary) -> Array:
	if v["spent"]:
		return [["Worn out. Only a dock can mend it", "danger"]]
	var lines := [["Works at %d%%" % floori(v["health"] * 100.0), _tone(v["health"])]]
	if v["dead_fuses"] > 0:
		lines.append(["1 dead fuse" if v["dead_fuses"] == 1 else "%d dead fuses" % v["dead_fuses"], "attention"])
	if v["patched"]:
		lines.append(["Patched. A dock can mend it fully", "attention"])
	elif lines.size() == 1 and v["health"] > 0.99:
		lines.append(["Nothing wrong with it", "good"])
	return lines


static func _tone(part: float) -> String:
	return "good" if part > 0.95 else "attention" if part > 0.35 else "danger"
