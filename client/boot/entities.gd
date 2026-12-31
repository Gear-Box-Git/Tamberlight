extends Node3D
## Gives everything the server tells us about a body on screen.
## Grey boxes stand in for people, and for ships that have no model yet.

## The server repeats which doors are open just after a place appears. Those must not swing.
const SETTLE_SECONDS := 1.0

@export var scenery: Scenery

var nodes: Dictionary[int, Node3D] = {}
var ships: Dictionary[int, ShipModel] = {}
var crates: Dictionary[int, String] = {} ## id -> what is in it
## Which seat each person is in, by the seat's name in the ship model.
var seats: Dictionary[int, String] = {}
## Places the server has named, so that its messages about doors find them.
var places: Dictionary[int, Place] = {}
var _appeared: Dictionary[int, float] = {}


func _ready() -> void:
	Game.spawned.connect(_on_spawned)
	Game.despawned.connect(_remove)
	Game.state_changed.connect(_on_state)
	Game.event.connect(_on_event)


func _on_spawned(id: int, info: Dictionary) -> void:
	_remove(id)
	var kind: Dictionary = info["kind"]
	if kind["type"] == "Place":
		var place := scenery.find(kind["name"], Game.transform_of(id).origin)
		if place == null and Game.is_outpost(info.get("body", -1)):
			place = scenery.open(kind["name"], info["body"], Game.is_on_ground(info["body"]))
		if place == null:
			push_error("The server named a place that is not built here: " + kind["name"])
			return
		places[id] = place
		_appeared[id] = _now()
		for point: Dictionary in place.points():
			place.set_point(point["name"], 0.0, 0.0)
		return
	var node := _ship(id, kind["model"]) if kind["type"] == "Ship" else _box_for(kind)
	nodes[id] = node
	add_child(node)
	Game.follow(id, node)
	if kind["type"] == "Crate":
		crates[id] = kind["good"]
	if ships.has(id):
		VfxRoot.current.fit(id, node)


func _ship(id: int, model: String) -> Node3D:
	if not ResourceLoader.exists("res://assets/ships/%s/%s_in.glb" % [model, model]):
		return _box_for({"type": "Ship"})
	var ship := ShipModel.create(model)
	if ship == null:
		return _box_for({"type": "Ship"})
	ships[id] = ship
	return ship


func _on_state(id: int, state: Dictionary) -> void:
	if ships.has(id) and state["ship"] != null:
		ships[id].apply_visible(state["ship"])


## Where this person's eyes are when seated, in the ship's own coordinates.
func eye(person: int, ship: int) -> Transform3D:
	var seat: String = seats.get(person, "pilot")
	return ships[ship].data.eye(seat) if ships.has(ship) else Transform3D(Basis(), Vector3(0, 3.2, -10))


func _remove(id: int) -> void:
	scenery.shut(places.get(id))
	places.erase(id)
	ships.erase(id)
	seats.erase(id)
	crates.erase(id)
	_appeared.erase(id)
	if nodes.has(id):
		nodes[id].queue_free()
		nodes.erase(id)


func _on_event(event: Dictionary) -> void:
	match event["type"]:
		"PointChanged" when places.has(event["target"]):
			var settling := _now() - _appeared[event["target"]] < SETTLE_SECONDS
			places[event["target"]].set_point(event["point"], event["open"], 0.0 if settling else -1.0)
		"PointChanged" when ships.has(event["target"]):
			ships[event["target"]].set_door(event["point"], event["open"] > 0.5)
		"Seated":
			seats[event["who"]] = event["seat"]
		"LeftSeat":
			seats.erase(event["who"])


func _now() -> float:
	return Time.get_ticks_msec() / 1000.0


func _box_for(kind: Dictionary) -> Node3D:
	var root := Node3D.new()
	match kind["type"]:
		"Ship":
			_box(root, Vector3(7, 4, 24), Vector3.ZERO, Color("9a9ea0"))
			_box(root, Vector3(18, 0.4, 5), Vector3(0, 0, 4), Color("6a6a69"))
			_box(root, Vector3(2.4, 1.2, 3), Vector3(0, 2.2, -9), Color("232a2e"))
		"Person":
			_box(root, Vector3(0.5, 1.8, 0.3), Vector3(0, 0.9, 0), Color("4f7566"))
		_:
			_box(root, Vector3(0.8, 0.8, 0.8), Vector3(0, 0.4, 0), Color("b8923a"))
	return root


func _box(parent: Node3D, size: Vector3, at: Vector3, colour: Color) -> void:
	var mesh := BoxMesh.new()
	mesh.size = size
	var paint := StandardMaterial3D.new()
	paint.albedo_color = colour
	paint.roughness = 0.6
	mesh.material = paint
	var box := MeshInstance3D.new()
	box.mesh = mesh
	box.position = at
	parent.add_child(box)
