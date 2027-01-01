## godot --headless --path client -s res://gear/tests/earned_looks_test.gd
## Every look that can be earned by teaching is worn by all four people through FightPeople, as the game does it.
extends SceneTree

const POSES := ["stand", "reach", "aim", "run", "sit", "squat"]
## A fold may open this far between two neighbouring points of the cloth, in metres. A spike opens much further.
const STRETCH := 0.06
## Cloth over the waist may hang this far from the suit. It once caught on the resting forearm, and stood out as a
## spike 0.1 m long when the arm went up.
const STANDS_OFF := 0.07
## Joined triangles of the cloth that may lie folded back on each other with an arm up. Under the arms it was once a
## ragged knot.
const FOLDED := 110

var _wrong := 0


class Room:
	extends Node3D
	var people: Dictionary[int, PersonRig] = {}
	var ships := {}
	var seats := {}
	var bodies := {}
	var helmet := false

	func body_of(id: int) -> String:
		return bodies[id]

	func has_helmet_on(_id: int) -> bool:
		return helmet


func _initialize() -> void:
	await process_frame
	var looks: Array = UiWords.LOOKS.keys()
	_check(looks.size() == 6, "there are six looks")
	for look: String in looks:
		_check(EarnedLooks.one([look], look.get_slice("_", 0)) == look, look + " cannot be worn")
	_check(EarnedLooks.one(["patch_of_tomorrow"], "patch") == "", "a look this game does not know is left out")
	for body: String in ["body_m", "body_f", "body_m2", "body_f2"]:
		await _person(body)
	print("earned looks: %d looks on 4 people, %d wrong" % [looks.size(), _wrong])
	quit(1 if _wrong else 0)


func _check(ok: bool, what: String) -> void:
	if not ok:
		_wrong += 1
		printerr("FAIL " + what)


func _person(body: String) -> void:
	var room := Room.new()
	root.add_child(room)
	var camera := Camera3D.new()
	camera.position = Vector3(0, 1, 5)
	room.add_child(camera)
	var rig := PersonRig.new()
	rig.auto_update = false
	room.add_child(rig)
	rig.set_look("res://assets/character/%s.glb" % body, "res://assets/character/suit_dray_%s.glb" % body, false)
	room.people[7] = rig
	room.bodies[7] = body
	# By its file, because the game's own globals are not there yet when this script is read.
	var crowd: Node = load("res://fight/fight_people.gd").new(room)
	root.add_child(crowd)
	var step := func() -> void: crowd.step(1.0 / 60, 1, [], camera)
	step.call()
	_check(_sewn(rig).is_empty(), body + " starts with nothing earned")

	for jacket: String in EarnedLooks.JACKETS:
		crowd.show_looks(7, ["patch_still_flying", jacket])
		step.call()
		# Both in one frame, while the last ones are still on their way out.
		var on := _sewn(rig)
		_check(on.size() == 2, "%s %s: %d things sewn on" % [body, jacket, on.size()])
		for m: MeshInstance3D in on:
			var cloth := m.mesh.get_surface_count() > 1
			for i in m.mesh.get_surface_count():
				_check((m.get_surface_override_material(i) is ShaderMaterial) == cloth, "%s %s: wrong cloth on %s" % [body, jacket, m.name])
			_check(m.skin != null and m.get_node(m.skeleton) == rig.get_skeleton(), "%s %s does not follow the body" % [body, jacket])
	_check(not _shown(rig, "plates") and not _shown(rig, "pack"), body + ": the jacket goes over the suit and shows its back indoors")
	room.helmet = true
	step.call()
	_check(_shown(rig, "pack") and not _shown(rig, "plates"), body + ": the air pack comes back with the helmet")
	room.helmet = false
	step.call()
	_check(not _shown(rig, "pack"), body + ": and goes with it")
	_trimmed(rig, body)
	var off := _stands_off(rig, body)
	_check(off < STANDS_OFF, "%s: the jacket stands %.3f m off the waist" % [body, off])
	for m: MeshInstance3D in _sewn(rig):
		for pose: String in POSES:
			GearPoses.strike(rig.get_skeleton(), pose)
			var worst := _stretch(m, rig.get_skeleton())
			_check(worst < STRETCH, "%s %s: the cloth opens %.3f m when it should bend (%s)" % [body, m.name, worst, pose])
			if m.mesh.get_surface_count() > 1 and pose in ["reach", "aim"]:
				var folds := _folded(m, rig.get_skeleton())
				if OS.has_environment("SAY"):
					print(body, " ", pose, " folded ", folds)
				_check(folds < FOLDED, "%s: %d folds in the cloth (%s)" % [body, folds, pose])

	# Armour on the chest or arms goes over a jacket, and there is one patch, on whatever is outermost.
	var all := ["patch_first_lesson", "paint_wingman_white", "jacket_instructor"]
	crowd.show_looks(7, all)
	crowd.wear(7, [["dray_medium_legs", 0]])
	step.call()
	_check(_sewn(rig).size() == 2 and _printed(rig) == 0, body + ": a jacket goes with armoured legs")
	for file in ResourceLoader.list_directory("res://assets/gear/armour"):
		if not file.ends_with("_arms.glb"):
			continue
		var arms := file.get_basename()
		crowd.wear(7, [[arms, 0]])
		step.call()
		_check(_sewn(rig).size() + _printed(rig) == 1, "%s in %s: %d patches sewn and %d on plates" % [body, arms, _sewn(rig).size(), _printed(rig)])
	crowd.wear(7, [["dray_medium_chest", 0]])
	step.call()
	_check(_sewn(rig).size() == 1, body + ": chest armour covers the jacket and not the patch")
	crowd.wear(7, [])
	crowd.show_looks(7, [])
	step.call()
	for part: String in ["suit_pressure", "ring_neck"]:
		_check(not _whole(rig, part).is_empty() and _whole(rig, part) == _worn(rig, part), "%s: %s is whole again without a jacket" % [body, part])
	_check(_sewn(rig).is_empty() and _shown(rig, "plates") and _shown(rig, "pack"), body + ": all of it comes off")
	crowd.free()

	# With teaching on and fighting on foot off, looks are worn just the same.
	var fight: Node = load("res://fight/fight.gd").new(null, room, camera)
	fight._on_event({"type": "Wears", "who": 7, "looks": all})
	fight._process(1.0 / 60)
	_check(not fight.on and _sewn(rig).size() == 2, body + ": looks are worn without any fighting")
	for part: Node in [fight.people, fight.fx, fight.hud, fight]:
		part.free()
	room.free()
	await process_frame


func _sewn(rig: PersonRig) -> Array:
	return rig.get_skeleton().get_children().filter(func(n: Node) -> bool:
		return n is MeshInstance3D and not n.is_queued_for_deletion() and n.mesh.resource_path.contains("/looks/"))


## How many plates have a patch on them.
func _printed(rig: PersonRig) -> int:
	var plates := {}
	for m: MeshInstance3D in rig.get_skeleton().find_children("*", "MeshInstance3D", true, false):
		var top: Node = m
		while top.get_parent() != rig.get_skeleton():
			top = top.get_parent()
		if top.is_queued_for_deletion():
			continue
		for i in m.get_surface_override_material_count():
			var mat := m.get_surface_override_material(i) as ShaderMaterial
			if mat != null and mat.get_shader_parameter("patch") != null and mat.get_shader_parameter("patch_wide") > 0.0:
				plates[top] = true
	return plates.size()


func _shown(rig: PersonRig, part: String) -> bool:
	return rig.find_children(part + "*", "MeshInstance3D", true, false).any(func(m: MeshInstance3D) -> bool:
		return m.visible and (m.get_meta(&"whole", m.mesh) as Mesh).resource_path.contains("suit_dray"))


func _worn(rig: PersonRig, part: String) -> PackedInt32Array:
	return (rig.find_child(part, true, false) as MeshInstance3D).mesh.surface_get_arrays(0)[Mesh.ARRAY_INDEX]


func _whole(rig: PersonRig, part: String) -> PackedInt32Array:
	var m: MeshInstance3D = rig.find_child(part, true, false)
	return (m.get_meta(&"whole", m.mesh) as Mesh).surface_get_arrays(0)[Mesh.ARRAY_INDEX]


## The suit came through the jacket at armpits and collar, so it is not drawn there. Legs, waist and wrists stay.
func _trimmed(rig: PersonRig, body: String) -> void:
	var m: MeshInstance3D = rig.find_child("suit_pressure", true, false)
	var at: PackedVector3Array = m.mesh.surface_get_arrays(0)[Mesh.ARRAY_VERTEX]
	var skeleton := rig.get_skeleton()
	var spot := func(bone: String) -> Vector3: return skeleton.get_bone_global_rest(skeleton.find_bone(bone)).origin
	var near := func(index: PackedInt32Array, p: Vector3) -> int:
		var n := 0
		for i in index:
			n += int(at[i].distance_to(p) < 0.09)
		return n
	for side: String in ["_l", "_r"]:
		var pit: Vector3 = spot.call("upperarm" + side) - Vector3(0, 0.1, 0)
		_check(near.call(_whole(rig, "suit_pressure"), pit) > 100 and near.call(_worn(rig, "suit_pressure"), pit) == 0, "%s: no suit under the jacket at the armpit" % body)
		for bone: String in ["thigh", "calf", "foot"]:
			var p: Vector3 = spot.call(bone + side)
			_check(near.call(_whole(rig, "suit_pressure"), p) == near.call(_worn(rig, "suit_pressure"), p), "%s: the suit is whole at the %s" % [body, bone])


## How many joined triangles lie folded back on each other in this pose.
func _folded(m: MeshInstance3D, skeleton: Skeleton3D) -> int:
	var bones := _bones(m, skeleton)
	var folds := 0
	for s in m.mesh.get_surface_count():
		if s == m.mesh.get_surface_count() - 1:
			break # the knitted bands are rolled in on purpose
		var arrays := m.mesh.surface_get_arrays(s)
		var now := _posed(arrays, bones)
		var rest: PackedVector3Array = arrays[Mesh.ARRAY_VERTEX]
		var index: PackedInt32Array = arrays[Mesh.ARRAY_INDEX]
		var beside := {}
		for t in range(0, index.size(), 3):
			var n := (now[index[t + 1]] - now[index[t]]).cross(now[index[t + 2]] - now[index[t]]).normalized()
			for e in 3:
				var a := rest[index[t + e]].snapped(Vector3.ONE * 0.0001)
				var b := rest[index[t + (e + 1) % 3]].snapped(Vector3.ONE * 0.0001)
				if beside.has([b, a]) and n.dot(beside[[b, a]]) < -0.2:
					folds += 1
				beside[[a, b]] = n
	return folds


func _bones(m: MeshInstance3D, skeleton: Skeleton3D) -> Array[Transform3D]:
	var bones: Array[Transform3D] = []
	for b in m.skin.get_bind_count():
		var bone := m.skin.get_bind_bone(b)
		if bone < 0:
			bone = skeleton.find_bone(m.skin.get_bind_name(b))
		bones.append(skeleton.get_bone_global_pose(bone) * m.skin.get_bind_pose(b))
	return bones


func _posed(arrays: Array, bones: Array[Transform3D]) -> PackedVector3Array:
	var rest: PackedVector3Array = arrays[Mesh.ARRAY_VERTEX]
	var which: PackedInt32Array = arrays[Mesh.ARRAY_BONES]
	var weight: PackedFloat32Array = arrays[Mesh.ARRAY_WEIGHTS]
	var each := which.size() / rest.size()
	var now := PackedVector3Array()
	now.resize(rest.size())
	for v in rest.size():
		var p := Vector3.ZERO
		for k in range(v * each, v * each + each):
			if weight[k] > 0.0:
				p += bones[which[k]] * rest[v] * weight[k]
		now[v] = p
	return now


## The furthest that two joined points of the cloth move apart in this pose.
func _stretch(m: MeshInstance3D, skeleton: Skeleton3D) -> float:
	var bones := _bones(m, skeleton)
	var worst := 0.0
	for s in m.mesh.get_surface_count():
		var arrays := m.mesh.surface_get_arrays(s)
		var rest: PackedVector3Array = arrays[Mesh.ARRAY_VERTEX]
		var index: PackedInt32Array = arrays[Mesh.ARRAY_INDEX]
		var now := _posed(arrays, bones)
		for t in range(0, index.size(), 3):
			for e in 3:
				var a := index[t + e]
				var b := index[t + (e + 1) % 3]
				worst = maxf(worst, now[a].distance_to(now[b]) - rest[a].distance_to(rest[b]))
	return worst


## The furthest that the cloth between hips and chest is from the suit under it, arms left out.
func _stands_off(rig: PersonRig, body: String) -> float:
	var skeleton := rig.get_skeleton()
	var top := skeleton.get_bone_global_rest(skeleton.find_bone("spine_03")).origin.y
	var suit: MeshInstance3D = rig.find_child("suit_pressure", true, false)
	var under := {}
	for p in _trunk(suit, skeleton, 0.2): # with what is not drawn, for its points are still there
		(under.get_or_add(Vector3i((p / STANDS_OFF).floor()), []) as Array).append(p)
	var jacket: MeshInstance3D = _sewn(rig).filter(func(m: MeshInstance3D) -> bool: return m.mesh.get_surface_count() > 1)[0]
	var cloth := _trunk(jacket, skeleton, 0.02)
	_check(cloth.size() > 500 and under.size() > 50, body + ": the cloth over the waist is there")
	var worst := 0.0
	for p in cloth:
		if p.y > top:
			continue
		var near := INF
		var cell := Vector3i((p / STANDS_OFF).floor())
		for i in 27:
			for q: Vector3 in under.get(cell + Vector3i(i % 3 - 1, i / 3 % 3 - 1, i / 9 - 1), []):
				near = minf(near, p.distance_to(q))
		worst = maxf(worst, near)
	return worst


## Points at rest with no more than this much of an arm in them.
func _trunk(m: MeshInstance3D, skeleton: Skeleton3D, most: float) -> PackedVector3Array:
	var arms := {}
	for b in m.skin.get_bind_count():
		var bone := m.skin.get_bind_bone(b)
		var called := str(m.skin.get_bind_name(b)) if bone < 0 else skeleton.get_bone_name(bone)
		if called.get_slice("_", 0) in ["upperarm", "lowerarm", "hand"]:
			arms[b] = true
	var out := PackedVector3Array()
	for s in m.mesh.get_surface_count():
		var arrays := m.mesh.surface_get_arrays(s)
		var at: PackedVector3Array = arrays[Mesh.ARRAY_VERTEX]
		var each: int = arrays[Mesh.ARRAY_BONES].size() / at.size()
		for v in at.size():
			var arm := 0.0
			for k in range(v * each, v * each + each):
				if arms.has(arrays[Mesh.ARRAY_BONES][k]):
					arm += arrays[Mesh.ARRAY_WEIGHTS][k]
			if arm <= most:
				out.append(at[v])
	return out
