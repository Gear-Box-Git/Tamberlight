## godot --headless --path client -s res://gear/tests/armour_model_test.gd
## Hangs every armour piece on a skeleton that rests with its arms straight out, then bends it.
extends SceneTree

var _wrong := 0


func _initialize() -> void:
	await process_frame
	var person := Skeleton3D.new()
	root.add_child(person)
	var bones := _build(person)
	var count := 0
	for maker: String in ["harrow", "ostrell", "reefwright", "calloway", "dray"]:
		for weight: String in ["light", "medium", "heavy", "powered"]:
			if weight == "powered" and maker != "ostrell":
				continue
			for slot in ArmourModel.SLOTS:
				count += 1
				var held := ArmourModel.wear(person, bones, maker, weight, slot)
				await process_frame
				_check(held.size() > 0, "%s %s %s has nothing to hang" % [maker, weight, slot])
				_look(person, held, "%s %s %s" % [maker, weight, slot])
				for h in held:
					h.free()
	await _bend(person, bones)
	print("armour: %d pieces, %d wrong" % [count, _wrong])
	quit(1 if _wrong or count != 96 else 0)


func _check(ok: bool, what: String) -> void:
	if not ok:
		_wrong += 1
		printerr("FAIL " + what)


## A 1.80 m person with arms straight out. Bones are turned at odd angles, as exporters like to do.
func _build(person: Skeleton3D) -> Dictionary:
	var at := {"hips": Vector3(0, 0.96, 0), "spine": Vector3(0, 1.08, 0), "chest": Vector3(0, 1.22, 0), "head": Vector3(0, 1.52, 0)}
	for s: String in ["_r", "_l"]:
		var x := 1.0 if s == "_r" else -1.0
		at["upper_arm" + s] = Vector3(0.19 * x, 1.42, 0.01)
		at["forearm" + s] = Vector3(0.47 * x, 1.42, 0.01)
		at["hand" + s] = Vector3(0.72 * x, 1.42, 0.01)
		at["thigh" + s] = Vector3(0.095 * x, 0.93, 0)
		at["shin" + s] = Vector3(0.1 * x, 0.50, 0)
		at["foot" + s] = Vector3(0.1 * x, 0.095, 0)
	var parents := {"spine": "hips", "chest": "spine", "head": "chest", "upper_arm": "chest", "forearm": "upper_arm", "hand": "forearm", "thigh": "hips", "shin": "thigh", "foot": "shin"}
	var bones := {}
	for part: String in at:
		var bone := person.add_bone("B-" + part)
		bones[part] = "B-" + part
		var whole := Transform3D(Basis.from_euler(Vector3(0.3 * bone, 1.1 * bone, 0.2)), at[part])
		var limb := part.trim_suffix("_l").trim_suffix("_r")
		if parents.has(limb):
			var up: String = parents[limb]
			var parent := person.find_bone("B-" + up + (part.right(2) if up in ["upper_arm", "forearm", "thigh", "shin"] else ""))
			person.set_bone_parent(bone, parent)
			whole = person.get_bone_global_rest(parent).affine_inverse() * whole
		person.set_bone_rest(bone, whole)
	person.reset_bone_poses()
	return bones


func _box(held: Node3D) -> AABB:
	var out := AABB()
	for mesh: MeshInstance3D in held.find_children("*", "MeshInstance3D", true, false):
		var b := mesh.global_transform * mesh.get_aabb()
		out = b if out.size == Vector3.ZERO else out.merge(b)
	return out


func _look(person: Skeleton3D, held: Array[Node3D], name: String) -> void:
	for h in held:
		var box := _box(h)
		var middle := box.get_center()
		var part := h.name.get_slice("_", 1)
		if h.name.ends_with("_r") or h.name.ends_with("_l"):
			_check(signf(middle.x) == (1.0 if h.name.ends_with("_r") else -1.0), "%s: %s is on the wrong side" % [name, h.name])
		match part:
			"head":
				_check(middle.y > 1.55, "%s: helmet at %s" % [name, middle])
			"forearm":
				_check(absf(middle.x) > 0.47 and absf(middle.y - 1.42) < 0.08, "%s: forearm not along the arm, at %s" % [name, middle])
			"hand":
				_check(absf(middle.x) > 0.70 and absf(middle.y - 1.42) < 0.08, "%s: hand not past the wrist, at %s" % [name, middle])
			"foot":
				_check(middle.z < -0.02 and box.position.y > -0.03, "%s: boot must point forward and stand on the floor, at %s" % [name, box])
		if name.ends_with("pack") and part == "chest" and not name.begins_with("harrow"):
			_check(middle.z > 0.1, "%s: pack must be on the back, at %s" % [name, middle])


## The plate stays with its bone when the knee bends.
func _bend(person: Skeleton3D, bones: Dictionary) -> void:
	var held := ArmourModel.wear(person, bones, "dray", "medium", "legs")
	var shin := person.find_bone(bones["shin_r"])
	var plate: Node3D = held.filter(func(h: Node3D) -> bool: return h.name == "legs_shin_r")[0]
	await process_frame
	var before := person.get_bone_global_pose(shin).affine_inverse() * plate.global_transform.origin
	var was := _box(plate).get_center()
	person.set_bone_pose_rotation(shin, Quaternion(Vector3.RIGHT, 1.2) * person.get_bone_pose_rotation(shin))
	await process_frame
	await process_frame
	var after := person.get_bone_global_pose(shin).affine_inverse() * plate.global_transform.origin
	_check(before.distance_to(after) < 0.001 and was.distance_to(_box(plate).get_center()) > 0.05, "the shin plate did not follow the knee")
