## godot --headless --path client -s res://gear/tests/pack_stow_test.gd
## A real person sits down and stands up again: the pack goes behind the seat without a jump, and comes back.
extends SceneTree

const STEP := 1.0 / 60
const ROOM := 0.40

var _wrong := 0


func _initialize() -> void:
	await process_frame
	_check(PackStow.room_behind("tern", "seat_pilot") > 0.2, "no measured room behind the Tern's pilot")
	_check(PackStow.room_behind("tern", "seat_galley_1") == 0.0, "the Tern's galley stools have no back")
	_check(PackStow.room_behind("nothing", "seat") < 0, "an unknown seat must have no room")
	for set_of: Array in [["body_m", "harrow", "heavy"], ["body_f", "dray", "heavy"], ["body_f2", "reefwright", "light"], ["body_m2", "ostrell", "powered"]]:
		await _sit(set_of[0], set_of[1], set_of[2])
	print("pack stow: 4 packs, %d wrong" % _wrong)
	quit(1 if _wrong else 0)


func _check(ok: bool, what: String) -> void:
	if not ok:
		_wrong += 1
		printerr("FAIL " + what)


func _sit(body: String, maker: String, weight: String) -> void:
	var name := "%s %s on %s" % [maker, weight, body]
	var rig := PersonRig.new()
	rig.auto_update = false
	rig.always_animate = true
	root.add_child(rig)
	rig.set_ground_probe(func(from: Vector3, delta: Vector3) -> Dictionary:
		return {"position": Vector3(from.x, 0, from.z), "normal": Vector3.UP} if from.y >= 0 and from.y + delta.y <= 0 else {})
	rig.set_look("res://assets/character/%s.glb" % body, "res://assets/character/suit_dray_%s.glb" % body, false)
	var held := ArmourModel.wear(rig.get_skeleton(), ArmourModel.BONES, maker, weight, "pack", [], 0.2, 0.05, body)
	var pack := held.filter(func(h: Node3D) -> bool: return h.name.ends_with("chest"))[0].get_child(0) as Node3D
	var hoses := held.filter(func(h: Node3D) -> bool: return h.name.ends_with("hose"))
	_check(hoses.size() == (1 if maker == "harrow" else 0), "%s: %d hose nodes" % [name, hoses.size()])
	var stow := PackStow.new()
	stow.set_process(false)
	rig.add_child(stow)
	stow.set_up(rig, held)
	stow.room = ROOM
	var worn := pack.transform
	var last := Vector3.INF
	var speed := Vector3.ZERO
	var worst := 0.0
	for i in 360:
		var seated := i >= 60 and i < 210
		rig.set_motion(Vector3.ZERO, Basis.IDENTITY, Vector3.ZERO, 6 if seated else 0, 0.0, 0.0)
		rig.advance(STEP)
		rig.get_skeleton().force_update_all_bone_transforms()  # no frames go by here to do it
		for h in held:
			if h is BoneAttachment3D:
				h.on_skeleton_update()
		stow.step(STEP)
		var now := pack.global_position
		if i > 5:                                  # a jump is a sudden change of speed
			worst = maxf(worst, (now - last - speed).length())
		if i > 0:
			speed = now - last
		last = now
		if i == 200:
			_check(stow.is_stowed() and pack.visible, name + ": not hung up")
			var skeleton := rig.get_skeleton()
			var hips := skeleton.global_transform * skeleton.get_bone_global_pose(skeleton.find_bone("pelvis")).origin
			var box := _box(pack)
			_check(absf(box.position.z - hips.z - ROOM) < 0.02, "%s: starts %.2f m behind the hips, not %.2f" % [name, box.position.z - hips.z, ROOM])
			_check(box.position.y > 0.05, "%s: hangs %.2f m from the floor" % [name, box.position.y])
			_check(hoses.all(func(h: Node3D) -> bool: return not h.visible), name + ": the hoses still show")
	_check(worst < 0.02, "%s: jumped %.3f m in one frame" % [name, worst])
	_check(pack.get_parent() == held.filter(func(h: Node3D) -> bool: return h.name.ends_with("chest"))[0] and pack.transform.is_equal_approx(worn), name + ": did not come back to the wearer")
	_check(hoses.all(func(h: Node3D) -> bool: return h.visible), name + ": the hoses did not come back")
	stow.room = -1.0
	for i in 60:
		rig.set_motion(Vector3.ZERO, Basis.IDENTITY, Vector3.ZERO, 6, 0.0, 0.0)
		rig.advance(STEP)
		stow.step(STEP)
	_check(not pack.visible, name + ": shows where there is no room")
	stow.room = 0.0                                # a stool
	for i in 90:
		rig.set_motion(Vector3.ZERO, Basis.IDENTITY, Vector3.ZERO, 6, 0.0, 0.0)
		rig.advance(STEP)
		stow.step(STEP)
	_check(pack.visible and pack.transform.is_equal_approx(worn), name + ": came off on a stool")
	rig.free()


func _box(node: Node3D) -> AABB:
	var out := AABB()
	for m: MeshInstance3D in node.find_children("*", "MeshInstance3D", true, false) + ([node] if node is MeshInstance3D else []):
		var b := m.global_transform * m.get_aabb()
		out = b if out.size == Vector3.ZERO else out.merge(b)
	return out
