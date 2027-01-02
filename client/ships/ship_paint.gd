class_name ShipPaint
extends RefCounted
## Puts somebody's own colours and number on the outside of a ship: a `Scheme` of tl-core, as `Game` tells it, with
## `rgb` (three times red, green and blue, or null for the maker's own), `wear` 0 to 100 and `number`.
## The maker's surface stays, and only its paint changes, so a Dray is still a Dray. See coat.gdshader.

const SHADER := preload("coat.gdshader")
const DIGITS := preload("digits.png") ## 0 to 9 side by side
const DIGIT := Vector2i(136, 176)
const PLATE := Vector2i(512, 256)
const PLACES := ShipData.FOLDER + "/numbers.json"
## Main, second and trim as each maker paints them, which is what gets replaced. From the finished pictures.
const MAKERS := {
	"Dray & Sons": ["e5dcd1", "1f4d3b", "67625a"],
	"Patchwork Union": ["d9cdba", "bc9637", "a5593a"],
	"Harrow": ["c48d2c", "d0cdc4", "8d8d8b"],
	"Calloway & Finch": ["f0e3cd", "a55b2d", "c6995c"],
	"Reefwright": ["d3cbbc", "9a5c38", "5f5b51"],
	"Ostrell Heavy": ["8b8c8f", "2b3436", "727476"],
	"Halloran Volt": ["e9e9e7", "6e1212", "d9b52f"],
}
## Surfaces that carry paint. Tiles, tyres, glass, bare metal and lamps do not.
const SKINS: Array[String] = ["paint", "palette", "harrow_yellow", "harrow_grey", "bone", "copperskin", "armour", "armourdark", "armourbelly"]

static var _noise: NoiseTexture2D
static var _places: Dictionary = {}
static var _pictures: Dictionary[Array, ImageTexture] = {}

## The coats put on, for the glow of a hot entry.
var coats: Array[ShaderMaterial] = []
var _ship: ShipModel
var _numbers: Array[Node3D] = []
var _by_skin: Dictionary[Material, ShaderMaterial] = {}
var _before: Dictionary[MeshInstance3D, Dictionary] = {}


func _init(ship: ShipModel) -> void:
	_ship = ship


static func is_plain(scheme: Dictionary) -> bool:
	return scheme.get("rgb", [null, null, null]).all(func(c: Variant) -> bool: return c == null) and int(scheme.get("wear", 0)) == 0 and scheme.get("number") == null


## `outside` are the roots of the outside's detail levels.
func wear(scheme: Dictionary, outside: Array[Node3D]) -> void:
	var rgb: Array = scheme.get("rgb", [null, null, null])
	var bare: bool = rgb.all(func(c: Variant) -> bool: return c == null) and int(scheme.get("wear", 0)) == 0
	if bare:
		_strip()
	else:
		if _by_skin.is_empty():
			for root in outside:
				for m: MeshInstance3D in root.find_children("*", "MeshInstance3D", true, false):
					_cover(m)
		for c in coats:
			_mix(c, rgb, float(scheme.get("wear", 0)) / 100.0)
	_number(scheme.get("number"), rgb)


func set_heat(colour: Color, power: float) -> void:
	for c in coats:
		c.set_shader_parameter(&"glow", colour)
		c.set_shader_parameter(&"glow_power", power)


func _strip() -> void:
	for m in _before:
		if is_instance_valid(m):
			for i: int in _before[m]:
				m.set_surface_override_material(i, _before[m][i])
	_before.clear()
	_by_skin.clear()
	coats.clear()


func _cover(m: MeshInstance3D) -> void:
	for i in m.mesh.get_surface_count() if m.mesh else 0:
		var made := m.mesh.surface_get_material(i) as BaseMaterial3D
		if made == null or made.resource_name not in SKINS or m.material_override != null:
			continue
		if not _by_skin.has(made):
			_by_skin[made] = _coat(made)
			coats.append(_by_skin[made])
		_before.get_or_add(m, {})[i] = m.get_surface_override_material(i)
		m.set_surface_override_material(i, _by_skin[made])


func _coat(made: BaseMaterial3D) -> ShaderMaterial:
	var c := ShaderMaterial.new()
	c.resource_name = made.resource_name
	c.shader = SHADER
	c.set_shader_parameter(&"albedo_tex", made.albedo_texture)
	c.set_shader_parameter(&"tint", made.albedo_color)
	c.set_shader_parameter(&"orm_tex", made.roughness_texture)
	c.set_shader_parameter(&"rough_metal", Vector2(made.roughness, made.metallic))
	if made.normal_enabled and made.normal_texture:
		c.set_shader_parameter(&"normal_tex", made.normal_texture)
		c.set_shader_parameter(&"normal_depth", made.normal_scale)
	if made.emission_texture:
		c.set_shader_parameter(&"heat_tex", made.emission_texture)
	c.set_shader_parameter(&"by_corner", made.vertex_color_use_as_albedo)
	if made.detail_albedo == ShipFiles.GRAIN:
		c.set_shader_parameter(&"grain_col", ShipFiles.GRAIN)
		c.set_shader_parameter(&"grain_size", ShipFiles.GRAIN_SIZE)
		c.set_shader_parameter(&"grain", 1.0 if made.detail_enabled else 0.0)
	c.set_shader_parameter(&"patches", noise())
	return c


func _mix(c: ShaderMaterial, rgb: Array, worn: float) -> void:
	var own: Array = MAKERS.get(_ship.data.raw.get("maker", ""), MAKERS["Dray & Sons"])
	var maker := PackedVector3Array()
	var chosen := PackedVector3Array()
	var painted := PackedFloat32Array()
	for i in 3:
		var k := Color(own[i])
		maker.append(Vector3(k.r, k.g, k.b))
		var to := colour(rgb[i], k)
		chosen.append(Vector3(to.r, to.g, to.b))
		painted.append(0.0 if rgb[i] == null else 1.0)
	c.set_shader_parameter(&"maker", maker)
	c.set_shader_parameter(&"chosen", chosen)
	c.set_shader_parameter(&"painted", painted)
	c.set_shader_parameter(&"wear", worn)


static func colour(rgb: Variant, otherwise: Color) -> Color:
	return otherwise if rgb == null else Color8(int(rgb[0]), int(rgb[1]), int(rgb[2]))


static func noise() -> Texture2D:
	if _noise == null:
		var n := FastNoiseLite.new()
		n.seed = 7
		n.frequency = 0.03
		n.fractal_octaves = 4
		_noise = NoiseTexture2D.new()
		_noise.width = 256
		_noise.height = 256
		_noise.seamless = true
		_noise.generate_mipmaps = true
		_noise.noise = n
	return _noise


# ---------------------------------------------------------------- the number

static func places_of(ship: String) -> Array:
	if _places.is_empty():
		_places = JSON.parse_string(FileAccess.get_file_as_string(PLACES))
	return _places.get(ship, [])


## On a plate of the second colour, so that it can be read on any ship and covers a number the maker put there.
## Shapes, not a picture: they stay sharp beside the ship and follow her detail levels for nothing.
func _number(number: Variant, rgb: Array) -> void:
	for n in _numbers:
		n.queue_free()
	_numbers.clear()
	if number == null:
		return
	var own: Array = MAKERS.get(_ship.data.raw.get("maker", ""), MAKERS["Dray & Sons"])
	var ground := colour(rgb[1], Color(own[1]))
	var ink := colour(rgb[0], Color(own[0]))
	if absf(ground.get_luminance() - ink.get_luminance()) < 0.22:
		ink = Color("2a2927") if ground.get_luminance() > 0.35 else Color("e8e4da")
	for p: Array in places_of(_ship.data.name):
		var high: float = p[6]
		var way := Vector3(p[3], p[4], p[5])
		var d := Decal.new()
		d.name = "Number%d" % _numbers.size()
		d.texture_albedo = picture(int(number), ground, ink)
		d.size = Vector3(high * 2.0, float(p[7]), high)
		# A decal looks along its own -y, and its picture's top is its own -z.
		var right := Vector3.UP.cross(way).normalized()
		var up := way.cross(right).normalized()
		d.transform = Transform3D(Basis(right, way, -up), Vector3(p[0], p[1], p[2]))
		d.cull_mask = ShipModel.OUTSIDE_LAYER | ShipModel.OWN_HULL_LAYER | ShipModel.DETAIL_LAYER
		d.normal_fade = 0.5
		d.upper_fade = 0.02
		d.lower_fade = 0.02
		d.distance_fade_enabled = true
		d.distance_fade_begin = high * 420.0
		d.distance_fade_length = high * 80.0
		_ship.add_child(d)
		_numbers.append(d)


## The plate with its thin edge and up to three digits.
static func picture(number: int, ground: Color, ink: Color) -> ImageTexture:
	var key := [number, ground, ink]
	if _pictures.has(key):
		return _pictures[key]
	var p := Image.create_empty(PLATE.x, PLATE.y, false, Image.FORMAT_RGBA8)
	p.fill(ground)
	var edge := Rect2i(Vector2i.ZERO, PLATE).grow(-12)
	p.fill_rect(edge, ink)
	p.fill_rect(edge.grow(-5), ground)
	var sheet := DIGITS.get_image()
	if sheet.is_compressed():
		sheet.decompress()
	var words := str(clampi(number, 0, 999))
	var from := Vector2i((PLATE.x - DIGIT.x * words.length()) / 2, (PLATE.y - DIGIT.y) / 2)
	for i in words.length():
		var n := int(words[i])
		for y in DIGIT.y:
			for x in DIGIT.x:
				var much := sheet.get_pixel(n * DIGIT.x + x, y).r
				if much > 0.0:
					p.set_pixel(from.x + i * DIGIT.x + x, from.y + y, ground.lerp(ink, much))
	p.generate_mipmaps()
	if _pictures.size() > 60:
		_pictures.clear()
	_pictures[key] = ImageTexture.create_from_image(p)
	return _pictures[key]
