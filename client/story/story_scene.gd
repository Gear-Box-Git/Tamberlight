class_name StoryScene
extends Node3D
## The people and things that the player's own stories put in the world. Only for show: they are not solid,
## and another player may see them elsewhere or not at all. Game says who and where.

const BODIES := "res://assets/character/"
const WEAR := {"work": "work_", "dray": "suit_dray_"}
const LOOK_AGAIN := 0.4 ## seconds
## Someone the story has done with stays while you see them this near.
const STAYS := 40.0
## They turn their heads to you this near.
const NOTICES := 5.0
## `Stance` of tl-core.
const STAND := 0
const SEATED := 6

var _scenery: Scenery
var _game: Node
var _shown: Dictionary[String, Node3D] = {}
var _items: Array = []
var _due := 0.0


func _init(scenery: Scenery) -> void:
	name = "Story"
	_scenery = scenery


func _ready() -> void:
	_game = get_node("/root/Game")


## Everyone you could talk to: {"who", "name", "at"}, and "resident" for one of the many, a number.
func people() -> Array:
	var out := []
	for i: Dictionary in _items:
		if i["kind"] == "person" and not i.get("gone", false) and _shown.has(i["key"]):
			var one := {"who": i["key"], "name": i["name"], "at": _shown[i["key"]].global_position}
			if i.has("resident"):
				one["resident"] = i["resident"]
			out.append(one)
	return out


func run_to(seconds: float, camera: Camera3D, dt: float) -> void:
	_due -= dt
	if _due <= 0.0:
		_due = LOOK_AGAIN
		_gather(camera)
	var poses: Array = _game.story_poses()
	for n in mini(poses.size(), _items.size()):
		var node: Node3D = _shown.get(_items[n]["key"])
		if node == null:
			continue
		var at: Transform3D = poses[n]
		if _items[n]["kind"] == "person":
			node.global_transform = at
			_move(node.get_child(0), _items[n], seconds, node.to_local(camera.global_position))
		else:
			node.global_transform = at.scaled_local(Vector3.ONE * float(_items[n]["size"]))


func _gather(camera: Camera3D) -> void:
	var keep := PackedStringArray()
	for i: Dictionary in _items:
		if i["kind"] == "person" and _shown.has(i["key"]):
			var at: Vector3 = _shown[i["key"]].global_position + camera.basis.y
			if at.distance_to(camera.global_position) < STAYS and camera.is_position_in_frustum(at):
				keep.append(i["key"])
	_items = _game.story_scene(keep)
	var wanted := {}
	var made := false
	for i: Dictionary in _items:
		wanted[i["key"]] = true
		# Lying down and lamplight belong to the place they were in.
		var stands := "%s %s %s" % [i.get("how", ""), i["place"], i.get("spot", "")]
		if _shown.has(i["key"]) and _shown[i["key"]].get_meta("stands") != stands:
			_shown[i["key"]].queue_free()
			_shown.erase(i["key"])
		# Loading one takes a moment, so one at a time.
		if not made and not _shown.has(i["key"]):
			_shown[i["key"]] = _make(i)
			_shown[i["key"]].set_meta("stands", stands)
			made = true
	if made:
		_due = 0.0
	for key: String in _shown.keys():
		if not wanted.has(key):
			_shown[key].queue_free()
			_shown.erase(key)


func _make(i: Dictionary) -> Node3D:
	var layer := _layer(i["place"], _items.find(i))
	if i["kind"] == "person":
		return _person(i, layer)
	var model: String = i["model"]
	var node: Node3D = null
	if model.begins_with("ship:"):
		var ship := model.trim_prefix("ship:")
		if ResourceLoader.exists("res://assets/ships/%s/%s_in.glb" % [ship, ship]):
			node = ShipModel.create(ship)
	else:
		node = StoryProps.make(model)
		if node != null:
			for m: VisualInstance3D in node.find_children("*", "GeometryInstance3D", true, false):
				m.layers = layer
	if node == null:
		push_warning("story: there is no %s to show" % model)
		node = Node3D.new()
	add_child(node)
	return node


func _person(i: Dictionary, layer: int) -> Node3D:
	var floor_node := Node3D.new()
	var rig := PersonRig.new()
	rig.set_ground_probe(_floor)
	floor_node.add_child(rig)
	add_child(floor_node)
	var body: String = "body_" + i["body"]
	if not rig.set_look(BODIES + body + ".glb", BODIES + WEAR[i["wear"]] + body + ".glb", false):
		push_warning("story: " + rig.get_error())
	rig.set_light_layer(layer)
	Residents.dress(rig, i["dye"])
	PersonFace.wear(rig, body, i["key"])
	rig.set_down(1 if i["how"] == "Lie" else 0)
	return floor_node


## Rooms have lamps of their own, and the Sun must not reach into them.
func _layer(place: String, n: int) -> int:
	var poses: Array = _game.story_poses()
	if place == "" or n < 0 or n >= poses.size():
		return 1
	var room := _scenery.find(place, poses[n].origin)
	return Place.INDOOR_LAYER if room != null and room._indoors(room.to_local(poses[n].origin)) else 1


func _move(rig: PersonRig, i: Dictionary, seconds: float, eye: Vector3) -> void:
	var t := seconds + float(hash(i["key"]) % 60)
	var yaw := sin(t * 0.31) * 0.4 + sin(t * 0.83) * 0.15
	var pitch := -0.05 + 0.06 * sin(t * 0.47)
	if eye.length() < NOTICES and eye.z < 1.0 and i["how"] != "Lie":
		yaw = clampf(atan2(-eye.x, -eye.z), -1.2, 1.2)
		pitch = clampf(atan2(eye.y - (1.2 if i["how"] == "Sit" else 1.65), Vector2(eye.x, eye.z).length()), -0.5, 0.5)
	# People fall backwards, but the head belongs towards -Z, and the middle of them on the spot.
	var lies: bool = i["how"] == "Lie"
	rig.set_motion(Vector3(0, 0, 0.3) if lies else Vector3.ZERO, Basis(Vector3.UP, PI) if lies else Basis.IDENTITY, Vector3.ZERO, SEATED if i["how"] == "Sit" else STAND, yaw, pitch)


## Every spot is on a floor.
func _floor(from: Vector3, delta: Vector3) -> Dictionary:
	if delta.y >= 0.0 or from.y < 0.0 or from.y + delta.y > 0.0:
		return {}
	return {"position": from + delta * (-from.y / delta.y), "normal": Vector3.UP}
