## godot --headless --path client -s res://gear/tests/mixed_armour_test.gd
## Shoulder plates of one maker beside helmets of another, on the game's own people, who aim a rifle all about:
## the plates keep out of the helmet and its collar, and make way for them without a jump.
extends SceneTree

const STEP := 1.0 / 60
## Metres a point of the plate may be inside a helmet or a collar.
const DEEP := 0.085
## Metres per frame that the speed of a plate's edge may change by, beyond what the shoulder under it does.
const JUMP := 0.012
const PAIRS := [["harrow_heavy", "harrow_medium"], ["dray_heavy", "harrow_heavy"], ["ostrell_heavy", "reefwright_heavy"], ["calloway_heavy", "ostrell_heavy"], ["ostrell_powered", "ostrell_powered"]]

var _wrong := 0
var _leant := 0.0 ## the most that any pack gave way to a belt


func _initialize() -> void:
	await process_frame
	for body: String in BodyFit.PEOPLE:
		for pair: Array in PAIRS:
			await _aim(body, pair[0], pair[1])
		await _beside_chest(body)
		await _pack_and_thighs(body)
	_check(_leant > 0.03, "no belt pushes any pack (%.3f)" % _leant)
	_whole()
	print("mixed armour: %d pairs on 4 people, %d wrong" % [PAIRS.size(), _wrong])
	quit(1 if _wrong else 0)


func _check(ok: bool, what: String) -> void:
	if not ok:
		_wrong += 1
		printerr("FAIL " + what)


func _aim(body: String, helmet: String, arms: String) -> void:
	var name := "%s arms beside a %s helmet on %s" % [arms, helmet, body]
	var rig := PersonRig.new()
	rig.auto_update = false
	rig.always_animate = true
	root.add_child(rig)
	rig.set_ground_probe(func(from: Vector3, delta: Vector3) -> Dictionary:
		return {"position": Vector3(from.x, 0, from.z), "normal": Vector3.UP} if from.y >= 0 and from.y + delta.y <= 0 else {})
	rig.set_look("res://assets/character/%s.glb" % body, "res://assets/character/suit_dray_%s.glb" % body, true)
	var skeleton := rig.get_skeleton()
	# The arms first, so that the plates have to notice the helmet by themselves.
	var worn := _wear(skeleton, body, arms, "arms")
	var caps := []
	for h in worn:
		if h.get_child(0) is ShoulderCap:
			caps.append(h.get_child(0))
	var hat := _wear(skeleton, body, helmet, "helmet")
	var rooms := HeadRoom.of(skeleton)
	_check(caps.size() == 2 and rooms.size() == 2, "%s: %d plates and %d things to keep out of" % [name, caps.size(), rooms.size()])
	var gun := GunModel.new()
	rig.tool_mount().add_child(gun)
	gun.build("dray_no20")
	rig.set_gun(gun.to_local(gun.point("hand_left").global_position), gun.eye_shouldered(true, true), 1.0, 1.0)
	var worst := 0.0
	var without := 0.0
	var jump := 0.0
	var last := {}
	for i in 240:
		var t := i * STEP
		rig.set_motion(Vector3.ZERO, Basis.IDENTITY, Vector3.ZERO, 0, 0.6 * sin(t * 2), 0.6 * cos(t * 2))
		rig.advance(STEP)
		skeleton.force_update_all_bone_transforms()
		for cap: ShoulderCap in caps:
			cap.step(STEP)
			var parent := skeleton.get_bone_global_pose(skeleton.get_bone_parent(cap._bone))
			var plain := parent * ShoulderCap.where(skeleton, cap._bone, cap._hang)
			var now := parent * cap.transform
			if i % 6 == 0:
				worst = maxf(worst, _deepest(skeleton, cap, rooms, now))
				without = maxf(without, _deepest(skeleton, cap, rooms, plain))
			# What making way adds to where the edge is.
			var edge := (now * cap._corners[0]) - (plain * cap._corners[0])
			if i > 60 and last.has(cap):
				jump = maxf(jump, (edge - last[cap][0] - last[cap][1]).length())
			last[cap] = [edge, edge - last[cap][0] if last.has(cap) else Vector3.ZERO]
	_check(worst < DEEP, "%s: a plate is %.3f m inside (%.3f if it did not make way)" % [name, worst, without])
	_check(jump < JUMP, "%s: a plate jumps by %.3f m" % [name, jump])
	if OS.has_environment("SAY"):
		print("%s: %.3f, without %.3f, jump %.4f" % [name, worst, without, jump])
	for h in hat:
		h.queue_free()
	_check(HeadRoom.of(skeleton).is_empty(), name + ": a helmet that is off is still in the way")
	for cap: ShoulderCap in caps:
		cap.step(STEP)
		_check(cap.transform.is_equal_approx(ShoulderCap.where(skeleton, cap._bone, cap._hang)), name + ": the plate does not go back when the helmet is off")
	rig.free()
	await process_frame


func _wear(skeleton: Skeleton3D, body: String, set_name: String, slot: String) -> Array[Node3D]:
	var w := set_name.split("_")
	return ArmourModel.wear(skeleton, ArmourModel.BONES, w[0], w[1], slot, [], 0.2, 0.05, body)


func _deepest(skeleton: Skeleton3D, cap: ShoulderCap, rooms: Array, at: Transform3D) -> float:
	var worst := 0.0
	for room: HeadRoom in rooms:
		var into := room.frame(skeleton, false)
		for i in cap._corners.size():
			worst = maxf(worst, room.depth(into * (at * cap._corners[i])).length())
	return worst


## Nothing that is part of a shoulder plate lies down on the arm, where it would stay behind when the arm goes up.
func _whole() -> void:
	for file in ResourceLoader.list_directory("res://assets/gear/armour"):
		if not file.ends_with("_arms.glb"):
			continue
		var piece := (load("res://assets/gear/armour/" + file) as PackedScene).instantiate()
		for part: String in ["shoulder_l", "shoulder_r"]:
			var cap := piece.find_child(part, true, false)
			for m: MeshInstance3D in ([cap] if cap is MeshInstance3D else []) + (cap.find_children("*", "MeshInstance3D", true, false) if cap else []):
				_check(m.get_aabb().position.y > -0.16, "%s: %s reaches %.2f m down the arm" % [file, part, -m.get_aabb().position.y])
		piece.free()


## Another maker's chest plate stands where the shoulder plate would lie, so the plate makes way for it too.
func _beside_chest(body: String) -> void:
	var without := 0.0
	var with := 0.0
	var person := (load("res://assets/character/suit_dray_%s.glb" % body) as PackedScene).instantiate() as Node3D
	root.add_child(person)
	var skeleton := person.find_children("*", "Skeleton3D", true, false)[0] as Skeleton3D
	for arms_set: String in ["harrow_heavy", "calloway_medium", "ostrell_heavy", "reefwright_heavy"]:
		for chest_set: String in ["harrow_heavy", "reefwright_heavy", "dray_heavy", "ostrell_medium"]:
			skeleton.reset_bone_poses()
			skeleton.remove_meta(HeadRoom.NAME)
			var arms := _wear(skeleton, body, arms_set, "arms")
			var chest := _wear(skeleton, body, chest_set, "chest")
			var rooms := HeadRoom.of(skeleton)
			_check(rooms.size() == 1, "%s: a %s chest plate is not something to keep out of" % [body, chest_set])
			for pose: String in ["stand", "sit", "aim", "run"]:
				GearPoses.strike(skeleton, pose)
				skeleton.force_update_all_bone_transforms()
				for h in arms:
					if h.get_child(0) is ShoulderCap:
						var cap := h.get_child(0) as ShoulderCap
						var parent := skeleton.get_bone_global_pose(skeleton.get_bone_parent(cap._bone))
						cap._new = true
						cap._rooms = [null]
						cap.step(STEP)
						with = maxf(with, _deepest(skeleton, cap, rooms, parent * cap.transform))
						without = maxf(without, _deepest(skeleton, cap, rooms, parent * ShoulderCap.where(skeleton, cap._bone, cap._hang)))
			for h in arms + chest:
				h.free()
	person.free()
	await process_frame
	if OS.has_environment("SAY"):
		print("%s beside a chest: %.3f, without making way %.3f" % [body, with, without])
	_check(without > 0.01 and with < without * 0.6, "%s: the plates lie %.3f m inside a chest plate, %.3f without making way" % [body, with, without])


## A pack leans out of the pouches on a belt that turns into it, and hangs straight without one. A thigh plate slides
## down and off a bent hip, and lies where it was made with the leg straight.
func _pack_and_thighs(body: String) -> void:
	var person := (load("res://assets/character/suit_dray_%s.glb" % body) as PackedScene).instantiate() as Node3D
	root.add_child(person)
	var skeleton := person.find_children("*", "Skeleton3D", true, false)[0] as Skeleton3D
	var most := 0.0
	for pack_set: String in ["dray_heavy", "ostrell_heavy"]:
		var pack := _wear(skeleton, body, pack_set, "pack")
		var ride: PackRide = pack[0].get_child(0)
		_check(ride.lean() == 0.0, body + ": a pack leans with no belt under it")
		for chest_set: String in ["ostrell_heavy", "harrow_heavy", "dray_heavy"]:
			var chest := _wear(skeleton, body, chest_set, "chest")
			for pose: String in ["aim", "aim_up", "aim_down", "run"]:
				GearPoses.strike(skeleton, pose)
				skeleton.force_update_all_bone_transforms()
				ride._new = true
				ride.step(STEP)
				most = maxf(most, ride.lean())
				_check(ride.lean() <= PackRide.MOST, body + ": a pack leans too far")
				ride._seen.fill(Transform3D(Basis.IDENTITY, Vector3.INF))
				_check(absf(ride.wanted() - ride.lean()) < 0.001, "%s: the pack does not lean as far as the %s belt pushes" % [body, chest_set])
			for h in chest:
				h.free()
		for h in pack:
			h.free()
	_leant = maxf(_leant, most)
	var legs := _wear(skeleton, body, "ostrell_heavy", "legs")
	var plates := legs.filter(func(h: Node3D) -> bool: return h.get_child(0) is ThighPlate)
	_check(plates.size() == 2, "%s: %d thigh plates" % [body, plates.size()])
	for h: Node3D in plates:
		var plate := h.get_child(0) as ThighPlate
		skeleton.reset_bone_poses()
		plate._follow()
		_check(plate.transform.is_equal_approx(plate._rest), body + ": a thigh plate is off its place on a straight leg")
		skeleton.set_bone_pose_rotation(plate._bone, skeleton.get_bone_rest(plate._bone).basis.get_rotation_quaternion() * Quaternion(plate._across, -0.9))
		plate._hand = -1
		plate._follow()
		var slid := (plate.transform.origin - plate._rest.origin).dot(plate._down)
		skeleton.set_bone_pose_rotation(plate._bone, skeleton.get_bone_rest(plate._bone).basis.get_rotation_quaternion() * Quaternion(plate._across, 0.9))
		plate._follow()
		slid = maxf(slid, (plate.transform.origin - plate._rest.origin).dot(plate._down))
		_check(slid > 0.03, "%s: a thigh plate slides only %.3f m on a bent hip" % [body, slid])
	person.free()
	await process_frame
