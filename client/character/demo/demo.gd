extends Node3D
## Walk a person round the course with the keyboard: `tl_foot::step` with no server.

const Course := preload("res://character/demo/course.gd")
const HELP := "WASD move  mouse look  Shift run  Space jump, up  C crouch, down  Q R roll\nE use  V view  X shoulder  H helmet  B bob  Esc mouse"
const START := Vector3(0, 0, 8)

var walker: RefCounted = ClassDB.instantiate("DemoWalker")
var rig: Node3D
var camera: PersonCamera
var crate: Node3D = Course.crate()
var label := Label.new()
var yaw := 0.0
var pitch := 0.0
var helmet := false
var since_tick := 0.0


func _ready() -> void:
	add_child(Course.new())
	add_child(label)
	label.position = Vector2(12, 8)
	rig = load("res://character/person.tscn").instantiate()
	add_child(rig)
	camera = rig.get_node("Camera")
	rig.set_look("res://assets/character/body_m.glb", "res://assets/character/suit_dray_body_m.glb", helmet)
	rig.set_seat(Course.SEAT_HEIGHT)
	add_child(crate)
	crate.position = Course.CRATE
	walker.start(get_world_3d().space, Course.WATER, Course.ZERO_G)
	walker.place(START, 0.0)
	Input.mouse_mode = Input.MOUSE_MODE_CAPTURED


func _physics_process(dt: float) -> void:
	var key := func(k: Key) -> float: return float(Input.is_physical_key_pressed(k))
	var move := Vector3(key.call(KEY_D) - key.call(KEY_A), key.call(KEY_SPACE) - key.call(KEY_C), key.call(KEY_S) - key.call(KEY_W))
	var buttons: Array[bool] = [key.call(KEY_SHIFT) > 0, key.call(KEY_C) > 0, key.call(KEY_SPACE) > 0]
	walker.tick(move.limit_length(), yaw, pitch, key.call(KEY_Q) - key.call(KEY_R), buttons, dt)
	since_tick = 0.0


func _process(dt: float) -> void:
	since_tick += dt
	walker.show(rig, clampf(since_tick * Engine.physics_ticks_per_second, 0, 1), yaw, pitch)
	label.text = "%s\n%s" % [walker.status(), HELP]


func _unhandled_input(event: InputEvent) -> void:
	if event is InputEventMouseMotion and Input.mouse_mode == Input.MOUSE_MODE_CAPTURED:
		yaw -= event.relative.x * 0.0025
		pitch -= event.relative.y * 0.0025
	elif event is InputEventMouseButton and event.pressed:
		Input.mouse_mode = Input.MOUSE_MODE_CAPTURED
	elif event is InputEventKey and event.pressed and not event.echo:
		match event.physical_keycode:
			KEY_ESCAPE: Input.mouse_mode = Input.MOUSE_MODE_VISIBLE
			KEY_E: _use()
			KEY_B: camera.bob = 0.0 if camera.bob > 0 else 0.35
			KEY_H:
				helmet = not helmet
				rig.set_helmet(helmet)


## Gets on or off the ladder or chair, or picks the crate up or puts it down, whichever is near.
func _use() -> void:
	var at: Vector3 = walker.position()
	var stance: int = walker.stance()
	if stance == 6 or stance == 3:
		walker.leave()
	elif crate.get_parent() == rig:
		crate.reparent(self)
		crate.position.y = at.y + 0.15
		rig.set_hands(null, null)
	elif at.distance_to(Course.LADDER.bottom) < 1.2:
		var l := Course.LADDER
		walker.climb(l.bottom, l.up, l.out, l.length)
	elif at.distance_to(Course.CHAIR) < 1.2:
		walker.sit(Course.CHAIR + Vector3(0, 0, -0.4))
	elif at.distance_to(crate.position) < 1.3:
		crate.reparent(rig)
		crate.transform = Transform3D(Basis.IDENTITY, Vector3(0, 1.0, -0.42))
		# Fingers forward, palms facing in.
		rig.set_hands(Transform3D(Basis(Vector3.BACK, PI / 2), Vector3(-0.21, 1.0, -0.42)),
				Transform3D(Basis(Vector3.BACK, -PI / 2), Vector3(0.21, 1.0, -0.42)))
