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
	for body: String in BodyFit.PEOPLE:
		await _fit(body)
		_neck(body)
		_ankles(body)
	await _hoses()
	_collars()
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
	at["shoulder_r"] = at["upper_arm_r"]
	at["shoulder_l"] = at["upper_arm_l"]
	for part: String in at:
		if part.begins_with("shoulder"):
			bones[part] = "B-upper_arm" + part.right(2)
			continue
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
	bones["knee_r"] = bones["shin_r"]
	bones["knee_l"] = bones["shin_l"]
	return bones


func _box(held: Node3D) -> AABB:
	var out := AABB()
	for mesh: MeshInstance3D in held.find_children("*", "MeshInstance3D", true, false):
		var b := mesh.global_transform * mesh.get_aabb()
		out = b if out.size == Vector3.ZERO else out.merge(b)
	return out


func _look(person: Skeleton3D, held: Array[Node3D], name: String) -> void:
	if name.ends_with("helmet"):
		_check(held.any(func(h: Node3D) -> bool: return h.name.get_slice("_", 1) == "chest"), "%s: nothing closes the neck between helmet and collar" % name)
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
	for h in held:
		h.free()
	# The cup stays over the front of the knee: once it swung down with the shin and left the knee bare.
	for weight: String in ["dray_light", "harrow_medium", "ostrell_powered", "calloway_light", "reefwright_heavy"]:
		person.reset_bone_poses()
		var worn := ArmourModel.wear(person, bones, weight.get_slice("_", 0), weight.get_slice("_", 1), "legs")
		var cups := worn.filter(func(h: Node3D) -> bool: return h.name.begins_with("legs_knee"))
		_check(cups.size() == 2, weight + ": a knee without a cup of its own")
		for bend: float in [0.0, 0.8, 1.6, 2.2]:
			person.set_bone_pose_rotation(shin, Quaternion(person.get_bone_global_rest(person.get_bone_parent(shin)).basis.inverse() * Vector3.LEFT, bend) * person.get_bone_rest(shin).basis.get_rotation_quaternion())
			await process_frame
			await process_frame
			var joint := person.get_bone_global_pose(shin).origin
			var out := _box(cups.filter(func(h: Node3D) -> bool: return h.name.ends_with("_r"))[0]).get_center() - joint
			var middle := Vector3.FORWARD.rotated(Vector3.LEFT, bend * 0.5)
			_check(rad_to_deg(out.angle_to(middle)) < 35.0 and out.length() < 0.16, "%s: bent by %.1f the cup is %.0f degrees off the knee, %.2f m out" % [weight, bend, rad_to_deg(out.angle_to(middle)), out.length()])
		for h in worn:
			h.free()
	person.reset_bone_poses()


## Inside a collar, under the helmet, lies nothing that is bare metal: flat metal there glares white in the sun.
func _collars() -> void:
	for maker: String in ["harrow", "ostrell", "dray"]:
		for weight: String in ["light", "medium", "heavy"]:
			var name := "%s_%s_helmet" % [maker, weight]
			var whole := (load("res://assets/gear/armour/%s.glb" % name) as PackedScene).instantiate() as Node3D
			root.add_child(whole)
			var top := -INF
			var what := ""
			for mesh: MeshInstance3D in whole.find_children("*", "MeshInstance3D", true, false):
				if not ("chest" in mesh.name or "chest" in mesh.get_parent().name):
					continue
				for s in mesh.mesh.get_surface_count():
					var faces := mesh.mesh.surface_get_arrays(s)
					var at: PackedVector3Array = faces[Mesh.ARRAY_VERTEX]
					var order: PackedInt32Array = faces[Mesh.ARRAY_INDEX]
					for i in range(0, order.size(), 3):
						var hit: Variant = Geometry3D.ray_intersects_triangle(mesh.global_transform.affine_inverse() * Vector3(0.05, 3, 0.02), Vector3.DOWN, at[order[i]], at[order[i + 1]], at[order[i + 2]])
						if hit != null and (hit as Vector3).y > top:
							top = (hit as Vector3).y
							what = mesh.mesh.surface_get_material(s).resource_name
			_check(what == "rubber", "%s: the collar is filled with '%s', not rubber" % [name, what])
			whole.free()


## Harrow's hoses keep still at rest, swing when the wearer jumps, settle again, and make way for a raised arm.
func _hoses() -> void:
	var person := (load("res://assets/character/suit_dray_body_m.glb") as PackedScene).instantiate() as Node3D
	root.add_child(person)
	var skeleton := person.find_children("*", "Skeleton3D", true, false)[0] as Skeleton3D
	for weight: String in ["light", "medium", "heavy"]:
		person.position = Vector3.ZERO
		GearPoses.strike(skeleton, "rest")
		var held := ArmourModel.wear(skeleton, ArmourModel.BONES, "harrow", weight, "pack", [], 0.2, 0.05, "body_m")
		var hose: HoseSwing
		for h in held:
			for s: Node in h.find_children("*", "Node3D", true, false):
				hose = s as HoseSwing if s is HoseSwing else hose
		_check(hose != null, "harrow %s: a hose that does not swing" % weight)
		if hose == null:
			continue
		hose.set_process(false)
		await process_frame
		var look := (hose.get_parent().get_child(0) if hose.get_parent().get_child(0) is MeshInstance3D else hose.get_parent().find_children("*", "MeshInstance3D", true, false)[0]) as MeshInstance3D
		var swing := func() -> Vector3: return (look.get_surface_override_material(0) as ShaderMaterial).get_shader_parameter("swing")
		for i in 60:
			hose.step(1.0 / 60)
		var still: Vector3 = swing.call()
		_check(still.length() < 0.02, "harrow %s: the hose hangs %.3f m from where it was made" % [weight, still.length()])
		var most := 0.0
		for i in 30:
			person.position.y += 0.05 if i < 15 else -0.05
			await process_frame
			hose.step(1.0 / 60)
			most = maxf(most, (swing.call() as Vector3).distance_to(still))
		_check(most > 0.004 and most <= HoseSwing.MOST + 0.001, "harrow %s: the hose swung %.3f m in a jump" % [weight, most])
		for i in 180:
			hose.step(1.0 / 60)
		_check((swing.call() as Vector3).distance_to(still) < 0.001, "harrow %s: the hose did not settle" % weight)
		GearPoses.strike(skeleton, "reach")
		skeleton.force_update_all_bone_transforms()
		for i in 60:
			hose.step(1.0 / 60)
		var gives: PackedVector3Array = (look.get_surface_override_material(0) as ShaderMaterial).get_shader_parameter("push_right")
		var furthest := 0.0
		for v in gives:
			furthest = maxf(furthest, v.length())
		_check(furthest > 0.03 and furthest < HoseSwing.FURTHEST + 0.001, "harrow %s: the hose gives way %.3f m to a raised arm" % [weight, furthest])
		for h in held:
			h.free()
	person.free()


## With the head tipped well forward, cloth covers all the skin between the helmet and the collar.
func _neck(body: String) -> void:
	var person := (load("res://assets/character/%s.glb" % body) as PackedScene).instantiate() as Node3D
	root.add_child(person)
	var skeleton := person.find_children("*", "Skeleton3D", true, false)[0] as Skeleton3D
	var held := ArmourModel.wear(skeleton, ArmourModel.BONES, "ostrell", "light", "helmet", [], 0.2, 0.05, body)
	var seals := held.filter(func(h: Node3D) -> bool: return h.name == "helmet_seal")
	_check(seals.size() == 1, "%s: no cloth at the neck" % body)
	if seals:
		var seal := seals[0] as MeshInstance3D
		var skin := person.find_child("skin_head", true, false) as MeshInstance3D
		_check(seal.skin == skin.skin and seal.get_node_or_null(seal.skeleton) == skeleton, "%s: the neck cloth does not bend with the neck" % body)
		var joint := skeleton.get_bone_global_rest(skeleton.find_bone("head")).origin
		var cloth: PackedInt32Array = seal.mesh.surface_get_arrays(0)[Mesh.ARRAY_INDEX]
		var covered := {}
		for i in cloth:
			covered[i] = true
		var at: PackedVector3Array = skin.mesh.surface_get_arrays(0)[Mesh.ARRAY_VERTEX]
		var bare := 0
		for i in at.size():
			if at[i].y < joint.y - 0.045 or at[i].z > joint.z + 0.05 and at[i].y < joint.y + 0.03:
				bare += 0 if covered.has(i) else 1
		_check(bare == 0, "%s: %d points of the neck and chin are bare" % [body, bare])
		ArmourModel.set_layer(held, PersonRig.OWN_HEAD_LAYER)
		_check(person.find_children("*", "MeshInstance3D", true, false).filter(func(m: MeshInstance3D) -> bool: return m.layers == PersonRig.OWN_HEAD_LAYER).size() >= 3, "%s: the wearer would see the inside of the helmet" % body)
	person.free()


## The trouser legs reach into every maker's boots, all the way round, and end inside them.
func _ankles(body: String) -> void:
	var person := (load("res://assets/character/suit_dray_%s.glb" % body) as PackedScene).instantiate() as Node3D
	root.add_child(person)
	var skeleton := person.find_children("*", "Skeleton3D", true, false)[0] as Skeleton3D
	var legs := _corners(person.find_child("suit_pressure", true, false) as MeshInstance3D)
	var ankles := _corners(person.find_child("ankles", true, false) as MeshInstance3D)
	for maker: String in ["harrow", "ostrell", "reefwright", "calloway", "dray"]:
		for weight: String in ["light", "medium", "heavy", "powered"]:
			if weight == "powered" and maker != "ostrell":
				continue
			var held := ArmourModel.wear(skeleton, ArmourModel.BONES, maker, weight, "boots", [], 0.2, 0.05, body)
			for side: String in ["l", "r"]:
				var shaft := PackedVector3Array()
				for h in held:
					if h.name == "boots_shin_" + side:
						for m: MeshInstance3D in h.find_children("*", "MeshInstance3D", true, false):
							shaft.append_array(person.global_transform.affine_inverse() * m.global_transform * _corners(m))
				var box := AABB(shaft[0], Vector3.ZERO)
				for p in shaft:
					box = box.expand(p)
				var middle := box.get_center()
				# Highest point and widest reach of the boot, lowest and widest of the cloth, in twelve directions.
				var top := _round(shaft, middle, func(p: Vector3) -> float: return p.y)
				var low := _round(ankles, middle, func(p: Vector3) -> float: return -p.y)
				var high := _round(ankles, middle, func(p: Vector3) -> float: return p.y)
				var hem := _round(legs, middle, func(p: Vector3) -> float: return -p.y)
				var at_rim := func(p: Vector3) -> float: return Vector2(p.x - middle.x, p.z - middle.z).length() if absf(p.y - box.end.y + 0.02) < 0.012 else 0.0
				var boot := _round(shaft, middle, at_rim)
				var cloth := _round(ankles, middle, at_rim)
				var who := "%s: %s %s boots, %s" % [body, maker, weight, side]
				for i in 12:
					_check(-low[i] < top[i] - 0.01, "%s: a gap of %.0f mm between trouser leg and boot" % [who, 1000 * (-low[i] - top[i])])
					_check(-hem[i] < high[i], "%s: a gap between trouser leg and ankle" % who)
					_check(boot[i] == 0.0 or cloth[i] < boot[i], "%s: the cloth is %.0f mm outside the boot" % [who, 1000 * (cloth[i] - boot[i])])
			for h in held:
				h.free()
	person.free()


func _corners(mesh: MeshInstance3D) -> PackedVector3Array:
	var out := PackedVector3Array()
	for i in mesh.mesh.get_surface_count():
		out.append_array(mesh.mesh.surface_get_arrays(i)[Mesh.ARRAY_VERTEX])
	return out


## The most of something in each of twelve directions round the leg at `middle`.
func _round(points: PackedVector3Array, middle: Vector3, of: Callable) -> Array[float]:
	var out: Array[float] = []
	out.resize(12)
	out.fill(-INF)
	for p in points:
		if signf(p.x) == signf(middle.x):
			var i := posmod(int(floor(atan2(p.z - middle.z, p.x - middle.x) / TAU * 12)), 12)
			out[i] = maxf(out[i], of.call(p))
	return out


## On the game's own people: every part finds its bone, the soft layers take a maker's cloth, and a shoulder cap
## stays on top of the shoulder when the arm comes up to aim.
func _fit(body: String) -> void:
	var person := (load("res://assets/character/suit_dray_%s.glb" % body) as PackedScene).instantiate() as Node3D
	root.add_child(person)
	var skeleton := person.find_children("*", "Skeleton3D", true, false)[0] as Skeleton3D
	SuitLook.dress(person, "harrow")
	var suit := person.find_child("suit_pressure", true, false) as MeshInstance3D
	_check(suit.get_surface_override_material(0) is ShaderMaterial, "%s: the pressure suit kept its own cloth" % body)
	SuitLook.dress(person, "dray")
	_check(suit.get_surface_override_material(0) == null, "%s: the pressure suit did not go back to Dray" % body)
	for slot in ArmourModel.SLOTS:
		_check(ArmourModel.wear(skeleton, ArmourModel.BONES, "harrow", "heavy", slot, [], 0.2, 0.05, body).size() > 0, "%s: nothing to wear for %s" % [body, slot])
	await process_frame
	var feet := AABB()
	for h: Node3D in skeleton.find_children("boots_foot_*", "BoneAttachment3D", true, false):
		feet = _box(h) if feet.size == Vector3.ZERO else feet.merge(_box(h))
	_check(absf(feet.position.y + 0.022) < 0.008, "%s: soles should be 22 mm under the bare foot, are at %.3f" % [body, feet.position.y])
	var cap := (skeleton.find_child("arms_shoulder_r", true, false) as Node3D).get_child(0) as ShoulderCap
	var arm := skeleton.find_child("arms_upper_arm_r", true, false) as Node3D
	var cap_was := cap.global_basis.y
	var arm_was := arm.global_basis.y
	GearPoses.strike(skeleton, "aim")
	await process_frame
	await process_frame
	var cap_turn := cap_was.angle_to(cap.global_basis.y)
	var arm_turn := arm_was.angle_to(arm.global_basis.y)
	_check(cap_turn > 0.1 and cap_turn < arm_turn * 0.8, "%s: the shoulder cap turned %.2f while the arm turned %.2f" % [body, cap_turn, arm_turn])
	person.free()
