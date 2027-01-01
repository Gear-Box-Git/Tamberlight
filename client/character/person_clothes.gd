class_name PersonClothes
## Everyday clothes on a person: an outfit as crates/tl-core/src/clothes.rs has it, {"on": bool, "worn": {kind: {"id", "colour"}}}.
## The pieces and their colours are in data/clothes/clothes.ron, the models come from art/character/wear.py, and here is
## how each looks. They show only without helmet and armour: whoever dresses people says when.

const MODEL := "res://assets/character/wear/%s_%s.glb"
const CLOTH := preload("res://character/cloth.gdshader")
const SUIT: Array[String] = ["suit_pressure", "plates", "pack", "boots", "gloves", "ring_neck", "ankles", "wrist", "collar", "helmet", "visor", "suit", "coverall", "belt"]
const LONG_HAIR: Array[String] = ["tail", "bun", "bob", "half"]
const PARTS := {"body": 0, "sleeve": 1, "leg": 2, "rib": 3, "collar": 4, "stand": 4, "skirt": 5}
## id, or id and the material's name: [cut, weave, repeats per metre, tone, bump, roughness, sheen, colour if not the one chosen].
## Cuts are those of cloth.gdshader.
const LOOKS := {
	"tee": [0, "canvas", 34.0, 0.10, 0.22, 0.92, 0.10],
	"work_shirt": [1, "canvas", 24.0, 0.20, 0.40, 0.88, 0.05],
	"jumper": [2, "canvas", 20.0, 0.04, 0.30, 0.95, 0.25],
	"trousers": [4, "canvas", 22.0, 0.22, 0.45, 0.86, 0.05],
	"cargo_trousers": [5, "canvas", 14.0, 0.28, 0.6, 0.88, 0.0],
	"bomber": [3, "canvas", 40.0, 0.12, 0.20, 0.52, 0.15],
	"gilet": [6, "canvas", 44.0, 0.10, 0.15, 0.55, 0.15],
	"long_coat": [7, "canvas", 11.0, 0.28, 0.65, 0.84, 0.05],
	"low_shoes/canvas": [9, "canvas", 16.0, 0.20, 0.7, 0.9, 0.0],
	"low_shoes/sock": [8, "canvas", 20.0, 0.16, 0.3, 0.95, 0.1, "8d8a82"],
	"low_shoes/rubber": [9, "polymer", 19.8, 0.15, 0.3, 0.72, 0.0, "c9c4b6"],
	"low_shoes/lace": [9, "canvas", 40.0, 0.2, 0.4, 0.9, 0.0, "cfcabd"],
	"work_gloves": [9, "leather", 9.0, 0.35, 0.8, 0.68, 0.0],
	"fingerless_gloves": [8, "canvas", 22.0, 0.2, 0.4, 0.95, 0.15],
	"web_belt/web": [10, "canvas", 30.0, 0.25, 0.7, 0.85, 0.0],
	"web_belt/catch": [9, "metal", 7.0, 0.1, 0.3, 0.38, 0.0, "6f7173"],
	"cap/hat": [11, "canvas", 20.0, 0.2, 0.45, 0.88, 0.0],
	"cap/peak": [12, "canvas", 20.0, 0.2, 0.45, 0.88, 0.0],
	"beanie": [8, "canvas", 20.0, 0.04, 0.3, 0.95, 0.25],
	"head_wrap": [9, "canvas", 26.0, 0.18, 0.35, 0.92, 0.1],
}
const EYEWEAR := ["round_glasses", "tinted_glasses", "dust_goggles"]
const METAL := ["web_belt/catch"]
## What is coloured by a tint over its own pictures: the colour those pictures have.
const TINTED := {"work_boots": "443e37", "leather_belt": "66584a"}
const PATCHED: Array[String] = ["bomber", "long_coat", "work_shirt", "jumper", "tee"] ## the outermost of these carries the patch
## What everybody has, and has on when nothing else of that kind is.
const LEAST := {"shirt": "tee", "legwear": "trousers", "footwear": "work_boots"}

static var _data := {} ## clothes.ron
static var _cloths := {} ## [id, part, colour, under] to its material, shared by everyone who wears it


static func data() -> Dictionary:
	if _data.is_empty():
		_data = GearBook.clothes() if ClassDB.class_exists("GearBook") else {}
	return _data


static func item(id: String) -> Dictionary:
	for i: Dictionary in data().get("items", []):
		if i.id == id:
			return i
	return {}


static func colour(id: String, index: int) -> Color:
	var all: Array = item(id).get("colours", [])
	return Color(all[clampi(index, 0, all.size() - 1)][1] as String) if not all.is_empty() else Color.GRAY


## Whether these pieces of armour go over everyday clothes and are seen. Light plates, which everybody starts with, fit beneath them.
static func covered_by(pieces: Array) -> bool:
	return pieces.any(func(id: String) -> bool: return id.get_slice("_", 1) != "light" and id.get_slice("_", 2) in ArmourModel.SLOTS)


## Puts the outfit on a PersonRig, or takes clothes off when `outfit` is null or not on. The suit stays loaded beneath,
## hidden, so changing takes no time.
static func wear(rig: PersonRig, body: String, outfit: Variant, long_hair := false) -> void:
	var bones := rig.get_skeleton()
	if bones == null:
		return
	for m: Node in bones.get_children():
		if m.has_meta(&"clothes"):
			(m as MeshInstance3D).mesh = ArrayMesh.new()
	if outfit == null or not outfit.on:
		PersonLook.set_over(rig, false, false)
		rig.set_covered(PackedStringArray())
		return
	var worn := {}
	for kind: String in LEAST:
		worn[kind] = {"id": LEAST[kind], "colour": 0}
	worn.merge(outfit.worn, true)
	var over: String = worn.get("outerwear", {}).get("id", "")
	var hides := PackedStringArray(SUIT)
	hides.append("suit_skin")
	if worn.shirt.id in ["tee", "work_shirt"]:
		_add(rig, bones, body, "arms", "arms", Color.WHITE, 0)
	if worn.get("gloves", {}).get("id", "") == "work_gloves":
		hides.append("skin_hands")
	for kind: String in worn:
		var id: String = worn[kind].id
		if kind == "patch":
			var on := PATCHED.filter(func(i: String) -> bool: return i in [over, worn.shirt.id])
			if on:
				_add(rig, bones, body, on[0], on[0] + "_patch", Color(), worn.patch.colour, id)
			continue
		if kind == "eyewear" and id == "dust_goggles" and worn.has("headgear"):
			continue # they are pushed up to where the hat is
		if kind == "belt" and over in ["bomber", "long_coat"]:
			continue
		var model := id
		if kind == "headgear" and long_hair:
			model += "_over"
		_add(rig, bones, body, id, model, colour(id, worn[kind].colour), _beneath(kind, over))
	PersonLook.set_over(rig, worn.has("headgear"), worn.get("eyewear", {}).get("id", "") in ["round_glasses", "tinted_glasses"])
	rig.set_covered(hides)


## What closes over it: nothing, a gilet, or something with sleeves. For trousers only a long coat counts.
static func _beneath(kind: String, over: String) -> int:
	if kind == "legwear":
		return 2 if over == "long_coat" else 0
	return 0 if kind != "shirt" or over == "" else 1 if over == "gilet" else 2


static func _add(rig: PersonRig, bones: Node3D, body: String, id: String, model: String, dye: Color, under: int, patch := "") -> void:
	var file := MODEL % [id, body]
	var parts := PackedStringArray([model])
	match id:
		"cap", "beanie", "head_wrap":
			file = MODEL % [model, body]
		"arms":
			parts = ["skin_arms"]
		"round_glasses", "tinted_glasses", "dust_goggles":
			model = "goggles_up" if id == "dust_goggles" else "glasses"
			parts = [model]
			file = "res://assets/character/extras_%s.glb" % body
	if not ResourceLoader.exists(file):
		return
	var before := bones.get_children()
	var mine := before.filter(func(m: Node) -> bool: return m.get_meta(&"clothes", "") == model)
	if mine.is_empty():
		if not rig.add_parts(file, parts):
			push_warning("clothes: " + rig.get_error())
			return
		mine = bones.get_children().filter(func(m: Node) -> bool: return m not in before)
		for m: MeshInstance3D in mine:
			m.set_meta(&"clothes", model)
			m.set_meta(&"mesh", m.mesh)
			m.name = "clothes_%s_%s" % [id, m.name]
		if id == "arms":
			PersonLook.add_arms(rig, body, mine)
			for m: MeshInstance3D in mine:
				m.set_meta(&"paint", m.get_surface_override_material(0))
	for m: MeshInstance3D in mine:
		m.mesh = m.get_meta(&"mesh")
		for i in m.mesh.get_surface_count():
			var part := m.mesh.surface_get_material(i).resource_name
			if patch != "":
				m.set_surface_override_material(i, _sewn(patch, under))
			elif id in EYEWEAR:
				m.set_surface_override_material(i, _eyewear(id, part, dye, m.mesh.surface_get_material(i)))
			elif TINTED.has(id):
				m.set_surface_override_material(i, _tinted(id, dye))
			elif id == "arms": # an empty mesh forgets what it was painted with
				m.set_surface_override_material(i, m.get_meta(&"paint"))
			else:
				m.set_surface_override_material(i, _cloth(id, part, dye, under))


static func _sewn(patch: String, index: int) -> Material:
	var key := [patch, index]
	if not _cloths.has(key):
		var made := ShaderMaterial.new()
		made.shader = load("res://character/patch.gdshader")
		made.set_shader_parameter("picture", load("res://assets/character/wear/%s_%d.png" % key))
		made.set_shader_parameter("lift", 0.008)
		_cloths[key] = made
	return _cloths[key]


## Thin metal round plain glass, a dark frame round coloured glass, and goggles by the colour of their strap.
static func _eyewear(id: String, part: String, dye: Color, was: Material) -> Material:
	var key := [id, part, dye]
	if not _cloths.has(key):
		var made: BaseMaterial3D = was.duplicate()
		match [id, part]:
			["round_glasses", "frame"]:
				made.albedo_color = dye
				made.metallic = 0.0 if dye.get_luminance() < 0.1 else 0.9
				made.roughness = 0.35
			["tinted_glasses", "frame"]:
				made.albedo_color = Color(0.03, 0.03, 0.035)
			["tinted_glasses", "lens"]:
				made.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
				made.albedo_color = Color(dye.darkened(0.45), 0.86)
				made.roughness = 0.05
			["dust_goggles", "strap"]:
				made.albedo_color = dye
		_cloths[key] = made
	return _cloths[key]


static func _tinted(id: String, dye: Color) -> Material:
	var key := [id, dye]
	if not _cloths.has(key):
		var made: BaseMaterial3D = load("res://assets/character/work_gear.tres").duplicate()
		var was := Color(TINTED[id] as String)
		made.albedo_color = Color(dye.r / was.r, dye.g / was.g, dye.b / was.b)
		_cloths[key] = made
	return _cloths[key]


static func _cloth(id: String, part: String, dye: Color, under: int) -> ShaderMaterial:
	var key := [id, part, dye, under]
	if not _cloths.has(key):
		var named := id + "/" + part
		var l: Array = LOOKS[named] if LOOKS.has(named) else LOOKS[id]
		if l.size() > 7:
			dye = Color(l[7] as String)
		var m := ShaderMaterial.new()
		m.shader = CLOTH
		var values := {"part": PARTS.get(part, 0), "cut": l[0], "weave": load(GearLook.TEX % l[1]), "weave_scale": l[2], "tone": l[3], "bump": l[4], "rough": l[5],
			"sheen": l[6], "cloth": dye, "thread": dye.lightened(0.28), "under": float(under), "metal": 1.0 if named in METAL else 0.0,
			"lift": 0.004 if id in ["bomber", "gilet", "long_coat"] else 0.002 if id == "jumper" else 0.0}
		for v: String in values:
			m.set_shader_parameter(v, values[v])
		_cloths[key] = m
	return _cloths[key]
