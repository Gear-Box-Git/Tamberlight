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
	if start.has("mag"):
		gun.show_event(&"MagazineOut")
		await create_timer(0.4).timeout
		var low := gun.to_local(gun.point("mag").global_position)
		_check(low.y < (start["mag"] as Vector3).y - 0.08, id + ": magazine must drop out downwards, went to %s" % low)
		_check(not gun.point("mag").visible, id + ": old magazine still showing")
		gun.show_event(&"MagazineIn")
		gun.show_event(&"ReloadDone")
		await create_timer(0.6).timeout
		_check(gun.point("mag").visible and gun.unsettled().is_empty(), id + ": new magazine not seated")
	if start.has("barrels"):
		var front := gun.to_local(gun.point("muzzle").global_position).y
		gun.show_event(&"Opened")
		await create_timer(0.4).timeout
		_check(gun.to_local(gun.point("muzzle").global_position).y < front - 0.05, id + ": barrels must drop open")
		gun.show_event(&"Closed")
		await create_timer(0.4).timeout
		_check(gun.unsettled().is_empty(), id + ": did not close")
	gun.free()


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
