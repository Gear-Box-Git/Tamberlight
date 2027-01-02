## godot --headless --fixed-fps 60 --path client -s res://gear/tests/gun_handling_test.gd
## Guns in the hands of a whole person, told of as the server tells of them: loaded, broken off, changed and worked.
## Nothing jumps, the hand is on what it moves, things happen in order, and nothing is left behind.
extends SceneTree

const DRUMS := ["ostrell_pd3", "ostrell_p9", "reef_tide", "dray_no20", "dray_steward"]
const BEGINS := 1.0
## How much the way of a hand or a gun may change from one frame to the next, metres at 60 frames a second.
const JERK := 0.055
## From the middle of the palm to what it carries. A round is at the end of the fingers.
const IN_HAND := 0.085
## The order of things (ANI-005).
const ORDER := {
	"Magazine": ["old magazine out", "hand empty", "new magazine in hand", "new magazine in"],
	"Tube": ["round in hand", "round in", "round in hand", "round in"],
	"Break": ["open", "round in hand", "round in", "shut"],
}

var _wrong := 0
var _told := {}
var _ent: Ent
var _people: Node
var _rig: PersonRig
var _camera: Camera3D
var _book: Node
var _own := false
var _hands := {}
var _lower := false
var _still: Array[Vector3] = []


class Ent:
	extends Node3D
	var people := {}
	var seats := {}
	var ships := {}

	func body_of(_id: int) -> String:
		return "body_f"

	func has_helmet_on(_id: int) -> bool:
		return false


func _initialize() -> void:
	_run.call_deferred()


func _run() -> void:
	_book = root.get_node("Game")
	_camera = Camera3D.new()
	root.add_child(_camera)
	_camera.position = Vector3(0, 1.5, -4)
	var guns: Array[String] = []
	for file in DirAccess.get_files_at("res://assets/gear/guns"):
		if file.ends_with(".glb.import"):
			guns.append(file.trim_suffix(".glb.import"))
	for gun in guns:
		await _loads(gun, [], true, 1.0)
		await _loads(gun, [], false, 1.0)
	for gun: String in DRUMS:
		await _loads(gun, ["mag_drum"], true, 1.0)
	for gun: String in ["ostrell_p9", "kettle_twelve", "harrow_breaker"]:
		await _loads(gun, [], true, 2.2) # with a bad arm
	for gun: String in ["ostrell_p9", "ostrell_sp2", "kettle_twelve", "harrow_breaker", "kettle_pocket", "harrow_torch"]:
		for share: float in [0.15, 0.5, 0.8]:
			for how: String in ["switch", "away", "down", "again"]:
				await _broken_off(gun, share, how)
	await _climbs()
	await _nobody_says()
	await _told_early()
	for gun: String in ["ostrell_p9", "ostrell_sp2", "ostrell_pd3"]:
		await _last_shot(gun)
	for gun: String in ["harrow_breaker", "harrow_tamper", "dray_porter"]:
		await _pumps(gun)
	for gun: String in GunModel.BY_HAND:
		if GunModel.BY_HAND[gun] != "pump":
			for own: bool in [false, true]:
				for how: String in ["still", "shot", "early", "lowered", "switch", "away", "cleared"] + (["loaded"] if GunModel.BY_HAND[gun] == "lever" else []):
					await _works(gun, how, own)
	print("gun handling: %d guns, %d wrong" % [guns.size(), _wrong])
	quit(1 if _wrong or guns.size() < 28 else 0)


func _check(ok: bool, what: String) -> void:
	if not ok:
		_wrong += 1
		if not _told.has(what):
			_told[what] = true
			printerr("FAIL " + what)


func _start(gun: String, parts: Array, own := false) -> Dictionary:
	_ent = Ent.new()
	root.add_child(_ent)
	_people = load("res://fight/fight_people.gd").new(_ent)
	root.add_child(_people)
	_rig = PersonRig.new()
	_rig.auto_update = false
	_rig.always_animate = true
	_ent.add_child(_rig)
	_rig.set_ground_probe(func(from: Vector3, delta: Vector3) -> Dictionary:
		return {"position": Vector3(from.x, 0, from.z), "normal": Vector3.UP} if from.y >= 0 and from.y + delta.y <= 0 else {})
	_rig.set_look("res://assets/character/body_f.glb", "res://assets/character/suit_dray_body_f.glb", false)
	_ent.people[1] = _rig
	_people.hold(1, [gun, parts], "Ready")
	_own = own
	_hands = {"sway": 0.0, "loaded": 5, "reloading": false}
	return _book.call("gun", gun, PackedStringArray(parts))


func _end() -> void:
	_people.free()
	_ent.free()


func _frame(stance := 0) -> float:
	await process_frame
	var dt := root.get_process_delta_time()
	_rig.set_motion(Vector3.ZERO, Basis.IDENTITY, Vector3.ZERO, stance, 0.0, 0.0)
	if _own:
		_people.mine("Lowered" if _lower else "Ready", _hands, _people.spec_of(1))
	_people.step(dt, 1 if _own else -1, [1, 1, 1, 1, 1, 1], _camera)
	_rig.advance(dt)
	return dt


## What the server says while a gun is loaded: [seconds, event].
func _script(spec: Dictionary, empty: bool, slow: float) -> Array:
	var s: float = spec["reload"] * slow
	var all: Array = {"Magazine": [[0.3, "MagazineOut"], [0.7, "MagazineIn"]] + ([[0.9, "Worked"], [1.0, "ReloadDone"]] if empty else [[0.86, "ReloadDone"]]),
		"Break": [[0.25, "Opened"], [0.75, "RoundIn"], [1.0, "Closed"], [1.0, "ReloadDone"]],
		"Tube": [[1.0, "RoundIn"], [2.0, "RoundIn"]] + ([[2.0, "Worked"]] if empty else []) + [[2.0, "ReloadDone"]]}[spec["feed"]]
	return all.map(func(e: Array) -> Array: return [e[0] * s, e[1]])


func _carried() -> Node3D:
	for n: Node3D in _rig.left_mount().get_children():
		if n.is_visible_in_tree() and not n.is_queued_for_deletion():
			return n
	return null


## Follows a hand or a gun, and says how much its way changed since the last frame.
class Path:
	var was := Vector3.INF
	var by := Vector3.INF
	var worst := 0.0

	func go(at: Vector3, dt: float) -> void:
		if was != Vector3.INF:
			var now := (at - was) / dt / 60.0
			if by != Vector3.INF:
				worst = maxf(worst, (now - by).length())
			by = now
		was = at


func _gap(of: Node3D) -> float:
	var palm: Vector3 = _rig.left_mount().global_position
	var near := INF
	for m: MeshInstance3D in ([of] if of is MeshInstance3D else []) + of.find_children("*", "MeshInstance3D", true, false):
		if m.mesh != null and m.is_visible_in_tree():
			for p in m.mesh.get_faces():
				near = minf(near, palm.distance_to(m.global_transform * p))
	return near


func _loads(id: String, parts: Array, empty: bool, slow: float) -> void:
	var spec := _start(id, parts)
	var name := "%s%s, %s%s" % [id, " with a drum" if parts else "", "empty" if empty else "part used", ", slowly" if slow > 1.0 else ""]
	for i in int(BEGINS * 60):
		await _frame()
	var gun: GunModel = _people.gun_of(1)
	_people.gun_event(1, "ReloadStarted", 0, false, empty)
	var todo := _script(spec, empty, slow)
	var seconds: float = spec["reload"] * slow
	var order: Array[String] = []
	var note := func(what: String) -> void:
		if order.is_empty() or order.back() != what:
			order.append(what)
	var hand := Path.new()
	var holds := Path.new()
	var apart := 0.0
	var at := 0.0
	var went := 0.0 # when the new magazine went in
	var early := 0.0 # how far the bolt was let go before that
	var inside := false
	var mag := gun.point("mag")
	while at < seconds * (2.0 if spec["feed"] == "Tube" else 1.0) + 0.7:
		while not todo.is_empty() and at >= todo[0][0]:
			var e: String = todo.pop_front()[1]
			_people.gun_event(1, e, 0)
			if spec["feed"] != "Magazine" and e == "RoundIn":
				note.call("round in")
		at += await _frame()
		hand.go(_rig.left_mount().global_position, 1.0 / 60.0)
		holds.go(_rig.tool_mount().global_position, 1.0 / 60.0)
		var has := _carried()
		if has != null and Engine.get_process_frames() % 6 == 0:
			apart = maxf(apart, _gap(has))
		if spec["feed"] == "Magazine":
			var off: float = mag.transform.origin.distance_to(gun._rest["mag"].origin)
			_check(not (has != null and mag.visible), name + ": two magazines")
			if has != null:
				note.call("new magazine in hand" if "hand empty" in order else "old magazine out")
			elif not mag.visible and not order.is_empty():
				note.call("hand empty")
			elif mag.visible and off < 0.002 and not order.is_empty() and order.back() == "new magazine in hand":
				note.call("new magazine in")
				went = at
			if gun.id in GunLoading.STAYS_BACK and empty and at > 0.1 and went == 0.0:
				early = maxf(early, 0.025 - gun.point("bolt").transform.origin.distance_to(gun._rest["bolt"].origin))
			if at < 0.66 * seconds:
				_check(went == 0.0, name + ": the new magazine is in before it is")
		else:
			if has != null:
				note.call("round in hand")
			if gun.point("barrels"):
				var hangs := rad_to_deg(gun.point("barrels").transform.basis.get_rotation_quaternion().angle_to(gun._rest["barrels"].basis.get_rotation_quaternion()))
				if order.is_empty() and hangs > 20.0:
					note.call("open")
				elif not order.is_empty() and order.back() == "round in" and hangs < 0.5:
					note.call("shut")
		var palm := gun.to_local(_rig.left_mount().global_position)
		# The only gun that is held from above has a casing this far each way from its barrel.
		inside = inside or id == "harrow_torch" and absf(palm.x) < 0.0795 and absf(palm.y) < 0.0795 and palm.z < -0.06
	_check(order == ORDER[spec["feed"]], "%s: the order was %s" % [name, order])
	_check(hand.worst < JERK, "%s: the hand jumps by %.0f mm" % [name, hand.worst * 1000])
	_check(holds.worst < JERK, "%s: the gun jumps by %.0f mm" % [name, holds.worst * 1000])
	_check(apart < IN_HAND, "%s: what the hand carries is %.0f mm from it" % [name, apart * 1000])
	_check(early < 0.001, "%s: the bolt is let go before the magazine is in" % name)
	_check(not inside, name + ": the hand goes through the gun")
	_check(_rig.left_mount().get_child_count() == 0 and gun.unsettled().is_empty() and gun.loading.away == 0.0, name + ": not as it was at the end")
	_end()


## Loading ends at this share of it: for another gun, none, a fall, or to begin again.
func _broken_off(id: String, share: float, how: String) -> void:
	var spec := _start(id, [])
	var name := "%s, %s at %d%%" % [id, how, share * 100]
	for i in int(BEGINS * 60):
		await _frame()
	_people.gun_event(1, "ReloadStarted", 0, false, true)
	var seconds: float = spec["reload"]
	var todo := _script(spec, true, 1.0).filter(func(e: Array) -> bool: return e[0] <= share * seconds)
	var at := 0.0
	var hand := Path.new()
	var holds := Path.new()
	var barrels := Path.new()
	var done := false
	var again := false
	while at < share * seconds + (1.5 if how != "again" else 0.3):
		while not todo.is_empty() and at >= todo[0][0]:
			_people.gun_event(1, todo.pop_front()[1], 0)
		if not done and at >= share * seconds:
			done = true
			match how:
				"switch":
					_people.hold(1, ["ostrell_lr9", []], "Ready")
				"away":
					_people.hold(1, null, "Lowered")
				"down":
					_people.set_how(1, "Down")
					_people.hold(1, null, "Lowered")
				"again":
					_people.gun_of(1).loading.stop()
		if how == "again" and done and not again and at >= share * seconds + 0.1:
			again = true
			_people.gun_event(1, "ReloadStarted", 0, false, true)
		at += await _frame()
		hand.go(_rig.left_mount().global_position, 1.0 / 60.0)
		holds.go(_rig.tool_mount().global_position, 1.0 / 60.0)
		var gun: GunModel = _people.gun_of(1)
		if gun != null and gun.point("barrels"):
			barrels.go(gun.point("barrels").transform * Vector3(0, 0, -0.2), 1.0 / 60.0)
	_check(hand.worst < JERK, "%s: the hand jumps by %.0f mm" % [name, hand.worst * 1000])
	_check(holds.worst < JERK, "%s: the gun jumps by %.0f mm" % [name, holds.worst * 1000])
	_check(barrels.worst < JERK, "%s: the barrels jump by %.0f mm" % [name, barrels.worst * 1000])
	if how != "again":
		_check(_rig.left_mount().get_child_count() == 0, name + ": something is stuck to the hand")
		_check((_people.gun_of(1) != null) == (how == "switch"), name + ": not the gun it should be")
	_end()


func _climbs() -> void:
	for id: String in ["ostrell_p9", "harrow_breaker"]:
		var spec := _start(id, [])
		for i in int(BEGINS * 60):
			await _frame()
		_people.gun_event(1, "ReloadStarted", 0, false, true)
		var at := 0.0
		while at < spec["reload"] * 1.2:
			at += await _frame(3)
			_check(_carried() == null, id + ": something in a hand that is on a ladder")
		_end()


## A hand in the backpack stops loading, and only the player's own numbers tell.
func _nobody_says() -> void:
	var spec := _start("ostrell_p9", [], true)
	for i in int(BEGINS * 60):
		await _frame()
	_hands["reloading"] = true
	_hands["loaded"] = 0
	_people.gun_event(1, "ReloadStarted", 0, false, true)
	var at := 0.0
	var told := false
	while at < spec["reload"] * 0.5 + 0.5:
		at += await _frame()
		if not told and at > spec["reload"] * 0.3:
			told = true
			_people.gun_event(1, "MagazineOut", 0)
		if at > spec["reload"] * 0.5:
			_hands["reloading"] = false
	var gun: GunModel = _people.gun_of(1)
	_check(not gun.loading.active and gun.loading.away == 0.0, "broken off without a word: still loading")
	_check(not gun.point("mag").visible and _carried() == null, "broken off without a word: a magazine out of nowhere")
	_end()


## What is said of the next gun while the last one is still going down is not lost.
func _told_early() -> void:
	_start("ostrell_p9", [])
	for i in int(BEGINS * 60):
		await _frame()
	_people.hold(1, ["kettle_twelve", []], "Ready")
	await _frame()
	_people.gun_event(1, "ReloadStarted", 0, false, true)
	_check(_people.gun_of(1).id == "kettle_twelve" and _people.gun_of(1).loading.active, "the next gun is not loaded when it is told of at once")
	_end()


## After the last round the bolt stays back at once. It does not shut and open again.
func _last_shot(id: String) -> void:
	var spec := _start(id, [], true)
	for i in int(BEGINS * 60):
		await _frame()
	var gun: GunModel = _people.gun_of(1)
	gun.show_event(&"Shot", 0, spec["gap"])
	_hands["loaded"] = 0
	var far := 0.0
	var shuts := 0.0
	for i in 40:
		await _frame()
		var back := gun.point("bolt").transform.origin.distance_to(gun._rest["bolt"].origin)
		far = maxf(far, back)
		shuts = maxf(shuts, far - back)
	_check(far > 0.02 and shuts < 0.005, "%s: after the last shot the bolt comes %.0f mm forward again" % [id, shuts * 1000])
	_end()


## A pump moves only with the hand on it: after a shot, after loading, and when a shot stopped the loading.
func _pumps(id: String) -> void:
	var spec := _start(id, [])
	for i in int(BEGINS * 60):
		await _frame()
	var gun: GunModel = _people.gun_of(1)
	var off := func() -> float: return _rig.left_mount().global_position.distance_to(gun.point("hand_left").global_position)
	var still: float = off.call()
	for share: float in [2.0, 1.5]:
		_people.gun_event(1, "ReloadStarted", 0, false, true)
		var at := 0.0
		var todo := _script(spec, true, 1.0).filter(func(e: Array) -> bool: return e[0] < share * spec["reload"] - 0.01)
		todo += [[share * spec["reload"], "Worked"], [share * spec["reload"], "ReloadDone"]] if share < 2.0 else _script(spec, true, 1.0).slice(todo.size())
		var worst := 0.0
		var far := 0.0
		while at < share * spec["reload"] + 1.0:
			while not todo.is_empty() and at >= todo[0][0]:
				_people.gun_event(1, todo.pop_front()[1], 0)
			at += await _frame()
			var back := gun.point("pump").transform.origin.distance_to(gun._rest["pump"].origin)
			far = maxf(far, back)
			if back > 0.006:
				worst = maxf(worst, off.call() - still)
		_check(far > 0.05 and worst < 0.02, "%s: the pump moves %.0f mm, with the hand %.0f mm off it" % [id, far * 1000, worst * 1000])
	_end()


## The middle of the right palm. The gun hangs on `tool_mount`, which stays when this hand leaves the grip.
func _right_palm() -> Vector3:
	var k := _rig.get_skeleton()
	var at := func(bone: String) -> Vector3: return k.global_transform * k.get_bone_global_pose(k.find_bone(bone)).origin
	return (at.call("hand_r") as Vector3).lerp(at.call("middle_01_r"), 0.75)


## A lever or a bolt moves only under the right hand, and the gun stays where it is meanwhile.
func _works(id: String, how: String, own: bool) -> void:
	var spec := _start(id, [], own)
	var name := "%s, %s, %s" % [id, how, "own" if own else "another's"]
	for i in int(BEGINS * 60):
		await _frame()
	var gun: GunModel = _people.gun_of(1)
	var piece := "lever" if GunModel.BY_HAND[id] == "lever" else "bolt"
	var grip := gun.to_local(_right_palm())
	match how:
		"loaded":
			gun.loading.begin(true, spec["reload"])
			gun.show_event(&"RoundIn")
			gun.show_event(&"Worked")
			gun.show_event(&"ReloadDone")
		"cleared":
			gun.show_event(&"Cleared")
		"still":
			_still.clear() # they breathe and shift their weight, so the gun is compared with itself at the same moment
		_:
			gun.show_event(&"Shot", 0, spec["gap"])
	var hand := Path.new()
	var miss := 0.0
	var moved := 0.0
	var off := 0.0
	for i in 110:
		if i == 18:
			match how:
				"early":
					gun.show_event(&"Shot", 0, spec["gap"])
				"lowered":
					_lower = true
					_people.hold(1, [id, []], "Lowered")
				"switch":
					_people.hold(1, ["ostrell_p9", []], "Ready")
				"away":
					_people.hold(1, null, "Lowered")
		await _frame()
		_rig.get_skeleton().force_update_all_bone_transforms()
		var palm := _right_palm()
		hand.go(palm, 1.0 / 60.0)
		if how == "still":
			_still.append(_rig.tool_mount().global_position)
		elif how in ["shot", "early", "cleared"]:
			off = maxf(off, _rig.tool_mount().global_position.distance_to(_still[i]))
		if is_instance_valid(gun) and _people.gun_of(1) == gun:
			var node := gun.point(piece)
			var tip := Vector3(0.04, -0.03, 0.02) if piece == "bolt" else Vector3(0, -0.07, 0.2)
			var far: float = (node.transform * tip).distance_to(gun._rest[piece] * tip)
			moved = maxf(moved, far)
			if far > 0.004:
				miss = maxf(miss, _nearest(node, palm))
	_lower = false
	_check(moved > 0.03 or how == "still", "%s: the %s does not move" % [name, piece])
	_check(miss < 0.04, "%s: the %s moves %.0f mm from the hand" % [name, piece, miss * 1000])
	_check(hand.worst < JERK, "%s: the right hand jumps by %.0f mm" % [name, hand.worst * 1000])
	_check(off < 0.02, "%s: the gun moves %.0f mm" % [name, off * 1000])
	if how in ["shot", "early", "cleared", "loaded"]:
		_check(gun.to_local(_right_palm()).distance_to(grip) < 0.005, name + ": the hand is not back on the grip")
	_end()


## From a point to the skin of a piece, metres.
func _nearest(of: Node3D, to: Vector3) -> float:
	var near := INF
	for m: MeshInstance3D in ([of] if of is MeshInstance3D else []) + of.find_children("*", "MeshInstance3D", true, false):
		var at := m.global_transform.affine_inverse() * to
		for p in m.mesh.get_faces():
			near = minf(near, at.distance_to(p))
	return near
