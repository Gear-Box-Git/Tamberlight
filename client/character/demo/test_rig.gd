extends SceneTree
## Headless checks of PersonRig. Exit code 1 if any fails.

const BODY := "res://assets/character/body_m.glb"
const SUIT := "res://assets/character/suit_dray_body_m.glb"
const Course := preload("res://character/demo/course.gd")
const DT := 1.0 / 60.0

var failed := 0
var steps := []


func _initialize() -> void:
	await process_frame
	_twisted_rests()
	_wrong_facing()
	_first_person()
	_footfalls()
	_small_jumps()
	_rebase()
	_hands()
	_faces()
	_fighting()
	_clothes()
	_extras()
	_sitting()
	_touching()
	await _course()
	print("FAILED: %d" % failed if failed else "all passed")
	quit(1 if failed else 0)


func check(ok: bool, what: String) -> void:
	print("ok    " if ok else "FAIL  ", what)
	failed += int(not ok)


func _rig(body := BODY, suit := SUIT) -> Node3D:
	var rig: Node3D = ClassDB.instantiate("PersonRig")
	rig.auto_update = false
	rig.always_animate = true
	rig.set_ground_probe(_flat)
	root.add_child(rig)
	rig.set_look(body, suit, true)
	return rig


func _flat(from: Vector3, delta: Vector3) -> Dictionary:
	if from.y < 0 or from.y + delta.y > 0:
		return {}
	return {position = from + delta * (from.y / -delta.y), normal = Vector3.UP}


func _walk(rig: Node3D, seconds: float) -> void:
	for i in int(seconds / DT):
		rig.set_motion(Vector3(0, 0, -1.4 * i * DT), Basis.IDENTITY, Vector3(0, 0, -1.4), 0, 0.5, -0.3)
		rig.advance(DT)


## Saves a changed copy of the body and returns its path.
func _variant(file: String, change: Callable) -> String:
	var scene: Node = load(BODY).instantiate()
	change.call(scene.find_children("*", "Skeleton3D", true, false)[0])
	var packed := PackedScene.new()
	packed.pack(scene)
	scene.free()
	ResourceSaver.save(packed, file)
	return file


## The same person with every bone's axes turned some arbitrary way must move identically.
func _twisted_rests() -> void:
	var twist := func(s: Skeleton3D) -> void:
		var rests := range(s.get_bone_count()).map(func(i): return s.get_bone_global_rest(i))
		var turned := range(rests.size()).map(func(i):
			return rests[i] * Transform3D(Basis.from_euler(Vector3(i * 0.7, i * 1.3, i * 2.1)), Vector3.ZERO))
		for i in rests.size():
			var p := s.get_bone_parent(i)
			s.set_bone_rest(i, turned[p].affine_inverse() * turned[i] if p >= 0 else turned[i])
	var plain := _rig()
	var twisted := _rig(_variant("user://twisted.scn", twist))
	_walk(plain, 1.3)
	_walk(twisted, 1.3)
	var a: Skeleton3D = plain.get_skeleton()
	var b: Skeleton3D = twisted.get_skeleton()
	var off := 0.0
	var moved := 0.0
	for i in a.get_bone_count():
		var turn_a := a.get_bone_global_pose(i) * a.get_bone_global_rest(i).affine_inverse()
		var turn_b := b.get_bone_global_pose(i) * b.get_bone_global_rest(i).affine_inverse()
		for v in [Vector3.ZERO, Vector3.ONE]:
			off = maxf(off, (turn_a * v).distance_to(turn_b * v))
			moved = maxf(moved, (turn_a * v).distance_to(v))
	check(off < 0.001, "twisted rest rotations give the same pose (worst %.5f m)" % off)
	check(moved > 0.1, "and that pose is not just the rest pose (%.2f m)" % moved)
	plain.free()
	twisted.free()


func _wrong_facing() -> void:
	print("(one error about toes is expected here)")
	var rig: Node3D = ClassDB.instantiate("PersonRig")
	root.add_child(rig)
	var ok: bool = rig.set_look(_variant("user://back.scn", func(s): s.rotation.y = PI), "", false)
	check(not ok and "toes" in rig.get_error(), "backwards model refused: " + rig.get_error())
	check(rig.get_skeleton() == null, "and nothing of it is shown")
	rig.free()


## Lamps draw every detail level into their shadows unless told otherwise, so only the one on show may cast.
func _one_shadow(rig: Node3D, parts: Dictionary) -> void:
	var casts := func() -> Array:
		return ["boots", "boots_lod1", "boots_lod2"].map(func(n): return parts[n].cast_shadow == GeometryInstance3D.SHADOW_CASTING_SETTING_ON)
	var eye := Camera3D.new()
	root.add_child(eye)
	eye.make_current()
	for far in [[3.0, 0], [12.0, 1], [40.0, 2], [3.0, 0]]:
		eye.global_position = rig.global_position + Vector3(0, 0, far[0])
		rig.advance(0.02)
		check(casts.call() == [0, 1, 2].map(func(i): return i == far[1]), "from %.0f m only detail level %d casts a shadow" % far)
	check(parts["eyes"].cast_shadow == GeometryInstance3D.SHADOW_CASTING_SETTING_OFF, "eyes never do")
	rig.shadows = false
	rig.advance(0.02)
	check(casts.call() == [false, false, false], "somebody told to cast none casts none")
	rig.shadows = true
	rig.advance(0.02)
	check(casts.call() == [true, false, false], "and casts one again")
	eye.free()


func _first_person() -> void:
	var rig := _rig()
	var own := 1 << 19
	var layers := func() -> Dictionary:
		var out := {}
		for m in rig.get_skeleton().find_children("*", "MeshInstance3D", true, false):
			out[str(m.name)] = m
		return out
	rig.set_first_person(true)
	var parts: Dictionary = layers.call()
	check(["skin_head", "eyes", "hair", "helmet"].all(func(n): return parts[n].layers == own), "own head only on the hidden layer")
	check(["gloves", "boots", "suit_pressure"].all(func(n): return parts[n].layers == 1 and parts[n].visible), "own hands, feet and body stay in view")
	check(["skin_head", "helmet"].all(func(n):
		return parts[n].visible and parts[n].cast_shadow == GeometryInstance3D.SHADOW_CASTING_SETTING_ON), "own head still casts a shadow")
	check(not parts["suit_skin"].visible and not parts["skin_hands"].visible, "skin under the suit is not drawn")
	rig.set_helmet(false)
	check(not parts["helmet"].visible and parts["skin_head"].visible, "helmet comes off")
	var wrong := []
	for part: String in parts:
		var hidden := ["helmet", "visor", "ankles", "suit_skin", "skin_hands"].any(func(n): return part.begins_with(n))
		var on_head := ["skin_head", "eyes", "brows", "lashes", "hair", "teeth", "helmet", "visor"].any(func(n): return part.begins_with(n))
		if part.begins_with("@") or parts[part].visible == hidden or (parts[part].layers == own) != on_head:
			wrong.append(part)
	check(parts.has("helmet_lod2") and wrong.is_empty(), "and the same at every distance %s" % [wrong])
	rig.set_first_person(false)
	check(parts["skin_head"].layers == 1, "head is back in third person")
	_one_shadow(rig, parts)
	rig.light_layer = 1 << 10
	check(["skin_head", "gloves"].all(func(n): return parts[n].layers == 1 << 10), "aboard, lit by the ship's own lights")
	rig.set_first_person(true)
	check(parts["skin_head"].layers == own and parts["gloves"].layers == 1 << 10, "and the own head stays hidden there")
	var cam: Camera3D = load("res://character/person_camera.gd").new()
	cam.rig = rig
	cam.third_person = true
	root.add_child(cam)
	cam.snap()
	for i in 60:
		cam.follow(DT)
	var far: float = cam.global_position.z
	cam.wall_probe = func(from: Vector3, move: Vector3, radius: float) -> float:
		return clampf((1.0 - radius - from.z) / move.z, 0.0, 1.0) if move.z > 0.0 else 1.0
	cam.follow(DT)
	check(far > 1.5 and cam.global_position.z < 0.9, "the camera stops at walls it is told of (%.2f, then %.2f m back)" % [far, cam.global_position.z])
	cam.free()
	rig.free()


func _faces() -> void:
	var rig := _rig()
	PersonFace.wear(rig, "body_m", "halvard")
	var head: MeshInstance3D = rig.get_skeleton().find_child("skin_head", true, false)
	check(PersonFace.SHAPES.all(func(n: String) -> bool: return head.find_blend_shape_by_name(n) >= 0), "a head can take every shape a face has")
	check(is_equal_approx(head.get("blend_shapes/jaw"), PersonFace.named("halvard").jaw), "people with names have their own")
	check(PersonFace.made_up("body_f", 7) == PersonFace.made_up("body_f", 7) and PersonFace.made_up("body_f", 7) != PersonFace.made_up("body_f", 8),
			"anyone else's follows from their number")
	rig.free()


func _fighting() -> void:
	var rig := _rig()
	_walk(rig, 0.5)
	var eye := Vector3(0, 0.137, 0.15)
	var mount: Node3D = rig.tool_mount()
	rig.set_gun(Vector3(0, 0.062, -0.32), eye, 1.0, 1.0)
	check(rig.get_aimed() < 1.0, "raising a gun takes a moment")
	_walk(rig, 1.0)
	var off: float = (rig.eye_transform().affine_inverse() * (mount.global_transform * eye)).length()
	check(is_equal_approx(rig.get_aimed(), 1.0) and off < 0.05, "aimed, the sights are at the eye (%.3f m off)" % off)
	rig.clear_gun()
	rig.set_hurt(1, 0, 0, 1)
	_walk(rig, 1.0)
	check(rig.get_aimed() == 0.0, "the gun is put away")
	var lids := func() -> float: return rig.get_skeleton().find_child("skin_head", true, false).get("blend_shapes/shut")
	var most := 0.0
	for i in 80:
		_walk(rig, 0.1)
		most = maxf(most, lids.call())
	check(most > 0.0, "people blink")
	rig.set_down(3)
	_walk(rig, 1.0)
	check(lids.call() == 1.0, "the eyes of the dead are shut")
	rig.set_down(1)
	_walk(rig, 1.5)
	check(lids.call() < 1.0, "and open when they come round")
	check(rig.is_down() and rig.eye_transform().origin.y < 0.5, "whoever is knocked down lies there")
	rig.set_down(0)
	_walk(rig, 1.0)
	check(rig.is_down(), "getting up takes a moment")
	_walk(rig, 1.5)
	check(not rig.is_down() and rig.eye_transform().origin.y > 1.2, "and then they stand again")
	rig.free()


func _clothes() -> void:
	for who: String in ["body_m", "body_f", "body_m2", "body_f2"]:
		var rig := _rig("res://assets/character/%s.glb" % who, "res://assets/character/work_%s.glb" % who)
		var seen := []
		var dyed := false
		for m: MeshInstance3D in rig.get_skeleton().find_children("*", "MeshInstance3D", true, false):
			if m.visible:
				seen.append(str(m.name))
			for i in m.mesh.get_surface_count():
				dyed = dyed or m.mesh.surface_get_material(i).resource_name == "suit"
		check(rig.get_error() == "" and dyed and ["coverall", "boots", "belt", "skin_hands", "coverall_lod2"].all(func(n): return n in seen)
				and not seen.any(func(n): return n.begins_with("suit_skin")), "%s wears work clothes, hands bare, nothing poking through" % who)
		rig.free()


func _extras() -> void:
	# Everything anybody can wear is there on their body, near and far.
	var faces: Dictionary = JSON.parse_string(FileAccess.get_file_as_string(PersonFace.NAMED))
	var known := {}
	for who: String in ["body_m", "body_f", "body_m2", "body_f2"]:
		var scene: Node = load("res://assets/character/extras_%s.glb" % who).instantiate()
		known[who] = scene.find_children("*", "MeshInstance3D", true, false).map(func(m): return str(m.name))
		scene.free()
	for name: String in faces:
		for part: String in faces[name].get("wears", []):
			check(known.values().any(func(k): return part in k), "%s wears a %s, and there is one" % [name, part])
		if faces[name].has("style"):
			check("hair_" + faces[name].style in known["body_f"] and "hair_" + faces[name].style in known["body_f2"], "%s's hair is there" % name)
	for who: String in known:
		var men := who.begins_with("body_m")
		check(("beard_full" in known[who]) == men and "hat_knit" in known[who], "%s has what fits them" % who)
	var rig := _rig("res://assets/character/body_m.glb", "res://assets/character/suit_dray_body_m.glb")
	PersonFace.wear(rig, "body_m", "hollis")
	var shown := func(part: String) -> bool:
		return rig.get_skeleton().find_children(part + "*", "MeshInstance3D", true, false).any(func(m): return m.visible)
	var other := _rig("res://assets/character/body_f.glb", "res://assets/character/suit_dray_body_f.glb")
	PersonFace.wear(other, "body_f", "nadia")
	var hair: Array = other.get_skeleton().find_children("hair*", "MeshInstance3D", true, false).filter(func(m): return m.mesh.get_surface_count() > 0)
	check(not hair.is_empty() and hair.all(func(m): return str(m.name).begins_with("hair_bob")), "one head of hair at a time")
	check(other.find_children("*", "MeshInstance3D", true, false).all(func(m): return m.mesh != null), "a face leaves no part without a mesh")
	other.free()
	rig.set_helmet(false)
	check(shown.call("beard_short") and shown.call("glasses_up"), "a beard and the glasses on top show")
	check(not shown.call("hat"), "nothing shows that they do not wear")
	rig.set_helmet(true)
	check(shown.call("beard_short") and not shown.call("glasses_up"), "glasses on top come off for a helmet, a beard stays")
	rig.set_first_person(true)
	check(rig.get_skeleton().find_child("beard_short", true, false).layers != rig.light_layer, "nobody sees their own beard from inside")
	check(not rig.add_parts("res://assets/character/none.glb", ["hat_knit"]) and rig.get_error() != "", "a model that is not there is an error, not a crash")
	rig.free()


func _sitting() -> void:
	var rig := _rig()
	var pack: Array = rig.get_skeleton().find_children("pack*", "MeshInstance3D", true, false)
	var shown := func(stance: int) -> bool:
		rig.set_motion(Vector3.ZERO, Basis.IDENTITY, Vector3.ZERO, stance, 0.0, 0.0)
		for i in 40:
			rig.advance(DT)
		return pack.any(func(m): return m.visible)
	var before: bool = shown.call(0)
	var seated: bool = shown.call(6)
	var skeleton: Skeleton3D = rig.get_skeleton()
	var hips := (skeleton.global_transform * skeleton.get_bone_global_pose(skeleton.find_bone("pelvis"))).origin
	check(absf(hips.z) < 0.05 and hips.y > 0.5, "sits with the hips over the seat (%s)" % hips)
	check(before and not seated and shown.call(0), "the pack comes off to sit and goes back on")
	var boots: Array = rig.get_skeleton().find_children("boots*", "MeshInstance3D", true, false)
	rig.set_covered(PackedStringArray(["boots", "pack"]))
	rig.set_first_person(true)
	rig.set_first_person(false)
	var under: bool = not boots.is_empty() and not (boots + pack).any(func(m): return m.visible)
	rig.set_covered(PackedStringArray(["suit_pressure", "gloves", "ring_neck"]))
	var skin: Array = rig.get_skeleton().find_children("suit_skin*", "MeshInstance3D", true, false) + rig.get_skeleton().find_children("skin_hands*", "MeshInstance3D", true, false)
	check(skin.any(func(m): return m.visible), "with the pressure suit taken off, the skin suit shows")
	rig.set_covered(PackedStringArray())
	var ankles: Array = rig.get_skeleton().find_children("ankles*", "MeshInstance3D", true, false)
	var bare: bool = not ankles.any(func(m): return m.visible)
	rig.set_covered(PackedStringArray(["boots"]))
	check(not ankles.is_empty() and bare and ankles.all(func(m): return m.visible), "trouser legs go on down when other boots take the place of the suit's own")
	rig.set_covered(PackedStringArray())
	check(under and boots.any(func(m): return m.visible) and shown.call(0), "suit parts stay hidden under armour, and come back")
	rig.free()


## Skins the real meshes of every body in both outfits and looks for hands inside the clothes.
func _touching() -> void:
	for who: String in ["body_m", "body_f", "body_m2", "body_f2"]:
		for wear: String in ["work", "suit_dray"]:
			var rig := _rig("res://assets/character/%s.glb" % who, "res://assets/character/%s_%s.glb" % [wear, who])
			var clothes := ["coverall_lod1"] if wear == "work" else ["suit_pressure_lod1"]
			var hands := ["skin_hands_lod1"] if wear == "work" else ["gloves_lod1"]
			var arm := ["clavicle", "upperarm", "lowerarm", "hand", "thumb", "index", "middle", "ring", "pinky"]
			var worst := {}
			var soles := INF
			for stance: int in [6, 0, 1]:
				for i in 100:
					var go := Vector3.ZERO if stance == 6 else Vector3(0, 0, -1.2)
					rig.set_motion(go * i * DT, Basis.IDENTITY, go, stance, 0.0, 0.0)
					rig.advance(DT)
					if i in [70, 84, 98]:
						var body := _skinned(rig, clothes, func(bone): return not arm.any(func(n): return bone.begins_with(n)), 1)
						for p in _skinned(rig, hands, func(_bone): return true, 5):
							worst[stance] = maxf(worst.get(stance, -INF), _inside(p[0], body))
						for p in _skinned(rig, ["boots_lod1"], func(_bone): return true, 1):
							soles = minf(soles, p[0].y)
			check(worst.values().all(func(d): return d < 0.012), "%s in %s: hands lie on the body, not in it (sitting %.3f, walking %.3f, crouched %.3f m)"
					% [who, wear, worst[6], worst[0], worst[1]])
			check(absf(soles) < 0.01, "and the soles are on the floor (%.3f m)" % soles)
			rig.free()


## [point, normal] of every so many-th vertex that mostly follows a bone `wanted` says yes to, in the person's space.
func _skinned(rig: Node3D, names: Array, wanted: Callable, every: int) -> Array:
	var out := []
	var skeleton: Skeleton3D = rig.get_skeleton()
	for m: MeshInstance3D in skeleton.find_children("*", "MeshInstance3D", true, false):
		if not str(m.name) in names:
			continue
		var turns: Array[Transform3D] = []
		var yes: Array[bool] = []
		for i in m.skin.get_bind_count():
			var bone := skeleton.find_bone(m.skin.get_bind_name(i)) if m.skin.get_bind_name(i) else m.skin.get_bind_bone(i)
			turns.append(skeleton.transform * skeleton.get_bone_global_pose(bone) * m.skin.get_bind_pose(i))
			yes.append(wanted.call(skeleton.get_bone_name(bone)))
		for surface in m.mesh.get_surface_count():
			var a := m.mesh.surface_get_arrays(surface)
			var each: int = a[Mesh.ARRAY_BONES].size() / a[Mesh.ARRAY_VERTEX].size()
			for v in range(0, a[Mesh.ARRAY_VERTEX].size(), every):
				var at := Vector3.ZERO
				var out_of := Vector3.ZERO
				var most := 0
				for k in each:
					var w: float = a[Mesh.ARRAY_WEIGHTS][v * each + k]
					if w > a[Mesh.ARRAY_WEIGHTS][v * each + most]:
						most = k
					if w > 0.0:
						var t := turns[a[Mesh.ARRAY_BONES][v * each + k]]
						at += w * (t * a[Mesh.ARRAY_VERTEX][v])
						out_of += w * (t.basis * a[Mesh.ARRAY_NORMAL][v])
				if yes[a[Mesh.ARRAY_BONES][v * each + most]]:
					out.append([at, out_of.normalized()])
	return out


## How deep a point is under the nearest piece of a surface.
func _inside(p: Vector3, surface: Array) -> float:
	# Pockets, flaps and hems have a back, whose corners face inwards. A point is in the clothes only
	# if all the nearest corners say so.
	var near: Array = []
	for s: Array in surface:
		var d: float = p.distance_squared_to(s[0])
		if d < 0.01:
			near.append([d, (s[0] - p).dot(s[1])])
	if near.is_empty():
		return -1.0
	near.sort_custom(func(a: Array, b: Array) -> bool: return a[0] < b[0])
	return near.slice(0, 6).reduce(func(least: float, n: Array) -> float: return minf(least, n[1]), INF)


func _footfalls() -> void:
	var rig := _rig()
	steps.clear()
	rig.footfall.connect(func(left, position, force): steps.append([left, position, force]))
	_walk(rig, 4.0)
	var alternate := true
	for i in range(1, steps.size()):
		alternate = alternate and steps[i][0] != steps[i - 1][0]
	check(steps.size() >= 5 and alternate, "footfalls while walking 4 s: %d, left and right in turn" % steps.size())
	check(steps.all(func(s): return absf(s[1].y) < 0.15), "footfalls are on the floor")
	rig.free()


func _small_jumps() -> void:
	var rig := _rig()
	var at := func(p: Vector3) -> float:
		rig.set_motion(p, Basis.IDENTITY, Vector3.ZERO, 0, 0.0, 0.0)
		rig.advance(DT)
		return rig.position.y
	at.call(Vector3.ZERO)
	var y: float = at.call(Vector3(0, 0.17, 0))
	check(y < 0.05, "a step up is spread over time")
	for i in 60:
		y = at.call(Vector3(0, 0.17, 0))
	check(absf(y - 0.17) < 0.001, "and arrives")
	check(at.call(Vector3(0, 50, 0)) == 50.0, "a teleport is immediate")
	rig.free()


func _rebase() -> void:
	var rig := _rig()
	_walk(rig, 1.0)
	var turn := Quaternion(Vector3(1, 2, 3).normalized(), 1.0)
	var shift := Vector3(500, -20, 7)
	var before: Vector3 = rig.eye_transform().origin
	rig.rebase(turn, shift)
	check((turn * before + shift).distance_to(rig.eye_transform().origin) < 0.001, "rebase keeps the person in place")
	rig.free()


## Walks the course with the real mover: stairs, ladder, pool, zero-g, chair.
func _hands() -> void:
	var person: Node3D = load("res://character/person.tscn").instantiate()
	person.auto_update = false
	person.set_ground_probe(_flat)
	root.add_child(person)
	person.set_look(BODY, SUIT, true)
	person.light_layer = 1 << 10
	var hands: PersonHands = person.get_node("Hands")
	hands.set_process(false)
	var run := func(seconds: float) -> void:
		for i in int(seconds / DT):
			hands.step(DT)
			person.set_motion(Vector3.ZERO, Basis.IDENTITY, Vector3.ZERO, 0, 0.0, 0.0)
			person.advance(DT)
	run.call(0.5)
	check(hands.tool == null, "no tool until one is held")
	hands.show_tool(&"Beam", false)
	run.call(1.0)
	var low: float = hands.tool.global_position.y
	hands.show_tool(&"Beam", true)
	run.call(1.0)
	var ahead := -hands.tool.global_basis.z
	check(hands.tool.global_position.y > low + 0.15 and ahead.z < -0.98, "working lifts the tool and points it ahead (%s)" % ahead)
	hands.show_tool(&"Patch", true)
	run.call(9.0)
	check((-hands.tool.global_basis.z).x < -0.4, "patching points it at the left arm, for as long as it takes")
	hands.show_tool(&"", false)
	hands.wear_slate(UiWristSlate.new().screen_only())
	hands.slate.open()
	run.call(1.0)
	var eye: Vector3 = person.eye_transform().origin
	check(not hands.tool.visible, "the tool is put away")
	check(hands.slate.global_basis.z.dot((eye - hands.slate.global_position).normalized()) > 0.4, "the open slate faces its wearer")
	check(hands.slate.find_children("*", "MeshInstance3D", true, false).all(func(m): return m.layers == 1 << 10), "and is lit like the person")
	person.free()


func _course() -> void:
	var course := Course.new()
	root.add_child(course)
	await physics_frame
	await physics_frame
	var w: RefCounted = ClassDB.instantiate("DemoWalker")
	w.start(course.get_world_3d().space, Course.WATER, Course.ZERO_G)
	var no: Array[bool] = [false, false, false]
	# move, seconds
	var go := func(move: Vector3, seconds: float) -> Vector3:
		for i in int(seconds * 30):
			w.tick(move, 0.0, 0.0, 0.0, no, 1.0 / 30)
		return w.position()
	w.place(Vector3(1.7, 0, 0), 0.0)
	var at: Vector3 = go.call(Vector3.FORWARD, 3.8)
	check(absf(at.y - Course.TOP) < 0.06 and w.stance() == 0, "walks up the stairs (at %s)" % at)
	w.place(Vector3(3.7, 0, 1), 0.0)
	at = go.call(Vector3.FORWARD, 4.5)
	check(absf(at.y - Course.TOP) < 0.06, "walks up the ramp (at %s)" % at)
	w.place(Vector3(7, 0, -3.3), 0.0)
	var l := Course.LADDER
	w.climb(l.bottom, l.up, l.out, l.length)
	go.call(Vector3.FORWARD, 1.0)
	check(w.stance() == 3, "climbs the ladder")
	for i in 400:
		if w.stance() == 3:
			go.call(Vector3.FORWARD, 0.034)
	at = go.call(Vector3.ZERO, 0.5)
	check(at.y > 2.9 and w.stance() == 0, "and steps off on top (at %s, stance %d)" % [at, w.stance()])
	w.place(Vector3(-6.5, -1, -6), 0.0)
	go.call(Vector3.ZERO, 1.0)
	check(w.stance() == 4, "swims in the pool")
	w.place(Vector3(-6.5, 1, 5), 0.0)
	go.call(Vector3.UP, 0.5)
	check(w.stance() == 5, "floats in the zero-g box")
	w.place(Course.CHAIR + Vector3(0, 0, -1), 0.0)
	w.sit(Course.CHAIR)
	check(w.stance() == 6, "sits")
	w.leave()
	at = go.call(Vector3.ZERO, 0.5)
	check(w.stance() == 0 and absf(at.y) < 0.05, "gets up (at %s)" % at)
	course.free()
