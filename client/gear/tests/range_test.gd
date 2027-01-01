## godot --headless --path client -s res://gear/tests/range_test.gd
## The player's lane at the firing range: where shots cross the paper, and what the screen counts. And no sight blocks
## the eye. Going there and shooting on a real server is in fight/tests/play.gd.
extends SceneTree

var _wrong := 0


func _initialize() -> void:
	await process_frame
	_holes()
	_results()
	_screens()
	_looked_through()
	_voices()
	print("firing range: %d wrong" % _wrong)
	quit(1 if _wrong else 0)


func _check(ok: bool, what: String) -> void:
	if not ok:
		_wrong += 1
		printerr("FAIL " + what)


func _holes() -> void:
	var eye := Vector3(1.2, 1.56, 0.0)
	var middle: Variant = FiringRange.through(eye, Vector3(1.2, 1.56, -100), 1.2, 10.0)
	_check(middle is Vector2 and middle.length() < 0.001, "a level shot down the lane hits the middle: %s" % middle)
	var off: Variant = FiringRange.through(eye, Vector3(3.2, 2.56, -100), 1.2, 50.0)
	_check(off is Vector2 and off.is_equal_approx(Vector2(1.0, 0.5)), "half way there it is half as far off: %s" % off)
	_check(FiringRange.through(eye, Vector3(1.2, 0, -8), 1.2, 10.0) == null, "a shot into the floor before the paper leaves no hole")
	_check(FiringRange.through(eye, Vector3(1.2, 1.56, 6), 1.2, 10.0) == null, "nor does one the other way")


func _results() -> void:
	var at := FiringRange.new(null)
	at.shots = 4
	at.holes = PackedVector2Array([Vector2.ZERO, Vector2(0.3, 0.4), Vector2(0.55, 0.55), Vector2(0.9, 0)])
	var r := at.results()
	_check(r["marks"] == 4 and r["hits"] == 3, "what misses the paper is not a hit: %s" % r)
	_check(r["points"] == 10, "points by ring: %s" % r)
	_check(absf(r["widest"] - Vector2(0.55, 0.55).length()) < 0.001, "the spread is between the two furthest hits: %s" % r)
	at.send(50)
	_check(at.metres == 50 and at.holes.is_empty() and at.shots == 0, "sending the target out puts up new paper")
	at.free()
	_check(RangePaper.points(Vector2.ZERO) == 10 and RangePaper.points(Vector2(0.45, 0)) == 2 and RangePaper.points(Vector2(0.51, 0)) == 0, "points by ring")


## At a counter it asks to go there, and at the lane it has the distances and every gun.
func _screens() -> void:
	RangeScreen.trying = {}
	var s := _open()
	_check(s.find_children("*", "Button", true, false).size() == 1, "with no gun it only says so, and goes back")
	s.free()
	var at := FiringRange.new(null)
	at.set_process(false)
	root.add_child(at)
	at.lane = 1
	s = _open()
	var keys := s.find_children("*", "Button", true, false).map(func(b: Node) -> String: return str(b.get_meta("key", "")))
	for d in FiringRange.DISTANCES:
		_check("far:%d" % d in keys, "a button for %d m" % d)
	for key: String in ["paper", "leave", "own", "gun:ostrell_p9", "gun:kettle_lever"]:
		_check(key in keys, "a button for " + key)
	_check(keys.filter(func(k: String) -> bool: return k.begins_with("gun:")).size() > 20, "every gun can be tried")
	s.free()
	at.free()


func _open() -> RangeScreen:
	var s := RangeScreen.new()
	s.setup(UiState.new(), UiGameLink.new(), UiControls.new())
	root.add_child(s)
	return s


## Pump, bolt and lever guns were silent between shots, and every gun loaded with the same clatter.
func _voices() -> void:
	for want: Array in [["harrow_breaker", "gun/shotgun", "gun/pump", "gun/shell_in"], ["cal_sporting", "gun/long", "gun/turnbolt", ""], ["kettle_lever", "gun/lever_rifle", "gun/work_lever", "gun/round_in"],
			["kettle_pocket", "gun/revolver", "", "gun/round_in"], ["dray_courier", "gun/pistol", "", ""], ["volt_long44", "gun/rail", "", ""], ["patch_bucket", "gun/launcher", "", "gun/shell_in"]]:
		var about := GearBook.bench(want[0], PackedStringArray(), 0, 500, "", "")
		_check(GunVoice.shot(about) == want[1] and GunVoice.worked(about) == want[2], "%s sounds like itself: %s, %s" % [want[0], GunVoice.shot(about), GunVoice.worked(about)])
		_check(want[3] == "" or GunVoice.moment("RoundIn", about) == want[3], "%s takes its rounds: %s" % [want[0], GunVoice.moment("RoundIn", about)])


## Anything solid in front of the eye must be a scope that is looked through, or the player would aim at the back of it.
func _looked_through() -> void:
	var seen := 0
	for file in ResourceLoader.list_directory("res://assets/gear/guns"):
		var id := file.get_basename()
		if not file.ends_with(".glb") or GearBook.bench(id, PackedStringArray(), 0, 500, "", "").is_empty():
			continue
		var fits: Array = [""]
		for p in GearBook.parts_for(id):
			if p.begins_with("sight_"):
				fits.append(p)
		for sight: String in fits:
			var parts := PackedStringArray([sight] if sight != "" else [])
			var gun: Dictionary = root.get_node("/root/Game").call("gun", id, parts)
			if gun.is_empty():
				continue
			var zoom: float = gun["zoom"]
			if ScopeView.closeness_for(zoom, 1.0) > 0.0:
				continue
			var m := GunModel.new()
			root.add_child(m)
			m.build(id, Array(Array(parts), TYPE_STRING, &"", null))
			var what := _in_the_way(m)
			_check(what == "", "%s with %s: %s is in front of the eye" % [id, sight if sight else "its own sight", what])
			m.free()
			seen += 1
	_check(seen > 40, "sights looked over: %d" % seen)


## How much of a small round patch about the line of sight is blocked, as the name of what blocks most of it.
func _in_the_way(m: GunModel) -> String:
	var eye := m.eye()
	var hits := {}
	var rays: Array[Vector3] = []
	for i in 8:
		# Just above the front post, which is meant to be there: 0.2 to 0.6 degrees up.
		var a := PI * (i + 0.5) / 8
		rays.append(Vector3(cos(a) * 0.004, 0.004 + sin(a) * 0.006, -1.0))
	for mesh: MeshInstance3D in m.find_children("*", "MeshInstance3D", true, false):
		if not mesh.is_visible_in_tree():
			continue
		var to := mesh.global_transform.affine_inverse() * m.global_transform
		var tri: TriangleMesh = mesh.mesh.generate_triangle_mesh()
		if tri == null:
			continue
		for r in rays.size():
			var hit := tri.intersect_ray(to * eye, (to.basis * rays[r]).normalized())
			if hit.is_empty():
				continue
			var look := _look_at(mesh, hit["face_index"])
			if look != "pane":
				hits[r] = "%s (%s)" % [mesh.name, look]
	return hits.values()[0] if hits.size() > rays.size() / 2 else ""


func _look_at(mesh: MeshInstance3D, face: int) -> String:
	for i in mesh.mesh.get_surface_count():
		var index: PackedInt32Array = mesh.mesh.surface_get_arrays(i)[Mesh.ARRAY_INDEX]
		var n := index.size() / 3
		if face < n:
			return mesh.mesh.surface_get_material(i).resource_name
		face -= n
	return "?"
