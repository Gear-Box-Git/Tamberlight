## godot --headless --path client -s res://gear/tests/gun_model_test.gd
## Plays every moving piece on every gun, and fits every part to every gun with a place for it.
## Pieces must move the right way (never forwards when they should go back) and settle where they began.
extends SceneTree

var _wrong := 0


func _initialize() -> void:
	Engine.max_fps = 200
	await process_frame
	var parts := _names("parts")
	var guns := _names("guns")
	for gun in guns:
		await _moving(gun)
		for part in parts:
			_fitting(gun, part)
	print("gun models: %d guns, %d parts, %d wrong" % [guns.size(), parts.size(), _wrong])
	quit(1 if _wrong or guns.size() < 28 else 0)


func _names(folder: String) -> Array[String]:
	var out: Array[String] = []
	for file in DirAccess.get_files_at("res://assets/gear/" + folder):
		if file.ends_with(".glb.import"):
			out.append(file.trim_suffix(".glb.import"))
	return out


func _check(ok: bool, what: String) -> void:
	if not ok:
		_wrong += 1
		printerr("FAIL " + what)


func _moving(id: String) -> void:
	var gun := GunModel.new()
	root.add_child(gun)
	gun.build(id)
	var start := {}
	for piece: String in ["bolt", "pump", "lever", "mag", "barrels"]:
		if gun.point(piece):
			start[piece] = gun.to_local(gun.point(piece).global_position)
	_check(gun.point("muzzle").global_position.z < minf(0.0, gun.eye().z) - 0.05, id + " does not point along -Z (ANI-003)")
	_check(start.has("bolt") or start.has("barrels") or start.has("pump") or id == "harrow_torch" or id == "kettle_pocket", id + " has no action to show")
	# Loading a gun takes a long frame, which would swallow the whole action.
	Engine.time_scale = 2.0
	for i in 4:
		await process_frame
	gun.show_event(&"Shot", 0, 0.5)
	var farthest := 0.0
	var lowest := 0.0
	# Slow enough to catch the quickest slide on several frames, for longer than any action takes.
	var passed := 0.0
	while passed < 1.1:
		await process_frame
		passed += root.get_process_delta_time()
		for piece: String in ["bolt", "pump"]:
			if start.has(piece):
				var z: float = gun.to_local(gun.point(piece).global_position).z - (start[piece] as Vector3).z
				farthest = maxf(farthest, z)
				lowest = minf(lowest, z)
	_check(lowest > -0.001, "%s: the action goes %.3f forward past its rest" % [id, -lowest])
	Engine.time_scale = 20.0
	_check(farthest > 0.004 or not start.has("bolt") or start.has("barrels"), id + ": nothing went back")
	_check(gun.unsettled().is_empty(), "%s did not settle: %s" % [id, gun.unsettled()])
	for empty: bool in [true, false]:
		_load(gun, id, empty)
	gun.free()


## A whole load, told as the server tells it. The hand never jumps, the old magazine leaves with it,
## and everything is back where it belongs at the end, also when it is broken off half way.
func _load(gun: GunModel, id: String, empty: bool) -> void:
	var spec: Dictionary = root.get_node("Game").call("gun", id, PackedStringArray())
	gun.set_feed(spec["feed"], spec["ammo"])
	var load := gun.loading
	var left := Node3D.new()
	root.add_child(left)
	const DT := 1.0 / 60.0
	const AT_BELT := Vector3(-0.2, -0.4, 0.0)
	var steady := gun.point("hand_left").position
	var events := {"Magazine": [[0.3, &"MagazineOut"], [0.7, &"MagazineIn"]] + ([[0.9, &"Worked"], [1.0, &"ReloadDone"]] if empty else [[0.86, &"ReloadDone"]]),
		"Break": [[0.25, &"Opened"], [0.75, &"RoundIn"], [1.0, &"Closed"], [1.0, &"ReloadDone"]],
		"Tube": [[1.0, &"RoundIn"], [2.0, &"RoundIn"], [2.0, &"ReloadDone"]]}
	for broken_off: bool in [false, true]:
		var todo: Array = events[spec["feed"]].duplicate()
		var seconds: float = spec["reload"]
		load.begin(empty, seconds)
		var was := steady
		var fastest := 0.0
		var carried := false
		var open := false
		var frozen := 0.0 # for how long the gun has not moved in the hands
		var longest := 0.0
		var way := load.turn
		var at := 0.0
		while at < seconds * 2.0 + 0.5:
			while not todo.is_empty() and at >= todo[0][0] * seconds:
				gun.show_event(todo.pop_front()[1])
			if broken_off and at > seconds * 0.5 and load.active:
				todo.clear()
				load.stop()
			load.step(DT, left)
			at += DT
			var hand := steady.lerp(load.hand.lerp(AT_BELT, load.belt), load.away)
			left.position = hand
			left.basis = GunLoading.hand_basis(load.fingers, load.palm)
			fastest = maxf(fastest, hand.distance_to(was) / DT)
			frozen = frozen + DT if load.active and way.angle_to(load.turn) < 0.0003 else 0.0
			longest = maxf(longest, frozen)
			_check(way.angle_to(load.turn) / DT < 9.0, "%s: the gun jerks, %.1f radians a second" % [id, way.angle_to(load.turn) / DT])
			way = load.turn
			was = hand
			carried = carried or load._held != null and is_instance_valid(load._held)
			if gun.point("mag") and carried and load.active and load.belt > 0.9:
				_check(not gun.point("mag").visible, id + ": old magazine still showing")
			open = open or gun.point("barrels") != null and gun.point("barrels").rotation.x < -0.4
		_check(fastest < 9.0, "%s: the hand jumps, %.1f m/s" % [id, fastest])
		_check(longest < 0.2, "%s: the gun is stiff for %.2f s while it is loaded" % [id, longest])
		if not broken_off:
			_check(carried, id + ": nothing in the hand")
			_check(open or gun.point("barrels") == null, id + ": barrels must drop open")
		for piece: String in gun._rest:
			var node := gun.point(piece)
			_check(node == null or node.transform.is_equal_approx(gun._rest[piece]) or piece in gun._moves, "%s: %s left out of place" % [id, piece])
		# Broken off after the old magazine came out, there is none in it, and the next time there is none to take out.
		_check(gun.point("mag") == null or gun.point("mag").visible != broken_off, id + (": a magazine out of nowhere" if broken_off else ": no magazine at the end"))
		_check(load.away == 0.0 and load.shift.length() < 0.001, id + ": the gun is not back in the shoulder")
	left.free()


func _fitting(id: String, part: String) -> void:
	var gun := GunModel.new()
	root.add_child(gun)
	gun.build(id)
	var place: String = GunModel.MOUNTS.get(part.get_slice("_", 0), part.get_slice("_", 0))
	if gun.point("mount_" + place):
		var before := gun.point("muzzle").global_position.z
		gun.build(id, [part] as Array[String])
		_check(gun.find_child(part, true, false) != null, "%s: %s missing" % [id, part])
		if part.begins_with("barrel_"):
			var grew := before - gun.point("muzzle").global_position.z
			var want: float = GunModel.BARREL_ADDS.get(part, 0.0)
			# A barrel that is already short can only lose what it has.
			var has: float = gun.point("mount_barrel").position.z - gun.point("muzzle").position.z - grew
			_check(absf(grew - want) < 0.09 or (want < 0 and grew < 0 and has < 0.25), "%s: %s moved the muzzle %.3f, not %.3f" % [id, part, grew, want])
	gun.free()
