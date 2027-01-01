## What mentors earn by teaching, as worn: a patch on the left upper arm, a paint scheme on the hard plates and a
## jacket over the suit. They are for the eye only. The keys are those of data/social/social.ron, and the first
## word of each says which of the three it is.
class_name EarnedLooks
extends RefCounted

const FILES := "res://assets/gear/looks/%s"
const CLOTH := preload("res://gear/jacket.gdshader")
const PAINTED := preload("res://gear/suit_scheme.gdshader")
const TAG := "patch_first_lesson"
## Each jacket's body, sleeves and bands: [weave, repeats per metre, colour, tone, bump, roughness, sheen].
const JACKETS := {
	"jacket_instructor": {
		"body": ["canvas", 26.0, "39432f", 0.22, 0.35, 0.62, 0.25], "sleeve": ["canvas", 26.0, "39432f", 0.22, 0.35, 0.62, 0.25],
		"rib": ["canvas", 30.0, "7c3a20", 0.15, 0.2, 0.9, 0.0], "trim": "c8973f", "badge": "back_instructor", "at": Vector4(0, 0.235, 0.165, 0.165),
	},
	"jacket_flight_school": {
		"body": ["canvas", 14.0, "18344a", 0.18, 0.5, 0.92, 0.35], "sleeve": ["leather", 7.0, "d9c9a6", 0.25, 0.5, 0.48, 0.0],
		"rib": ["canvas", 30.0, "18344a", 0.15, 0.2, 0.9, 0.0], "trim": "ece4d2", "badge": "back_flight_school", "at": Vector4(0, 0.235, 0.135, 0.135),
	},
}
## Main, second and trim, which of those the stripes have, and by part of the body the pattern in gear.gdshaderinc.
const PAINTS := {
	"paint_training_stripes": {
		"colours": ["e6e0d2", "d8601f", "26282a"], "stripe": 1,
		"parts": {"head": 2, "shoulder_l": 1, "shoulder_r": 1, "forearm_l": 1, "forearm_r": 1, "shin_l": 1, "shin_r": 1, "knee_l": 1, "knee_r": 1},
	},
	"paint_wingman_white": {"colours": ["eeeeea", "b9c0c8", "1f3f7a"], "stripe": 2, "parts": {"head": 2, "forearm_l": 3, "forearm_r": 3}},
}

## Metres of suit left under the edges of a jacket, and for the cuff a share of the forearm.
const UNDER_HEM := 0.035
const UNDER_NECK := 0.004
const UNDER_CUFF := 0.15

static var _cache := {}


## Which of `looks` is of this kind: "patch", "paint" or "jacket". Empty for none, and for one this game does not know.
static func one(looks: Array, kind: String) -> String:
	for look: String in looks:
		if look.get_slice("_", 0) == kind and (JACKETS.has(look) or PAINTS.has(look) or ResourceLoader.exists(FILES % look + ".png")):
			return look
	return ""


static func paint(look: String) -> Array[Color]:
	var out: Array[Color] = []
	if PAINTS.has(look):
		out.assign(PAINTS[look]["colours"].map(func(c: String) -> Color: return Color(c)))
	return out


static func stripe(look: String) -> Color:
	return paint(look)[PAINTS[look]["stripe"]]


static func pattern(look: String, slot: String, part: String) -> int:
	# Collars and hoses belong to a helmet too.
	return PAINTS[look]["parts"].get(part, 0) if PAINTS.has(look) and slot in ["helmet", "arms", "legs"] else 0


## The hard parts of the shared Dray suit in this scheme, or as they came for "".
static func paint_suit(suit: Node, look: String) -> void:
	for m: MeshInstance3D in suit.find_children("*", "MeshInstance3D", true, false):
		if not (m.name.begins_with("plates") or m.name.begins_with("helmet")) or m.name == "helmet_seal":
			continue
		for i in m.mesh.get_surface_count():
			var made := m.mesh.surface_get_material(i) as BaseMaterial3D
			if made and made.resource_name == "suit":
				m.set_surface_override_material(i, _scheme(made, look) if PAINTS.has(look) else null)


static func _scheme(made: BaseMaterial3D, look: String) -> ShaderMaterial:
	var key := [made.albedo_texture, look]
	if not _cache.has(key):
		var m := ShaderMaterial.new()
		m.shader = PAINTED
		m.resource_name = "suit_" + look
		m.set_shader_parameter("suit_colour", made.albedo_texture)
		m.set_shader_parameter("suit_normal", made.normal_texture)
		m.set_shader_parameter("suit_orm", made.roughness_texture)
		m.set_shader_parameter("scheme", load(FILES % "suit_scheme.png"))
		m.set_shader_parameter("main", paint(look)[0])
		m.set_shader_parameter("second", paint(look)[1])
		m.set_shader_parameter("stripe", stripe(look))
		var parts: Array = PAINTS[look]["parts"].values()
		m.set_shader_parameter("which", Vector3(1.0 if 1 in parts else 0.0, 1.0, 1.0 if 3 in parts else 0.0))
		_cache[key] = m
	return _cache[key]


## The jacket and the patch for someone, on their skeleton. `over` is what the patch is sewn to: "plates", "suit" or
## "jacket", or empty when their armour carries it. Free what comes back to take them off.
static func wear(skeleton: Skeleton3D, body: String, looks: Array, over: String) -> Array[Node3D]:
	var out: Array[Node3D] = []
	var jacket := one(looks, "jacket") if over == "jacket" else ""
	var patch := one(looks, "patch") if over != "" else ""
	if jacket == "" and patch == "":
		return out
	var root := (load(FILES % "jacket_%s.glb" % body) as PackedScene).instantiate()
	for m: MeshInstance3D in root.find_children("*", "MeshInstance3D", true, false):
		# Read now, because the name changes when the last one is still on its way out.
		var cloth := m.name == "jacket"
		var wanted := jacket != "" if cloth else patch != "" and m.name == "patch_" + over
		if not wanted:
			continue
		m.owner = null
		m.reparent(skeleton, false)
		m.skeleton = NodePath("..")
		m.name = "earned_" + ("jacket" if cloth else "patch")
		for i in m.mesh.get_surface_count():
			m.set_surface_override_material(i, _cloth(jacket, m.mesh.surface_get_material(i).resource_name) if cloth else sewn(patch))
		out.append(m)
	root.free()
	return out


## The suit under a jacket is left out where the jacket hides it, so that it cannot come through a fold in any pose.
## Called again with false, the suit is whole.
static func trim_suit(suit: Node, body: String, jacket: bool) -> void:
	for part: String in ["suit_pressure", "ring_neck"]:
		var m := suit.find_child(part, true, false) as MeshInstance3D
		if m == null:
			continue
		var whole: Mesh = m.get_meta(&"whole", m.mesh)
		if not jacket:
			m.mesh = whole
			continue
		m.set_meta(&"whole", whole)
		var key := [whole, body]
		if not _cache.has(key):
			_cache[key] = _trimmed(whole, m.skin, body)
		var over := range(whole.get_surface_count()).map(func(i: int) -> Material: return m.get_surface_override_material(i))
		m.mesh = _cache[key]
		for i in over.size():
			m.set_surface_override_material(i, over[i])


static func _trimmed(whole: Mesh, skin: Skin, body: String) -> ArrayMesh:
	var fit: Array = JacketFit.PEOPLE[body]
	var arm_bones := {}
	var ends := {}
	for b in skin.get_bind_count():
		var name := str(skin.get_bind_name(b))
		if name.get_slice("_", 0) in ["upperarm", "lowerarm", "hand"]:
			arm_bones[b] = true
			ends[name] = skin.get_bind_pose(b).affine_inverse().origin
	var out := ArrayMesh.new()
	for s in whole.get_surface_count():
		var arrays := whole.surface_get_arrays(s)
		var at: PackedVector3Array = arrays[Mesh.ARRAY_VERTEX]
		var bones: PackedInt32Array = arrays[Mesh.ARRAY_BONES]
		var weights: PackedFloat32Array = arrays[Mesh.ARRAY_WEIGHTS]
		var each := bones.size() / at.size()
		var under := PackedByteArray()
		under.resize(at.size())
		for v in at.size():
			var arm := 0.0
			for k in range(v * each, v * each + each):
				if arm_bones.has(bones[k]):
					arm += weights[k]
			var from: Vector3 = at[v] - fit[1]
			var high := from.dot(fit[2])
			var hidden: bool = (from - high * fit[2]).length() > fit[3] + UNDER_NECK or high < -0.05
			if arm > 0.5:
				var side := "_l" if at[v].x < 0.0 else "_r"
				var elbow: Vector3 = ends["lowerarm" + side]
				var fore: Vector3 = ends["hand" + side] - elbow
				hidden = hidden and (at[v] - elbow).dot(fore) / fore.length_squared() < JacketFit.CUFF - UNDER_CUFF
			else:
				hidden = hidden and at[v].y > fit[0] + UNDER_HEM
			under[v] = 1 if hidden else 0
		var kept := PackedInt32Array()
		var index: PackedInt32Array = arrays[Mesh.ARRAY_INDEX]
		for t in range(0, index.size(), 3):
			if under[index[t]] + under[index[t + 1]] + under[index[t + 2]] < 3:
				kept.append_array(index.slice(t, t + 3))
		if kept.is_empty():
			kept = index.slice(0, 3)
		arrays[Mesh.ARRAY_INDEX] = kept
		out.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, arrays, [], {}, whole.surface_get_format(s) & ~Mesh.ARRAY_FLAG_COMPRESS_ATTRIBUTES)
		out.surface_set_material(s, whole.surface_get_material(s))
	return out


static func _cloth(jacket: String, surface: String) -> ShaderMaterial:
	var key := [jacket, surface]
	if not _cache.has(key):
		var j: Dictionary = JACKETS[jacket]
		var part := surface.trim_prefix("jacket_")
		var l: Array = j[part]
		var m := ShaderMaterial.new()
		m.shader = CLOTH
		m.set_shader_parameter("part", ["body", "sleeve", "rib"].find(part))
		m.set_shader_parameter("weave", load(GearLook.TEX % l[0]))
		m.set_shader_parameter("cloth", Color(l[2] as String))
		m.set_shader_parameter("trim", Color(j["trim"] as String))
		var names := ["weave_scale", "", "tone", "bump", "roughness", "sheen"]
		for i in names.size():
			if names[i] != "":
				m.set_shader_parameter(names[i], l[1 + i])
		m.set_shader_parameter("badge", load(FILES % j["badge"] + ".png"))
		m.set_shader_parameter("badge_at", j["at"])
		m.set_shader_parameter("name_tag", load(FILES % TAG + ".png"))
		_cache[key] = m
	return _cache[key]


static func sewn(patch: String) -> StandardMaterial3D:
	if not _cache.has(patch):
		var m := StandardMaterial3D.new()
		m.albedo_texture = load(FILES % patch + ".png")
		m.roughness = 0.85
		m.texture_filter = BaseMaterial3D.TEXTURE_FILTER_LINEAR_WITH_MIPMAPS_ANISOTROPIC
		_cache[patch] = m
	return _cache[patch]
