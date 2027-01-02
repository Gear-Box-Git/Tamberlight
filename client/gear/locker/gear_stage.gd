## A lit corner of nowhere that shows one person in armour, or one gun, inside a screen.
## Drag it, or call `turn`, to look from another side.
class_name GearStage
extends SubViewportContainer

## Each: which way it is turned, how bright, its colour, and whether it throws shadows.
const LAMPS := [[Vector3(-38, 35, 0), 1.7, "fff1de", true], [Vector3(-15, -120, 0), 0.8, "cfe2ff", false], [Vector3(-20, 170, 0), 0.6, "ffffff", false]]
## Suit parts the armour takes the place of.
const UNDER := ["plates", "pack", "helmet", "visor"]

## What the player made of themselves in the character creator, so that they see their own face here.
static var own_look := {}
var view: SubViewport
var turntable: Node3D
var camera: Camera3D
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
	resized.connect(_frame_gun)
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
		camera.fov = 26
		camera.position = Vector3(0, 0.95, 4.7)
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
	var yaw := _yaw if same else deg_to_rad(90)
	_empty()
	_shown = want
	_yaw = yaw
	var model := GunModel.new()
	turntable.add_child(model)
	model.build(gun, parts, paint, wear)
	_box = _bounds(model)
	model.position = -_box.get_center()
	_frame_gun()
	_turned()


## As large as fits, a little low to leave room for words above it.
func _frame_gun() -> void:
	if _shown.is_empty() or _shown[0] != "gun":
		return
	camera.fov = 20
	var tall := maxf(_box.size.z * 1.1 / maxf(0.5, size.x / maxf(1, size.y)), _box.size.y * 1.35)
	camera.position = Vector3(0, tall * 0.11, tall * 0.5 / tan(deg_to_rad(10)) + _box.size.x)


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


func _turned() -> void:
	turntable.rotation.y = _yaw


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
