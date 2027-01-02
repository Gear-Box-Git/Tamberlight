class_name Hands
extends RefCounted
## What the player can do right here: finds the nearest door, seat, crate or tower, tells the
## interface, and sends the request when the button is pressed.

## A thing a little to the side is still what you mean; one behind you is not.
const FACING := 0.35
## What a story asks to be looked at comes before a board, a person or a door right beside it, which are
## there again once it is done, metres.
const STORY_FIRST := 3.0
## Whoever the story waits for comes before somebody else who stands with them, metres.
const AWAITED_FIRST := 1.5
const EYES := 1.6
const CRATE_REACH := 2.2
## As long as the server waits for the second ask.
const WARN_SECONDS := 6.0
## News of a cut comes more often than this while somebody is at it.
const CUT_SECONDS := 1.5
const DOOR_REACH := 2.0
const SEAT_REACH := 1.3
## From the feet to a button on a hull, which hangs at chest height.
const BUTTON_REACH := 3.0
## The server lets people trade up to 4 m apart.
const TRADE_REACH := 3.0
## From the foot of a ramp or stair, whose door is up out of reach.
const FOOT_REACH := 2.5
const LADDER_REACH := 1.6
## From the feet to a seat of a rover, and to one that lies on its side.
const ROVER_REACH := 1.5
const OVER_REACH := 2.4
const OUT := {"Busy": "Stop first.", "NoSpace": "There is no room to get out here."}
## Drawers are close together, so it is the one looked straight at, from the eyes.
const DRAWER_REACH := 1.9
const TAXI_AIM := 0.7
const TAXI_POST := "taxi_call_"
const DRAWER_AIM := 0.95
## Service hatches as well: as far as this from the eyes, and this far out from the middle, where 1 is the edge of the frame.
const HATCH_REACH := 2.6
const HATCH_AIM := 1.2
## From the feet to a unit on the deck. The same as GRAB in crates/tl-systems/src/refit.rs.
const UNIT_REACH := 1.8
const UNIT_AIM := 0.96
## The same for talking to people in stories.
const TALK_REACH := 3.0
## Small talk and shutting a door come after whatever else is there, metres: a passer-by at a shut door is not
## what somebody at it means, above all with a crate in their hands.
const LATER := 2.0
## Longer words than this do not fit beside a key.
const LONGEST := 44
## Where a crate goes down: this far in front of the feet.
const PUT_DOWN := 0.9
## How near the bed of a rover is for a crate to go on it. The server allows 2.5 m from the feet.
const BED_REACH := 2.3
## Desks that tell you something, and what reading them is called. The same as `desk` in crates/tl-server/src/notices.rs.
const NOTICES := {"term_weather": "Read the weather", "term_relay": "Hear the news", "term_radio": "Hear the news"}
## The vault of False Bottom and the hooks of its keys. The same as `KEYS` in crates/tl-server/src/vault.rs.
const VAULT := {"term_vault": "Use the vault's lock", "term_watch": "Take the red key, one notch", "term_bar": "Take the blue key, two notches", "term_stall_1": "Take the yellow key, three notches"}
## Desks that send crates from one depot to the other. The same as `DEPOTS` in crates/tl-server/src/depots.rs.
const FREIGHT := {"term_manifest": "Send your crates to Corrin", "term_port_freight": "Send your crates to the Harrow depot"}
## Places with a counter that trades: the towns in crates/tl-server/src/deals.rs, and data/market/outposts.ron.
const TRADES: Array[String] = ["corrin_hall", "vantry",
	"ostrell_canyon_fort", "ostrell_dust_clinic", "ostrell_cold_battery", "ostrell_motor_pool", "reefwright_terraces", "reefwright_fan",
	"harrow_garage", "stack_halfway", "stack_pound", "stack_pithead", "stack_breakers", "stack_clinic",
	"stack_greens", "stack_needle", "burrow_cellars", "picked_clean", "slow_puncture", "harrow_refinery",
	"ostrell_bastion", "lantern_drum_two", "lantern_high_table", "reefwright_shell", "stackhouse", "odd_lot",
	"false_bottom", "burrow", "burrow_hollow",
]
## Where clothes are sold, as in data/clothes/clothes.ron.
const OUTFITTERS := ["corrin_hall", "vantry"]
## Corrin's tower, which sends a tow to wrecks that are near no port.
const CORRIN := 5

var entities: Node3D
## The people of the stories. Null where there are none.
var scene: Node3D
## Other parts of the game add what can be done near the feet here: functions from the feet to a
## list of {"at", "reach", "text", "action"}.
var more: Array[Callable] = []
## What `use` does now: {"text", "action"} or {"text", "screen"}. Empty when there is nothing.
## `why` says in words why the server would refuse it, by refusal.
var use := {}
## What the second button does at a hatch: {"text", "order"}, or empty.
var other := {}
var _me := -1
var _marks: Array = []
var _trade := false # shops and trade are switched on here
## What the repair desk beside you asks, as `Workshop` in crates/tl-client/src/combat.rs. Empty until it has said.
var workshop := {}
## The ship's combat state, empty while there is none.
var fight := {}


func _init(all: Node3D) -> void:
	entities = all


func on_combat(e: Dictionary) -> void:
	if e["type"] == "Workshop":
		workshop = e


## The prompts to show. `me` is `Game.local_state()`, `ship` the ship around you or -1.
func look(me: Dictionary, ship: int, feet: Vector3, camera: Transform3D) -> Array:
	use = {}
	other = {}
	_me = me.get("id", -1)
	_marks = me.get("marks", [])
	_trade = me.get("deals", {}).get("open", false)
	if me["context"] == "pilot":
		var seated := [{"action": "leave_seat", "text": "Leave the seat"}]
		if _wrecked(me):
			seated.push_front({"action": "tower", "text": "Call for a tow"})
		elif me.get("tower", -1) >= 0 and not me["landing"].get("state", "") in ["asked", "queued", "cleared", "leaving"]:
			seated.push_front({"action": "tower", "text": "Call the tower"})
		return seated
	if me["context"] == "drive":
		return [{"action": "drive_leave", "text": "Get out"}, {"action": "drive_lamps", "text": "Lamps"}]
	if me["context"] == "gunner":
		var next: Variant = me["combat"].get("next_turret")
		var out := [{"action": "gun_leave", "text": "Leave the seat"}]
		if next != null:
			out.push_front({"action": "gun_next", "text": "Let go of the turret" if next["order"] == null else "Next turret"})
		return out
	if UiState.at_station(me.get("combat", {}), me["context"], me["person"]):
		return _station(me["combat"])
	if me["person"]["stance"] == "Seated":
		use = {"text": "Stand up", "action": {"type": "LeaveSeat"}}
		if not me.get("rover", {}).is_empty():
			use = {"text": "Get out", "action": {"type": "LeaveSeat"}, "why": OUT}
		return [{"action": "use", "text": use["text"]}]
	fight = me.get("combat", {})
	if _spreads(me, ship):
		return [{"action": "put_down", "text": "Spread the net"}] + _use_prompt(ship, feet, camera, false)
	var bay := _bay(entities.ships[ship], camera) if entities.ships.has(ship) else {}
	if fight.get("carried") != null:
		return _bay_prompts(bay) + [{"action": "put_down", "text": "Put down"}] + (_use_prompt(ship, feet, camera, false) if bay.is_empty() else [])
	if not bay.is_empty() and not has_crate(me):
		return _bay_prompts(bay)
	if entities.ships.has(ship) and _carried(me) < 0:
		use = _unit(entities.ships[ship], feet, camera)
		if not use.is_empty():
			return [{"action": "use", "text": use["text"]}]
	if _carried(me) >= 0:
		var out := [{"action": "put_down", "text": "Put down"}]
		if ship >= 0 or _bed_near(feet) >= 0:
			out.push_front({"action": "strap", "text": "Strap it down" if ship >= 0 else "Strap it on the rover"})
		return out + _use_prompt(ship, feet, camera, false)
	var here := _use_prompt(ship, feet, camera, true)
	if use.is_empty() and fight.get("fix") != null and fight.get("doing") == null:
		use = {"text": fight["fix"], "order": {"type": "FixHere"}}
		return [{"action": "use", "text": use["text"]}]
	if use.is_empty() and entities.ships.has(ship):
		use = _drawer(entities.ships[ship], camera)
		if not use.is_empty():
			return [{"action": "use", "text": use["text"]}]
	return here


## The request for a button pressed this moment, or {}. A screen to open comes back as {"screen"}.
func press(me: Dictionary, ship: int, pressed: Callable) -> Dictionary:
	if me["context"] == "pilot":
		# A wreck is towed from anywhere, by whichever port is asked.
		var tower: int = me.get("tower", -1)
		if pressed.call("tower") and (tower >= 0 or _wrecked(me)):
			return {"type": "HailTower", "station": tower if tower >= 0 else CORRIN}
		return {"type": "LeaveSeat"} if pressed.call("leave_seat") else {}
	if me["context"] == "drive":
		use = {"action": {"type": "LeaveSeat"}, "why": OUT}
		return use["action"] if pressed.call("drive_leave") else {}
	if me["context"] == "gunner":
		return {"type": "LeaveSeat"} if pressed.call("gun_leave") else {}
	if UiState.at_station(me.get("combat", {}), me["context"], me["person"]):
		return {"type": "LeaveSeat"} if pressed.call("seat_leave") else {}
	if _spreads(me, ship) and pressed.call("put_down"):
		return {"order": {"type": "LayNet"}}
	if not other.is_empty() and pressed.call("bay_other"):
		return {"order": other["order"]}
	if me.get("combat", {}).get("carried") != null:
		if ship >= 0 and pressed.call("put_down"):
			return {"order": _put_down(me)}
	elif _carried(me) >= 0:
		for strap: bool in [true, false]:
			if pressed.call("strap" if strap else "put_down") and (ship >= 0 or not strap or _bed_near(Game.transform_of(me["id"]).origin) >= 0):
				return {"type": "Place", "pose": _in_front(me["pose"], me["person"].get("look_yaw", 0.0)), "strap": strap}
	if use.is_empty() or not pressed.call("use"):
		return {}
	if use.has("drawer"): # nothing is kept in them, so only this player's own picture changes
		var model: ShipModel = entities.ships[ship]
		model.move_group(use["drawer"], 0.0 if model.group_value(use["drawer"]) > 0.5 else 1.0, 0.45)
		return {}
	if use.has("order"):
		return {"order": use["order"]}
	if use.has("pump"):
		return {"screen": use["screen"], "pump": use["pump"]}
	if use.has("screen"):
		if use.has("counter"):
			return {"screen": use["screen"], "counter": use["counter"]}
		return {"screen": use["screen"], "then": use["action"]} if use.has("action") else {"screen": use["screen"]}
	return use["action"]


## What somebody in a working seat other than the pilot's can do from it.
static func _station(c: Dictionary) -> Array:
	var out := []
	if c["role"] == "Engineer":
		out.append({"action": "systems", "text": "Power and damage"})
		if c.get("fix") != null and c.get("doing") == null:
			out.append({"action": "seat_load", "text": c["fix"]})
	if c.get("load") != null:
		out.append({"action": "seat_load", "text": "Load a torpedo"})
	if c["role"] == "Loader" and c.get("tubes", 0) > 0:
		out.append({"action": "seat_torpedo", "text": "Fire a torpedo" if c["tube_lock"] >= 1.0 else "Fire a torpedo once it has a lock"})
	if c["role"] != "Engineer" and not CombatHud.hostile(c).is_empty():
		out.append({"action": "seat_target", "text": "Mark the next ship"})
	if c["role"] == "Scanner" and not c["incoming"].is_empty():
		out.append({"action": "seat_decoy", "text": "Throw a decoy"})
	if c.get("next_turret") != null:
		out.append({"action": "seat_turret", "text": "Take a turret"})
	out.append({"action": "seat_leave", "text": "Stand up"})
	return out


func _use_prompt(ship: int, feet: Vector3, camera: Transform3D, hands_free: bool) -> Array:
	use = _taxi(camera)
	if not use.is_empty():
		return [{"action": "use", "text": use["text"]}]
	var best := INF
	for t: Dictionary in _things(ship, feet, hands_free):
		var to: Vector3 = t["at"] - feet
		if t.has("first"): # from any part of the body, as the server does
			to -= t["up"] * clampf(to.dot(t["up"]), 0.0, EYES)
		var away := to.length()
		if away > t["reach"]:
			continue
		# Measured flat, so that looking down at a crate or up at a door does not matter.
		var up := camera.basis.y
		var ahead := (-camera.basis.z).slide(up)
		var facing := _facing(to.slide(up), ahead)
		if t.has("door"): # the button is often a step in front, so behind whoever has walked right up to it
			facing = maxf(facing, _facing((t["door"] - feet).slide(up), ahead))
		var score: float = away - facing - t.get("first", 0.0) + t.get("later", 0.0)
		if facing < FACING or score > best:
			continue
		best = score
		use = t
	return [] if use.is_empty() else [{"action": "use", "text": use["text"]}]


## Where a unit goes down: as a crate does, but on the deck, by an order to the ship and in her axes, which are those the
## player aboard is measured in.
static func _put_down(me: Dictionary) -> Dictionary:
	var at: Array = _in_front(me["pose"], me["person"].get("look_yaw", 0.0))["pos"]
	return {"type": "Order", "value": {"type": "PutDown", "value": Vector3(at[0], at[1], at[2])}}


## The bay whose hatch the eyes are on, or {}. They sit close together, so the one aimed at best wins.
func _bay(model: ShipModel, camera: Transform3D) -> Dictionary:
	var out := {}
	var best := HATCH_AIM
	if fight.get("doing") != null or not fight.has("bays"):
		return out
	var eye := model.global_transform.affine_inverse() * camera
	for b: Dictionary in fight["bays"]:
		if not b["near"] or b["hatch"] == null or b["acts"].is_empty():
			continue
		var h: Dictionary = b["hatch"]
		var n: Vector3 = h["faces"]
		var way := -eye.basis.z
		var far: float = (h["at"] - eye.origin).dot(n) / minf(way.dot(n), -0.05) # where the line of sight meets its plane
		if way.dot(n) > -0.1 or far < 0.0 or far > HATCH_REACH:
			continue
		var off: Vector3 = eye.origin + way * far - h["at"]
		var side := Vector3.UP.cross(n).normalized() if n.y < 0.9 else Vector3.RIGHT
		var half: float = h["wide"] / 2.0
		var aim := maxf(absf(off.dot(side)) / half, absf(off.dot(n.cross(side))) / (half * (0.75 if n.y < 0.9 else 1.0)))
		if aim < best:
			best = aim
			out = b
	return out


## Units on the deck that one person can lift.
func _units() -> Array:
	return fight.get("loose", []).filter(func(u: Dictionary) -> bool: return u["held"] == null and not u["part"]["heavy"]) if fight.get("doing") == null else []


static func _lift(u: Dictionary) -> String:
	return "Pick up the " + String(u["name"]).to_lower()


## The one the eyes are on, or {}: it lies before its own hatch as often as not, where mending is offered as well.
func _unit(model: ShipModel, feet: Vector3, camera: Transform3D) -> Dictionary:
	var out := {}
	var best := UNIT_AIM
	for u: Dictionary in _units():
		var at: Vector3 = model.global_transform * u["at"]
		var aim := (at + model.global_basis.y * 0.15 - camera.origin).normalized().dot(-camera.basis.z)
		if at.distance_to(feet) < UNIT_REACH and aim > best:
			best = aim
			out = {"text": _lift(u), "order": u["order"]}
	return out


## What can be done at the bay looked at: the likeliest on `use`, the next on a second button.
func _bay_prompts(bay: Dictionary) -> Array:
	if bay.is_empty():
		return []
	use = bay["acts"][0]
	var out := [{"action": "use", "text": use["text"]}]
	if bay["acts"].size() > 1:
		other = bay["acts"][1]
		out.append({"action": "bay_other", "text": other["text"]})
	return out


static func _facing(to: Vector3, ahead: Vector3) -> float:
	return 1.0 if to.length() < 0.4 or ahead.length() < 0.1 else to.normalized().dot(ahead.normalized())


## The line of the list in a taxi that the eyes are nearest to, or {} anywhere else.
func _taxi(camera: Transform3D) -> Dictionary:
	var out := {}
	var best := TAXI_AIM
	for t: Dictionary in Game.taxi_list():
		var aim := camera.origin.direction_to(t["at"]).dot(-camera.basis.z)
		if aim > best:
			best = aim
			out = {"text": "Fly to %s, %d credits" % [t["name"], t["fare"]], "action": _interact(_vantry(), t["point"]),
				"why": {"Busy": "Another taxi is in the way there. Try again in a moment."}}
	return out


func _vantry() -> int:
	for id: int in entities.places:
		if entities.places[id].get("place") == "vantry":
			return id
	return -1


## The drawer the eyes are on, or {}. Doors, seats and crates come first.
func _drawer(model: ShipModel, camera: Transform3D) -> Dictionary:
	var out := {}
	var best := DRAWER_AIM
	for m: Dictionary in model.data.motions:
		if not String(m["group"]).begins_with("drawer_"):
			continue
		var front := model.find_child(m["part"], true, false) as Node3D
		var to := front.global_position - camera.origin
		var aim := to.normalized().dot(-camera.basis.z)
		if to.length() < DRAWER_REACH and aim > best:
			best = aim
			out = {"drawer": StringName(m["group"]), "text": "Shut the drawer" if model.group_value(m["group"]) > 0.5 else "Open the drawer"}
	return out


func _things(ship: int, feet: Vector3, hands_free: bool) -> Array:
	var out := []
	# A base offers its doors and desks as a place does.
	for id: int in entities.places.keys() + entities.bases.keys():
		var place: Node3D = entities.places.get(id, entities.bases.get(id))
		for p: Dictionary in place.points():
			var words := _point_words(p, place)
			if words == "":
				continue
			var at: Array = p["at"]
			var t := {"at": place.global_transform * Vector3(at[0], at[1], at[2]), "reach": p["radius"], "text": words, "later": LATER if words.begins_with("Shut") else 0.0}
			if words in ["Open the door", "Open the gate"] and p.get("moves", false):
				var leaf: Array = p["origin"]
				t["door"] = place.global_transform * Vector3(leaf[0], leaf[1], leaf[2])
			if p["name"].begins_with("term_jobs"):
				t["screen"] = "jobs"
			elif p["name"] == "term_outfitter":
				t["screen"] = "outfitter"
				t["counter"] = {"target": id, "point": p["name"]}
			elif p["name"] == "term_wardrobe": # with fighting on, `more` offers the suit locker here, and the last of two wins
				t["screen"] = "clothes"
			elif p["name"].begins_with("term_ships"):
				t["screen"] = "yard"
			elif p["name"] == "term_map":
				t["screen"] = "map"
			elif p["name"] in ["term_base", "term_bench"]:
				t["screen"] = p["name"].trim_prefix("term_")
			elif p["name"] == "term_ship":
				t["screen"] = "ships"
				t["pump"] = _interact(id, p["name"])
			elif p["kind"] == "terminal" and p.get("moves", false): # a switch or a lever, not a desk
				t["action"] = _interact(id, p["name"])
				if p["name"] == "term_start":
					t["why"] = {"NotAllowed": "It will not turn over. Three switches on the cable along the wall feed it, and one is still off."}
			elif p["name"].begins_with("term_call"):
				t["screen"] = "ships" # a desk in a hall, with no ship beside it to fuel
			elif p["name"].begins_with(TAXI_POST):
				t["action"] = _interact(id, p["name"])
				t["why"] = {"Busy": "Every taxi is in use. Try again in a minute, or take the tram."}
			elif p["name"] == "term_repair":
				t["action"] = _interact(id, p["name"])
				t["why"] = {"TooFar": "Your ship has to stand on the pad here.", "Gone": "Your ship needs no repairs.", "Busy": "They are working on your ship already.", "NotAllowed": "You cannot pay for this repair."}
			elif p["kind"] == "terminal" and not _is_pump(p["name"]) and not NOTICES.has(p["name"]) and not _of_vault(p, place) and not FREIGHT.has(p["name"]):
				t["screen"] = "trade"
			else:
				t["action"] = _interact(id, p["name"])
				if p["name"] == "door_dock":
					t["why"] = {"NotAllowed": "No ship is docked at this door."}
				elif p["name"].begins_with("door_old_"):
					t["why"] = {"NotAllowed": "There is no power to this door. The old generator stands in the wing marked WORKS."}
				elif _is_pump(p["name"]):
					t["why"] = {"TooFar": "Your ship has to stand near the pump."}
			out.append(t)
	for id: int in entities.ships:
		var model: ShipModel = entities.ships[id]
		if model.global_position.distance_to(feet) > model.data.length:
			continue
		for d: Dictionary in model.data.doors:
			if ship != id and not "outside" in d["joins"]:
				continue
			if _cut(id, d["name"]) >= 1.0:
				continue # it will not shut again
			var words := _door_words(id, d)
			var act := _interact(id, d["name"])
			var shut := {"NotAllowed": "Not here. Land, leave the air or push off from the station first."}
			if ship != id and entities.prizes.get(id, {}).get("locked", false) and entities.ships[id].group_value(d["group"]) < 0.5:
				words = _cut_words(id, d["name"])
			for at: Vector3 in [d["pos"]] + (d.get("buttons", []) if ship != id else []):
				out.append({"at": model.global_transform * at, "reach": DOOR_REACH if at == d["pos"] else BUTTON_REACH, "text": words, "action": act, "why": shut})
			# From the foot of the ramp too, unless there is a button near it.
			if ship != id:
				for e: Dictionary in model.data.raw["entries"]:
					if e.get("group") == d["group"] and not d.get("buttons", []).any(func(b: Vector3) -> bool: return b.distance_to(e["pos"]) < 5.0):
						out.append({"at": model.global_transform * e["pos"], "reach": FOOT_REACH, "text": words, "action": act, "why": shut})
		if hands_free:
			for l: Dictionary in model.data.raw["ladders"]:
				for end: String in ["foot", "top"]:
					out.append({"at": model.global_transform * l[end], "reach": LADDER_REACH, "text": "Climb the ladder", "action": _interact(id, l["name"])})
		if ship != id or not hands_free:
			continue
		for t: Dictionary in model.data.raw.get("terms", []):
			if t["name"] == "term_fuses" and not fight.is_empty():
				var panel := {"at": model.global_transform * t["pos"], "reach": 1.8, "text": "Work the fuse panel", "screen": "systems"}
				if fight["role"] != "Engineer": # using it again would let go of it
					panel["action"] = _interact(id, t["name"])
				out.append(panel)
			elif t.get("use") == "map":
				out.append({"at": model.global_transform * t["pos"], "reach": t["reach"], "text": "Look at the map", "screen": "map"})
		for s: Dictionary in model.data.seats:
			var words := "Take the pilot's seat" if s["role"] == "pilot" else "Sit down"
			out.append({"at": model.global_transform * s["pos"], "reach": SEAT_REACH, "text": words, "action": _interact(id, s["name"]),
				"why": {"NotAllowed": "Her crew still hold her." if entities.prizes.get(id, {}).get("locked", false) else "This is somebody else's ship."}})
		for r: Dictionary in fight.get("repairs", []):
			if r["near"] and fight.get("doing") == null:
				# Level with the feet: how high a part hangs does not make it further than a door.
				var at: Vector3 = model.global_transform * r["at"]
				var up := model.global_basis.y.normalized()
				out.append({"at": at - up * (at - feet).dot(up), "reach": r["reach"] + 0.5, "text": r["text"], "order": r["order"]})
		for u: Dictionary in _units():
			out.append({"at": model.global_transform * u["at"], "reach": UNIT_REACH, "text": _lift(u), "order": u["order"]})
	if hands_free:
		_rovers(feet, out)
		for offer: Callable in more:
			out.append_array(offer.call(feet))
		for id: int in entities.crates:
			if entities.crates[id] is CargoCrate and entities.crates[id].edge >= CargoCrate.FREIGHT_EDGE:
				continue # a tonne; dock hands shift those
			out.append({"at": entities.nodes[id].global_position, "reach": CRATE_REACH, "text": "Pick up the crate", "action": {"type": "PickUp", "item": id}})
	if ship < 0:
		for m: Dictionary in _marks:
			if m.get("act", "") == "Look":
				var words: String = m["text"]
				out.append({"at": m["position"], "reach": m["radius"], "text": words if words.length() <= LONGEST else "Look closer", "action": _story("Look"), "first": STORY_FIRST, "up": m["up"]})
		if scene != null:
			for p: Dictionary in scene.people():
				out.append({"at": p["at"], "reach": TALK_REACH, "later": LATER if p.has("resident") else -AWAITED_FIRST if p.get("awaited", false) else 0.0, "text": "Talk to " + p["name"], "action": {"type": "Greet", "value": int(p["resident"])} if p.has("resident") else _story({"type": "Talk", "who": p["who"]})})
	if _trade:
		for id: int in entities.people:
			if id != _me and entities.players.has(id):
				out.append({"at": entities.people[id].global_position, "reach": TRADE_REACH, "text": "Trade with them", "action": {"type": "Deal", "value": {"type": "Swap", "with": id}}})
	return out


## The seats of rovers, and a hand for one that lies on its side.
func _rovers(feet: Vector3, out: Array) -> void:
	for id: int in entities.rovers:
		var rover: RoverModel = entities.rovers[id]
		if rover.global_position.distance_to(feet) > 4.0:
			continue
		if Game.rover_over(id):
			out.append({"at": rover.global_position, "reach": OVER_REACH, "text": "Put it back on its wheels", "action": _interact(id, "right")})
			continue
		for s: Dictionary in rover.shape["seats"]:
			if entities.riders.values().any(func(r: Array) -> bool: return r[0] == id and r[1] == s["name"]):
				continue
			var at: Array = s["pos"]
			out.append({"at": rover.global_transform * Vector3(at[0], s["floor"], at[2]), "reach": ROVER_REACH, "text": "Drive" if s["name"] == "seat_driver" else "Sit beside the driver",
				"action": _interact(id, s["name"]), "why": {"NotAllowed": "This is somebody else's rover.", "Busy": "Somebody sits there."}})


## Empty for things that do nothing yet, such as benches: offering them would only be refused.
func _point_words(p: Dictionary, place: Node3D) -> String:
	# What an old power box or generator drives stays on, and the doors it opens stay open: crates/tl-server/src/old_power.rs.
	if p.get("moves", false) and _is_old(p["name"]) and place.point_open(p["name"]) > 0.5:
		return ""
	match p["kind"]:
		"door":
			return "Shut the door" if place.point_open(p["name"]) > 0.5 else "Open the door"
		"bay" when p.get("moves", false):
			return "Shut the gate" if place.point_open(p["name"]) > 0.5 else "Open the gate"
		"lift":
			# A car in a hangar goes to the hall, and one in a hall to your own hangar.
			if p["name"] == "ride_ring":
				return "Go up to the hall"
			return "Go to your hangar" if p["name"].begins_with("ride_") else "Use the lift"
		"terminal" when p.get("moves", false) and p["name"] == "term_start":
			return "Start the old generator"
		"terminal" when p.get("moves", false) and p["name"].begins_with("term_power_"):
			return "Throw the old switch"
		"terminal" when p["name"].begins_with(TAXI_POST):
			var due: int = Game.taxi_due(int(p["name"]))
			return "" if due == 0 else "Call a taxi" if due < 0 else "A taxi lands in %d s" % due
		"terminal" when p["name"].begins_with("term_jobs"):
			return "Look at the job board"
		"terminal" when p["name"] == "term_ship":
			return "See to your ships"
		"terminal" when p["name"].begins_with("term_call"):
			return "Ship desk"
		"terminal" when _trade and p["name"].begins_with("term_ships"):
			return "Look at ships for sale"
		"terminal" when NOTICES.has(p["name"]):
			return NOTICES[p["name"]]
		"terminal" when FREIGHT.has(p["name"]):
			return FREIGHT[p["name"]]
		"terminal" when _of_vault(p, place):
			return VAULT[p["name"]]
		"terminal" when p["name"] == "term_map":
			return "Look at the map"
		"terminal" when _is_pump(p["name"]):
			return "Fill the ship's tank, up to 200 credits"
		"terminal" when p["name"] == "term_repair":
			var price: Variant = workshop.get("price")
			return "Repair your ship for " + UiWords.credits(int(price)) if price != null and price > 0 and workshop["left"] == null else "Repair your ship"
		"terminal" when p["name"] == "term_outfitter" and place.get("place") in OUTFITTERS:
			return "Look at the clothes"
		"terminal" when p["name"] == "term_wardrobe":
			return "Open the wardrobe"
		"terminal" when p["name"] == "term_base":
			return "See to the base"
		"terminal" when p["name"] == "term_bench":
			return "Use the workbench"
		"terminal" when _trade and place.get("place") in TRADES and (p["name"].begins_with("term_shop") or p["name"].begins_with("term_port")):
			return "Buy and sell"
	return ""


static func _of_vault(p: Dictionary, place: Node3D) -> bool:
	return VAULT.has(p["name"]) and place.get("place") == "false_bottom"


static func _is_old(point: String) -> bool:
	return point == "term_start" or point.begins_with("term_power_") or point.begins_with("door_old_")


static func _story(ask: Variant) -> Dictionary:
	return {"type": "Story", "value": ask}


static func _interact(target: int, point: String) -> Dictionary:
	return {"type": "Interact", "target": target, "point": point}


## Whether they hold a crate: a unit out of a ship's bay is carried too, but it is no cargo.
static func has_crate(me: Dictionary) -> bool:
	return _carried(me) >= 0 and me.get("combat", {}).get("carried") == null


## Out in space with a pirate net in their arms.
func _spreads(me: Dictionary, ship: int) -> bool:
	return ship < 0 and me["person"].get("stance", "") == "Float" and entities.goods.get(_carried(me), "") == CombatNets.GOOD


static func _carried(me: Dictionary) -> int:
	var body: Variant = me.get("person")
	return body["carrying"] if body is Dictionary and body.get("carrying") != null else -1


## Where they look, `turn` from where the body faces: someone who stands still turns the head a long way
## before the feet follow, and a crate has to land on the square they are looking at.
static func _in_front(pose: Dictionary, turn: float) -> Dictionary:
	var p: Array = pose["pos"]
	var r: Array = pose["rot"]
	var to := Quaternion(r[0], r[1], r[2], r[3]) * Quaternion(Vector3.UP, turn)
	var ahead := to * Vector3(0, 0, -PUT_DOWN)
	return {"frame": pose["frame"], "pos": [p[0] + ahead.x, p[1] + ahead.y, p[2] + ahead.z], "rot": [to.x, to.y, to.z, to.w]}


func _wrecked(me: Dictionary) -> bool:
	return me.get("ship", {}).get("hull", 1.0) <= 0.0


## The rover within reach with nothing on its bed yet, or -1.
func _bed_near(feet: Vector3) -> int:
	for id: int in entities.rovers:
		var bed: Vector3 = entities.rovers[id].global_transform * entities.rovers[id].bed()
		if bed.distance_to(feet) < BED_REACH and not id in entities.loads.values():
			return id
	return -1


## The same names as `is_pump` in crates/tl-server/src/rescue.rs.
static func _is_pump(point: String) -> bool:
	return point.begins_with("term_fuel") or point == "term_ship"


## How far somebody has cut through a door, 0 to 1.
func _cut(ship: int, door: String) -> float:
	return entities.locks.get("%d/cut_%s" % [ship, door], [0.0, 0.0])[0]


func _cut_words(ship: int, door: String) -> String:
	var cut: Array = entities.locks.get("%d/cut_%s" % [ship, door], [0.0, -100.0])
	if Time.get_ticks_msec() / 1000.0 - cut[1] < CUT_SECONDS:
		return "Cutting. Stay by the door, %d%%" % roundi(cut[0] * 100.0)
	return "Locked. Cut through the door" if cut[0] <= 0.0 else "Go on cutting, %d%% through" % roundi(cut[0] * 100.0)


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
		var air := roundi(_air(ship, room) * 100.0)
		if "outside" in door["joins"]:
			return "Open it now. The air is still at %d%% and will rush out" % air
		return "Stop. The door opens when the pressure matches, air now %d%%" % air
	var warned: Array = entities.locks.get(key % [ship, "warn"], [0.0, -100.0])
	if Time.get_ticks_msec() / 1000.0 - warned[1] < WARN_SECONDS:
		if warned[0] > 1.5: # in a long burn
			return "Press again to open. Step out and the ship leaves you behind"
		if not "outside" in door["joins"]:
			return "Press again to open. There is a leak behind it, and the air in here will go too"
		return "Press again to let all the air out and open the door to space"
	return ("Shut" if entities.ships[ship].door_open(door["group"]) > 0.5 else "Open") + " the door"
