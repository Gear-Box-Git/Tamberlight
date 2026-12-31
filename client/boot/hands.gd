class_name Hands
extends RefCounted
## What the player can do right here: finds the nearest door, seat, crate or tower, tells the
## interface, and sends the request when the button is pressed.

## A thing a little to the side is still what you mean; one behind you is not.
const FACING := 0.35
const CRATE_REACH := 2.2
## As long as the server waits for the second ask.
const WARN_SECONDS := 6.0
const DOOR_REACH := 2.0
const SEAT_REACH := 1.3
## From the feet to a button on a hull, which hangs at chest height.
const BUTTON_REACH := 3.0
## The server lets people trade up to 4 m apart.
const TRADE_REACH := 3.0
## Where a crate goes down: this far in front of the feet.
const PUT_DOWN := 0.9
## Which tower answers, by map id.
const TOWERS := {"corrin": 5, "oru": 7}

var entities: Node3D
## Other parts of the game add what can be done near the feet here: functions from the feet to a
## list of {"at", "reach", "text", "action"}.
var more: Array[Callable] = []
## What `use` does now: {"text", "action"} or {"text", "screen"}. Empty when there is nothing.
var use := {}
var _me := -1
var _trade := false # shops and trade are switched on here
## The ship's combat state, empty while there is none.
var fight := {}


func _init(all: Node3D) -> void:
	entities = all


## The prompts to show. `me` is `Game.local_state()`, `ship` the ship around you or -1.
func look(me: Dictionary, ship: int, feet: Vector3, camera: Transform3D) -> Array:
	use = {}
	_me = me.get("id", -1)
	_trade = me.get("deals", {}).get("open", false)
	if me["context"] == "pilot":
		var seated := [{"action": "leave_seat", "text": "Leave the seat"}]
		if _wrecked(me):
			seated.push_front({"action": "tower", "text": "Call for a tow"})
		elif TOWERS.has(me.get("here", "")) and not me["landing"].get("state", "") in ["asked", "queued", "cleared", "leaving"]:
			seated.push_front({"action": "tower", "text": "Call the tower"})
		return seated
	if me["context"] == "gunner":
		return [{"action": "gun_leave", "text": "Leave the seat"}]
	if me["person"]["stance"] == "Seated":
		use = {"text": "Stand up", "action": {"type": "LeaveSeat"}}
		return [{"action": "use", "text": use["text"]}]
	if _carried(me) >= 0:
		var out := [{"action": "put_down", "text": "Put down"}]
		if ship >= 0:
			out.push_front({"action": "strap", "text": "Strap it down"})
		return out + _use_prompt(ship, feet, camera, false)
	fight = me.get("combat", {})
	var here := _use_prompt(ship, feet, camera, true)
	if use.is_empty() and fight.get("fix") != null and fight.get("doing") == null:
		use = {"text": fight["fix"], "order": {"type": "FixHere"}}
		return [{"action": "use", "text": use["text"]}]
	return here


## The request for a button pressed this moment, or {}. A screen to open comes back as {"screen"}.
func press(me: Dictionary, ship: int, pressed: Callable) -> Dictionary:
	if me["context"] == "pilot":
		# A wreck is towed from anywhere, by whichever port is asked.
		if pressed.call("tower") and (TOWERS.has(me.get("here", "")) or _wrecked(me)):
			return {"type": "HailTower", "station": TOWERS.get(me.get("here", ""), TOWERS["corrin"])}
		return {"type": "LeaveSeat"} if pressed.call("leave_seat") else {}
	if me["context"] == "gunner":
		return {"type": "LeaveSeat"} if pressed.call("gun_leave") else {}
	if _carried(me) >= 0:
		for strap: bool in [true, false]:
			if pressed.call("strap" if strap else "put_down") and (ship >= 0 or not strap):
				return {"type": "Place", "pose": _in_front(me["pose"]), "strap": strap}
	if use.is_empty() or not pressed.call("use"):
		return {}
	if use.has("order"):
		return {"order": use["order"]}
	if use.has("screen"):
		return {"screen": use["screen"], "then": use["action"]} if use.has("action") else {"screen": use["screen"]}
	return use["action"]


func _use_prompt(ship: int, feet: Vector3, camera: Transform3D, hands_free: bool) -> Array:
	var best := INF
	for t: Dictionary in _things(ship, feet, hands_free):
		var to: Vector3 = t["at"] - feet
		var away := to.length()
		if away > t["reach"]:
			continue
		# Measured flat, so that looking down at a crate or up at a door does not matter.
		var up := camera.basis.y
		var flat := to.slide(up)
		var ahead := (-camera.basis.z).slide(up)
		var facing := 1.0 if flat.length() < 0.4 or ahead.length() < 0.1 else flat.normalized().dot(ahead.normalized())
		if facing < FACING or away - facing > best:
			continue
		best = away - facing
		use = t
	return [] if use.is_empty() else [{"action": "use", "text": use["text"]}]


func _things(ship: int, feet: Vector3, hands_free: bool) -> Array:
	var out := []
	# A base offers its doors and desks as a place does.
	for id: int in entities.places.keys() + entities.bases.keys():
		var place: Node3D = entities.places.get(id, entities.bases.get(id))
		for p: Dictionary in place.points():
			var words := _point_words(p, place)
			if words == "" or (p["kind"] == "seat" and not hands_free):
				continue
			var at: Array = p["at"]
			var t := {"at": place.global_transform * Vector3(at[0], at[1], at[2]), "reach": p["radius"], "text": words}
			if p["name"].begins_with("term_jobs"):
				t["screen"] = "jobs"
			elif p["name"] in ["term_base", "term_bench"]:
				t["screen"] = p["name"].trim_prefix("term_")
			elif p["kind"] == "terminal" and not _is_pump(p["name"]):
				t["screen"] = "trade"
			else:
				t["action"] = _interact(id, p["name"])
			out.append(t)
	for id: int in entities.ships:
		var model: ShipModel = entities.ships[id]
		if model.global_position.distance_to(feet) > model.data.length:
			continue
		for d: Dictionary in model.data.doors:
			if ship != id and not "outside" in d["joins"]:
				continue
			var words := _door_words(id, d)
			for at: Vector3 in [d["pos"]] + (d.get("buttons", []) if ship != id else []):
				out.append({"at": model.global_transform * at, "reach": DOOR_REACH if at == d["pos"] else BUTTON_REACH, "text": words, "action": _interact(id, d["name"])})
		if ship != id or not hands_free:
			continue
		for t: Dictionary in model.data.raw.get("terms", []):
			if t["name"] == "term_fuses" and not fight.is_empty():
				var panel := {"at": model.global_transform * t["pos"], "reach": 1.8, "text": "Work the fuse panel", "screen": "systems"}
				if fight["role"] != "Engineer": # using it again would let go of it
					panel["action"] = _interact(id, t["name"])
				out.append(panel)
		for s: Dictionary in model.data.seats:
			var words := "Take the pilot's seat" if s["role"] == "pilot" else "Sit down"
			out.append({"at": model.global_transform * s["pos"], "reach": SEAT_REACH, "text": words, "action": _interact(id, s["name"])})
	if hands_free:
		for offer: Callable in more:
			out.append_array(offer.call(feet))
		for id: int in entities.crates:
			if entities.crates[id] is CargoCrate and entities.crates[id].edge >= CargoCrate.FREIGHT_EDGE:
				continue # a tonne; dock hands shift those
			out.append({"at": entities.nodes[id].global_position, "reach": CRATE_REACH, "text": "Pick up the crate", "action": {"type": "PickUp", "item": id}})
	if _trade:
		for id: int in entities.people:
			if id != _me:
				out.append({"at": entities.people[id].global_position, "reach": TRADE_REACH, "text": "Trade with them", "action": {"type": "Deal", "value": {"type": "Swap", "with": id}}})
	return out


## Empty for things that do nothing yet: offering them would only be refused.
func _point_words(p: Dictionary, place: Node3D) -> String:
	match p["kind"]:
		"door":
			return "Shut the door" if place.point_open(p["name"]) > 0.5 else "Open the door"
		"lift":
			return "Use the lift"
		"seat":
			return "Sit down"
		"terminal" when p["name"].begins_with("term_jobs"):
			return "Look at the job board"
		"terminal" when _is_pump(p["name"]):
			return "Fill the ship's tank, up to 200 credits"
		"terminal" when p["name"] == "term_base":
			return "See to the base"
		"terminal" when p["name"] == "term_bench":
			return "Use the workbench"
		"terminal" when _trade and (p["name"].begins_with("term_shop") or p["name"].begins_with("term_port")):
			return "Buy and sell"
	return ""


static func _interact(target: int, point: String) -> Dictionary:
	return {"type": "Interact", "target": target, "point": point}


static func _carried(me: Dictionary) -> int:
	var body: Variant = me.get("person")
	return body["carrying"] if body is Dictionary and body.get("carrying") != null else -1


static func _in_front(pose: Dictionary) -> Dictionary:
	var p: Array = pose["pos"]
	var r: Array = pose["rot"]
	var ahead := Quaternion(r[0], r[1], r[2], r[3]) * Vector3(0, 0, -PUT_DOWN)
	return {"frame": pose["frame"], "pos": [p[0] + ahead.x, p[1] + ahead.y, p[2] + ahead.z], "rot": r}


func _wrecked(me: Dictionary) -> bool:
	return me.get("ship", {}).get("hull", 1.0) <= 0.0


## The same names as `is_pump` in crates/tl-server/src/rescue.rs.
static func _is_pump(point: String) -> bool:
	return point.begins_with("term_fuel") or point == "term_ship"


## The air in a room of a ship, 0 to 1.
func _air(ship: int, room: String) -> float:
	return entities.locks.get("%d/air_%s" % [ship, room], [1.0, 0.0])[0]


## What using a ship's door would do, or what it is doing.
func _door_words(ship: int, door: Dictionary) -> String:
	var key := "%%d/%%s_%s" % door["name"]
	if entities.locks.get(key % [ship, "wait"], [0.0, 0.0])[0] > 0.5:
		var room: String = door["joins"][0]
		for r: String in door["joins"]:
			if r != "outside" and _air(ship, r) < _air(ship, room):
				room = r
		return "Stop. The door opens when the pressure matches, air now %d%%" % roundi(_air(ship, room) * 100.0)
	if Time.get_ticks_msec() / 1000.0 - entities.locks.get(key % [ship, "warn"], [0.0, -100.0])[1] < WARN_SECONDS:
		return "Press again to let all the air out and open the door to space"
	return ("Shut" if entities.ships[ship].group_value(door["group"]) > 0.5 else "Open") + " the door"
