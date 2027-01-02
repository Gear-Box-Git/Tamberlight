class_name DoorSound
extends SoundPart
## Doors, ramps, airlocks and lifts of places and ships, heard where they are.
## Big ones hum for as long as the drawn door moves and then land; small ones are one recording each way.

const SETTLE := 1.0  ## How long after something appears its doors are only being told, not moved. As in entities.gd.
const REACH := 2.6  ## From someone's chest to the button they press.
const CHEST := Vector3(0, 1.1, 0)
const INNER := -14.0  ## A door in the rooms of a ship you are not in.
const FAR := 400.0

const GREAT := {"loop": "door/hangar_loop", "end": "door/hangar_end"}
const RAMP := {"loop": "door/ramp_loop", "end": "door/ramp_end"}
const LIFT := {"loop": "lift/loop", "end": "lift/stop"}
const SHIP := {"open": "door/ship_open", "shut": "door/ship_close"}
const PLAIN := {"open": "door/shop", "shut": "door/shop"}
const LEVER := {"open": "use/lever", "shut": "use/lever"}  ## Switches on a wall, as in First Landing.


class Move:
	extends RefCounted
	var anchor: Node3D
	var layer: LoopLayer
	var kind: Dictionary
	var now: Callable  ## How open the drawn door is.
	var goal := 0.0
	var loss: Callable
	var db := 0.0
	var pitch := 1.0
	var done := false


var _moves: Dictionary[String, Move] = {}
var _seen: Dictionary[int, float] = {}  # seconds since each place and ship appeared
var _rooms: PlaceSound


func forget() -> void:
	for key: String in _moves.keys():
		_drop(key)
	_seen.clear()


func on_event(e: Dictionary) -> void:
	if e.get("type") != "PointChanged" or director.stage == null:
		return
	var id := int(e["target"])
	if _seen.get(id, 0.0) < SETTLE:
		return
	if ":" in e["point"]: # a button of a lift
		if e["open"] > 0.5 and director.stage.places.has(id):
			_lift_button(director.stage.places[id], e["point"])
	elif director.stage.places.has(id):
		_place_door(id, director.stage.places[id], e["point"], e["open"])
	elif _bases().has(id):
		var site: Node3D = _bases()[id]
		for p: Dictionary in site.points():
			if p.name == e["point"] and site.point_open(p.name) != float(e["open"]):
				var at := site.to_global(Place._v(p.at) + CHEST)
				_press([at], false, _hall().loss_to(at))
				_play("door/shop", at, _hall().loss_to(at))
	elif director.stage.ships.has(id):
		_ship_door(id, director.stage.ships[id], e["point"], e["open"])


func hear(dt: float, me: Dictionary) -> void:
	if director.stage == null or not me.has("id"):
		return
	_count(dt)
	for key: String in _moves.keys():
		var m := _moves[key]
		if not is_instance_valid(m.anchor):
			_moves.erase(key)
			continue
		var loss: float = m.db + m.loss.call()
		if not m.done and absf(m.now.call() - m.goal) < 0.002:
			m.done = true
			_play(m.kind["end"], m.anchor.global_position, loss)
		if m.done:
			m.layer.to(0.0, dt, m.pitch)
			if m.layer.level <= 0.0:
				_drop(key)
		else:
			m.layer.to(db_to_linear(loss) if loss > PlaceSound.SILENT else 0.0, dt, m.pitch)


## Bases that players have built, whose doors are all small sliding ones.
func _bases() -> Dictionary:
	var all: Variant = director.stage.get("bases")
	return all if all is Dictionary else {}


## A long frame counts as a short one, or a slow join would pass for a second.
func _count(dt: float) -> void:
	var stage := director.stage
	for id: int in _seen.keys():
		if not stage.places.has(id) and not stage.ships.has(id) and not _bases().has(id):
			_seen.erase(id)
	for all: Dictionary in [stage.places, stage.ships, _bases()]:
		for id: int in all:
			_seen[id] = _seen.get(id, 0.0) + minf(dt, 0.1)


func _place_door(id: int, place: Place, point: String, goal: float) -> void:
	var p := {}
	for q: Dictionary in place.points():
		if q.name == point and q.moves:
			p = q
	if p.is_empty():
		return
	# Leaves with one button are one door, as they are to the server.
	var leaves: Array = place.points().filter(func(q: Dictionary) -> bool: return q.moves and q.kind == p.kind and q.at == p.at)
	var key := "%d %s" % [id, leaves[0].name]
	if _turned(key, goal) or place.point_open(point) == goal:
		return
	var mid := Vector3.ZERO
	for q: Dictionary in leaves:
		var leaf: MeshInstance3D = place.get_node(NodePath(q.name))
		mid += leaf.transform * leaf.get_aabb().get_center() / leaves.size()
	var kind := PLAIN
	if p.kind == "lift":
		kind = LIFT
	elif p.kind == "terminal":
		kind = LEVER
	elif p.kind == "bay" or p.seconds >= 6.0:
		kind = GREAT
	elif p.seconds >= 2.0:
		kind = RAMP
	elif "lock" in point:
		kind = SHIP
	var buttons: Array[Vector3] = [place.to_global(Place._v(p.at) + CHEST)]
	if p.has("panels"):
		buttons.clear() # they have their own event
	elif p.kind == "lift":
		buttons.append(place.to_global(mid + CHEST))
	var loss := func() -> float: return _hall().loss_to(place.to_global(mid), point)
	_press(buttons, kind == GREAT, loss.call())
	# One leaf, or a lift with you on it, carries its own sound along.
	var parent: Node3D = place.get_node(NodePath(p.name)) if leaves.size() == 1 else place
	_begin(key, kind, parent, place.to_global(mid), goal, place.point_open.bind(point), loss)


## The click of a lift's button as it lights up, and of the ones like it at other floors.
func _lift_button(place: Place, point: String) -> void:
	for p: Dictionary in place.points():
		if p.name != point.get_slice(":", 0):
			continue
		var at: Array[Vector3] = []
		for q: Dictionary in p.get("panels", []):
			if q.buttons.any(func(b: Variant) -> bool: return int(b) == int(point.get_slice(":", 1))):
				at.append(place.to_global(Place._v(q.at) + (Place._v(p.travel) * place.point_open(p.name) if q.rides else Vector3.ZERO)))
		_press(at, false, _hall().loss_to(place.to_global(Place._v(p.at))))


func _ship_door(id: int, ship: ShipModel, point: String, goal: float) -> void:
	var d := ship.data.door(point)
	var key := "%d %s" % [id, point]
	if d.is_empty() or _turned(key, goal) or ship.door_open(d.group) == goal:
		return
	var outer: bool = "outside" in d.joins
	var area: float = d.size.x * d.size.y
	var at: Vector3 = d.pos + Vector3.UP * d.size.y * 0.5
	var kind := SHIP
	var db := 0.0
	var pitch := 1.0
	if d.seconds >= 10.0:
		kind = GREAT
	elif d.seconds >= 2.0:
		kind = RAMP
		if area < 4.0:  # a door with a folding stair is a lighter thing than a cargo ramp
			db = -5.0
			pitch = 1.2
	var loss := func() -> float: return _ship_loss(id, ship, outer)
	_press(_panels(ship, d), d.seconds >= 6.0, loss.call())
	if kind == RAMP and goal > 0.0 and d.airtight:
		_play(SHIP["open"], ship.to_global(at), loss.call())  # the seal lets go first
	if kind == SHIP: # one step from your ears, in a quiet cabin
		db = -4.0 if d.airtight else -8.0
	_begin(key, kind, ship, ship.to_global(at), goal, ship.door_open.bind(StringName(d.group)), loss, db, pitch)


## True if the door is already on its way: it is turned round, or this is another leaf of it.
func _turned(key: String, goal: float) -> bool:
	if not _moves.has(key) or not is_instance_valid(_moves[key].anchor):
		return false
	var m := _moves[key]
	if m.goal != goal:
		m.goal = goal
		m.done = false
		m.layer.level *= 0.3  # the motor stops and takes up the load again
	return true


func _begin(key: String, kind: Dictionary, parent: Node3D, at: Vector3, goal: float, now: Callable, loss: Callable, db := 0.0, pitch := 1.0) -> void:
	if not kind.has("loop"):
		_play(kind["open"] if goal > 0.0 else kind["shut"], at, db + loss.call())
		return
	var m := Move.new()
	m.anchor = Node3D.new()
	parent.add_child(m.anchor)
	m.anchor.global_position = at
	m.layer = LoopLayer.new(m.anchor, kind["loop"], true, 0.35, 0.3)
	m.kind = kind
	m.now = now
	m.goal = goal
	m.loss = loss
	m.db = db
	m.pitch = pitch
	_moves[key] = m


func _drop(key: String) -> void:
	if is_instance_valid(_moves[key].anchor):
		_moves[key].anchor.queue_free()
	_moves.erase(key)


## Outside your own ship you hear another only through air, and its rooms through its hull.
func _ship_loss(id: int, ship: ShipModel, outer: bool) -> float:
	if id == director.aboard:
		return 0.0
	return _hall().loss_to(ship.global_position) + (0.0 if outer else INNER)


## The buttons of a ship's door: those on the hull, and the panels inside that stand beside it.
func _panels(ship: ShipModel, d: Dictionary) -> Array[Vector3]:
	var out: Array[Vector3] = []
	for b: Vector3 in d.get("buttons", []):
		out.append(ship.to_global(b))
	for t: Dictionary in ship.data.raw.get("terms", []):
		if t.use in ["airlock", "cargo_door", "dock_panel"] and t.pos.distance_to(d.pos + CHEST) < REACH:
			out.append(ship.to_global(t.pos))
	if out.is_empty():
		out.append(ship.to_global(d.pos + CHEST))
	return out


## The click under the hand of whoever is at the door. The tower, and doors that shut by themselves, have none.
func _press(buttons: Array[Vector3], lever: bool, loss: float) -> void:
	var best := REACH
	var at := Vector3.INF
	for id: int in director.stage.people:
		if director.stage.seats.has(id):
			continue
		# As drawn, like the buttons: the game itself is a frame ahead, which is metres in flight.
		var chest: Vector3 = director.stage.people[id].global_transform * CHEST
		for b in buttons:
			if chest.distance_to(b) < best:
				best = chest.distance_to(b)
				at = b
	if at != Vector3.INF:
		_play("use/lever" if lever else "use/button", at, loss)


func _play(id: String, at: Vector3, db: float) -> void:
	var camera := get_viewport().get_camera_3d()
	if db > PlaceSound.SILENT and (camera == null or camera.global_position.distance_to(at) < FAR):
		director.play_at(id, at, db, 0.02)


func _hall() -> PlaceSound:
	if _rooms == null:
		for p in director.parts:
			if p is PlaceSound:
				_rooms = p
	return _rooms
