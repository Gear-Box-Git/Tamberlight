class_name PersonLook
## Puts the look that a player made in the character creator on their rig. The dictionary is `Look` of
## crates/tl-core/src/look.rs, field by field. The files come from art/character/looks.py.

const BODIES: Array[String] = ["body_m", "body_f", "body_m2", "body_f2"]
const HEADS: Array[String] = ["ada", "bela", "chen", "dov", "emil", "femi", "goro", "hana"]
const SHAPES: Array[String] = ["nose", "nose_wide", "nose_tip", "hook", "bridge", "chin", "chin_wide", "jaw", "cheeks", "cheekbones", "mouth", "mouth_high",
	"lips", "smile", "brow", "eye_open", "eye_slant", "eye_fold", "ears", "face_long", "old"]
const MARKS: Array[String] = ["stubble", "freckles", "blush", "liner", "shadow", "lipstick", "scar_brow", "scar_cheek", "scar_lip"]
const HAIR: Array[String] = ["bald", "crop", "short", "curls", "tail", "bun", "bob", "half"]
const BEARDS: Array[String] = ["none", "short", "full", "moustache"]
## No more heads than this go into one face, and their shares come to 100 at most.
const MOST_HEADS := 4

const FOLDER := "res://assets/character/looks/%s_%s"
const TONES: Array = [["fair", 8.0], ["mid", 45.0], ["deep", 82.0]] ## the pictures of skin, and where in `skin` each is right
## Which hairline shows on the scalp: short, tied back.
const SCALP := {"bald": [0.0, 0.0], "crop": [0.85, 0.0], "short": [1.0, 0.0], "curls": [1.0, 0.0], "tail": [0.0, 1.0], "bun": [0.0, 1.0], "bob": [0.0, 1.0], "half": [1.0, 0.0]}
const UNDER_HAT := {"short": "crop", "curls": "crop", "bun": "tail", "half": "bob"}
const IRIS := "res://assets/character/body_f.glb" ## a light iris, which takes any colour


## What each body looks like before anything is changed. Every field is there.
static func plain(body := "body_m") -> Dictionary:
	var look := {
		"body": body, "heads": {}, "shape": {}, "skin": 25, "warmth": 0, "hair": "short", "hair_colour": [70, 50, 36], "grey": 0,
		"beard": "none", "eyes": [104, 76, 44], "glasses": false, "marks": {}, "figure": {}, "lip_colour": [150, 60, 60], "shadow_colour": [90, 70, 80],
	}
	for h in HEADS:
		look.heads[h] = 0
	for s in SHAPES:
		look.shape[s] = 0
	for m in MARKS:
		look.marks[m] = 0
	for f in PersonFigure.SLIDERS:
		look.figure[f] = 0
	match body:
		"body_m": look.marks.stubble = 55
		"body_f": look.merge({"skin": 22, "hair": "tail", "hair_colour": [92, 58, 38], "eyes": [82, 106, 92]}, true)
		"body_m2":
			look.merge({"skin": 82, "hair": "curls", "hair_colour": [46, 42, 40], "grey": 60, "eyes": [58, 36, 24]}, true)
			look.marks.stubble = 50
		"body_f2": look.merge({"skin": 35, "hair": "bun", "hair_colour": [40, 34, 31], "eyes": [58, 36, 24]}, true)
	return look


## A believable person, different each time.
static func chance(rng: RandomNumberGenerator, body := "") -> Dictionary:
	var look := plain(body if body else BODIES[rng.randi() % BODIES.size()])
	var woman: bool = look.body.begins_with("body_f")
	var some := HEADS.duplicate()
	var left := 100
	for i in rng.randi_range(1, 3):
		var head: String = some.pop_at(rng.randi() % some.size())
		var share := mini(left, rng.randi_range(20, 60))
		look.heads[head] = share
		left -= share
	for s in SHAPES:
		look.shape[s] = clampi(roundi(rng.randfn(0.0, 24.0)), -60, 60)
	for f in PersonFigure.SLIDERS:
		look.figure[f] = clampi(roundi(rng.randfn(0.0, 30.0)), -80, 80)
	look.shape.old = rng.randi_range(-30, 50)
	look.skin = rng.randi_range(0, 100)
	look.warmth = clampi(roundi(rng.randfn(0.0, 30.0)), -80, 80)
	look.hair = _one_of(rng, ["tail", "bun", "bob", "half", "short", "curls", "crop", "bob"] if woman else ["crop", "short", "short", "curls", "bald", "tail", "bun"])
	# Mostly dark, more so on dark skin.
	var fair: float = rng.randf() * (1.0 - look.skin / 130.0)
	look.hair_colour = [22, 19, 18] if fair < 0.16 else [40, 34, 31] if fair < 0.3 else [70, 50, 36] if fair < 0.48 else [92, 58, 38] if fair < 0.64 \
		else [130, 92, 58] if fair < 0.78 else [186, 150, 98] if fair < 0.9 else [140, 62, 30]
	look.grey = rng.randi_range(20, 100) if rng.randf() < 0.2 else 0
	look.beard = "none" if woman else _one_of(rng, ["none", "none", "none", "short", "full", "moustache"])
	look.eyes = [58, 36, 24] if fair < 0.3 else _one_of(rng, [[104, 76, 44], [118, 104, 56], [82, 106, 92], [84, 112, 140], [110, 120, 126]])
	look.glasses = rng.randf() < 0.12
	look.marks.stubble = 0 if woman else _one_of(rng, [0, 30, 60, 80])
	look.marks.freckles = rng.randi_range(20, 90) if look.skin < 55 and rng.randf() < 0.3 else 0
	if woman and rng.randf() < 0.6:
		look.marks.blush = rng.randi_range(5, 35)
		look.marks.liner = rng.randi_range(0, 80)
		look.marks.shadow = rng.randi_range(0, 50)
		look.marks.lipstick = rng.randi_range(0, 80)
		look.lip_colour = _one_of(rng, [[150, 60, 60], [160, 30, 34], [190, 86, 70], [188, 98, 122]])
	for scar: String in ["scar_brow", "scar_cheek", "scar_lip"]:
		if rng.randf() < 0.07:
			look.marks[scar] = rng.randi_range(40, 100)
	return look


## The same look with what injuries left: through the brow, across the cheek, on the lip. The deeper scar is seen.
static func scarred(look: Dictionary, scars: Array) -> Dictionary:
	if scars.all(func(s: float) -> bool: return s <= 0):
		return look
	var out := look.duplicate(true)
	for i in scars.size():
		var mark: String = ["scar_brow", "scar_cheek", "scar_lip"][i]
		out["marks"][mark] = maxi(out["marks"].get(mark, 0), scars[i])
	return out


static func _one_of(rng: RandomNumberGenerator, from: Array) -> Variant:
	return from[rng.randi() % from.size()]


## Call after PersonRig.set_look() with the files of look.body, and again whenever anything but the body has changed:
## then only what is different is touched, so it can follow a slider. `rig` may also be a plain copy of
## body_*.glb, or a node that holds the meshes of one.
static func wear(rig: Node3D, look: Dictionary) -> void:
	var body: String = look.body
	var bones := _skeleton(rig)
	if bones == null:
		return
	# What was changed already is written on the skeleton, which goes when another body comes.
	var did: Dictionary = bones.get_meta(&"look", {})
	if did.is_empty():
		if not _begin(bones, body, did):
			return
		bones.set_meta(&"look", did)
	_style(rig, bones, did, body, look)
	_shape(did, look)
	_colour(did, body, look)
	if bones is Skeleton3D:
		PersonFigure.wear(bones, look.get("figure", {}))


static func _skeleton(rig: Node3D) -> Node3D:
	if rig is PersonRig:
		return rig.get_skeleton()
	var bones := rig.find_children("*", "Skeleton3D", true, false)
	return bones[0] if bones else rig


static func _file(body: String, what: String) -> String:
	return FOLDER % [body, what]


## Swaps in the heads that can take every shape, and gives skin and eyes materials that can take every colour.
static func _begin(bones: Node3D, body: String, did: Dictionary) -> bool:
	did.merge({"shaped": [], "skin": [], "eyes": [], "brows": [], "own_hair": [], "extra": {}, "blend": {}, "hair": [], "beard": [], "dyed": []})
	var faces := [_meshes(_file(body, "face.glb")), _meshes(_file(body, "face_lod1.glb"))]
	if faces[0].is_empty():
		return false
	for m: MeshInstance3D in bones.find_children("*", "MeshInstance3D", true, false):
		if m.mesh == null:
			continue
		var part := String(m.name)
		var level := 1 if part.ends_with("_lod1") else 2 if part.ends_with("_lod2") else 0
		part = part.trim_suffix("_lod%d" % level)
		var old: Array[Material] = []
		for i in m.mesh.get_surface_count():
			old.append(m.mesh.surface_get_material(i))
		if level < 2 and faces[level].has(part):
			m.mesh = faces[level][part]
			did.shaped.append(m)
			for i in old.size():
				m.set_surface_override_material(i, old[i])
		if part in ["skin_head", "skin_hands"]:
			var paint := _skin(old[0] as BaseMaterial3D, body, part == "skin_head", level == 0)
			m.set_surface_override_material(0, paint)
			did.skin.append(paint)
		elif part == "eyes" and old[0] is ShaderMaterial:
			var eyes := old[0].duplicate() as ShaderMaterial
			eyes.set_shader_parameter("picture", _iris())
			eyes.set_shader_parameter("recolour", 1.0)
			eyes.set_shader_parameter("iris_light", 0.16)
			m.set_surface_override_material(0, eyes)
			did.eyes.append(eyes)
		elif part == "brows":
			did.brows.append(m)
		elif part.begins_with("hair"):
			did.own_hair.append(m)
			m.mesh = ArrayMesh.new() # empty, not null: others count the surfaces of every part
	return true


static func _skin(old: BaseMaterial3D, body: String, head: bool, near: bool) -> ShaderMaterial:
	var made := ShaderMaterial.new()
	made.shader = load("res://character/skin.gdshader" if near else "res://character/skin_far.gdshader")
	made.set_shader_parameter("normals", old.normal_texture)
	if old.roughness_texture:
		made.set_shader_parameter("orm", old.roughness_texture)
	if head:
		for mask: String in ["hairs", "paint", "marks", "scars"]:
			made.set_shader_parameter(mask, load(_file(body, mask + ".jpg")))
	made.set_meta(&"pictures", "skin_%s.jpg" if head else "hands_%s.jpg")
	return made


## Somebody puts a hat, or glasses over those of the look, on or takes them off.
static func set_over(rig: Node3D, hat: bool, glasses: bool) -> void:
	var bones := _skeleton(rig)
	if bones.get_meta(&"hat", false) == hat and bones.get_meta(&"glasses", false) == glasses:
		return
	bones.set_meta(&"hat", hat)
	bones.set_meta(&"glasses", glasses)
	var did: Dictionary = bones.get_meta(&"look", {})
	if did.has("look"):
		wear(rig, did.look)


## Bare arms, which clothes add to somebody: skin like the rest of them.
static func add_arms(rig: Node3D, body: String, arms: Array) -> void:
	var bones := _skeleton(rig)
	var did: Dictionary = bones.get_meta(&"look", {})
	for m: MeshInstance3D in arms:
		var made := ShaderMaterial.new()
		made.shader = load("res://character/skin_far.gdshader" if "_lod" in m.name else "res://character/skin.gdshader")
		made.set_shader_parameter("normals", load("res://assets/character/wear/%s_arms_normal.jpg" % body))
		made.set_shader_parameter("orm", _plain_rough())
		made.set_meta(&"pictures", "arms_%s.jpg")
		m.set_surface_override_material(0, made)
		if not did.is_empty():
			did.skin.append(made)
	if not did.is_empty():
		_colour(did, body, did.look, true)


static func _plain_rough() -> Texture2D:
	if not _kept.has("rough"):
		var image := Image.create(4, 4, false, Image.FORMAT_RGB8)
		image.fill(Color(1, 0.56, 0))
		_kept.rough = ImageTexture.create_from_image(image)
	return _kept.rough


## Puts on hair, beard and glasses. What was worn before keeps its place without a mesh, for when it is chosen again.
static func _style(rig: Node3D, bones: Node3D, did: Dictionary, body: String, look: Dictionary) -> void:
	# Under a hat hair lies close, and nothing is piled up.
	var style: String = UNDER_HAT.get(look.hair, look.hair) if bones.get_meta(&"hat", false) else look.hair
	var hair: String = "hair_" + style if style != "bald" else ""
	var beard: String = {"none": "", "moustache": "moustache"}.get(look.beard, "beard_" + look.beard)
	for want: Array in [["hair", hair], ["beard", beard], ["glasses", "glasses" if look.glasses and not bones.get_meta(&"glasses", false) else ""]]:
		var kind: String = want[0]
		if did.get("worn_" + kind) == want[1]:
			continue
		for m: MeshInstance3D in did.extra.get(did.get("worn_" + kind, ""), []):
			m.mesh = ArrayMesh.new()
			did.shaped.erase(m)
		did["worn_" + kind] = want[1]
		did.erase("tint")
		did.blend.clear()
		if want[1] == "":
			did[kind] = []
			continue
		if not did.extra.has(want[1]):
			did.extra[want[1]] = _add(rig, bones, "res://assets/character/extras_%s.glb" % body if kind == "glasses" else _file(body, want[1] + ".glb"),
				"glasses" if kind == "glasses" else "", kind)
		did[kind] = did.extra[want[1]]
		for m: MeshInstance3D in did[kind]:
			m.mesh = m.get_meta(&"mesh")
			if kind == "beard" and m.mesh.get_blend_shape_count() > 0:
				did.shaped.append(m)


static func _add(rig: Node3D, bones: Node3D, file: String, only: String, kind: String) -> Array:
	var before := bones.find_children("*", "MeshInstance3D", true, false)
	var names := PackedStringArray([only]) if only else PackedStringArray(_meshes(file).keys())
	if rig is PersonRig:
		if not rig.add_parts(file, names):
			push_warning("look: " + rig.get_error())
	else:
		var scene := (load(file) as PackedScene).instantiate()
		for m: MeshInstance3D in scene.find_children("*", "MeshInstance3D", true, false):
			if String(m.name) in names:
				m.owner = null
				m.reparent(bones, false)
				m.skeleton = (before[0] as MeshInstance3D).skeleton
		scene.free()
	var new := bones.find_children("*", "MeshInstance3D", true, false).filter(func(m: Node) -> bool: return m not in before)
	for m: MeshInstance3D in new:
		m.set_meta(&"mesh", m.mesh)
		m.set_meta(&"kind", kind)
	return new


static func _shape(did: Dictionary, look: Dictionary) -> void:
	for part: String in ["heads", "shape"]:
		var names: Array[String] = HEADS if part == "heads" else SHAPES
		for n in names:
			var much: float = look[part].get(n, 0) / 100.0
			var key: String = "head_" + n if part == "heads" else n
			if did.blend.get(key, INF) == much:
				continue
			did.blend[key] = much
			for m: MeshInstance3D in did.shaped:
				var i := m.find_blend_shape_by_name(key)
				if i >= 0:
					m.set_blend_shape_value(i, much)


static func _colour(did: Dictionary, body: String, look: Dictionary, again := false) -> void:
	var tint := [look.beard, look.skin, look.warmth, look.hair, look.hair_colour, look.grey, look.eyes, look.marks.duplicate(), look.lip_colour, look.shadow_colour]
	if did.get("tint") == tint and not again:
		return
	did.look = look
	did.tint = tint
	var hair: Color = rgb(look.hair_colour).lerp(Color8(138, 135, 130), look.grey / 100.0)
	for eyes: ShaderMaterial in did.eyes:
		eyes.set_shader_parameter("iris_colour", rgb(look.eyes))
	var two := 0 if look.skin < TONES[1][1] else 1
	var from: float = TONES[two][1]
	var to: float = TONES[two + 1][1]
	var past := clampf((look.skin - TONES[2][1]) / 18.0, 0.0, 1.0)
	var before := clampf((TONES[0][1] - look.skin) / 8.0, 0.0, 1.0)
	var warm: float = look.warmth / 100.0
	var tone: Vector3 = Vector3(1 + 0.05 * warm, 1, 1 - 0.14 * warm) * (1 - 0.35 * past + 0.05 * before)
	var much := func(a: String, b: String, c: String) -> Vector3: return Vector3(look.marks.get(a, 0), look.marks.get(b, 0), look.marks.get(c, 0)) / 100.0
	for skin: ShaderMaterial in did.skin:
		var pictures: String = skin.get_meta(&"pictures")
		var folder := "res://assets/character/wear/%s_%s" if pictures.begins_with("arms") else FOLDER
		skin.set_shader_parameter("skin_a", load(folder % [body, pictures % TONES[two][0]]))
		skin.set_shader_parameter("skin_b", load(folder % [body, pictures % TONES[two + 1][0]]))
		skin.set_shader_parameter("skin_mix", clampf((look.skin - from) / (to - from), 0.0, 1.0))
		skin.set_shader_parameter("tone", tone)
		if not pictures.begins_with("skin"):
			continue
		var scalp: Array = SCALP[look.hair]
		skin.set_shader_parameter("hairs_much", Vector3(maxf(look.marks.get("stubble", 0) * 0.008, 0.7 if look.beard in ["short", "full"] else 0.0), scalp[0], scalp[1]))
		skin.set_shader_parameter("marks_much", Vector3(look.marks.get("blush", 0) * 0.01, look.marks.get("freckles", 0) * 0.01, 0.9))
		skin.set_shader_parameter("paint_much", much.call("lipstick", "shadow", "liner"))
		skin.set_shader_parameter("scars_much", much.call("scar_brow", "scar_cheek", "scar_lip"))
		skin.set_shader_parameter("hair_colour", hair)
		skin.set_shader_parameter("lip_colour", rgb(look.lip_colour))
		skin.set_shader_parameter("shadow_colour", rgb(look.shadow_colour))
	for m: MeshInstance3D in did.hair + did.beard:
		_dye(did, m, hair / 0.62) # the pictures' middle grey
	for m: MeshInstance3D in did.brows:
		_dye(did, m, hair.lerp(Color8(40, 32, 28), 0.3) * 1.05)


static func _dye(did: Dictionary, m: MeshInstance3D, colour: Color) -> void:
	for i in m.mesh.get_surface_count():
		var old := m.get_surface_override_material(i) as BaseMaterial3D
		if old == null or not old.has_meta(&"dyed"):
			old = (old if old else m.mesh.surface_get_material(i)).duplicate()
			if old.next_pass:
				old.next_pass = old.next_pass.duplicate()
			old.set_meta(&"dyed", true)
			did.dyed.append(old) # so that they outlive the meshes: Godot looks at them once more when a mesh goes
			m.set_surface_override_material(i, old)
		old.albedo_color = Color(colour, 1)
		if old.backlight_enabled:
			old.backlight = old.albedo_color * 0.25
		if old.next_pass is BaseMaterial3D:
			old.next_pass.albedo_color = old.albedo_color


static func rgb(c: Array) -> Color:
	return Color8(int(c[0]), int(c[1]), int(c[2]))


static var _kept := {} ## the face files by name: {part: Mesh}. Not the hair, of which there is a lot.


static func _meshes(file: String) -> Dictionary:
	if _kept.has(file):
		return _kept[file]
	var out := {}
	if not ResourceLoader.exists(file):
		push_warning("look: there is no " + file)
		return out
	var scene := (load(file) as PackedScene).instantiate()
	for m: MeshInstance3D in scene.find_children("*", "MeshInstance3D", true, false):
		out[String(m.name)] = m.mesh
	scene.free()
	if "_face" in file:
		_kept[file] = out
	return out


static func _iris() -> Texture2D:
	if not _kept.has("iris"):
		var eyes := _meshes(IRIS)["eyes"] as Mesh
		_kept.iris = (eyes.surface_get_material(0) as ShaderMaterial).get_shader_parameter("picture")
	return _kept.iris
