class_name JobEyes
extends Node3D
## Whoever a job has to stay out of sight of, and the people who ride along on it. Patrols fly and guards walk
## where the server says they are, each with a ring as wide as they see. It decides nothing.

const ALERT := Color(1.0, 0.42, 0.16)
const SEATED := 6
const BODIES := ["body_m", "body_f", "body_m2", "body_f2"]
## Which ship a patrol flies, by a word in its name. Anything else is a Stoat.
const SHIPS := {"yacht": "evensong", "cutter": "wren", "tender": "drudge", "checkpoint": "mastiff", "picket": "mastiff", "surveyor": "wren", "courier": "wren", "skiff": "stray", "rival": "magpie", "follower": "stray", "waiting": "wren", "raider": "stray", "salvage": "magpie"}
## Somebody who moved further than this since the last frame was moved by us, not by their feet.
const STEP := 1.5

var _eyes: Array[Dictionary] = []
var _riders: Dictionary[int, Node3D] = {}


func show_eyes(eyes: Array, riders: Array, delta: float) -> void:
	while _eyes.size() > eyes.size() or not _eyes.is_empty() and _eyes.size() <= eyes.size() and _names() != eyes.slice(0, _eyes.size()).map(func(e: Dictionary) -> String: return e["name"]):
		_eyes.pop_back()["node"].queue_free()
	for i in range(_eyes.size(), eyes.size()):
		_eyes.append(_make(eyes[i], i))
	for i in eyes.size():
		_move(_eyes[i], eyes[i], delta)
	for who in _riders.keys():
		if not riders.any(func(r: Dictionary) -> bool: return r["who"] == who):
			_riders[who].queue_free()
			_riders.erase(who)
	for r: Dictionary in riders:
		if not _riders.has(r["who"]):
			_riders[r["who"]] = person(self, r["who"] + 2)
			(_riders[r["who"]].get_child(0) as Node3D).call("set_motion", Vector3.ZERO, Basis.IDENTITY, Vector3.ZERO, SEATED, 0.0, 0.0)
		_riders[r["who"]].global_transform = Transform3D(_looking(r["way"], r["up"]), r["position"])


func _names() -> Array:
	return _eyes.map(func(e: Dictionary) -> String: return e["name"])


## Somebody on a floor of their own, which keeps them upright wherever it is turned.
static func person(into: Node3D, number: int) -> Node3D:
	var floor_node := Node3D.new()
	var rig := PersonRig.new()
	into.add_child(floor_node)
	floor_node.add_child(rig)
	var body: String = BODIES[number % BODIES.size()]
	rig.set_look("res://assets/character/%s.glb" % body, "res://assets/character/work_%s.glb" % body, false)
	PersonFace.wear(rig, body, number)
	rig.set_ground_probe(func(from: Vector3, delta: Vector3) -> Dictionary:
		if delta.y >= 0.0 or from.y < 0.0 or from.y + delta.y > 0.0:
			return {}
		return {"position": from + delta * (-from.y / delta.y), "normal": Vector3.UP})
	return floor_node


func _make(e: Dictionary, number: int) -> Dictionary:
	var it := {"name": e["name"], "people": e["people"], "was": e["position"], "walked": Vector3.ZERO, "facing": null}
	var called: String = e["name"].to_lower()
	if e["people"]:
		it["node"] = person(self, number + 7)
		it["ring"] = _ring(e["reach"])
		it["node"].add_child(it["ring"])
		return it
	var node := Node3D.new()
	add_child(node)
	it["node"] = node
	if "storm" in called:
		node.add_child(_storm(e["reach"]))
	elif "boulder" in called:
		node.add_child(JobThings.rock(number, clampf(e["reach"] * 0.3, 4.0, 40.0)))
		it["spin"] = true
	else:
		var ship := "stoat"
		for word: String in SHIPS:
			if word in called:
				ship = SHIPS[word]
				break
		if "drone" in called:
			node.add_child(_drone())
		else:
			node.add_child(_ship(ship))
		node.add_child(_lamp())
	return it


func _move(it: Dictionary, e: Dictionary, delta: float) -> void:
	var node: Node3D = it["node"]
	var at: Vector3 = e["position"]
	var flat := _looking(e["way"], e["up"])
	if it["people"]:
		var base := _upright(e["up"])
		var gone: Vector3 = base.inverse() * (at - it["was"])
		if gone.length() > STEP:
			gone = Vector3.ZERO
		it["was"] = at
		it["walked"] += gone
		var toward: Vector3 = base.inverse() * (e["way"] as Vector3)
		var yaw := atan2(-toward.x, -toward.z)
		it["facing"] = yaw if it["facing"] == null else lerp_angle(it["facing"], yaw, minf(1.0, delta * 5.0))
		node.global_transform = Transform3D(base, at - base * it["walked"])
		var pace := Vector3(toward.x, 0, toward.z).normalized() * float(e["moves"])
		node.get_child(0).call("set_motion", it["walked"], Basis(Vector3.UP, it["facing"]), pace, 0, 0.0, 0.0)
		it["ring"].position = it["walked"] + Vector3.UP * 0.04
		return
	# A patrol turns round at the end of its beat as a ship does, not in one frame.
	var turn := flat.get_rotation_quaternion()
	it["facing"] = turn if it["facing"] == null else (it["facing"] as Quaternion).slerp(turn, minf(1.0, delta * 0.8))
	var facing: Quaternion = it["facing"]
	if it.has("spin"):
		facing = Quaternion(Vector3(0.3, 0.8, 0.5).normalized(), Time.get_ticks_msec() / 9000.0)
	node.global_transform = Transform3D(Basis(facing), at)


static func _looking(way: Vector3, up: Vector3) -> Basis:
	return Basis.looking_at(way, up) if way.cross(up).length() > 0.01 else _upright(up)


static func _upright(up: Vector3) -> Basis:
	return Basis(Quaternion(Vector3.UP, up.normalized())) if up.normalized().y > -0.999 else Basis(Vector3.RIGHT, PI)


## The hull alone: nobody gets aboard, and it is never nearer than a patrol keeps.
static func _ship(ship: String) -> Node3D:
	var files := ShipFiles.load_ship(ship)
	return Node3D.new() if files == null else files.outside[mini(1, files.outside.size() - 1)].instantiate() as Node3D


static func _drone() -> Node3D:
	var it := Node3D.new()
	JobThings._box(it, Vector3.ZERO, Vector3(1.1, 0.7, 2.2), JobThings.DARK)
	JobThings._box(it, Vector3(0, 0.38, 0.2), Vector3(0.8, 0.1, 1.4), JobThings.PAINT)
	for side: float in [-1.0, 1.0]:
		JobThings._box(it, Vector3(side * 1.9, 0, 0.3), Vector3(2.4, 0.05, 1.1), Color(0.09, 0.12, 0.24))
		JobThings._drum(it, Vector3(side * 0.45, -0.45, 1.0), 0.14, 0.3, JobThings.STEEL)
	JobThings._drum(it, Vector3(0, 0, -1.2), 0.3, 0.35, JobThings.STEEL).rotation.x = PI / 2
	JobThings._drum(it, Vector3(0, 0, -1.39), 0.22, 0.02, ALERT, 2.0).rotation.x = PI / 2
	return it


static func _lamp() -> Node3D:
	var lamp := OmniLight3D.new()
	lamp.light_color = ALERT
	lamp.light_energy = 4.0
	lamp.omni_range = 40.0
	lamp.position.y = 6.0
	var bulb := MeshInstance3D.new()
	var ball := SphereMesh.new()
	ball.radius = 0.35
	ball.height = 0.7
	bulb.mesh = ball
	bulb.material_override = JobThings._paint(ALERT, 6.0)
	lamp.add_child(bulb)
	return lamp


## Dark billows about as wide as the storm reaches, lit from within now and then.
static func _storm(reach: float) -> Node3D:
	var it := Node3D.new()
	var rng := RandomNumberGenerator.new()
	rng.seed = int(reach)
	var soft := _cloud()
	for i in 26:
		var puff := MeshInstance3D.new()
		var size := reach * rng.randf_range(0.7, 1.25)
		puff.mesh = VfxKit.quad(Vector2(size, size * 0.75))
		puff.material_override = soft
		puff.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		puff.position = Vector3(rng.randfn(0, 0.34), rng.randfn(0, 0.16), rng.randfn(0, 0.34)) * reach
		it.add_child(puff)
	var flash := OmniLight3D.new()
	flash.omni_range = reach * 1.5
	flash.light_color = Color(0.7, 0.8, 1.0)
	flash.light_energy = 0.0
	it.add_child(flash)
	flash.ready.connect(func() -> void:
		var t := flash.create_tween().set_loops()
		t.tween_interval(rng.randf_range(2.0, 5.0))
		for level: float in [9.0, 1.0, 6.0, 0.0]:
			t.tween_property(flash, "light_energy", level * reach * 0.05, 0.06))
	return it


static func _cloud() -> StandardMaterial3D:
	var fade := Gradient.new()
	fade.set_color(0, Color(1, 1, 1, 0.55))
	fade.set_color(1, Color(1, 1, 1, 0))
	fade.add_point(0.55, Color(1, 1, 1, 0.3))
	var round_ := GradientTexture2D.new()
	round_.gradient = fade
	round_.fill = GradientTexture2D.FILL_RADIAL
	round_.fill_from = Vector2(0.5, 0.5)
	round_.fill_to = Vector2(1.0, 0.5)
	var m := StandardMaterial3D.new()
	m.albedo_texture = round_
	m.albedo_color = Color(0.2, 0.19, 0.24)
	m.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	m.billboard_mode = BaseMaterial3D.BILLBOARD_ENABLED
	m.shading_mode = BaseMaterial3D.SHADING_MODE_PER_VERTEX
	m.proximity_fade_enabled = true
	m.proximity_fade_distance = 30.0
	return m


## How near they notice somebody who walks upright, drawn on their floor.
static func _ring(reach: float) -> MeshInstance3D:
	var band := TorusMesh.new()
	band.inner_radius = maxf(0.1, reach - 0.06)
	band.outer_radius = reach
	band.rings = 72
	band.ring_segments = 4
	var paint := StandardMaterial3D.new()
	paint.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	paint.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	paint.albedo_color = Color(ALERT, 0.55)
	var it := MeshInstance3D.new()
	it.mesh = band
	it.material_override = paint
	it.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	return it
