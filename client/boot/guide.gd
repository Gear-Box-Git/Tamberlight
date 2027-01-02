class_name Guide
extends RefCounted
## Where to walk next for the job in hand, as a marker for the HUD. Flying, the map and tower lead the way.

## Where crates are handed over: the middle of each `drop` in data/jobs/spots.ron, or a clear part of its area.
const DROPS := {
	"corrin.hangar": [["corrin_hangar", "Hangar floor", Vector3(18.4, 1.2, 3.2)], ["bay_small", "Hangar floor", Vector3(-9.0, 1.2, 13.8)],
		["bay_large", "Hangar floor", Vector3(-20.0, 1.2, 108.5)]],
	"corrin.freight": [["corrin_hangar", "Freight lift", Vector3(25.7, 1.2, 3.25)], ["bay_small", "Freight floor", Vector3(-9.0, 1.2, 13.8)],
		["bay_large", "Freight floor", Vector3(-20.0, 1.2, 108.5)]],
	"vantry.pad": [["vantry", "Landing pad", Vector3(18.0, 1.2, 8.0)], ["pit_small", "Hangar floor", Vector3(-8.0, 1.2, 14.0)],
		["pit_medium", "Hangar floor", Vector3(-12.0, 1.2, 30.0)]],
	"vantry.clinic": [["vantry", "Clinic", Vector3(71.6, 1.2, 4.95)]],
	"sill_camp.strip": [["sill_camp", "Freight square", Vector3(30.5, 1.2, -4.9)]],
	"sill_camp.clinic": [["sill_camp", "Clinic", Vector3(-29.4, 1.2, -16.0)]],
	"sill_camp.the_thaw": [["sill_camp", "The Thaw", Vector3(9.4, 1.2, -25.2)]],
	"sill_camp.bunks": [["sill_camp", "Bunks", Vector3(-31.6, 1.2, -30.0)]],
	"sill_camp.weather_post": [["sill_camp", "Weather post", Vector3(34.4, 1.2, -18.2)]],
	"corrin_yards.hall": [["corrin_yards", "Ship hall", Vector3(-1.0, 1.5, 35.8)], ["pit_small", "Hangar floor", Vector3(-8.0, 1.2, 14.0)],
		["pit_medium", "Hangar floor", Vector3(-12.0, 1.2, 30.0)]],
	"corrin_yards.freight": [["corrin_yards", "Freight floor", Vector3(0.0, 1.2, 46.0)], ["pit_small", "Hangar floor", Vector3(-8.0, 1.2, 14.0)],
		["pit_medium", "Hangar floor", Vector3(-12.0, 1.2, 30.0)]],
	"corrin_yards.harrow_yard": [["corrin_yards", "The yard", Vector3(0.0, 1.2, -52.0)]],
	"corrin_yards.harrow_office": [["corrin_yards", "Harrow's office", Vector3(31.9, 1.5, -19.7)]],
	"corrin_yards.committee_room": [["corrin_yards", "Committee room", Vector3(-35.6, 1.5, -21.7)]],
	"corrin_yards.bunkhouses": [["corrin_yards", "Bunkhouses", Vector3(-84.9, 1.5, -19.6)]],
	"corrin_yards.slow_lorry": [["corrin_yards", "Lorry stand", Vector3(-126.9, 1.2, 0.0)]],
	"ostrell_picket.dock": [["ostrell_picket", "Customs hall", Vector3(0.0, 1.2, -4.0)]],
}
## Where riders stand in the lift of a hangar, and in the first of a hall. Nothing else joins the two.
const CAR := "car_ring"
const HALL_CAR := "car_1"
## Where goods for sale can lie at Vantry, as in data/jobs/spots.ron, and how far each reaches from its middle.
const PADS: Array[String] = ["pad_1", "pad_2", "pad_3"]
const PAD := 21.0
## Whoever stands this near the middle of a lift is on it, metres.
const NICHE := 4.0
## A crate that cannot be seen from this near is not there any more.
const NOT_THERE := 3.0
## This near the foot of a ramp, it can be let down or walked up.
const FOOT := 2.0
const CHEST := Vector3(0, 1.2, 0)

## They have been to the foot of the ramp, so the way on is up it.
static var _at_ramp := false


## Something the next step is at, further off than this, is reached by ship.
const FLY := 1500.0
## This near the middle of the square for a job's crates, which is at chest height, one put down lands on the
## square: it goes 0.9 m ahead, and the smallest square is 1.8 m across.
const HERE := 2.0
## This near the button that opens her, it says so.
const NEAR := 7.0
## Your own ship is marked from this far, metres.
const LEFT := 8.0
## A ship in the store of a port is further off than anything can fly, metres. See `SHELF` in the server's store.rs.
const STORED := 5.0e10
## Metres that each metre to another floor counts as.
const STAIR := 8.0


## What the HUD marks on foot: where the next step is, marked `goal`, then `leads`, the way to the points of a
## job or story, which come with the state, then the ship you came in. `me` is `Game.local_state()`.
static func markers(state: UiState, entities: Node, feet: Vector3, ship: int, carrying: bool, leads := [], me := {}) -> Array:
	if not state.in_the_open():
		return []
	# Out in a suit, the way back comes first.
	var out := []
	var to := _door(entities, feet, me) if state.person.get("stance", "") == "Float" else _next(state, entities, feet, ship, carrying, leads, me)
	if ship < 0 and not to.is_empty() and state.person.get("stance", "") != "Float":
		to = _let_in(entities, feet, to, carrying)
	if not to.is_empty() and state.person.get("stance", "") != "Float":
		to = _by_lift(entities, feet, to)
	if not to.is_empty():
		to["distance"] = feet.distance_to(to["position"])
		to["goal"] = true
		to.get_or_add("tone", "good")
		out.append(to)
	out.append_array(leads.filter(func(m: Dictionary) -> bool: return not m.get("landed", false)))
	var mine: Dictionary = me.get("mine", {})
	if _stored(mine):
		var desk := _desk(entities, feet)
		if not desk.is_empty() and not to.get("mine", false):
			out.append(desk.merged({"distance": feet.distance_to(desk["position"]), "tone": "quiet"}))
	elif not mine.is_empty() and mine["id"] != ship and mine["distance"] > LEFT and not to.get("mine", false):
		out.append({"name": "Your ship", "position": mine["position"], "distance": mine["distance"], "tone": "quiet"})
	return out


## What is in another hangar, or in the hall above, is reached by lift, so the lift comes first.
static func _by_lift(entities: Node, feet: Vector3, to: Dictionary) -> Dictionary:
	var here := _hangar(entities, feet)
	var there := _hangar(entities, to["position"])
	if here == there:
		return to
	var best := {}
	for place: Place in entities.places.values():
		if here != null and place != here:
			continue
		for p: Dictionary in place.data.get("spawns", []):
			if p["name"] == CAR and place == here or here == null and p["name"].begins_with("car_") and p["name"] != CAR:
				best = _nearer(best, "Lift", place.global_transform * (Vector3(p["at"][0], p["at"][1], p["at"][2]) + CHEST), feet)
	return to.merged(best, true).merged({"note": ""}, true) if not best.is_empty() else to


## The closed hangar somebody or something is in, if it is one that only a lift goes to. Its lifts stand in niches
## outside its rooms, the one for freight too.
static func _hangar(entities: Node, at: Vector3) -> Place:
	for place: Place in entities.places.values():
		var car: Array = place.data.get("spawns", []).filter(func(p: Dictionary) -> bool: return p["name"] == CAR)
		if car.is_empty():
			continue
		var niches := [Vector3(car[0]["at"][0], car[0]["at"][1], car[0]["at"][2]) + CHEST]
		for to: Array in DROPS["corrin.freight"]:
			if to[0] == place.place:
				niches.append(to[2])
		if place.is_indoors(at) or niches.any(func(n: Vector3) -> bool: return (place.global_transform * n).distance_to(at) < NICHE):
			return place
	return null


static func _stored(mine: Dictionary) -> bool:
	return float(mine.get("distance", 0.0)) > STORED


## Where your ship is called up, while it is in the store below. Nothing where there is no desk.
static func _desk(entities: Node, feet: Vector3) -> Dictionary:
	return _terminal(entities, feet, "term_call", "Ship desk")


static func _next(state: UiState, entities: Node, feet: Vector3, ship: int, carrying: bool, leads: Array, me: Dictionary) -> Dictionary:
	# The story you follow is the mission on the HUD, so its next step comes before a job's.
	var story: Dictionary = me.get("errand", {})
	if not story.is_empty():
		return _aboard(entities, feet, ship, me) if story["aboard"] or _far(leads) else {}
	if state.jobs.is_empty():
		var board := _board(entities, feet) if leads.is_empty() else {}
		return board if board.is_empty() else board.merged({"tone": "", "idle": true})
	# Where a ship has to stand is no place to walk to.
	if _far(leads) or leads.any(func(m: Dictionary) -> bool: return m.get("landed", false)) or not leads.is_empty() and me.get("marks", []).any(func(m: Dictionary) -> bool: return m.get("next", false) and (m["ship"] or m["hold"])):
		return _aboard(entities, feet, ship, me)
	var job: Dictionary = state.jobs[0]
	# Tonnes are loaded and unloaded by the dock hands, who are asked at a job board.
	var by_hand: bool = not str(job.get("good", "")).ends_with("_tonne")
	# At the wrong port there is nothing to do but go back aboard.
	if me.get("job_far", false) or job.get("goal", "") == "Deliver" and _drop(entities, feet, job).is_empty():
		return _aboard(entities, feet, ship, me)
	match job.get("goal", ""):
		"Shop":
			return _goods(entities, feet, job, carrying)
		"Load", "Deliver" when not by_hand:
			return _board(entities, feet)
		"Seam":
			return _seam(entities, feet)
		"Load":
			return _hold(entities, feet, ship, me) if carrying else _crate(entities, feet, job, false)
		"Enter":
			# A hangar is yours while your ship stands in it.
			if not me.get("mine", {}).is_empty():
				return _aboard(entities, feet, ship, me)
			# A moment before we are told where she is, the desk is still the way to her.
			var desk := _desk(entities, feet)
			return desk if not desk.is_empty() else _drop(entities, feet, {"to": job.get("site", "")})
		"Sit", "Clearance", "Leave", "Burn", "Air", "Land":
			return _aboard(entities, feet, ship, me)
		"Deliver":
			if carrying:
				var to := _drop(entities, feet, job)
				return to.merged({"note": "put the crate down here"}) if to["position"].distance_to(feet) < HERE else to
			# Those handed over are gone, so one on the floor was put down in the wrong place.
			var crate := _crate(entities, feet, job, true)
			if crate.is_empty():
				crate = _crate(entities, feet, job, false)
			return crate if not crate.is_empty() else _drop(entities, feet, job)
	return {}


static func _board(entities: Node, feet: Vector3) -> Dictionary:
	return _terminal(entities, feet, "term_jobs", "Job board")


## The nearest terminal of a kind. One on another floor counts as further off, for the way there is by a stair.
static func _terminal(entities: Node, feet: Vector3, point: String, words: String) -> Dictionary:
	var best := {}
	var least := INF
	for place: Place in entities.places.values():
		for p: Dictionary in place.points():
			if p["name"].begins_with(point):
				var at: Vector3 = place.global_transform * (Vector3(p["at"][0], p["at"][1], p["at"][2]) + CHEST)
				var off := at - feet
				var far := off.length() + STAIR * maxf(0.0, absf((off - place.global_basis * CHEST).dot(place.global_basis.y.normalized())) - 2.0)
				if far < least:
					least = far
					best = {"name": words, "position": at}
	return best


## The nearest crate of the job's goods. Loading, those already aboard are done with.
static func _crate(entities: Node, feet: Vector3, job: Dictionary, aboard: bool) -> Dictionary:
	var best := {}
	for id: int in entities.crates:
		if entities.goods.get(id) == job.get("good") and (Game.ship_of(id) >= 0) == aboard:
			best = _nearer(best, job.get("cargo", "Crate"), entities.nodes[id].global_position + Vector3(0, 0.6, 0), feet)
	return best


static func _far(leads: Array) -> bool:
	return not leads.is_empty() and float(leads[0].get("distance", 0.0)) > FLY


## To the pilot's seat of your ship, or of the one you are in.
static func _aboard(entities: Node, feet: Vector3, ship: int, me: Dictionary) -> Dictionary:
	if ship >= 0:
		return _seat(entities, ship)
	var own := _seat(entities, int(me.get("mine", {}).get("id", -1))) if not _stored(me.get("mine", {})) else {}
	return own.merged({"name": "Your ship", "mine": true}, true) if not own.is_empty() else _door(entities, feet, me)


## The way into the hold of your own ship, or of the nearest where that is not known.
static func _door(entities: Node, feet: Vector3, me := {}) -> Dictionary:
	var mine: Dictionary = me.get("mine", {})
	if _stored(mine): # nowhere to walk to until it is called up
		var desk := _desk(entities, feet)
		return desk.merged({"mine": true}) if not desk.is_empty() else desk
	var best := {}
	for id: int in entities.ships:
		var ship: ShipModel = entities.ships[id]
		if not mine.is_empty() and id != mine["id"]:
			continue
		var ways: Array = ship.data.doors.filter(func(d: Dictionary) -> bool: return d["name"] == "door_cargo")
		if ways.is_empty(): # not every ship has a ramp
			ways = ship.data.doors.filter(func(d: Dictionary) -> bool: return "outside" in d["joins"]).slice(0, 1)
		for d: Dictionary in ways:
			best = _nearer(best, "Your ship", ship.global_transform * (d["pos"] + CHEST), feet)
	if best.is_empty() and not mine.is_empty(): # too far to be drawn
		best = {"name": "Your ship", "position": mine["position"]}
	return best.merged({"mine": true}) if not best.is_empty() else best


## With a crate in hand: to the foot of the ramp, however near another door is, then up it to where crates stand.
static func _hold(entities: Node, feet: Vector3, ship: int, me: Dictionary) -> Dictionary:
	var id := ship if ship >= 0 else int(me.get("mine", {}).get("id", -1))
	var model: ShipModel = entities.ships.get(id)
	var door := _door(entities, feet, me)
	var spots: Array = model.data.raw.get("crates", []) if model else []
	if spots.is_empty():
		return door
	var to := {"name": "Your ship's hold", "position": model.global_transform * (spots[0]["pos"] + CHEST), "mine": true}
	var ramp: Array = model.data.doors.filter(func(d: Dictionary) -> bool: return d["name"] == "door_cargo")
	if ship >= 0 or ramp.is_empty():
		return to
	for e: Dictionary in model.data.raw.get("entries", []):
		if e.get("group") == ramp[0]["group"]:
			var off := model.global_transform.affine_inverse() * feet - (e["pos"] as Vector3)
			var away := Vector2(off.x, off.z).length()
			_at_ramp = away < (3.0 * FOOT if _at_ramp else FOOT)
			if off.y < 0.5 and not _at_ramp:
				to["position"] = model.global_transform * (e["pos"] + CHEST)
				to["name"] = "Your ship's ramp"
	return to


## What is aboard a ship that is shut is no use to walk to: first the button that opens her, or the foot of her
## steps where she has none. With a crate in hand that is the cargo ramp's.
static func _let_in(entities: Node, feet: Vector3, to: Dictionary, carrying: bool) -> Dictionary:
	for model: ShipModel in entities.ships.values():
		var at: Vector3 = model.global_transform.affine_inverse() * to["position"]
		var rooms: Array = model.data.raw.get("rooms", [])
		if not rooms.any(func(r: Dictionary) -> bool: return AABB(r["min"], r["max"] - r["min"]).grow(0.3).has_point(at)) \
				and not (to.get("mine", false) and model.data.box.grow(8.0).has_point(at)):
			continue
		var ways: Array = model.data.doors.filter(func(d: Dictionary) -> bool: return "outside" in d["joins"] and _foot(model, d) != null)
		if ways.any(func(d: Dictionary) -> bool: return model.door_open(d["group"]) > 0.5 and (not carrying or d["name"] == "door_cargo" or ways.size() == 1)):
			return to
		if carrying and ways.any(func(d: Dictionary) -> bool: return d["name"] == "door_cargo"):
			ways = ways.filter(func(d: Dictionary) -> bool: return d["name"] == "door_cargo")
		var best := {}
		for d: Dictionary in ways:
			var buttons: Array = d.get("buttons", [])
			best = _nearer(best, "Your ship", model.global_transform * (buttons[0] if not buttons.is_empty() else _foot(model, d) + CHEST), feet)
		if best.is_empty():
			return to
		best["mine"] = true
		return best if best["position"].distance_to(feet) > NEAR else best.merged({"note": "open the ramp here" if ways[0]["name"] == "door_cargo" and ways.size() == 1 else "open the door here"})
	return to


## Where people on the ground come to a door, or null for one that nobody can walk up to.
static func _foot(model: ShipModel, door: Dictionary) -> Variant:
	for e: Dictionary in model.data.raw.get("entries", []):
		if e.get("group") == door["group"]:
			return e["pos"]
	return null


static func _seat(entities: Node, ship: int) -> Dictionary:
	var model: ShipModel = entities.ships.get(ship)
	return {"name": "Pilot's seat", "position": model.global_transform * model.data.seat("pilot")["pos"]} if model else {}


static func _drop(entities: Node, feet: Vector3, job: Dictionary) -> Dictionary:
	var best := {}
	var here := _hangar(entities, feet)
	for to: Array in DROPS.get(job.get("to", ""), []):
		for place: Place in entities.places.values():
			if place.place == to[0]:
				if place == here: # the one you are in, and not one through the wall
					return {"name": to[1], "position": place.global_transform * to[2]}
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
