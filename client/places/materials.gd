class_name PlaceMaterials
## Full materials for places, looked up by the names used in the models.

const DIR := "res://assets/places/"
const WEAR_SIZE := 5.3  ## Metres. Not a multiple of any tile's size.
const TURF_BACK := Color(2.3, 1.95, 2.45)  ## What the picture of grass takes from the sod's own colour, and a little less green.
const WEAR_BACK := 1.045  ## Makes up for what it darkens.
## What is laid over a material hides this much of its own bumps (kit/overlays.py), so they are made so much stronger.
## At first it hid all of them, and every wall and floor was smooth on High and Ultra.
const UNDER := 2.0
## These have pictures so wide that they blur at your feet or an arm away. They get a grain up close.
const COARSE: Array[String] = ["floor_polished", "grown_floor", "apron", "apron_dry", "pad_slab", "pad_dry"]
const COARSE_ROCK: Array[String] = ["hill_rock", "hill_stone", "cliff", "strata", "strata_near", "rock"]
const FLOOR_BACK := 1.08
## Walls and floors that somebody cleans every night: halls, clinics, washrooms. With a workshop's wear they looked stained.
const CLEAN: Array[String] = ["plaster_white", "terrazzo", "terrazzo_hall", "tile_white"]
const CLEAN_BACK := 1.012
const ROCK_SIZE := 1.7  ## Metres.
const ROCK_BACK := 1.05
const ON_SALT: Array[String] = ["stack_halfway"]
static var _spec: Dictionary = {}
static var _made: Dictionary = {}
static var _worn: Dictionary[String, StandardMaterial3D] = {}
static var _shows_wear := true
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


## The same with years of use: broad patches, faint runs and scuffs over every wall and floor, laid on from the sides and
## above and much wider than any tile. Plain paint is no longer one flat colour, and pictures that repeat no longer look it.
## It stays where it is in the world, so doors and lifts go without.
static func worn(name: String) -> StandardMaterial3D:
	if _worn.has(name):
		return _worn[name]
	var m := get_material(name)
	var s: Dictionary = _spec.get(name, {})
	if m == null or m.transparency != BaseMaterial3D.TRANSPARENCY_DISABLED or s.is_empty() or s.emit > 0.0 or s.has("glow") or s.has("maps"):
		return m
	m = m.duplicate()
	if name in COARSE_ROCK:
		lay_over(m, "grain_rock", ROCK_SIZE, ROCK_BACK, true)
	elif name in COARSE:
		lay_over(m, "grain_floor", WEAR_SIZE, FLOOR_BACK, true)
	elif name in CLEAN:
		lay_over(m, "wear_clean", WEAR_SIZE, CLEAN_BACK)
	else:
		lay_over(m, "wear", WEAR_SIZE)
	m.uv2_world_triplanar = true
	show_over(m, _shows_wear)
	_worn[name] = m
	return m


## Lays a picture `size` metres wide over `m`, from the sides and above. It shows after `show_over`.
static func lay_over(m: BaseMaterial3D, picture: String, size: float, back := WEAR_BACK, bumps := false) -> void:
	var made := m.albedo_color
	m.albedo_color = Color(made.r * back, made.g * back, made.b * back, made.a)
	m.detail_blend_mode = BaseMaterial3D.BLEND_MODE_MUL
	m.detail_uv_layer = BaseMaterial3D.DETAIL_UV_2
	m.detail_albedo = load(DIR + "tex/%s_a.png" % picture)
	if bumps:
		m.detail_normal = load(DIR + "tex/%s_n.jpg" % picture)
	m.uv2_triplanar = true
	m.uv2_triplanar_sharpness = 4.0
	m.uv2_scale = Vector3.ONE / size


static func show_over(m: BaseMaterial3D, on: bool) -> void:
	if on != m.detail_enabled:
		m.detail_enabled = on
		m.normal_scale *= UNDER if on else 1.0 / UNDER


## It is read three times for each dot of the screen, so only High and Ultra have it.
static func show_wear(on: bool) -> void:
	if on != _shows_wear:
		_shows_wear = on
		for m: StandardMaterial3D in _worn.values():
			show_over(m, on)
		PlaceGlow.show_wear(on)


## A moving part without the wear, which would slide over it.
static func bare(n: MeshInstance3D) -> void:
	for i in n.mesh.get_surface_count():
		var m := n.mesh.surface_get_material(i)
		if m is StandardMaterial3D and m.detail_albedo:
			n.set_surface_override_material(i, get_material(m.resource_name))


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
			var m := worn(old.resource_name) if glows else get_material(old.resource_name)
			mesh.surface_set_material(i, PlaceGlow.fading(m) if i in fades else m)
	return mesh


## The earth banked up round a footing looked like planks with the bedded rock of cliffs on it. It gets the moon's own ground.
## `place` is for its colour: some stand on a salt flat.
## The sod of a lawn, which was one smooth green sheet under its blades.
static func turf(mesh: Mesh) -> void:
	for i in mesh.get_surface_count():
		var old := mesh.surface_get_material(i) as StandardMaterial3D
		if old and old.resource_name == "lantern_leaf":
			var m: StandardMaterial3D = old.duplicate()
			m.resource_name = "turf"
			m.cull_mode = BaseMaterial3D.CULL_BACK
			m.albedo_color = TURF_BACK
			m.albedo_texture = load(DIR + "tex/turf_a.jpg")
			m.normal_enabled = true
			m.normal_texture = load(DIR + "tex/turf_n.jpg")
			m.roughness = 1.0
			m.metallic_specular = 0.15
			m.uv1_triplanar = true  # a metre each, so four fit a piece of lawn and pieces meet
			mesh.surface_set_material(i, m)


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
