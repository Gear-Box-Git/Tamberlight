class_name StoryScene
extends Node3D
## The people and things that the player's own stories put in the world. Only for show: they are not solid,
## and another player may see them elsewhere or not at all. Game says who and where.

const BODIES := "res://assets/character/"
const WEAR := {"work": "work_", "dray": "suit_dray_"}
const LOOK_AGAIN := 0.4 ## seconds
## Someone the story has done with stays while you see them this near.
const STAYS := 40.0
## They look at you this near, and stop what they are doing to hear you this near. Two who talk look up later.
const NOTICES := 4.0
const HEARS := 2.4
## `Stance` of tl-core.
const STAND := 0
const SEATED := 6

var _scenery: Scenery
var _game: Node
var _shown: Dictionary[String, Node3D] = {}
var _items: Array = []
var _due := 0.0
var _walks: Array = [] ## For each of _items, null or how they walk: see Game.story_strolls.
var _with: PackedInt32Array ## For each of _items, the one they talk to, or -1.


func _init(scenery: Scenery) -> void:
	name = "Story"
	_scenery = scenery


func _ready() -> void:
	_game = get_node("/root/Game")


## Everyone you could talk to: {"who", "name", "at"}, and "resident" for one of the many, a number.
func people() -> Array:
	var out := []
	for n in _items.size():
		var i: Dictionary = _items[n]
		if i["kind"] == "person" and not i.get("gone", false) and _shown.has(i["key"]) and _there(n):
			var one := {"who": i["key"], "name": i["name"], "at": _feet(i["key"]), "awaited": i.get("awaited", false)}
			if i.has("resident"):
				one["resident"] = i["resident"]
			out.append(one)
	return out


## Standing where they belong, and not on their way.
func _there(n: int) -> bool:
	return n >= _walks.size() or _walks[n] == null or _walks[n][4]


## Where somebody is drawn. Those who walk are moved inside the building, so that their feet stay put.
func _feet(key: String) -> Vector3:
	var node := _shown[key]
	return node.to_global(node.get_meta("at", Vector3.ZERO))


func run_to(seconds: float, camera: Camera3D, dt: float) -> void:
	_due -= dt
	if _due <= 0.0:
		_due = LOOK_AGAIN
		_gather(camera)
	var poses: Array = _game.story_poses()
	_walks = _game.story_strolls()
	if _with.size() != _items.size():
		_pair(poses)
	for n in mini(poses.size(), _items.size()):
		var node: Node3D = _shown.get(_items[n]["key"])
		if node == null:
			continue
		var at: Transform3D = poses[n]
		if _items[n]["kind"] == "person":
			var walk: Variant = _walks[n] if n < _walks.size() else null
			node.global_transform = at if walk == null else walk[0]
			node.set_meta("at", Vector3.ZERO if walk == null else walk[1])
			node.set_meta("up", Vector3.UP if walk == null else (walk[2] as Basis).y)
			_move(node.get_child(0), n, poses, seconds, at.affine_inverse() * camera.global_position)
		else:
			node.global_transform = at.scaled_local(Vector3.ONE * float(_items[n]["size"]))


func _gather(camera: Camera3D) -> void:
	var keep := PackedStringArray()
	for i: Dictionary in _items:
		if i["kind"] == "person" and _shown.has(i["key"]):
			var at: Vector3 = _feet(i["key"]) + camera.basis.y
			if at.distance_to(camera.global_position) < STAYS and camera.is_position_in_frustum(at):
				keep.append(i["key"])
	_items = _game.story_scene(keep)
	_with.clear()
	var wanted := {}
	var made := false
	for i: Dictionary in _items:
		wanted[i["key"]] = true
		# Lying down and lamplight belong to the place they were in.
		var stands := "%s %s" % [i.get("how", ""), i["place"]]
		if _shown.has(i["key"]) and _shown[i["key"]].get_meta("stands") != stands:
			_shown[i["key"]].queue_free()
			_shown.erase(i["key"])
		elif _shown.has(i["key"]) and i["kind"] == "person" and i["how"] == "Stand":
			_suit(i)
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


## They have come to another spot: other things to do there, and maybe other light.
func _suit(i: Dictionary) -> void:
	var rig: PersonRig = _shown[i["key"]].get_child(0)
	var mug: bool = i["busy"] == "Drink"
	if rig.get_meta("busy", "") != i["busy"] and _there(_items.find(i)):
		rig.set_meta("busy", i["busy"])
		Manners.equip(rig, Manners.BUSY[i["busy"]])
		if rig.has_meta("mug"):
			rig.get_meta("mug").visible = mug
	var layer := _layer(i["place"], _items.find(i))
	if layer != rig.light_layer:
		rig.set_light_layer(layer)


func _person(i: Dictionary, layer: int) -> Node3D:
	var floor_node := Node3D.new()
	var rig := PersonRig.new()
	rig.set_ground_probe(_floor.bind(floor_node))
	floor_node.add_child(rig)
	add_child(floor_node)
	var body: String = "body_" + i["body"]
	if not rig.set_look(BODIES + body + ".glb", BODIES + WEAR[i["wear"]] + body + ".glb", false):
		push_warning("story: " + rig.get_error())
	rig.set_light_layer(layer)
	if i["wear"] == "dray":
		SuitCollar.wear(rig)
	if i["how"] == "Stand":
		rig.set_meta("busy", i["busy"])
		Manners.equip(rig, Manners.BUSY[i["busy"]])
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


func _pair(poses: Array) -> void:
	_with.resize(_items.size())
	_with.fill(-1)
	var who := PackedInt32Array()
	var at: Array[Transform3D] = []
	for n in mini(poses.size(), _items.size()):
		if _items[n]["kind"] == "person" and _items[n]["how"] == "Stand" and _there(n):
			who.append(n)
			at.append(poses[n])
	var pairs := Manners.pairs(at)
	for k in who.size():
		if pairs[k] >= 0:
			_with[who[k]] = who[pairs[k]]


func _move(rig: PersonRig, n: int, poses: Array, seconds: float, eye: Vector3) -> void:
	var i: Dictionary = _items[n]
	var me := hash(i["key"])
	var lies: bool = i["how"] == "Lie"
	var sits: bool = i["how"] == "Sit"
	var doing: int = Manners.Doing.NOTHING if lies else Manners.Doing.WAIT if sits else Manners.BUSY[i["busy"]]
	var yaw := 0.0
	var pitch := -0.03
	var with := _with[n]
	var walks := not _there(n)
	if walks:
		doing = Manners.Doing.WAIT
		with = -1
	if with >= 0 and _there(with):
		var other := hash(_items[with]["key"])
		doing = Manners.talk(mini(me, other), me < other, doing, seconds)
		if doing != Manners.BUSY[i["busy"]] or doing == Manners.Doing.DRINK:
			yaw = Manners.bearing(poses[n], poses[with].origin)
	if not lies and eye.z < 0.3 and eye.length() < (HEARS if with >= 0 else NOTICES):
		yaw = clampf(atan2(-eye.x, -eye.z), -1.2, 1.2)
		pitch = clampf(atan2(eye.y - (1.2 if sits else 1.65), Vector2(eye.x, eye.z).length()), -0.5, 0.5)
		if eye.length() < HEARS and doing not in [Manners.Doing.LEAN, Manners.Doing.DRINK, Manners.Doing.WAIT]:
			doing = Manners.Doing.DRINK if doing == Manners.Doing.TOAST else Manners.Doing.LISTEN
	Manners.set_doing(rig, me, doing)
	if n < _walks.size() and _walks[n] != null:
		var w: Array = _walks[n]
		rig.set_motion(w[1], w[2], w[3], STAND, yaw, pitch)
		return
	# People fall backwards, but the head belongs towards -Z, and the middle of them on the spot.
	rig.set_motion(Vector3(0, 0, 0.3) if lies else Vector3.ZERO, Basis(Vector3.UP, PI) if lies else Basis.IDENTITY, Vector3.ZERO, SEATED if sits else STAND, yaw, pitch)


## Every spot and every way is on a floor, and it is flat enough under one person. On a wheel it is not level.
func _floor(from: Vector3, delta: Vector3, who: Node3D) -> Dictionary:
	var up: Vector3 = who.get_meta("up", Vector3.UP)
	var over := (from - (who.get_meta("at", Vector3.ZERO) as Vector3)).dot(up)
	var fall := delta.dot(up)
	if fall >= 0.0 or over < 0.0 or over + fall > 0.0:
		return {}
	return {"position": from - delta * (over / fall), "normal": up}
