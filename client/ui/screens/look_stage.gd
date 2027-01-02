## A lit stage that shows one living person, for the character creator. Drag to turn them, roll the wheel to come
## closer, and on a face drag the round handles to shape it.
class_name LookStage
extends SubViewportContainer

signal grabbed(handle: String)
## `moved` is how far from where it was taken, in shares of the stage's height: right and up are more. On a handle
## off the middle of the face, away from the middle is more.
signal dragged(handle: String, moved: Vector2)
signal let_go
signal wheeled

## What can be dragged on a face: [sideways shape, up and down shape, where it sits in metres from the point between
## the eyes, in the head's own axes: +X their right, +Y up, -Z ahead]. A place off the middle in MIRRORED is on both sides.
const HANDLES := {
	"Brow": ["eye_slant", "brow", Vector3(-0.035, 0.009, -0.014)],
	"Bridge of the nose": ["bridge", "hook", Vector3(0, -0.006, -0.026)],
	"Tip of the nose": ["nose_wide", "nose_tip", Vector3(0, -0.043, -0.040)],
	"Mouth corner": ["mouth", "mouth_high", Vector3(-0.024, -0.071, -0.014)],
	"Cheekbone": ["cheekbones", "cheeks", Vector3(0.052, -0.026, 0.004)],
	"Jaw corner": ["jaw", "face_long", Vector3(0.054, -0.082, 0.040)],
	"Chin": ["chin_wide", "chin", Vector3(0, -0.100, -0.014)],
}
const DOWNWARD: Array[String] = ["chin", "face_long"] ## more of these goes down, so dragging down adds to them
const MIRRORED: Array[String] = ["Cheekbone", "Jaw corner"]
const FOV := 28.0
const REACH := 13.0 ## how near the mouse must be to a handle, on the reference screen

var view: SubViewport
var camera: Camera3D
var turntable: Node3D
var rig: Node3D ## a PersonRig, or null without the client library
var over: Control ## takes the mouse and draws the handles
var near := 1.0 ## 1 is head and shoulders, 0 the whole person
var handles := false:
	set(v):
		handles = v
		if over != null:
			over.queue_redraw()
var suited := false ## in the suit rather than work clothes
var outfit: Variant = null ## everyday clothes over the suit, as PersonClothes takes them
var moving := Vector3.ZERO ## for pictures of them walking on the spot
var stance := 0
var _near := 1.0 ## as shown
var _yaw := 0.0
var _eye := 1.6
var _settle := 3 ## frames until the new body's eye height is taken as it is
var _look := {}
var _worn := "" ## body and clothes on the rig
var _outfit_on := ""
var _head := Vector2.ZERO ## where the head is turned: left and up
var _holding := "" ## a handle, or "turn"
var _side := 1.0
var _from := Vector2.ZERO
var _hover := ""


func _init() -> void:
	stretch = true
	mouse_filter = Control.MOUSE_FILTER_IGNORE
	size_flags_horizontal = Control.SIZE_EXPAND_FILL
	size_flags_vertical = Control.SIZE_EXPAND_FILL
	view = SubViewport.new()
	view.own_world_3d = true
	view.msaa_3d = Viewport.MSAA_4X
	view.handle_input_locally = false
	add_child(view)
	_light()
	turntable = Node3D.new()
	view.add_child(turntable)
	camera = Camera3D.new()
	camera.near = 0.05
	camera.fov = FOV
	camera.rotation.y = PI # a person faces -Z
	view.add_child(camera)
	if ClassDB.class_exists("PersonRig"):
		rig = ClassDB.instantiate("PersonRig")
		rig.set("always_animate", true)
		rig.call("set_ground_probe", _floor)
		turntable.add_child(rig)
	over = Control.new()
	over.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	over.mouse_filter = Control.MOUSE_FILTER_STOP
	over.gui_input.connect(_mouse)
	over.draw.connect(_draw_handles)
	add_child(over)


## Soft warm light from the front at one side, a weak cool one from the other, and an edge of light from behind.
func _light() -> void:
	var sky := Environment.new()
	sky.background_mode = Environment.BG_COLOR
	sky.background_color = Color("242f32") # a frame round them, so their edges are not cut off by nothing
	sky.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR
	sky.ambient_light_color = Color("b4bfc2")
	sky.ambient_light_energy = 0.5
	sky.reflected_light_source = Environment.REFLECTION_SOURCE_SKY
	var dome := Sky.new()
	var paint := ProceduralSkyMaterial.new()
	paint.sky_top_color = Color("95a6ac")
	paint.sky_horizon_color = Color("e2e6e4")
	paint.ground_bottom_color = Color("2a2c2c")
	paint.ground_horizon_color = Color("928f8a")
	dome.sky_material = paint
	sky.sky = dome
	sky.tonemap_mode = Environment.TONE_MAPPER_AGX
	var world := WorldEnvironment.new()
	world.environment = sky
	view.add_child(world)
	# A lamp shines along its own -Z, so one turned half round lights the face.
	for lamp: Array in [[Vector3(-26, 220, 0), 0.95, "ffecd6", true], [Vector3(-8, 125, 0), 0.35, "c8daf5", false], [Vector3(-22, 28, 0), 0.9, "eef2ff", true]]:
		var l := DirectionalLight3D.new()
		l.rotation_degrees = lamp[0]
		l.light_energy = lamp[1]
		l.light_color = Color(lamp[2] as String)
		l.shadow_enabled = lamp[3]
		l.shadow_blur = 2.5
		l.shadow_opacity = 0.75
		l.directional_shadow_max_distance = 8.0
		view.add_child(l)


## `look` is a complete one, as PersonLook.plain gives. The body is loaded anew only when it or the clothes change.
func show_look(look: Dictionary) -> void:
	_look = look
	if rig == null:
		return
	var body: String = look["body"]
	var want := "%s %s" % [body, suited]
	if want != _worn:
		var other_body := _worn.get_slice(" ", 0) != body
		_worn = want
		rig.call("set_look", "res://assets/character/%s.glb" % body, "res://assets/character/%s%s.glb" % ["suit_dray_" if suited else "work_", body], false)
		if suited:
			SuitCollar.wear(rig)
		_stand()
		_outfit_on = ""
		if other_body:
			_settle = 3
	PersonLook.wear(rig as PersonRig, look)
	var on := "" if outfit == null else "%s %s" % [outfit, look["hair"]]
	if on != _outfit_on:
		_outfit_on = on
		PersonClothes.wear(rig as PersonRig, body, outfit, look["hair"] in PersonClothes.LONG_HAIR)


func wear_outfit(on: Variant) -> void:
	outfit = on.duplicate(true) if on is Dictionary else null
	if not _look.is_empty():
		show_look(_look)


func wear_suit(on: bool) -> void:
	suited = on
	if not _look.is_empty():
		show_look(_look)


func turn(radians: float) -> void:
	_yaw = wrapf(_yaw + radians, -PI, PI)
	turntable.rotation.y = _yaw


func closer(by: float) -> void:
	near = clampf(near + by, 0.0, 1.0)


## Where a handle shows in this control: one place, or two for one on both sides. Empty when the face is turned away.
func places(handle: String) -> PackedVector2Array:
	var out := PackedVector2Array()
	if rig == null or not handles or _near < 0.7 or absf(_yaw) > 0.9 or view.size.x < 2:
		return out
	var at: Vector3 = HANDLES[handle][2]
	var head: Transform3D = rig.call("eye_transform")
	for side: float in [1.0, -1.0] if handle in MIRRORED else [1.0]:
		out.append(camera.unproject_position(head * Vector3(at.x * side, at.y, at.z)) * size / Vector2(view.size))
	return out


## The handle under a point, and which side of the face it is on: 1 to the right on screen, -1 to the left, as dragging reads it.
func handle_at(point: Vector2) -> Array:
	var best := ""
	var side := 1.0
	var least := REACH * 1.4
	for h: String in HANDLES:
		var all := places(h)
		for i in all.size():
			var d := all[i].distance_to(point)
			if d < least:
				least = d
				best = h
				var x: float = HANDLES[h][2].x * (1.0 if i == 0 else -1.0)
				side = 1.0 if x <= 0.0 else -1.0
	return [best, side]


func _mouse(e: InputEvent) -> void:
	if e is InputEventMouseButton:
		if e.button_index == MOUSE_BUTTON_LEFT:
			if e.pressed:
				var hit := handle_at(e.position)
				_holding = hit[0] if hit[0] != "" else "turn"
				_side = hit[1]
				_from = e.position
				if hit[0] != "":
					grabbed.emit(_holding)
			else:
				if _holding != "" and _holding != "turn":
					let_go.emit()
				_holding = ""
			over.accept_event()
		elif e.pressed and e.button_index in [MOUSE_BUTTON_WHEEL_UP, MOUSE_BUTTON_WHEEL_DOWN]:
			closer(0.25 if e.button_index == MOUSE_BUTTON_WHEEL_UP else -0.25)
			wheeled.emit()
			over.accept_event()
	elif e is InputEventMouseMotion:
		if _holding == "turn":
			turn(e.relative.x * 0.01)
		elif _holding != "":
			var moved: Vector2 = (e.position - _from) / maxf(size.y, 1.0)
			dragged.emit(_holding, Vector2(moved.x * _side, -moved.y))
		else:
			_hover = handle_at(e.position)[0]
			over.mouse_default_cursor_shape = Control.CURSOR_POINTING_HAND if _hover != "" else Control.CURSOR_ARROW


func _draw_handles() -> void:
	for h: String in HANDLES:
		var lit := h == _hover or h == _holding
		for p in places(h):
			over.draw_circle(p, 6.0 if lit else 4.5, Color(UiStyle.DARK, 0.55), true, -1.0, true)
			over.draw_circle(p, 6.0 if lit else 4.5, UiStyle.TEXT if lit else Color(UiStyle.FILL, 0.85), false, 1.5, true)
			if lit:
				over.draw_circle(p, 2.0, UiStyle.TEXT, true, -1.0, true)
	var named := _holding if HANDLES.has(_holding) else _hover
	if named != "" and not places(named).is_empty():
		var font := UiStyle.font()
		var wide := font.get_string_size(named, HORIZONTAL_ALIGNMENT_LEFT, -1, UiStyle.px(UiStyle.SIZE_SMALL)).x
		var at := Vector2((over.size.x - wide) / 2.0, over.size.y - 10.0)
		over.draw_string_outline(font, at, named, HORIZONTAL_ALIGNMENT_LEFT, -1, UiStyle.px(UiStyle.SIZE_SMALL), 6, Color(0, 0, 0, 0.8))
		over.draw_string(font, at, named, HORIZONTAL_ALIGNMENT_LEFT, -1, UiStyle.px(UiStyle.SIZE_SMALL), UiStyle.TEXT)


func _stand() -> void:
	rig.call("set_motion", Vector3.ZERO, Basis(), moving, stance, _head.x, _head.y)


func _floor(from: Vector3, delta: Vector3) -> Dictionary:
	if from.y < 0.0 or from.y + delta.y > 0.0:
		return {}
	return {"position": Vector3(from.x, 0, from.z), "normal": Vector3.UP}


func _process(dt: float) -> void:
	if not is_visible_in_tree():
		return
	var push := Input.get_joy_axis(0, JOY_AXIS_RIGHT_X)
	if absf(push) > 0.2:
		turn(push * dt * 2.5)
	# The head follows the mouse a little, and holds still while a face is being shaped.
	if rig != null:
		if _holding == "":
			var to := Vector2.ZERO
			var mouse := over.get_local_mouse_position() - over.size / 2.0
			if not handles and Rect2(-over.size, over.size * 2.0).has_point(mouse):
				to = Vector2(clampf(mouse.x / over.size.x, -0.6, 0.6) * 0.4, clampf(-mouse.y / over.size.y, -0.6, 0.6) * 0.2)
			_head = _head.lerp(to, minf(dt * 4.0, 1.0))
		_stand()
		var eye: float = (rig.call("eye_transform") as Transform3D).origin.y
		_eye = eye if _settle > 0 else lerpf(_eye, eye, minf(dt * 1.5, 1.0))
		_settle = maxi(_settle - 1, 0)
	_near = lerpf(_near, near, minf(dt * 7.0, 1.0))
	_frame()
	if handles:
		over.queue_redraw()


## [height looked at, metres that must show upwards, metres that must show across]
func _frame() -> void:
	var aspect := size.x / maxf(size.y, 1.0)
	var face := [_eye - 0.045, 0.43, 0.30]
	var whole := [(_eye + 0.13) / 2.0, _eye + 0.36, 0.80]
	var t := smoothstep(0.0, 1.0, _near)
	var aim := lerpf(whole[0], face[0], t)
	var tall := lerpf(maxf(whole[1], whole[2] / aspect), maxf(face[1], face[2] / aspect), t)
	camera.position = Vector3(0, aim, -tall / 2.0 / tan(deg_to_rad(FOV / 2.0)))
