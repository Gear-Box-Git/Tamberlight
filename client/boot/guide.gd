class_name Guide
extends RefCounted
## Where to walk next for the job in hand, as a marker for the HUD. Flying, the map and tower lead the way.

const CLINIC := Vector3(71.6, 1.2, 4.95) ## drop_clinic in vantry.ron
const CHEST := Vector3(0, 1.2, 0)


## One marker, `{"name", "position", "distance"}`, or none.
static func markers(state: UiState, entities: Node, feet: Vector3, ship: int, carrying: bool) -> Array:
	if state.context != "foot":
		return []
	# Out in a suit, the way back comes first.
	var to := _door(entities, feet) if state.person.get("stance", "") == "Float" else _next(state, entities, feet, ship, carrying)
	if to.is_empty():
		return []
	to["distance"] = feet.distance_to(to["position"])
	return [to]


static func _next(state: UiState, entities: Node, feet: Vector3, ship: int, carrying: bool) -> Dictionary:
	if state.jobs.is_empty():
		return _board(entities, feet) if state.offers.any(func(o: Dictionary) -> bool: return o.get("guide", false)) else {}
	var job: Dictionary = state.jobs[0]
	match job.get("goal", ""):
		"Load":
			return _door(entities, feet) if carrying else _crate(entities, feet, job, false)
		"Sit":
			return _seat(entities, ship) if ship >= 0 else _door(entities, feet)
		"Deliver":
			if carrying:
				return _clinic(entities, feet)
			var crate := _crate(entities, feet, job, true)
			return crate if not crate.is_empty() else _clinic(entities, feet)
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


static func _clinic(entities: Node, feet: Vector3) -> Dictionary:
	var best := {}
	for place: Place in entities.places.values():
		if place.place == "vantry":
			best = _nearer(best, "Clinic", place.global_transform * CLINIC, feet)
	return best


static func _nearer(best: Dictionary, name: String, at: Vector3, feet: Vector3) -> Dictionary:
	return best if not best.is_empty() and feet.distance_to(best["position"]) <= feet.distance_to(at) else {"name": name, "position": at}
