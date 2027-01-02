class_name ShipFiles
extends RefCounted
## Loads a ship's models once and fixes up the materials every copy of the ship shares.
## What differs from ship to ship (glow, heat, lamps, screens) is done in ShipModel.

## Plates of undersides. Their relief is laid on thinly: at full strength it tilts parts of a belly in shadow towards a low
## Sun, and they shine as bright stripes. The gaps between the plates are in the colour picture too.
const BELLY: Array[String] = ["tile", "tilegrey", "armourbelly"]
const GLASS_SHADER := preload("glass.gdshader")
## Skin, heat tiles and engine throats that reach into some rooms. They change as the ship flies.
const OUTSIDE_KINDS := ["paint", "throat", "tile", "tilegrey"]
const ROOM_WEAR_SIZE := 3.7  ## Metres.
const GLASS := ["glass", "glassclear", "glasscopper"]
const GRAIN := preload("grain_col.png")
const GRAIN_NORMAL := preload("grain_nrm.png")
const GRAIN_SIZE := 1.2                       # metres one tile covers
## The inside is drawn at least this near. By this distance glass has gone solid, so nobody sees through an empty hull.
const INSIDE_NEAR := 60.0
## Ships kept spotless: a hospital, and the liners. Wear looked like mould on the Gannet's white walls.
const SPOTLESS := ["gannet", "linnet", "evensong", "nocturne"]

static var _cache: Dictionary[String, ShipFiles] = {}
static var _coming: Dictionary[String, bool] = {}
static var _grained: Array[BaseMaterial3D] = []

## Outside, most detailed first.
var outside: Array[PackedScene] = []
## Null if the ship has no rooms.
var inside: PackedScene


## Null, with an error, when the ship has no models.
static func load_ship(ship: String) -> ShipFiles:
	if _cache.has(ship):
		return _cache[ship]
	var f := ShipFiles.new()
	var stem := "%s/%s/%s" % [ShipData.FOLDER, ship, ship]
	while true:
		var scene := _scene("%s_out_lod%d.glb" % [stem, f.outside.size()], f.outside.size())
		if scene == null:
			break
		f.outside.append(scene)
	f.inside = _scene(stem + "_in.glb", 0)
	if f.outside.is_empty():
		push_error("Ship '%s' has no model: %s_out_lod0.glb is missing or did not import" % [ship, stem])
		return null
	_cache[ship] = f
	return f


static func is_loaded(ship: String) -> bool:
	return _cache.has(ship)


## Loads a kind of ship without holding up the game, which `load_ship` does for up to half a second. Pictures come on
## another thread. Models do not, because Godot updates their new materials on the main thread meanwhile, but only
## one comes in each frame.
static func load_quietly(ship: String, tree: SceneTree) -> void:
	while _coming.has(ship):  # asking for a picture twice at once is an error
		await tree.process_frame
	if _cache.has(ship):
		return
	_coming[ship] = true
	var held: Array[Resource] = []  # until the ship holds them
	for part: String in ["out_lod0", "out_lod1", "out_lod2", "in"]:
		var path := "%s/%s/%s_%s.glb" % [ShipData.FOLDER, ship, ship, part]
		if not ResourceLoader.exists(path):
			continue
		var asked: Array[String] = []
		for d in ResourceLoader.get_dependencies(path):
			var file := d.get_slice("::", 2) if d.get_slice_count("::") > 2 else d
			if file.get_extension() in ["png", "jpg"] and ResourceLoader.exists(file) and ResourceLoader.load_threaded_request(file) == OK:
				asked.append(file)
		for file in asked:
			while ResourceLoader.load_threaded_get_status(file) == ResourceLoader.THREAD_LOAD_IN_PROGRESS:
				await tree.process_frame
			held.append(ResourceLoader.load_threaded_get(file))
		held.append(load(path))
		await tree.process_frame
	load_ship(ship)
	_coming.erase(ship)
	await tree.process_frame


static func _scene(path: String, level: int) -> PackedScene:
	var scene: PackedScene
	if ResourceLoader.exists(path):
		scene = load(path) as PackedScene
	elif FileAccess.file_exists(path):          # not imported yet: read the file itself
		var doc := GLTFDocument.new()
		var state := GLTFState.new()
		if doc.append_from_file(path, state) != OK:
			return null
		var root := doc.generate_scene(state)
		scene = PackedScene.new()
		scene.pack(root)
		root.free()
	if scene == null:
		return null
	var probe := scene.instantiate()            # its meshes and materials are the shared ones
	for mi: MeshInstance3D in probe.find_children("*", "MeshInstance3D", true, false):
		for s in mi.mesh.get_surface_count():
			var m := mi.mesh.surface_get_material(s) as BaseMaterial3D
			if m:
				mi.mesh.surface_set_material(s, _shared(m, level))
				if path.contains("_out_") and m.resource_name not in GLASS:
					m.cull_mode = BaseMaterial3D.CULL_DISABLED    # covers, panels and hatches show their backs as they turn, and behind a gap is dark hull, not sky
				if path.ends_with("_in.glb") and path.get_file().trim_suffix("_in.glb") not in SPOTLESS and _takes_wear(m):
					_wear(m)
	probe.free()
	return scene


## Fine scuffs over the painted picture, which is only about a centimetre a dot. Laid on from the three sides.
## Follows the detail setting: off at Low and Medium.
static func _grain(m: BaseMaterial3D) -> void:
	m.detail_uv_layer = BaseMaterial3D.DETAIL_UV_2
	m.detail_blend_mode = BaseMaterial3D.BLEND_MODE_MUL
	m.detail_albedo = GRAIN
	m.detail_normal = GRAIN_NORMAL
	m.uv2_triplanar = true
	m.uv2_scale = Vector3.ONE / GRAIN_SIZE
	_follow_detail(m)


static func _follow_detail(m: BaseMaterial3D) -> void:
	_grained.append(m)
	_set_grain()
	if not Quality.shared().changed.is_connected(_set_grain):
		Quality.shared().changed.connect(_set_grain)


## Rooms get the same patches, runs and scuffs as the walls of places, so that plain panels are not one flat colour.
static func _takes_wear(m: BaseMaterial3D) -> bool:
	return m.transparency == BaseMaterial3D.TRANSPARENCY_DISABLED and not m.emission_enabled and m.detail_albedo == null \
		and m.resource_name not in GLASS and m.resource_name not in OUTSIDE_KINDS and not PrintPaper.is_print(m.resource_name) and not m.resource_name.begins_with("screen")


static func _wear(m: BaseMaterial3D) -> void:
	var made := m.albedo_color
	m.albedo_color = Color(minf(made.r * PlaceMaterials.WEAR_BACK, 1.0), minf(made.g * PlaceMaterials.WEAR_BACK, 1.0), minf(made.b * PlaceMaterials.WEAR_BACK, 1.0))
	m.detail_uv_layer = BaseMaterial3D.DETAIL_UV_2
	m.detail_blend_mode = BaseMaterial3D.BLEND_MODE_MUL
	m.detail_albedo = load(PlaceMaterials.DIR + "tex/wear_a.jpg")
	m.uv2_triplanar = true
	m.uv2_triplanar_sharpness = 4.0
	m.uv2_scale = Vector3.ONE / ROOM_WEAR_SIZE
	_follow_detail(m)


static func _set_grain() -> void:
	for m in _grained:
		m.detail_enabled = Quality.level("detail") >= 2


static func _shared(m: BaseMaterial3D, level: int) -> Material:
	if PrintPaper.is_print(m.resource_name):
		var paper := PrintPaper.material(m.resource_name)
		return paper if paper else m
	m.texture_filter = BaseMaterial3D.TEXTURE_FILTER_LINEAR_WITH_MIPMAPS_ANISOTROPIC
	if m.resource_name == "paint" and level == 0:
		_grain(m)
	if m.resource_name in BELLY:
		m.normal_scale = 0.15
	if m.resource_name not in GLASS:
		return m
	if level > 0:
		m.transparency = BaseMaterial3D.TRANSPARENCY_DISABLED
		m.albedo_color.a = 1.0
		return m
	var g := ShaderMaterial.new()
	g.resource_name = m.resource_name
	g.shader = GLASS_SHADER
	g.set_shader_parameter(&"tint", m.albedo_color)
	g.set_shader_parameter(&"roughness", m.roughness)
	g.set_shader_parameter(&"solid_from", INSIDE_NEAR * 0.7)
	g.set_shader_parameter(&"solid_at", INSIDE_NEAR)
	return g
