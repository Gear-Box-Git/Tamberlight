## godot --headless --path client -s res://gear/tests/range_test.gd
## The firing range: shots leave holes, the paper counts them, nothing is asked of the shop. And no sight blocks the eye.
extends SceneTree

const STEP := 1.0 / 30
var _wrong := 0


func _initialize() -> void:
	await process_frame
	await _range()
	await _nothing_to_try()
	_looked_through()
	_voices()
	print("firing range: %d wrong" % _wrong)
	quit(1 if _wrong else 0)


func _check(ok: bool, what: String) -> void:
	if not ok:
		_wrong += 1
		printerr("FAIL " + what)


func _open() -> RangeScreen:
	var s := RangeScreen.new()
	s.setup(UiState.new(), UiGameLink.new(), UiControls.new())
	root.add_child(s)
	s.set_process(false)
	await process_frame
	await process_frame
	return s


func _shoot(s: RangeScreen, aim: bool, frames: int) -> void:
	for i in frames:
		s.step({"aim": aim, "trigger": i > 30 and i % 12 == 0}, STEP)


## With a menu up the game does not hear these buttons, so the range has to.
func _by_controller() -> void:
	RangeScreen.trying = {"id": "ostrell_p9", "parts": ["sight_window"], "seed": 3}
	var s := await _open()
	var pad := func(axis: JoyAxis, to: float) -> void:
		var e := InputEventJoypadMotion.new()
		e.axis = axis
		e.axis_value = to
		e.set_meta("pad", true)
		s.controls.feed(e)
	s.controls._ready()
	s.controls.blocked = true
	pad.call(JOY_AXIS_TRIGGER_LEFT, 1.0)
	pad.call(JOY_AXIS_RIGHT_X, 1.0)
	for i in 30:
		s._process(STEP)
	_check(s._look.x > 2.0 and s._now["aimed"] > 0.5, "the stick turns and the left trigger aims: %s" % s._look)
	pad.call(JOY_AXIS_RIGHT_X, 0.0)
	pad.call(JOY_AXIS_TRIGGER_RIGHT, 1.0)
	for i in 5:
		s._process(STEP)
	_check(s.shots > 0, "the right trigger fires")
	pad.call(JOY_AXIS_TRIGGER_RIGHT, 0.0)
	var key := InputEventJoypadButton.new()
	key.button_index = JOY_BUTTON_RIGHT_SHOULDER
	key.pressed = true
	key.set_meta("pad", true)
	s._process(STEP)
	s.controls.feed(key)
	s._process(STEP)
	_check(s._now["reloading"], "and the bumper reloads")
	s.controls.free()
	s.controls = null
	s.free()


## Stephen could not tell that a gun loads, and could hold a breath for ever.
func _rounds_and_breath() -> void:
	RangeScreen.trying = {"id": "dray_courier", "parts": [], "seed": 3}
	var s := await _open()
	for i in 60:
		s.step({}, STEP)
	_check(s._rounds.text.begins_with("12 / 12"), "the rounds are shown: %s" % s._rounds.text)
	var clicks := 0
	for i in 400:
		s.step({"trigger": i % 6 < 2}, STEP)
		clicks += s._now["events"].filter(func(e: Array) -> bool: return e[0] == "Empty").size()
	_check(s._now["loaded"] == 0 and clicks > 0 and s._rounds.text.begins_with("Empty"), "an empty gun clicks and says so: %s, %d" % [s._rounds.text, clicks])
	var held_at := s.model.transform
	s.step({"reload": true}, STEP)
	for i in 12:
		s.step({}, STEP)
	_check(s._rounds.text == "Loading" and s.model.transform.basis.y.angle_to(held_at.basis.y) > 0.3, "it is turned up to be loaded")
	for i in 120:
		s.step({}, STEP)
	_check(s._now["loaded"] == 12, "and is full again")
	var calm := 0.0
	var tired := 0.0
	var held := 0
	for i in 400:
		s.step({"aim": true, "breath": true}, STEP)
		if s._now["winded"] >= 1.0:
			held = i
		var off := Vector2(s._now["sway"][0], s._now["sway"][1]).length()
		if held == 0 and i > 20:
			calm = maxf(calm, off)
		elif held > 0:
			tired = maxf(tired, off)
	_check(held * STEP > 4.0 and held * STEP < 6.0, "a breath lasts about five seconds: %.1f" % (held * STEP))
	_check(tired > calm * 5.0, "and then the sights wander: %.2f after %.2f" % [tired, calm])
	s.free()


func _range() -> void:
	RangeScreen.trying = {"id": "ostrell_p9", "parts": ["sight_window"], "seed": 3}
	var s := await _open()
	_shoot(s, true, 160)
	_check(s.shots >= 8, "aimed shots were fired: %d" % s.shots)
	_check(s.holes.size() == s.shots, "one hole for each shot: %d of %d" % [s.holes.size(), s.shots])
	var aimed := RangeGun.group(s.holes, s.metres)
	_check(aimed < 0.6, "aimed shots stay together at 25 m: %.2f m" % aimed)
	_check(s.model.visible and s._scope.closeness == 0.0, "a window sight is looked at, not through a tube")
	s.go_to(100)
	_check(s.shots == 0 and s.holes.is_empty() and s._paper.holes.is_empty(), "a new distance is a new paper")
	s.go_to(25)
	for i in 60:
		s.step({}, STEP)
	_shoot(s, false, 160)
	_check(RangeGun.group(s.holes, s.metres) > aimed * 1.5, "shots from the hip spread wider")
	await process_frame
	_check(root.gui_get_focus_owner() != null, "keys have somewhere to start")
	s.free()

	await _by_controller()
	await _rounds_and_breath()
	RangeScreen.trying = {"id": "ostrell_p9", "parts": ["sight_scope26"], "seed": 3}
	s = await _open()
	_shoot(s, true, 40)
	_check(s._scope.closeness == 1.0 and not s.model.visible, "a scope is looked through")
	_check(s._camera.fov < RangeScreen.FOV / 4, "a scope brings the paper closer")
	_shoot(s, false, 40)
	_check(s._scope.closeness == 0.0 and s.model.visible, "lowering the gun leaves the scope")
	s.free()
	_check(RangePaper.points(Vector2.ZERO) == 10 and RangePaper.points(Vector2(0.45, 0)) == 2 and RangePaper.points(Vector2(0.51, 0)) == 0, "points by ring")


func _nothing_to_try() -> void:
	RangeScreen.trying = {}
	var s := await _open()
	_check(s.model == null and not s.is_processing(), "with no gun it says so and does nothing")
	s.free()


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
			var gun := RangeGun.new()
			if not gun.load(id, parts, 0, 500):
				continue
			var zoom: float = gun.step({}, 0.01)["zoom"]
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
