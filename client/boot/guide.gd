class_name Guide
extends RefCounted
## Where to walk next for the job in hand, as a marker for the HUD. Flying, the map and tower lead the way.

## Where crates are handed over: the middle of each `drop` in data/jobs/spots.ron, or a clear part of its area.
const DROPS := {
	"corrin.hangar": ["corrin_hangar", "Hangar floor", Vector3(18.4, 1.2, 3.2)],
	"corrin.freight": ["corrin_hangar", "Freight lift", Vector3(25.7, 1.2, 3.25)],
	"vantry.pad": ["vantry", "Landing pad", Vector3(18.0, 1.2, 8.0)],
	"vantry.clinic": ["vantry", "Clinic", Vector3(71.6, 1.2, 4.95)],
	"ostrell_picket.dock": ["ostrell_picket", "Customs hall", Vector3(0.0, 1.2, -4.0)],
}
## Where goods for sale can lie at Vantry, as in data/jobs/spots.ron, and how far each reaches from its middle.
const PADS: Array[String] = ["pad_1", "pad_2", "pad_3"]
const PAD := 21.0
## A crate that cannot be seen from this near is not there any more.
const NOT_THERE := 3.0
const CHEST := Vector3(0, 1.2, 0)


## At most one marker of our own, `{"name", "position", "distance"}`, and then `leads`: the way to the
## points of a job, which come with the state.
static func markers(state: UiState, entities: Node, feet: Vector3, ship: int, carrying: bool, leads := []) -> Array:
	if state.context != "foot":
		return []
	# Out in a suit, the way back comes first.
	var to := _door(entities, feet) if state.person.get("stance", "") == "Float" else _next(state, entities, feet, ship, carrying)
	if to.is_empty():
		return leads
	to["distance"] = feet.distance_to(to["position"])
	return [to] + leads


static func _next(state: UiState, entities: Node, feet: Vector3, ship: int, carrying: bool) -> Dictionary:
	if state.jobs.is_empty():
		return _board(entities, feet) if state.offers.any(func(o: Dictionary) -> bool: return o.get("guide", false)) else {}
	var job: Dictionary = state.jobs[0]
	# Tonnes are loaded and unloaded by the dock hands, who are asked at a job board.
	var by_hand: bool = not str(job.get("good", "")).ends_with("_tonne")
	# At the wrong port there is nothing to do but go back aboard.
	if job.get("goal", "") == "Deliver" and _drop(entities, feet, job).is_empty():
		return _door(entities, feet) if ship < 0 else _seat(entities, ship)
	match job.get("goal", ""):
		"Shop":
			return _goods(entities, feet, job, carrying)
		"Load", "Deliver" when not by_hand:
			return _board(entities, feet)
		"Seam":
			return _seam(entities, feet)
		"Load":
			return _door(entities, feet) if carrying else _crate(entities, feet, job, false)
		"Sit":
			return _seat(entities, ship) if ship >= 0 else _door(entities, feet)
		"Deliver":
			if carrying:
				return _drop(entities, feet, job)
			var crate := _crate(entities, feet, job, true)
			return crate if not crate.is_empty() else _drop(entities, feet, job)
	return {}


static func _board(entities: Node, feet: Vector3) -> Dictionary:
	var best := {}
	for place: Place in entities.places.values():
		for p: Dictionary in place.points():
			if p["name"].begins_with("term_jobs"):
				best = _nearer(best, "Job board", place.global_transform * (Vector3(p["at"][0], p["at"][1], p["at"][2]) + CHEST), feet)
	return best


## The nearest crate of the job's goods. Loading, those already aboard are done with.
static func _crate(entities: Node, feet: Vector3, job: Dictionary, aboard: bool) -> Dictionary:
	var best := {}
	for id: int in entities.crates:
		if entities.goods.get(id) == job.get("good") and (Game.ship_of(id) >= 0) == aboard:
			best = _nearer(best, job.get("cargo", "Crate"), entities.nodes[id].global_position + Vector3(0, 0.6, 0), feet)
	return best


static func _door(entities: Node, feet: Vector3) -> Dictionary:
	var best := {}
	for ship: ShipModel in entities.ships.values():
		for d: Dictionary in ship.data.doors:
			if d["name"] == "door_cargo":
				best = _nearer(best, "Your ship", ship.global_transform * (d["pos"] + CHEST), feet)
	return best


static func _seat(entities: Node, ship: int) -> Dictionary:
	var model: ShipModel = entities.ships.get(ship)
	return {"name": "Pilot's seat", "position": model.global_transform * model.data.seat("pilot")["pos"]} if model else {}


static func _drop(entities: Node, feet: Vector3, job: Dictionary) -> Dictionary:
	var best := {}
	var to: Array = DROPS.get(job.get("to", ""), [])
	for place: Place in entities.places.values():
		if not to.is_empty() and place.place == to[0]:
			best = _nearer(best, to[1], place.global_transform * to[2], feet)
	return best


## To the shop, by way of what has to be sold or melted there: crates on a landing pad count, and those in a
## ship, but not those lying where they were dug.
static func _goods(entities: Node, feet: Vector3, job: Dictionary, carrying: bool) -> Dictionary:
	var wants: Variant = job.get("wants")
	if wants == null or wants[0] == "Buy":
		return _board(entities, feet)
	if carrying:
		return _drop(entities, feet, {"to": "vantry.pad"})
	var best := {}
	for id: int in entities.crates:
		if entities.goods.get(id) == wants[1] and Game.ship_of(id) < 0 and not _on_a_pad(entities, entities.nodes[id].global_position):
			best = _nearer(best, "Crate to bring to the pad", entities.nodes[id].global_position + Vector3(0, 0.6, 0), feet)
	for id: int in entities.unseen.keys():
		var last: Array = entities.unseen[id]
		if last[0] != wants[1] or not last[1] in entities.places.values():
			continue
		var at: Vector3 = last[1].global_transform * last[2]
		if at.distance_to(feet) < NOT_THERE: # near enough to see that it has gone
			entities.unseen.erase(id)
		elif not _on_a_pad(entities, at):
			best = _nearer(best, "Crate to bring to the pad", at + Vector3(0, 0.6, 0), feet)
	return best if not best.is_empty() else _board(entities, feet)


static func _on_a_pad(entities: Node, at: Vector3) -> bool:
	for place: Place in entities.places.values():
		var here := place.global_transform.affine_inverse() * at
		for p: Dictionary in place.data.get("spawns", []):
			if p["name"] in PADS and absf(here.x - p["at"][0]) < PAD and absf(here.z - p["at"][2]) < PAD:
				return true
	return false


static func _seam(entities: Node, feet: Vector3) -> Dictionary:
	var best := {}
	for s: SeamRock in entities.seams.values():
		if not s.state["gone"]:
			best = _nearer(best, "Seam", s.global_position, feet)
	return best


static func _nearer(best: Dictionary, name: String, at: Vector3, feet: Vector3) -> Dictionary:
	return best if not best.is_empty() and feet.distance_to(best["position"]) <= feet.distance_to(at) else {"name": name, "position": at}
