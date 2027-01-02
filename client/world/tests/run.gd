extends SceneTree
## godot --headless --path client -s res://world/tests/run.gd
## What the world draws of storms. Where they are is worked out and tested in crates/tl-world.

const SCENE := preload("res://world/world.tscn")
const MOONS := {2: 0, 3: 1, 4: 2}  # a moon, and the kind of its storm
const RADIUS := {2: 200000.0, 3: 125000.0, 4: 90000.0}
const WIDE := {2: 30000.0, 3: 24000.0, 4: 13000.0}  # about as wide as its storm, metres

var _bad := 0
var _checks := 0
var world: World


func _initialize() -> void:
	_run.call_deferred()
	create_timer(50.0).timeout.connect(func() -> void:
		printerr("FAIL: the test did not finish")
		quit(1))


func ok(cond: bool, what: String) -> void:
	_checks += 1
	if not cond:
		_bad += 1
		printerr("FAIL: ", what)


## Puts the camera `up` metres over a moon, `off` storm radii from its storm.
func look(moon: int, off: float, up: float, seconds := 100.0) -> Dictionary:
	var over: Vector3 = (world._ground.storm(moon, seconds) as Vector3).normalized()
	var side := over.cross(Vector3.UP).normalized()
	var turn: float = off * WIDE[moon] / RADIUS[moon]
	var way: Vector3 = over * cos(turn) + side * sin(turn)
	var ground: float = world._ground.ground_height(moon, way.x * RADIUS[moon], way.y * RADIUS[moon], way.z * RADIUS[moon])
	var at: Vector3 = way * (RADIUS[moon] + ground + up)
	world.set_view(moon, at.x, at.y, at.z, seconds)
	return world.surroundings


func _run() -> void:
	world = SCENE.instantiate()
	root.add_child(world)
	_kinds()
	_same_for_all()
	_light()
	_bolts()
	world.free()
	print("world: %d checks, %d failed" % [_checks, _bad])
	quit(1 if _bad else 0)


func _kinds() -> void:
	for moon: int in MOONS:
		var s := look(moon, 1.6, 1.7)
		ok(s.storm_kind == MOONS[moon] and s.storm_radius > 0.0, "moon %d has its own kind of storm" % moon)
		ok(s.dust < 0.01, "and clear air outside it")
		ok(world._haze.get_shader_parameter("atmo_storm_radius") == s.storm_radius, "which the haze draws")
		ok(s.storm_rim.size() == 32, "with an uneven edge")
		s = look(moon, 0.0, 1.7)
		ok(s.dust > 0.9, "and it is thick in the middle: %s" % s.dust)
	var s := look(2, 9.0, 1.7)
	ok(s.dust == 0.0 and not world._bolt.visible, "on the far side of the moon there is none of it")


## Whoever turns the graphics down must not see further into a storm.
func _same_for_all() -> void:
	look(2, 1.2, 0.0)
	var seen: Array[Dictionary] = []
	for level in 4:
		world.set_quality(level, level)
		look(2, 1.2, 0.0)
		var now := {}
		for p: Dictionary in world._haze.shader.get_shader_uniform_list():
			if p.name.begins_with("atmo_"):
				now[p.name] = world._haze.get_shader_parameter(p.name)
		seen.append(now)
	ok(seen[0].size() > 15, "%d values describe the air" % seen[0].size())
	ok(seen.all(func(one: Dictionary) -> bool: return one == seen[0]), "and they are the same from Low to Ultra")
	world.set_quality(2, 2)


func _light() -> void:
	var day := World.storm_light(look(2, 0.0, 1.7))
	ok(day.x > day.y and day.y > day.z, "light inside dust is tan")
	ok(day.x < World.STAR.x * 0.25, "and dim: %s" % day)
	var snow := World.storm_light({"storm_kind": 1, "sunlight": 1.0, "sun_direction": Vector3.UP, "planet_center": Vector3.DOWN * 1e5})
	ok(snow.z > snow.x, "inside snow it is blue")


func _bolts() -> void:
	var one := StormBolt.shape(77, 9000.0)
	ok(one.get_surface_count() == 1, "a bolt is one thing to draw")
	var points: PackedVector3Array = one.surface_get_arrays(0)[Mesh.ARRAY_VERTEX]
	ok(points == StormBolt.shape(77, 9000.0).surface_get_arrays(0)[Mesh.ARRAY_VERTEX], "everybody sees the same one")
	ok(points != StormBolt.shape(78, 9000.0).surface_get_arrays(0)[Mesh.ARRAY_VERTEX], "and the next is another")
	var low := INF
	var high := -INF
	for p in points:
		low = minf(low, p.y)
		high = maxf(high, p.y)
	ok(absf(low) < 1.0 and high > 2500.0, "it reaches from the cloud to the ground: %s to %s" % [low, high])
	# One that is really due, at the moment it strikes, and a while later.
	var when: float = world._ground.next_strike(2, 100.0, true, 0.0, 9.0, 30000.0)
	ok(when > 100.0, "one comes")
	look(2, 1.2, 1.7, when + 0.05)
	ok(world.surroundings.strikes.size() > 0 and world._bolt.visible, "and is drawn")
	look(2, 1.2, 1.7, when + 3.0)
	ok(not world._bolt.visible, "and is over at once")
	for moon: int in [3, 4]:
		ok(world._ground.next_strike(moon, 100.0, false, 0.0, 0.0, 1e6) < 0.0, "no lightning on moon %d" % moon)
