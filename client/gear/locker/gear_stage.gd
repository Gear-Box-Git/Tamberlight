## A lit corner of nowhere that shows one person in armour, or one gun, inside a screen.
## Drag it, or call `turn`, to look from another side. A gun on the bench is rolled over where it lies.
class_name GearStage
extends SubViewportContainer

## Each: which way it is turned, how bright, its colour, and whether it throws shadows.
const LAMPS := [[Vector3(-38, 35, 0), 1.7, "fff1de", true], [Vector3(-15, -120, 0), 0.8, "cfe2ff", false], [Vector3(-20, 170, 0), 0.6, "ffffff", false]]
## Suit parts the armour takes the place of.
const UNDER := ["plates", "pack", "helmet", "visor"]
const Sets := preload("res://gear/locker/stage_sets.gd")
const EDGES := preload("res://gear/locker/stage_edges.gdshader")
## How steeply the workbench is looked down on, in degrees.
const BENCH_TILT := 60.0
## What the locker room must show of someone standing in it, in metres: the tallest suit with room to spare, and
## the widest. The floor a little below the soles is part of it.
const FIGURE := Rect2(-0.52, -0.15, 1.04, 2.23)

## What the player made of themselves in the character creator, so that they see their own face here.
static var own_look := {}
var view: SubViewport
var turntable: Node3D
var camera: Camera3D
## What stands round it: "bench" for a gun, "lockers" for a person, or nothing at all.
var room := "":
	set(v):
		room = v
		_furnish()
## Pixels kept clear above and below a gun on the bench, for the names of its parts.
var margin := 0.0:
	set(v):
		if not is_equal_approx(v, margin):
			margin = v
			_frame()
var _set: Node3D
var _sky: Environment
var _framed := [] ## what the bench was last laid out for
var _lamps: Array[DirectionalLight3D] = []
var _looks := {} ## the one shown now
var _yaw := 0.0
var push := 0.0 ## how far a right stick is pushed
var _shown := []
var _person: Node3D
var _lamp: SuitLampFitting ## on the suit's ring
var _under: Node3D
var _held: Dictionary[String, Array] = {}
var _wears := {}
var _paint: Array[Color] = []
var _number := -1
var _box := AABB()
var _plain := AABB() ## the gun's own box, before it is laid anywhere


func _init() -> void:
	stretch = true
	mouse_filter = Control.MOUSE_FILTER_STOP
	size_flags_horizontal = Control.SIZE_EXPAND_FILL
	size_flags_vertical = Control.SIZE_EXPAND_FILL
	view = SubViewport.new()
	view.own_world_3d = true
	view.transparent_bg = true
	view.msaa_3d = Viewport.MSAA_4X
	view.handle_input_locally = false
	add_child(view)
	resized.connect(_frame)
	var sky := Environment.new()
	sky.background_mode = Environment.BG_COLOR
	sky.background_color = Color(0, 0, 0, 0)
	sky.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR
	sky.ambient_light_color = Color("aebfc4")
	sky.ambient_light_energy = 0.55
	sky.reflected_light_source = Environment.REFLECTION_SOURCE_SKY
	var dome := Sky.new()
	var look := ProceduralSkyMaterial.new()
	look.sky_top_color = Color("8fa3aa")
	look.sky_horizon_color = Color("dfe6e4")
	look.ground_bottom_color = Color("23282a")
	look.ground_horizon_color = Color("8a8f8e")
	dome.sky_material = look
	sky.sky = dome
	sky.tonemap_mode = Environment.TONE_MAPPER_AGX
	_sky = sky
	var world := WorldEnvironment.new()
	world.environment = sky
	view.add_child(world)
	for lamp: Array in LAMPS:
		var l := DirectionalLight3D.new()
		l.rotation_degrees = lamp[0]
		l.light_energy = lamp[1]
		l.light_color = Color(lamp[2] as String)
		l.shadow_enabled = lamp[3]
		view.add_child(l)
		_lamps.append(l)
	turntable = Node3D.new()
	view.add_child(turntable)
	camera = Camera3D.new()
	camera.near = 0.05
	view.add_child(camera)


## `worn` lists `{id, sides}`, as the server does. Only the pieces that changed are taken off and put on.
func show_person(body: String, worn: Array, paint: Array[Color] = [], number := -1) -> void:
	if _person == null or _shown != ["person", body] or _looks != own_look:
		_empty()
		_shown = ["person", body]
		_person = (load("res://assets/character/suit_dray_%s.glb" % body) as PackedScene).instantiate()
		turntable.add_child(_person)
		_add_body(body)
		_looks = own_look.duplicate(true)
		if own_look.get("body") == body:
			PersonLook.wear(_under, own_look)
			PersonFigure.wear(_skeleton(), own_look.get("figure", {}))
		_yaw = deg_to_rad(155)
		_frame()
		GearPoses.strike(_skeleton(), "stand")
		_lamp = SuitCollar.lamp_on(_skeleton())
	if paint != _paint or number != _number:
		_paint = paint
		_number = number
		_wears.clear()
	var now := {}
	for p: Dictionary in worn:
		var bits: PackedStringArray = p["id"].split("_")
		now[bits[2]] = [bits[0], bits[1], condition(p)]
	SuitLook.dress(_person, now["pressure"][0] if now.has("pressure") else "dray")
	SuitLook.dress(_under, now["skin"][0] if now.has("skin") else "dray")
	_see(_person, ["suit_pressure", "gloves", "ring_neck"], now.has("pressure"))
	_lamp.visible = now.has("pressure")
	_see(_under, ["suit_skin", "skin_hands"], not now.has("pressure"))
	for m: MeshInstance3D in _under.get_children():
		if String(m.name).begins_with("hair") or m.get_meta(&"kind", "") == "hair":
			m.visible = not now.has("helmet")
	_see(_person, UNDER, false)
	# The pressure suit has no feet of its own.
	_see(_person, ["boots"], now.has("pressure") and not now.has("boots"))
	_see(_person, ["ankles"], now.has("pressure") and now.has("boots"))
	for slot in ArmourModel.SLOTS:
		var want: Array = now.get(slot, [])
		if _wears.get(slot, ["never"]) == want:
			continue
		for h: Node3D in _held.get(slot, []):
			h.queue_free()
		_held.erase(slot)
		_wears[slot] = want
		if want:
			_held[slot] = ArmourModel.wear(_skeleton(), ArmourModel.BONES, want[0], want[1], slot, _paint, wear_shown(want[2]), 0.05, body, _number)
	_turned()


func show_gun(gun: String, parts: Array[String], paint: Array[Color] = [], wear := 0.2) -> void:
	var same: bool = _shown.size() > 1 and _shown[0] == "gun" and _shown[1] == gun
	var want := ["gun", gun, parts.duplicate(), paint.duplicate(), wear]
	if _shown == want:
		return
	var yaw := _yaw if same else (0.0 if room == "bench" else deg_to_rad(90))
	_empty()
	_shown = want
	_yaw = yaw
	var model := GunModel.new()
	turntable.add_child(model)
	model.build(gun, parts, paint, wear)
	if room == "bench": # it lies on its side, its top away from whoever looks
		model.rotation.z = -PI / 2.0
	_plain = _bounds(model)
	var box := model.transform * _plain
	model.position = -box.get_center()
	if room == "bench":
		model.position.y = -box.position.y
	_box = AABB(box.position + model.position, box.size)
	_frame()
	_turned()


func _frame() -> void:
	if _shown.is_empty():
		return
	var aspect := size.x / maxf(1, size.y) if size.y > 0 else 1.0
	if _shown[0] == "person":
		camera.fov = 26
		if room != "lockers":
			camera.transform = Transform3D(Basis(), Vector3(0, 0.95, 4.7))
			return
		var tan_half := tan(deg_to_rad(13))
		var far := maxf(FIGURE.size.y, FIGURE.size.x / maxf(0.2, aspect)) / 2.0 / tan_half
		var middle := Vector3(0, FIGURE.end.y - maxf(FIGURE.size.y, FIGURE.size.x / maxf(0.2, aspect)) / 2.0, 0)
		middle.y = maxf(middle.y, FIGURE.get_center().y)
		# A little from above, so that the floor is there to stand on.
		var from := Basis(Vector3.RIGHT, deg_to_rad(-4))
		camera.transform = Transform3D(from, middle + from.z * far)
	elif room == "bench":
		_frame_bench(aspect)
	else:
		# As large as fits, a little low to leave room for words above it.
		camera.fov = 20
		var tall := maxf(_box.size.z * 1.1 / maxf(0.5, aspect), _box.size.y * 1.35)
		camera.transform = Transform3D(Basis(), Vector3(0, tall * 0.11, tall * 0.5 / tan(deg_to_rad(10)) + _box.size.x))


## The gun as large as fits with `margin` left above and below, and the bench laid out round what is then seen.
func _frame_bench(aspect: float) -> void:
	camera.fov = 22
	var tan_v := tan(deg_to_rad(11))
	var tan_h := tan_v * aspect
	var from := Basis(Vector3.RIGHT, deg_to_rad(-BENCH_TILT))
	var share_y := clampf(1.0 - 2.0 * margin / maxf(1.0, size.y), 0.3, 0.8)
	var side_on := Basis(Vector3.UP, PI / 2.0) # as it first lies, before anybody turns it
	var aim := side_on * _box.get_center()
	var far := 0.9 # a pistol is not brought any nearer than this
	for i in 8:
		var c := side_on * _box.get_endpoint(i) - aim
		far = maxf(far, c.dot(from.z) + maxf(absf(c.dot(from.x)) / (tan_h * 0.82), absf(c.dot(from.y)) / (tan_v * share_y)))
	camera.transform = Transform3D(from, aim + from.z * far)
	var now := [snappedf(far, 0.001), snappedf(aspect, 0.001)]
	if now == _framed and _set != null:
		return
	_framed = now
	var at := camera.transform
	var spot := func(on: Vector2) -> Vector3:
		var way := at.basis * Vector3((on.x * 2.0 - 1.0) * tan_h, (1.0 - on.y * 2.0) * tan_v, -1.0)
		return at.origin + way * (-at.origin.y / way.y)
	if _set != null:
		_set.free()
	_set = Sets.bench(spot, 2.0 * far * tan_h)
	view.add_child(_set)
	_lamps[0].directional_shadow_max_distance = far + 2.0


## The set, and the lights that go with it.
func _furnish() -> void:
	if _set != null:
		_set.free()
		_set = null
	_framed = []
	material = null
	if room == "":
		return
	var edges := ShaderMaterial.new()
	edges.shader = EDGES
	material = edges
	var key := _lamps[0]
	key.directional_shadow_mode = DirectionalLight3D.SHADOW_ORTHOGONAL
	key.shadow_bias = 0.02
	key.shadow_normal_bias = 0.6
	key.shadow_blur = 1.5
	if room == "lockers":
		_set = Sets.lockers()
		view.add_child(_set)
		key.directional_shadow_max_distance = 9.0
		key.light_energy = 2.0
		edges.set_shader_parameter("fade", Vector2(0.09, 0.05))
	else:
		# From high behind and to the left, so that the shadow falls towards whoever looks.
		key.rotation_degrees = Vector3(-56, -150, 0)
		key.light_energy = 1.25
		_lamps[1].rotation_degrees = Vector3(-50, 30, 0)
		_lamps[1].light_energy = 0.35
		_lamps[1].light_color = Color("fff1de")
		_lamps[2].rotation_degrees = Vector3(-25, -70, 0)
		_lamps[2].light_energy = 0.35
		_sky.ambient_light_energy = 0.32


## The share of a piece that is left, over all its sides.
static func condition(piece: Dictionary) -> float:
	var total := 0.0
	var sides: Array = piece.get("sides", [1.0, 1.0, 1.0, 1.0])
	for s: float in sides:
		total += s
	return total / sides.size()


## How worn a piece looks at this condition. A new one is clean, and nothing is ever only bare metal.
static func wear_shown(left: float) -> float:
	return lerpf(0.75, 0.05, clampf(left, 0, 1))


func turn(radians: float) -> void:
	_yaw += radians
	_turned()


## How far what is shown has been turned, in radians.
func turned() -> float:
	return _yaw


func _turned() -> void:
	if room != "bench" or _shown.is_empty() or _shown[0] != "gun":
		turntable.rotation.y = _yaw
		return
	# Rolled about its barrel, and set down again, so that it always rests on the bench.
	turntable.rotation.y = PI / 2.0
	var model := turntable.get_child(0) as Node3D
	model.rotation.z = -PI / 2.0 + _yaw
	var box := Transform3D(model.transform.basis) * _plain
	model.position = -box.get_center()
	model.position.y = -box.position.y
	# Standing higher, it is drawn back a little, so that it stays in the middle of the picture.
	model.position.x -= (box.size.y / 2.0 - _box.get_center().y) / tan(deg_to_rad(BENCH_TILT))


func _gui_input(e: InputEvent) -> void:
	if e is InputEventMouseMotion and e.button_mask & MOUSE_BUTTON_MASK_LEFT:
		turn(e.relative.x * 0.01)
		accept_event()


## Any controller's right stick, not only the first one plugged in.
func _input(e: InputEvent) -> void:
	if e is InputEventJoypadMotion and e.axis == JOY_AXIS_RIGHT_X:
		push = e.axis_value


func _process(dt: float) -> void:
	if absf(push) > 0.2 and is_visible_in_tree():
		turn(push * dt * 2.5)


func _skeleton() -> Skeleton3D:
	return _person.find_children("*", "Skeleton3D", true, false)[0]


## The suit files hold no person. The bare body, in its skin suit, goes on the same skeleton.
func _add_body(body: String) -> void:
	_under = Node3D.new()
	_skeleton().add_child(_under)
	var bare := (load("res://assets/character/%s.glb" % body) as PackedScene).instantiate()
	for m: MeshInstance3D in bare.find_children("*", "MeshInstance3D", true, false):
		m.owner = null
		m.reparent(_under, false)
		m.skeleton = NodePath("../..")
	bare.free()


func _see(of: Node, names: Array, yes: bool) -> void:
	for n: String in names:
		var mesh := of.find_child(n, true, false) as Node3D
		if mesh != null:
			mesh.visible = yes


func _empty() -> void:
	for c in turntable.get_children():
		c.free()
	_held.clear()
	_wears.clear()
	_person = null


func _bounds(of: Node3D) -> AABB:
	var out := AABB()
	for m: MeshInstance3D in of.find_children("*", "MeshInstance3D", true, false):
		if not m.is_visible_in_tree():
			continue
		var box := (of.global_transform.affine_inverse() * m.global_transform) * m.get_aabb()
		out = out.merge(box) if out.size != Vector3.ZERO else box
	return out
