## A lit stand that shows one ship from outside, for the yard: in any fit and any paint. Drag to walk round it, roll the
## wheel to come closer. It turns slowly by itself until somebody does.
class_name UiShipStage
extends SubViewportContainer

const FOV := 30.0
const TURN := 0.12 ## radians a second

var view: SubViewport
var camera: Camera3D
var ship: ShipModel
var model := ""
var yaw := 2.45 ## from the front at one side
var pitch := 0.2
var near := 1.0
var still := false ## for pictures, and once somebody has turned it
var _held := false


func _init() -> void:
	stretch = true
	focus_mode = Control.FOCUS_NONE
	size_flags_horizontal = Control.SIZE_EXPAND_FILL
	view = SubViewport.new()
	view.own_world_3d = true
	view.msaa_3d = Viewport.MSAA_4X
	view.handle_input_locally = false
	add_child(view)
	_light()
	camera = Camera3D.new()
	camera.fov = FOV
	camera.far = 2000.0
	view.add_child(camera)


func _light() -> void:
	var env := Environment.new()
	env.background_mode = Environment.BG_COLOR
	env.background_color = Color("242f32")
	env.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR
	env.ambient_light_color = Color("b4bfc2")
	env.ambient_light_energy = 0.55
	env.reflected_light_source = Environment.REFLECTION_SOURCE_SKY
	var dome := Sky.new()
	var paint := ProceduralSkyMaterial.new()
	paint.sky_top_color = Color("95a6ac")
	paint.sky_horizon_color = Color("e2e6e4")
	paint.ground_bottom_color = Color("2a2c2c")
	paint.ground_horizon_color = Color("928f8a")
	dome.sky_material = paint
	env.sky = dome
	env.tonemap_mode = Environment.TONE_MAPPER_AGX
	var world := WorldEnvironment.new()
	world.environment = env
	view.add_child(world)
	for lamp: Array in [[Vector3(-34, 205, 0), 1.15, "ffecd6", true], [Vector3(-12, 100, 0), 0.4, "c8daf5", false], [Vector3(-20, 20, 0), 0.8, "eef2ff", false]]:
		var l := DirectionalLight3D.new()
		l.rotation_degrees = lamp[0]
		l.light_energy = lamp[1]
		l.light_color = Color(lamp[2] as String)
		l.shadow_enabled = lamp[3]
		view.add_child(l)


## `paint` is a scheme with its `rgb`, as `Game` tells it.
func show_ship(name: String, paint: Dictionary) -> void:
	if name != model:
		model = name
		if ship != null:
			ship.queue_free()
		ship = ShipModel.create(name) if DirAccess.dir_exists_absolute("%s/%s" % [ShipData.FOLDER, name]) else null
		if ship != null:
			view.add_child(ship)
			if ship.has_group(&"gear"):
				ship.set_group(&"gear", 1.0)
			for l: Light3D in view.find_children("*", "DirectionalLight3D", true, false):
				l.directional_shadow_max_distance = ship.data.length * 4.0
		_place()
	if ship != null:
		ship.wear_paint(paint)


func _place() -> void:
	if ship == null:
		return
	var size := ship.data.length
	var middle := ship.data.box.get_center()
	# Far enough that the whole length fits across, however narrow the stand is.
	var wide := tan(deg_to_rad(FOV * 0.5)) * clampf(size_ratio(), 0.6, 2.4)
	var far := size * 0.56 / wide * near
	camera.position = middle + Vector3(sin(yaw) * cos(pitch), sin(pitch), cos(yaw) * cos(pitch)) * far
	camera.look_at_from_position(camera.position, middle)


func size_ratio() -> float:
	return size.x / maxf(size.y, 1.0)


func _process(dt: float) -> void:
	if not still:
		yaw += dt * TURN
	_place()


func _gui_input(e: InputEvent) -> void:
	if e is InputEventMouseButton:
		if e.button_index == MOUSE_BUTTON_LEFT:
			_held = e.pressed
		elif e.pressed and e.button_index in [MOUSE_BUTTON_WHEEL_UP, MOUSE_BUTTON_WHEEL_DOWN]:
			near = clampf(near * (0.9 if e.button_index == MOUSE_BUTTON_WHEEL_UP else 1.1), 0.3, 1.5)
			accept_event()
	elif e is InputEventMouseMotion and _held:
		still = true
		yaw -= e.relative.x * 0.008
		pitch = clampf(pitch + e.relative.y * 0.006, -0.6, 1.3)
		accept_event()
