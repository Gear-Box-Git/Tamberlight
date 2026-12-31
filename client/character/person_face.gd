class_name PersonFace
## Gives one of the four bodies a face of its own: the shape of the features, and the colour of hair and skin.
## Call wear() once, after PersonRig.set_look(). faces.json has the people with names; anyone else gets a face
## worked out from a number, the same on every machine.
##
## A face: nose, hook, chin, jaw, cheeks, mouth, lips, old: from -1 to 1. hair, skin: what their usual colours are
## multiplied by. light, skin_light: how much brighter they are, for white on a dark-haired body. bald: true.
## wears: parts of extras_body_*.glb: beard_full, beard_short, moustache, glasses, glasses_up, goggles_up, lamp_up,
## hat_knit, hat_straw, hat_hard. style: other hair for body_f and body_f2: bob, half (shaved on one side) or short.
## Hats fit their own hair only. hat: what the hat's colour is multiplied by.

const NAMED := "res://character/faces.json"
const SHAPES: Array[String] = ["nose", "hook", "chin", "jaw", "cheeks", "mouth", "lips", "old"]
## Colours of hair for each body, beside its own. The older ones are greyer.
const HAIR := {
	"body_m": ["#ffffff", "#5a5a62", "#d8c49a", "#ffb27a", "#a7a39c"],
	"body_f": ["#ffffff", "#4c4a52", "#c9c08a", "#8d7f78", "#ddc7b0"],
	"body_m2": ["#ffffff", "#8a8784", "#cfcac4"],
	"body_f2": ["#ffffff", "#f0d8c8", "#ffe9dc", "#c8a890"],
}
static var _named := {}
static var _paint := {}  ## [material, colour] to the painted copy, so that people share them.


## `body` is the name of the model, such as body_m.
static func wear(rig: Node3D, body: String, who: Variant) -> void:
	var face := named(who) if who is String else {}
	if face.is_empty():
		face = made_up(body, hash(who))
	var wears := PackedStringArray(face.get("wears", []))
	var style := "hair_" + (face.style as String) if face.has("style") else ""
	if style:
		wears.append(style)
	if not wears.is_empty() and not rig.add_parts("res://assets/character/extras_%s.glb" % body, wears):
		push_warning("face: " + rig.get_error())
	for m: MeshInstance3D in rig.find_children("*", "MeshInstance3D", true, false):
		var part := String(m.name)
		var beard := part.begins_with("beard") or part.begins_with("moustache")
		if beard or part.begins_with("skin_head"):
			for shape in SHAPES:
				if m.find_blend_shape_by_name(shape) >= 0:
					m.set("blend_shapes/" + shape, float(face.get(shape, 0.0)))
		if part.begins_with("hair") and (face.get("bald", false) or style and not part.begins_with(style)):
			m.mesh = ArrayMesh.new()        # empty, not null: others dye and count the surfaces of every part
		elif beard or part.begins_with("hair") or part.begins_with("brows"):
			_tint(m, Color(face.get("hair", "#ffffff")), face.get("light", 1.0))
		elif part.begins_with("skin"):
			_tint(m, Color(face.get("skin", "#ffffff")), face.get("skin_light", 1.0))
		elif part.begins_with("hat"):
			_tint(m, Color(face.get("hat", "#ffffff")), 1.0)


static func named(who: String) -> Dictionary:
	if _named.is_empty():
		_named = JSON.parse_string(FileAccess.get_file_as_string(NAMED))
	return _named.get(who, {})


static func made_up(body: String, number: int) -> Dictionary:
	var rng := RandomNumberGenerator.new()
	rng.seed = number
	var face := {}
	for shape in SHAPES:
		face[shape] = clampf(rng.randfn(0.0, 0.33), -0.6, 0.6)
	var hair: Array = HAIR.get(body, ["#ffffff"])
	face.hair = hair[rng.randi() % hair.size()]
	var light := rng.randf_range(0.8, 1.0)
	face.skin = Color(light, light * rng.randf_range(0.96, 1.0), light * rng.randf_range(0.92, 1.0)).to_html(false)
	# Some have a beard, and some need glasses.
	var luck := rng.randf()
	var wears := []
	if body.begins_with("body_m") and luck < 0.42:
		wears.append("beard_short" if luck < 0.2 else "beard_full" if luck < 0.32 else "moustache")
	if rng.randf() < 0.09:
		wears.append("glasses")
	if body.begins_with("body_f") and rng.randf() < 0.6:
		face.style = ["bob", "bob", "short"][rng.randi() % 3]
	face.wears = wears
	return face


static func _tint(m: MeshInstance3D, colour: Color, much: float) -> void:
	if m.mesh == null or colour == Color.WHITE and much == 1.0:
		return
	for i in m.mesh.get_surface_count():
		var old := m.mesh.surface_get_material(i) as BaseMaterial3D
		if old == null:
			continue
		var key := [old, colour, much]
		if not _paint.has(key):
			_paint[key] = _painted(old, colour, much)
		m.set_surface_override_material(i, _paint[key])


static func _painted(old: BaseMaterial3D, colour: Color, much: float) -> BaseMaterial3D:
	var made := old.duplicate() as BaseMaterial3D
	made.albedo_color = Color(old.albedo_color.r * colour.r * much, old.albedo_color.g * colour.g * much, old.albedo_color.b * colour.b * much)
	if old.next_pass is BaseMaterial3D:
		made.next_pass = _painted(old.next_pass, colour, much)
	return made
