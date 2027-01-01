class_name PlaceMaterials
## Full materials for places, looked up by the names used in the models.

const DIR := "res://assets/places/"
const ON_SALT: Array[String] = ["stack_halfway"]
static var _spec: Dictionary = {}
static var _made: Dictionary = {}
static var _banks: Dictionary[bool, ShaderMaterial] = {}


static func get_material(name: String) -> StandardMaterial3D:
	if _made.has(name):
		return _made[name]
	if PrintPaper.is_print(name):
		return PrintPaper.material(name)
	if _spec.is_empty():
		_spec = JSON.parse_string(FileAccess.get_file_as_string(DIR + "materials.json"))
	if not _spec.has(name):
		push_warning("No place material called " + name)
		return null
	var s: Dictionary = _spec[name]
	var m := StandardMaterial3D.new()
	m.resource_name = name
	m.albedo_color = Color(s.color as String)
	m.roughness = s.rough
	m.metallic = s.metal
	m.vertex_color_use_as_albedo = true
	if s.tex != null:
		var base: String = DIR + "tex/" + s.tex
		m.albedo_texture = load(base + ("_a.png" if s.get("cut", false) else "_a.jpg"))
		m.normal_enabled = true
		m.normal_texture = load(base + "_n.jpg")
		m.normal_scale = s.get("bump", 1.0)
		var orm: Texture2D = load(base + "_r.jpg")
		m.roughness_texture = orm
		m.roughness_texture_channel = BaseMaterial3D.TEXTURE_CHANNEL_GREEN
		m.ao_enabled = true
		m.ao_texture = orm
		m.ao_texture_channel = BaseMaterial3D.TEXTURE_CHANNEL_RED
		if s.get("metal_map", false):  # stone with metal only here and there
			m.metallic_texture = orm
			m.metallic_texture_channel = BaseMaterial3D.TEXTURE_CHANNEL_BLUE
		m.uv1_scale = Vector3.ONE / float(s.tile)
		m.texture_filter = BaseMaterial3D.TEXTURE_FILTER_LINEAR_WITH_MIPMAPS_ANISOTROPIC
		m.uv1_triplanar = s.get("wrap", false)  # hills: laid on from three sides and blended, so that a round face has no seams
	if s.has("spec"):  # wet floors mirror more than dry ones
		m.metallic_specular = s.spec
	if s.has("maps"):  # relief and shine from a person's clothes; the colour is in the mesh
		var worn := "res://assets/character/tex/" + (s.maps as String)
		m.normal_enabled = true
		m.normal_texture = load(worn + "_normal.png")
		m.roughness_texture = load(worn + "_orm.jpg")
		m.roughness_texture_channel = BaseMaterial3D.TEXTURE_CHANNEL_GREEN
	if s.emit > 0.0:
		m.emission_enabled = true
		m.emission = m.albedo_color
		m.emission_energy_multiplier = s.emit
	if s.has("glow"):  # a picture that gives the light itself, such as a room behind a window
		m.albedo_color = Color(0.03, 0.03, 0.035)
		m.emission = Color.BLACK
		m.emission_texture = load(DIR + "tex/" + (s.glow as String) + "_a.jpg")
	if s.has("alpha"):
		m.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
		m.albedo_color.a = s.alpha
	if s.get("cut", false):
		m.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA_SCISSOR
		m.cull_mode = BaseMaterial3D.CULL_DISABLED
		if not s.get("open", false):  # leaves stay leaves at any distance
			m.next_pass = _closed(m)
	if s.get("double", false):
		m.cull_mode = BaseMaterial3D.CULL_DISABLED
	_made[name] = m
	return m


## Bars thinner than a pixel break up and crawl as you walk. So a grating closes with distance into a plain sheet as dark as
## its bars and holes together.
static func _closed(bars: StandardMaterial3D) -> StandardMaterial3D:
	var m := StandardMaterial3D.new()
	m.albedo_color = bars.albedo_color.darkened(0.55)
	m.roughness = 0.8
	m.metallic = bars.metallic * 0.5
	m.vertex_color_use_as_albedo = true
	m.cull_mode = BaseMaterial3D.CULL_DISABLED
	m.distance_fade_mode = BaseMaterial3D.DISTANCE_FADE_PIXEL_ALPHA
	m.distance_fade_min_distance = 3.0
	m.distance_fade_max_distance = 8.0
	return m


## The pictures a material still has to read from disk, so that they can be read on another thread.
static func textures(name: String) -> Array[String]:
	var out: Array[String] = []
	if PrintPaper.is_print(name):
		if name != PrintPaper.SHADOW and not PrintPaper._made.has(name):
			out.append(PrintPaper.DIR + name.trim_prefix("print_") + ".png")
		return out
	if not _is_known(name) or _made.has(name):
		return out
	if _spec[name].has("glow"):
		out.append(DIR + "tex/" + (_spec[name].glow as String) + "_a.jpg")
	if _spec[name].tex == null:
		return out
	var base: String = DIR + "tex/" + _spec[name].tex
	for end: String in ["_a.png" if _spec[name].get("cut", false) else "_a.jpg", "_n.jpg", "_r.jpg"]:
		out.append(base + end)
	return out


## Swaps the plain colours stored in a model for the full materials, by name. `glows` if PlaceGlow lights it from far off.
static func dress(mesh: Mesh, glows := false) -> Mesh:
	if glows and mesh is ArrayMesh and not mesh.has_meta(PlaceGlow.KEY) and not mesh.has_meta(PlaceGlow.FADES):  # imported before there were any
		_is_known("")
		PlaceGlow.bake(mesh, _spec)
	var fades: Array = mesh.get_meta(PlaceGlow.FADES, []) if glows else []
	for i in mesh.get_surface_count():
		var old := mesh.surface_get_material(i)
		if old and _is_known(old.resource_name):
			var m := get_material(old.resource_name)
			mesh.surface_set_material(i, PlaceGlow.fading(m) if i in fades else m)
	return mesh


## The earth banked up round a footing looked like planks with the bedded rock of cliffs on it. It gets the moon's own ground.
## `place` is for its colour: some stand on a salt flat.
static func earth(mesh: Mesh, place: String) -> void:
	for i in mesh.get_surface_count():
		var old := mesh.surface_get_material(i)
		if old and (old.resource_name == "rock" or place in ON_SALT and old.resource_name == "snow"):
			mesh.surface_set_material(i, bank(place in ON_SALT))


static func bank(salt: bool) -> ShaderMaterial:
	if not _banks.has(salt):
		var m := ShaderMaterial.new()
		m.resource_name = "bank"
		m.shader = load("res://places/bank.gdshader")
		for n: String in ["noise", "sand", "rock"]:
			m.set_shader_parameter(n if n == "noise" else n + "_close", load("res://world/ground_%s.png" % n))
		if salt:
			m.set_shader_parameter("sand", Color(0.86, 0.82, 0.75))
			m.set_shader_parameter("sand_red", Color(0.80, 0.73, 0.64))
			m.set_shader_parameter("stones", Color(0.70, 0.60, 0.50))
		_banks[salt] = m
	return _banks[salt]


static func _is_known(name: String) -> bool:
	if PrintPaper.is_print(name):
		return true
	if _spec.is_empty():
		_spec = JSON.parse_string(FileAccess.get_file_as_string(DIR + "materials.json"))
	return _spec.has(name)
