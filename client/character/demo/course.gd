extends Node3D
## A small lit course made of boxes: floor, stairs, ramp, ladder, pool, zero-g box, chair, crate.

const RISE := 0.17
const RUN := 0.29
const STEPS := 8
const TOP := RISE * STEPS

## Every solid box: [centre, size, slope about X in radians, colour].
var boxes := []
const LADDER := {bottom = Vector3(7, 0, -3.9), up = Vector3.UP, out = Vector3.BACK, length = 3.0}
## Water fills this, up to its top. Zero-g fills the other.
const WATER := AABB(Vector3(-9, -2.5, -9), Vector3(5, 2.4, 6))
const ZERO_G := AABB(Vector3(-9, 0, 2), Vector3(5, 4, 6))
const CHAIR := Vector3(0, 0, 5)
const SEAT_HEIGHT := 0.45
const CRATE := Vector3(3, 0.2, 5)

const FLOOR := Color(0.55, 0.53, 0.5)
const STEEL := Color(0.45, 0.5, 0.52)
const ORANGE := Color(0.75, 0.38, 0.15)


func _init() -> void:
	_box(Vector3(3, -1.5, 0), Vector3(14, 3, 20), FLOOR)
	_box(Vector3(-6.5, -1.5, 3.5), Vector3(5, 3, 13), FLOOR)
	_box(Vector3(-6.5, -1.5, -9.5), Vector3(5, 3, 1), FLOOR)
	_box(Vector3(-9.5, -1.5, 0), Vector3(1, 3, 20), FLOOR)
	_box(Vector3(-6.5, -2.75, -6), Vector3(5, 0.5, 6), STEEL)
	for i in STEPS:
		var h := RISE * (i + 1)
		_box(Vector3(1.7, h / 2, -2 - RUN * (i + 0.5)), Vector3(1.4, h, RUN), STEEL)
	var end := -2 - RUN * STEPS
	_box(Vector3(2.7, TOP / 2, end - 1), Vector3(3.4, TOP, 2), STEEL)
	var length := Vector2(3.4, TOP).length()
	var slope := atan2(TOP, 3.4)
	var middle := Vector3(3.7, TOP / 2, end + 1.7)
	_box(middle - Vector3(0, cos(slope), sin(slope)) * 0.1, Vector3(1.4, 0.2, length), ORANGE, slope)
	_box(Vector3(7, 1.5, -5), Vector3(2, 3, 2), STEEL)
	_box(CHAIR + Vector3(0, SEAT_HEIGHT - 0.05, 0), Vector3(0.5, 0.1, 0.5), ORANGE)
	_box(CHAIR + Vector3(0, 0.75, 0.28), Vector3(0.5, 0.7, 0.06), ORANGE)


func _ready() -> void:
	for b in boxes:
		add_child(_solid(b))
	for y in range(0, 10):
		_look(Vector3(7, 0.3 * y, -3.9), Vector3(0.5, 0.03, 0.03), ORANGE)
	for x in [6.75, 7.25]:
		_look(Vector3(x, 1.5, -3.9), Vector3(0.05, 3.0, 0.05), ORANGE)
	_look(WATER.get_center(), WATER.size, Color(0.1, 0.35, 0.45, 0.45))
	_look(ZERO_G.get_center(), ZERO_G.size, Color(0.5, 0.4, 0.8, 0.12))
	var sun := DirectionalLight3D.new()
	sun.rotation = Vector3(-0.9, 0.6, 0)
	sun.shadow_enabled = true
	sun.directional_shadow_max_distance = 30.0
	add_child(sun)
	var env := Environment.new()
	env.background_mode = Environment.BG_COLOR
	env.background_color = Color(0.62, 0.68, 0.72)
	env.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR
	env.ambient_light_color = Color(0.7, 0.75, 0.8)
	env.ambient_light_energy = 0.6
	var world := WorldEnvironment.new()
	world.environment = env
	add_child(world)


func _box(centre: Vector3, size: Vector3, colour: Color, slope := 0.0) -> void:
	boxes.append([centre, size, slope, colour])


func _solid(b: Array) -> StaticBody3D:
	var body := StaticBody3D.new()
	body.position = b[0]
	body.rotation.x = b[2]
	var shape := CollisionShape3D.new()
	shape.shape = BoxShape3D.new()
	shape.shape.size = b[1]
	body.add_child(shape)
	body.add_child(_mesh(b[1], b[3]))
	return body


func _look(centre: Vector3, size: Vector3, colour: Color) -> MeshInstance3D:
	var m := _mesh(size, colour)
	m.position = centre
	add_child(m)
	return m


## A loose crate to carry: 40 cm, handles at the sides.
static func crate() -> MeshInstance3D:
	return _mesh(Vector3(0.4, 0.3, 0.35), Color(0.25, 0.5, 0.3))


static func _mesh(size: Vector3, colour: Color) -> MeshInstance3D:
	var m := MeshInstance3D.new()
	m.mesh = BoxMesh.new()
	m.mesh.size = size
	var paint := StandardMaterial3D.new()
	paint.albedo_color = colour
	if colour.a < 1.0:
		paint.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
		m.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	else:
		paint.albedo_texture = _checks()
		paint.uv1_triplanar = true
		paint.uv1_world_triplanar = true
		paint.uv1_scale = Vector3.ONE * 2.0
	m.material_override = paint
	return m


static var _tile: ImageTexture
## Squares of 25 cm, so a sliding foot shows.
static func _checks() -> ImageTexture:
	if not _tile:
		var i := Image.create(64, 64, false, Image.FORMAT_RGB8)
		i.fill(Color(0.8, 0.8, 0.8))
		i.fill_rect(Rect2i(0, 0, 32, 32), Color.WHITE)
		i.fill_rect(Rect2i(32, 32, 32, 32), Color.WHITE)
		i.generate_mipmaps()
		_tile = ImageTexture.create_from_image(i)
	return _tile
