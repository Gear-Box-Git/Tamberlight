## Checks that whatever the character creator can ask for shows on a person, on all four bodies. Import the project first.
##   godot --headless --path client -s res://character/tests/run.gd
extends SceneTree

const BODY := "res://assets/character/%s.glb"

var _checks := 0
var _wrong := 0


func _initialize() -> void:
	await process_frame
	for body in PersonLook.BODIES:
		_files(body)
		_shapes(body)
		await _figure(body)
		_same_again(body)
		_changes(body)
		_on_a_copy(body)
		_clothes(body)
	_chance()
	print("character: %d checks, %d failed" % [_checks, _wrong])
	quit(1 if _wrong or _checks < 500 else 0)


func check(ok: bool, what: String) -> void:
	_checks += 1
	if not ok:
		_wrong += 1
		printerr("FAIL " + what)


func _rig(body: String) -> PersonRig:
	var rig := PersonRig.new()
	rig.auto_update = false
	root.add_child(rig)
	check(rig.set_look(BODY % body, BODY % ("suit_dray_" + body), false), body + " loads")
	return rig


func _meshes(rig: Node3D) -> Array[MeshInstance3D]:
	var out: Array[MeshInstance3D] = []
	out.assign(rig.find_children("*", "MeshInstance3D", true, false))
	return out


func _named(rig: Node3D, part: String) -> MeshInstance3D:
	return rig.find_children(part, "MeshInstance3D", true, false)[0]


## What is drawn of hair, beard or glasses.
func _worn(rig: Node3D, kind: String) -> Array[MeshInstance3D]:
	return _meshes(rig).filter(func(m: MeshInstance3D) -> bool: return m.get_meta(&"kind", "") == kind and m.mesh.get_surface_count() > 0)


func _files(body: String) -> void:
	var wanted := ["face", "face_lod1"]
	for h in PersonLook.HAIR:
		if h != "bald":
			wanted.append_array(["hair_" + h, "hair_%s_lod1" % h, "hair_%s_lod2" % h])
	for b: String in ["beard_short", "beard_full", "moustache"]:
		wanted.append_array([b, b + "_lod1", b + "_lod2"])
	for w: String in wanted:
		check(ResourceLoader.exists("res://assets/character/looks/%s_%s.glb" % [body, w]), "%s has %s" % [body, w])
	for p: String in ["skin_fair", "skin_mid", "skin_deep", "hands_fair", "hands_mid", "hands_deep", "hairs", "paint", "marks", "scars"]:
		check(ResourceLoader.exists("res://assets/character/looks/%s_%s.jpg" % [body, p]), "%s has the picture %s" % [body, p])


## Every slider and every head moves the face by something one can see, and never the neck ring or an open eye's ball.
func _shapes(body: String) -> void:
	var rig := _rig(body)
	PersonLook.wear(rig, PersonLook.plain(body))
	var skin := _named(rig, "skin_head")
	check(skin.mesh.get_blend_shape_name(0) == &"shut", body + " blinks with its first shape, which PersonRig counts on")
	var at: PackedVector3Array = skin.mesh.surface_get_arrays(0)[Mesh.ARRAY_VERTEX]
	var moved := skin.mesh.surface_get_blend_shape_arrays(0)
	var low := INF
	for p in at:
		low = minf(low, p.y)
	var names := PersonLook.SHAPES.duplicate()
	for h in PersonLook.HEADS:
		names.append("head_" + h)
	for n: String in names:
		var i := skin.find_blend_shape_by_name(n)
		check(i >= 0, "%s has the shape %s" % [body, n])
		if i < 0:
			continue
		var to: PackedVector3Array = moved[i][Mesh.ARRAY_VERTEX]
		var relative := (skin.mesh as ArrayMesh).blend_shape_mode == Mesh.BLEND_SHAPE_MODE_RELATIVE
		var most := 0.0
		var ring := 0.0
		for k in at.size():
			var far := to[k].length() if relative else to[k].distance_to(at[k])
			most = maxf(most, far)
			if at[k].y < low + 0.004:
				ring = maxf(ring, far)
		check(most > 0.0015 and most < 0.04, "%s: %s moves the face by %.1f mm" % [body, n, most * 1000])
		check(ring < 0.0005, "%s: %s leaves the neck ring alone: %.1f mm" % [body, n, ring * 1000])
	for part: String in ["lashes", "brows", "skin_head_lod1", "brows_lod1"]:
		var m := _named(rig, part)
		for n: String in ["eye_open", "brow", "head_hana"]:
			check(m.find_blend_shape_by_name(n) >= 0, "%s: %s go along with %s" % [body, part, n])
	rig.free()


## The look goes to the server and back as JSON, and gives the same face to the last number.
func _same_again(body: String) -> void:
	var rng := RandomNumberGenerator.new()
	rng.seed = hash(body)
	var look := PersonLook.chance(rng, body)
	var one := _rig(body)
	var two := _rig(body)
	PersonLook.wear(one, look)
	PersonLook.wear(two, JSON.parse_string(JSON.stringify(look)))
	check(_face(one) == _face(two), body + " comes back from the server with the same face")
	# And by another way round: any other look first.
	PersonLook.wear(two, PersonLook.chance(rng, body))
	check(_face(one) != _face(two), body + " looks different with another look")
	PersonLook.wear(two, look)
	check(_face(one) == _face(two), body + " is the same again after looking different for a while")
	one.free()
	two.free()


## All that a look decides, as it is on the meshes.
func _face(rig: Node3D) -> Dictionary:
	var out := {}
	for m in _meshes(rig):
		if m.mesh == null or m.mesh.get_surface_count() == 0:
			continue
		var of := []
		for i in m.get_blend_shape_count():
			of.append(snappedf(m.get_blend_shape_value(i), 0.0001))
		var paint := m.get_surface_override_material(0)
		if paint is ShaderMaterial:
			for p: Dictionary in paint.shader.get_shader_uniform_list():
				of.append(str(paint.get_shader_parameter(p["name"])))
		elif paint is BaseMaterial3D:
			of.append(paint.albedo_color.to_html())
		out[str(m.mesh.get_rid()) + str(m.visibility_range_begin)] = of
	return out


func _changes(body: String) -> void:
	var rig := _rig(body)
	var look := PersonLook.plain(body)
	for h in PersonLook.HAIR:
		look.hair = h
		PersonLook.wear(rig, look)
		var on := _worn(rig, "hair")
		check(on.is_empty() == (h == "bald"), "%s: %s shows" % [body, h])
		var near := on.filter(func(m: MeshInstance3D) -> bool: return m.visibility_range_begin == 0.0)
		rig.set_helmet(true)
		var out := near.filter(func(m: MeshInstance3D) -> bool: return m.visible).size()
		check(out == near.size() - (1 if h in ["tail", "bun", "bob", "half"] else 0), "%s: long hair (%s) is tucked away in a helmet" % [body, h])
		rig.set_helmet(false)
		check(near.all(func(m: MeshInstance3D) -> bool: return m.visible), "%s: %s is back when the helmet is off" % [body, h])
	for b in PersonLook.BEARDS:
		look.beard = b
		look.shape.chin = 60
		PersonLook.wear(rig, look)
		var on := _worn(rig, "beard")
		check(on.is_empty() == (b == "none"), "%s: the beard %s shows" % [body, b])
		if b in ["short", "full"]:
			check(is_equal_approx(on[0].get_blend_shape_value(on[0].find_blend_shape_by_name("chin")), 0.6), body + ": a beard goes along with the chin")
	look.glasses = true
	PersonLook.wear(rig, look)
	check(_worn(rig, "glasses").size() > 0, body + " wears glasses")
	look.glasses = false
	# Once, a slider that went back to the middle while the hair changed stayed where it was.
	look.hair = "crop"
	look.shape.chin = 0
	PersonLook.wear(rig, look)
	var skin := _named(rig, "skin_head")
	check(skin.get_blend_shape_value(skin.find_blend_shape_by_name("chin")) == 0.0, body + ": the chin goes back to the middle")
	check(_worn(rig, "glasses").is_empty(), body + " takes the glasses off")
	# A suit instead of work clothes loads everything anew, with the same look as before.
	check(rig.set_look(BODY % body, BODY % ("work_" + body), false), body + " changes clothes")
	PersonLook.wear(rig, look)
	check(_worn(rig, "hair").size() > 0 and _named(rig, "skin_head").get_surface_override_material(0) is ShaderMaterial, body + " keeps its look in other clothes")
	rig.free()


## The suit locker shows the same person without a PersonRig.
## Everything the outfitters sell has a model on this body, and shows in the colour it was bought in.
func _clothes(body: String) -> void:
	var rig := _rig(body)
	PersonLook.wear(rig, PersonLook.plain(body))
	var kinds := {}
	for long: bool in [false, true]:
		for i: Dictionary in PersonClothes.data()["items"]:
			kinds[i["kind"]] = true
			var outfit := {"on": true, "worn": {i["kind"]: {"id": i["id"], "colour": 1}}}
			PersonClothes.wear(rig, body, outfit, long)
			var on: Array[MeshInstance3D] = _clothed(rig).filter(func(m: MeshInstance3D) -> bool: return _about(m, i))
			check(not on.is_empty(), "%s wears %s" % [body, i["id"]])
			for m in on:
				for s in m.mesh.get_surface_count():
					check(m.get_surface_override_material(s) != null, "%s: %s has its colour" % [body, i["id"]])
			if i["kind"] in ["headgear", "eyewear"]:
				PersonClothes.wear(rig, body, {"on": true, "worn": {}}, long)
				check(_clothed(rig).filter(func(m: MeshInstance3D) -> bool: return _about(m, i)).is_empty(), "%s takes %s off" % [body, i["id"]])
	check(kinds.size() == 9, "all nine kinds")
	# All of it at once, in every pairing of shirt and coat, with one patch on the outermost.
	for shirt: String in ["tee", "work_shirt", "jumper"]:
		for over: String in ["", "gilet", "bomber", "long_coat"]:
			var worn := {"shirt": {"id": shirt, "colour": 0}, "patch": {"id": "patch_ondra", "colour": 0}}
			if over != "":
				worn["outerwear"] = {"id": over, "colour": 0}
			PersonClothes.wear(rig, body, {"on": true, "worn": worn})
			var patch: Array = _clothed(rig).filter(func(m: MeshInstance3D) -> bool: return m.get_meta(&"clothes").ends_with("_patch") and not "_lod" in m.name)
			check(patch.size() == 1 and patch[0].get_meta(&"clothes") == ("%s_patch" % (shirt if over in ["", "gilet"] else over)), "%s: one patch on %s and %s" % [body, shirt, over])
			# The cloth is drawn a little nearer than it is. Once that hid the patch.
			for m in _clothed(rig):
				var cloth: Variant = m.get_surface_override_material(0).get_shader_parameter("lift") if m.get_surface_override_material(0) is ShaderMaterial else null
				check(cloth == null or m == patch[0] or "_patch" in String(m.get_meta(&"clothes")) or cloth < patch[0].get_surface_override_material(0).get_shader_parameter("lift"), "%s: the patch shows on %s" % [body, m.name])
	PersonClothes.wear(rig, body, null)
	check(_clothed(rig).is_empty() and _named(rig, "suit_pressure").visible, body + " is back in the suit")
	rig.free()


func _clothed(rig: PersonRig) -> Array[MeshInstance3D]:
	return _meshes(rig).filter(func(m: MeshInstance3D) -> bool: return m.has_meta(&"clothes") and m.mesh.get_surface_count() > 0)


func _about(m: MeshInstance3D, i: Dictionary) -> bool:
	var what: String = m.get_meta(&"clothes")
	match i["kind"]:
		"patch": return what.ends_with("_patch")
		"eyewear": return what in ["glasses", "goggles_up"]
	return what in [i["id"], i["id"] + "_over"]


func _on_a_copy(body: String) -> void:
	var look := PersonLook.plain(body)
	look.hair = "bob"
	GearStage.own_look = look
	var stage := GearStage.new()
	root.add_child(stage)
	var hair := func() -> Array: return _worn(stage.turntable, "hair").filter(func(m: MeshInstance3D) -> bool: return m.visible)
	stage.show_person(body, [])
	check(hair.call().size() > 0, body + " has their own hair at the suit locker")
	stage.show_person(body, [{"id": "dray_light_helmet", "sides": [1.0, 1.0, 1.0, 1.0]}])
	check(hair.call().is_empty(), body + " has no hair through the helmet at the suit locker")
	GearStage.own_look = {}
	stage.free()


func _chance() -> void:
	var rng := RandomNumberGenerator.new()
	rng.seed = 5
	var keys: Array = PersonLook.plain().keys()
	for i in 100:
		var look := PersonLook.chance(rng)
		var heads: Array = look.heads.values().filter(func(v: int) -> bool: return v > 0)
		check(look.keys() == keys and look.heads.size() == 8 and look.shape.size() == PersonLook.SHAPES.size() and look.marks.size() == PersonLook.MARKS.size() and look.figure.size() == PersonFigure.SLIDERS.size(),
			"a random look has every field")
		check(heads.size() <= PersonLook.MOST_HEADS and heads.reduce(func(a: int, b: int) -> int: return a + b, 0) <= 100, "a random look is one the server takes")


## The sliders for a figure widen skin, suit, clothes and armour by the same amount, on what is there and on what comes later.
func _figure(body: String) -> void:
	var rig := PersonRig.new()
	root.add_child(rig)
	rig.set_look("res://assets/character/%s.glb" % body, "res://assets/character/suit_dray_%s.glb" % body, false)
	var look := PersonLook.plain(body)
	PersonLook.wear(rig, look)
	var bones := rig.get_skeleton()
	check(not bones.has_meta(&"figure"), body + ": nobody pays for a figure they have not changed")
	var plates := ArmourModel.wear(bones, ArmourModel.BONES, "harrow", "heavy", "legs", [], 0.2, 0.05, body)
	var thigh: Node3D = plates.filter(func(h: Node3D) -> bool: return h.name == "legs_thigh_r")[0].get_child(0)
	var plain := thigh.transform
	look.figure.merge({"build": 100, "legs": 100, "belly": -100}, true)
	PersonLook.wear(rig, look)
	var wide := PersonFigure.widened(bones, "thigh_r")
	var hip := bones.get_bone_global_rest(bones.find_bone("thigh_r")).origin
	var along := (bones.get_bone_global_rest(bones.find_bone("calf_r")).origin - hip).normalized()
	var across := along.cross(Vector3.BACK).normalized()
	check((wide * along).is_equal_approx(along) and (wide * across).is_equal_approx(across * 1.29), body + ": a thigh is wider and no longer")
	check(thigh.transform.is_equal_approx(Transform3D(wide, Vector3.ZERO) * plain), body + ": plates go along")
	PersonClothes.wear(rig, body, {"on": true, "worn": {}})
	var later := ArmourModel.wear(bones, ArmourModel.BONES, "dray", "light", "legs", [], 0.2, 0.05, body)
	check(later.any(func(h: Node3D) -> bool: return h.get_child(0).has_meta(&"unfitted")), body + ": plates put on later are fitted at once")
	await process_frame
	var bare := 0
	for m: MeshInstance3D in bones.find_children("*", "MeshInstance3D", true, false):
		if m.skin == null:
			continue
		var from: Skin = m.skin.get_meta(&"plain", null)
		if from == null:
			bare += 1
			continue
		for i in from.get_bind_count():
			if from.get_bind_name(i) == &"thigh_r":
				bare += int(not m.skin.get_bind_pose(i).is_equal_approx(Transform3D(wide, Vector3.ZERO) * from.get_bind_pose(i)))
			elif from.get_bind_name(i) in [&"head", &"hand_r", &"foot_l"]:
				bare += int(m.skin.get_bind_pose(i) != from.get_bind_pose(i))
	check(bare == 0, "%s: %d skins do not have the figure" % [body, bare])
	look.figure = PersonLook.plain(body).figure
	PersonLook.wear(rig, look)
	check(thigh.transform.is_equal_approx(plain) and PersonFigure.widened(bones, "thigh_r") == Basis.IDENTITY, body + ": and back")
	rig.free()
