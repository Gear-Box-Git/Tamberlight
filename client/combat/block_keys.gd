class_name BlockKeys
extends RefCounted
## One key for each thing that takes power: a press gives it a spare block, holding the key takes one away.
## For whoever has the fine controls (`fine` in the combat state), from the seat and on the systems screen.

const KEYS := {"Guns": "seat_block_guns", "Shield": "seat_block_shield", "Engines": "seat_block_engines",
	"LongDrive": "seat_block_drive", "Air": "seat_block_air", "Cooling": "seat_block_cooling"}
## Held this long, a press takes a block away instead. Milliseconds.
const HOLD := 350

var _since := {} ## id to when it went down, or -1 once the hold has been answered


## What was asked for this frame: {} for nothing, {"order"} to send, or {"why"} it cannot be. `id` and `add` come with both.
func step(controls: UiControls, s: Dictionary) -> Dictionary:
	if not s.get("fine", false):
		_since.clear()
		return {}
	for id: String in KEYS:
		var down := maxf(controls.strength(KEYS[id]), controls.held(KEYS[id])) > 0.5
		if down and not _since.has(id):
			_since[id] = Time.get_ticks_msec()
		elif down and _since[id] >= 0 and Time.get_ticks_msec() - _since[id] >= HOLD:
			_since[id] = -1
			return _ask(s, id, false)
		elif not down and _since.has(id):
			var short: bool = _since[id] >= 0
			_since.erase(id)
			if short:
				return _ask(s, id, true)
	return {}


func let_go() -> void:
	_since.clear()


static func _ask(s: Dictionary, id: String, add: bool) -> Dictionary:
	var why := why_not(s, id, add)
	if why != "":
		return {"why": why, "id": id, "add": add}
	return {"order": order(id, add), "id": id, "add": add}


static func order(id: String, add: bool) -> Dictionary:
	return {"type": "MoveBlock", "from": null if add else id, "to": id if add else null}


static func row(s: Dictionary, id: String) -> Dictionary:
	for c: Dictionary in s.get("power", []):
		if c["id"] == id:
			return c
	return {}


## Why a block cannot go there, or come from there. Empty when it can.
static func why_not(s: Dictionary, id: String, add: bool) -> String:
	var c := row(s, id)
	if c.is_empty():
		return "There is nothing there to power."
	if not add:
		return "%s has no blocks to take." % c["name"] if int(c["blocks"]) == 0 else ""
	if int(c["blocks"]) >= int(c["most"]):
		return "%s takes no more than %d." % [c["name"], int(c["most"])]
	return "No blocks to spare. Take one from something else first." if int(s.get("spare", 0)) <= 0 else ""


## "Guns 5, 1 to spare", as it will be once the server agrees.
static func told(s: Dictionary, id: String, add: bool) -> String:
	var by := 1 if add else -1
	return "%s %d, %d to spare" % [row(s, id)["name"], int(row(s, id)["blocks"]) + by, int(s.get("spare", 0)) - by]
