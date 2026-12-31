extends Node3D
## Puts a person through each motion and saves one sheet per motion: time runs left to right,
## seen from their right side above and from the front (or behind, or their own eyes) below.
## With CLOSE set, the rows are close-ups instead, about half a metre away: names from `CLOSE_UPS`,
## or `all`, separated by commas.
## The person stays centred, so follow the floor squares (25 cm) to see whether a foot slides.

const Course := preload("res://character/demo/course.gd")
const STEP := 1.0 / 60.0
## name: [bone, offset of what is looked at in the person's axes, where the camera is from there].
const CLOSE_UPS := {
	face = ["head", Vector3(0, 0.08, 0), Vector3(-0.08, 0, -0.55)],
	cheek = ["head", Vector3(0.03, 0.03, -0.05), Vector3(0.3, 0.05, -0.32)],
	face34 = ["head", Vector3(0, 0.08, 0), Vector3(-0.4, 0.05, -0.4)],
	face_side = ["head", Vector3(0, 0.08, 0), Vector3(0.55, 0, 0)],
	head_back = ["head", Vector3(0, 0.08, 0), Vector3(0.15, 0.1, 0.55)],
	head_top = ["head", Vector3(0, 0.12, 0), Vector3(0.1, 0.5, -0.3)],
	eyes = ["head", Vector3(0, 0.08, 0), Vector3(-0.02, 0, -0.26)],
	neck = ["neck_01", Vector3(0, 0.02, 0), Vector3(-0.25, 0.25, -0.4)],
	chest = ["spine_03", Vector3(0, 0, 0), Vector3(-0.2, 0.05, -0.65)],
	back = ["spine_03", Vector3(0, 0, 0), Vector3(0.2, 0.1, 0.75)],
	armpit = ["upperarm_l", Vector3(0, -0.08, 0), Vector3(-0.35, -0.05, -0.45)],
	armpit_r = ["upperarm_r", Vector3(0, -0.14, 0.02), Vector3(0.35, 0.0, 0.3)],
	shoulder = ["upperarm_r", Vector3(0, 0, 0), Vector3(0.4, 0.25, 0.3)],
	elbow = ["lowerarm_l", Vector3(0, 0, 0), Vector3(-0.45, 0.05, 0.25)],
	hand_l = ["hand_l", Vector3(0, -0.06, 0), Vector3(-0.4, 0.1, -0.2)],
	palm_l = ["hand_l", Vector3(0, -0.06, 0), Vector3(0.25, 0, -0.35)],
	hand_r = ["hand_r", Vector3(0, -0.06, 0), Vector3(0.4, 0.1, -0.2)],
	grip = ["hand_r", Vector3(0, -0.04, -0.05), Vector3(-0.35, 0.1, -0.3)],
	fore_end = ["hand_l", Vector3(0, 0, -0.05), Vector3(0.38, 0.1, -0.2)],
	slate = ["lowerarm_l", Vector3(0, -0.1, 0), Vector3(-0.55, 0.15, -0.3)],
	hips = ["pelvis", Vector3(0, 0, 0), Vector3(-0.25, 0.05, -0.6)],
	seat = ["pelvis", Vector3(0, -0.05, 0), Vector3(0.25, 0.05, 0.6)],
	hip_side = ["thigh_l", Vector3(0, 0, 0), Vector3(-0.6, 0.05, 0)],
	knee = ["calf_l", Vector3(0, 0, 0), Vector3(-0.35, 0.05, -0.45)],
	knee_back = ["calf_r", Vector3(0, 0, 0), Vector3(0.3, 0, 0.5)],
	foot_l = ["foot_l", Vector3(0, 0, 0), Vector3(-0.45, 0.12, -0.25)],
	foot_front = ["foot_r", Vector3(0, 0, 0), Vector3(0.05, 0.2, -0.55)],
	heel = ["foot_r", Vector3(0, 0, 0), Vector3(0.2, 0.12, 0.5)],
}

enum { STAND, CROUCH, FALL, CLIMB, SWIM, FLOAT, SEATED }

## name: [seconds before the first picture, seconds between pictures, pictures, second view, motion].
## Times suit a stride of about a second. `motion(t)` returns the arguments of `set_motion`.
var motions := {
	stand = [1.0, 0.5, 4, "front", func(t): return _go(Vector3(0, 0, 1), Vector3.ZERO, t)],
	look = [0.6, 0.5, 5, "front", func(t):
		return _go(Vector3(0, 0, 1), Vector3.ZERO, t, STAND, 1.2 * sin(t * 2), 0.7 * cos(t * 2))],
	turn = [0.5, 0.2, 8, "front", func(t):
		return [Vector3(0, 0, 1), Basis(Vector3.UP, t * 1.6), Vector3.ZERO, STAND, 0.0, 0.0]],
	walk_f = [1.5, 0.13, 8, "front", func(t): return _go(Vector3(-1.5, 0, 8), Vector3(0, 0, -1.4), t)],
	walk_b = [1.5, 0.13, 8, "front", func(t): return _go(Vector3(0, 0, -4), Vector3(0, 0, 1.1), t)],
	walk_l = [1.5, 0.13, 8, "front", func(t): return _go(Vector3(3, 0, 2), Vector3(-1.2, 0, 0), t)],
	walk_r = [1.5, 0.13, 8, "front", func(t): return _go(Vector3(-3, 0, 2), Vector3(1.2, 0, 0), t)],
	run = [1.2, 0.08, 8, "front", func(t): return _go(Vector3(-1.5, 0, 9), Vector3(0, 0, -4.5), t)],
	crouch_walk = [1.5, 0.16, 8, "front", func(t): return _go(Vector3(-1.5, 0, 6), Vector3(0, 0, -0.9), t, CROUCH)],
	jump = [0.4, 0.11, 8, "front", func(t): return _jump(t)],
	stairs_up = [1.6, 0.16, 8, "front", func(t): return _stairs(t, -1)],
	stairs_down = [1.6, 0.16, 8, "front", func(t): return _stairs(t, 1)],
	ramp = [1.6, 0.16, 8, "front", func(t): return _ramp(t)],
	ladder = [0.8, 0.22, 8, "back", func(t):
		return [Course.LADDER.bottom + Vector3(0, 0.6 * t, 0.42), Basis.IDENTITY, Vector3(0, 0.6, 0), CLIMB, 0.0, 0.3]],
	swim = [1.5, 0.25, 8, "front", func(t): return _swim(t, -1.55, Vector3(0, 0, -1.0))],
	dive = [1.5, 0.25, 8, "front", func(t): return _swim(t, -2.0, Vector3(0, -0.15, -0.9))],
	float = [1.0, 0.4, 8, "front", func(t):
		var b := Basis.from_euler(Vector3(0.4 * sin(t), 0.3 * t, 0.3 * t))
		return [Vector3(-6.5, 1.0, 5.5) + Vector3(0, 0, -0.3 * t), b, Vector3(0, 0, -0.3), FLOAT, 0.2, 0.1]],
	sit = [1.0, 0.5, 4, "front", func(t): return _go(Course.CHAIR, Vector3.ZERO, t, SEATED, 0.5 * sin(t), 0.0)],
	carry = [1.5, 0.13, 8, "front", func(t): return _go(Vector3(-1.5, 0, 8), Vector3(0, 0, -1.2), t)],
	eyes_down = [1.5, 0.13, 8, "eyes", func(t): return _go(Vector3(-1.5, 0, 8), Vector3(0, 0, -1.4), t, STAND, 0.0, -1.2)],
	eyes_level = [1.5, 0.2, 5, "eyes", func(t): return _go(Vector3(-1.5, 0, 8), Vector3(0, 0, -1.4), t, STAND, 0.0, -0.5)],
	eyes_seat = [1.0, 0.4, 3, "eyes", func(t): return _go(Course.CHAIR, Vector3.ZERO, t, SEATED, 0.0, -0.8)],
	eyes_run = [1.2, 0.1, 5, "eyes", func(t): return _go(Vector3(-1.5, 0, 9), Vector3(0, 0, -4.5), t, STAND, 0.0, -0.9)],
	eyes_crouch = [1.5, 0.2, 5, "eyes", func(t): return _go(Vector3(-1.5, 0, 6), Vector3(0, 0, -0.9), t, CROUCH, 0.0, -0.9)],
	eyes_ladder = [0.8, 0.22, 5, "eyes", func(t):
		return [Course.LADDER.bottom + Vector3(0, 0.6 * t, 0.42), Basis.IDENTITY, Vector3(0, 0.6, 0), CLIMB, 0.0, 0.3 - 0.9 * t]],
	eyes_float = [1.0, 0.4, 5, "eyes", func(t): return _go(Vector3(-6.5, 1.0, 5.5), Vector3(0, 0, -0.3), t, FLOAT, 0.0, -0.4 * t)],
	eyes_swim = [1.5, 0.25, 5, "eyes", func(t):
		var m := _swim(t, -1.55, Vector3(0, 0, -1.0))
		m[5] = 0.3 - 0.6 * (t - 1.5)
		return m],
	eyes_carry = [1.5, 0.2, 5, "eyes", func(t): return _go(Vector3(-1.5, 0, 8), Vector3(0, 0, -1.2), t, STAND, 0.0, -0.7)],
	tool_low = [1.5, 0.13, 8, "front", func(t): return _go(Vector3(-1.5, 0, 8), Vector3(0, 0, -1.4), t)],
	tool_run = [1.2, 0.08, 8, "front", func(t): return _go(Vector3(-1.5, 0, 9), Vector3(0, 0, -4.5), t)],
	tool_aim = [1.0, 0.4, 6, "front", func(t): return _go(Vector3(0, 0, 1), Vector3.ZERO, t, STAND, 0.6 * sin(t * 2), 0.6 * cos(t * 2))],
	eyes_aim = [1.5, 0.2, 5, "eyes", func(t): return _go(Vector3(-1.5, 0, 8), Vector3(0, 0, -1.4), t, STAND, 0.0, -0.1)],
	eyes_patch = [0.3, 0.3, 5, "eyes", func(t): return _go(Vector3(0, 0, 1), Vector3.ZERO, t, STAND, 0.0, -0.2)],
	eyes_slate = [0.3, 0.2, 6, "eyes", func(t): return _go(Vector3(0, 0, 1), Vector3.ZERO, t, STAND, 0.0, -0.2)],
	hold_hull = [1.0, 0.25, 8, "side", func(t): return _go(Vector3(0, 0, 0.55), Vector3(0, 0.6, 0), t, FLOAT)],
	gun_low = [1.5, 0.13, 8, "front", func(t): return _go(Vector3(-1.5, 0, 8), Vector3(0, 0, -1.4), t)],
	gun_ready = [1.5, 0.16, 6, "front", func(t): return _go(Vector3(-1.5, 0, 6), Vector3(0, 0, -0.9), t, CROUCH)],
	gun_aim = [1.0, 0.4, 6, "front", func(t): return _go(Vector3(0, 0, 1), Vector3.ZERO, t, STAND, 0.6 * sin(t * 2), 0.6 * cos(t * 2))],
	pistol_aim = [1.0, 0.4, 6, "front", func(t): return _go(Vector3(0, 0, 1), Vector3.ZERO, t, STAND, 0.6 * sin(t * 2), 0.6 * cos(t * 2))],
	eyes_gun_aim = [1.5, 0.2, 5, "eyes", func(t): return _go(Vector3(-1.5, 0, 8), Vector3(0, 0, -1.4), t, STAND, 0.0, -0.1)],
	eyes_gun_ready = [1.5, 0.2, 5, "eyes", func(t): return _go(Vector3(-1.5, 0, 8), Vector3(0, 0, -1.4), t, STAND, 0.0, -0.1)],
	eyes_pistol_aim = [1.5, 0.2, 5, "eyes", func(t): return _go(Vector3(-1.5, 0, 8), Vector3(0, 0, -1.4), t, STAND, 0.0, -0.1)],
	fall_over = [0.45, 0.16, 8, "front", func(t): return _go(Vector3(0, 0, 1), Vector3.ZERO, t)],
	get_up = [2.05, 0.28, 8, "front", func(t): return _go(Vector3(0, 0, 1), Vector3.ZERO, t)],
	limp = [1.5, 0.15, 8, "front", func(t): return _go(Vector3(-1.5, 0, 8), Vector3(0, 0, -1.0), t)],
	switch_view = [1.0, 0.07, 8, "eyes", func(t): return _go(Vector3(-1.5, 0, 8), Vector3(0, 0, -1.4), t, STAND, 0.0, -0.2)],
}

var rig: Node3D
var eyes: PersonCamera
var camera := Camera3D.new()
var crate: Node3D = Course.crate()


func _ready() -> void:
	var args := OS.get_cmdline_user_args()
	add_child(Course.new())
	add_child(camera)
	camera.projection = Camera3D.PROJECTION_ORTHOGONAL
	camera.size = 2.3
	await get_tree().physics_frame
	await get_tree().physics_frame
	for motion in motions:
		if args.size() < 2 or motion in args.slice(1):
			await _sheet(motion, args[0])
	crate.free()
	get_tree().quit()


func _sheet(motion: String, out: String) -> void:
	var m: Array = motions[motion]
	var second: String = m[3]
	if rig:
		rig.free()
	rig = load("res://character/person.tscn").instantiate()
	rig.auto_update = false
	rig.always_animate = true
	add_child(rig)
	eyes = rig.get_node("Camera")
	eyes.set_process(false)
	eyes.near = 0.04
	var who := OS.get_environment("WHO") if OS.has_environment("WHO") else "body_m"
	var wear := OS.get_environment("WEAR") if OS.has_environment("WEAR") else "suit_dray"
	var model := "res://assets/character/%s.glb"
	if not rig.set_look(model % who, model % (wear + "_" + who), motion.hash() % 2 == 0 or OS.has_environment("HELMET")):
		get_tree().quit(1)
		return
	if OS.has_environment("FACE"):
		PersonFace.wear(rig, who, OS.get_environment("FACE"))
	if m[4].call(0.0)[3] == CLIMB:
		var l := Course.LADDER
		rig.set_ladder(l.bottom, l.up, l.out, l.length)
	if motion.ends_with("carry"):
		rig.add_child(crate)
		crate.position = Vector3(0, 1.0, -0.42)
		# Fingers forward, palms facing in.
		rig.set_hands(Transform3D(Basis(Vector3.BACK, PI / 2), Vector3(-0.21, 1.0, -0.42)),
				Transform3D(Basis(Vector3.BACK, -PI / 2), Vector3(0.21, 1.0, -0.42)))
	var hands: PersonHands = rig.get_node("Hands")
	hands.set_process(false)
	if motion.begins_with("tool") or motion in ["eyes_aim", "eyes_patch"]:
		hands.show_tool(&"Patch" if motion == "eyes_patch" else &"Beam", motion == "eyes_patch" or motion.ends_with("aim"))
	hands.wear_slate(UiWristSlate.new().screen_only())
	if "gun" in motion or "pistol" in motion:
		hands.wear_slate(null)
		var gun := GunModel.new()
		rig.tool_mount().add_child(gun)
		gun.build(OS.get_environment("GUN") if OS.has_environment("GUN") else "dray_courier" if "pistol" in motion else "dray_no20")
		var up := 0.0 if motion.ends_with("low") else 1.0
		rig.set_gun(gun.to_local(gun.point("hand_left").global_position), gun.eye_shouldered(not motion.begins_with("eyes"), rig.has_helmet()), up, up if motion.ends_with("aim") else 0.0)
	if motion == "hold_hull":
		rig.set_holding(true)
		rig.set_ground_probe(func(from: Vector3, way: Vector3) -> Dictionary:
			var along := -from.z / way.z if way.z < 0 else -1.0
			return {position = from + way * along, normal = Vector3.BACK} if along >= 0 and along <= 1 else {})
	if OS.has_environment("SHUT"):
		for part: MeshInstance3D in rig.find_children("*", "MeshInstance3D", true, false):
			if part.find_blend_shape_by_name("shut") >= 0:
				part.set("blend_shapes/shut", float(OS.get_environment("SHUT")))
	if motion == "limp":
		rig.set_hurt(1.0, 0.0, 0.0, 1.0)
	if motion == "eyes_slate":
		hands.slate.open()
	var cell := get_window().size
	var rows: Array = ["side", second]
	if OS.has_environment("CLOSE"):
		rows = Array(OS.get_environment("CLOSE").split(","))
		if rows == ["all"]:
			rows = CLOSE_UPS.keys()
		camera.projection = Camera3D.PROJECTION_PERSPECTIVE
		camera.fov = 45
	var sheet := Image.create(cell.x * m[2], cell.y * rows.size(), false, Image.FORMAT_RGB8)
	var frame := 0
	for i in int(m[2]):
		var until: float = m[0] + m[1] * i
		while frame * STEP < until:
			if motion == "switch_view" and i == 1:
				eyes.third_person = true
			frame += 1
			if motion in ["fall_over", "get_up"]:
				var t := frame * STEP
				rig.set_down(0 if t < 0.4 or motion == "get_up" and t > 2.0 else 2)
			rig.callv("set_motion", m[4].call(frame * STEP))
			hands.step(STEP)
			rig.advance(STEP)
			if second == "eyes":
				eyes.follow(STEP)
		for row in rows.size():
			_aim(rows[row])
			await RenderingServer.frame_post_draw
			var shot := get_viewport().get_texture().get_image()
			shot.convert(Image.FORMAT_RGB8)
			sheet.blit_rect(shot, Rect2i(Vector2i.ZERO, cell), Vector2i(cell.x * i, cell.y * row))
	sheet.save_png(out.path_join(motion + ".png"))
	print("saved ", motion)
	if crate.get_parent() == rig:
		rig.remove_child(crate)


func _aim(view: String) -> void:
	if view == "eyes":
		eyes.current = true
		return
	camera.current = true
	if view in CLOSE_UPS:
		var c: Array = CLOSE_UPS[view]
		var skeleton: Skeleton3D = rig.get_skeleton()
		var at := skeleton.global_transform * skeleton.get_bone_global_pose(skeleton.find_bone(c[0])).origin
		at += rig.global_basis * c[1]
		camera.near = 0.03
		camera.look_at_from_position(at + rig.global_basis * c[2], at)
		return
	var middle := rig.position + Vector3(0, 0.95, 0)
	var from: Vector3 = {side = Vector3(4, 0.5, 0), front = Vector3(-0.8, 0.8, -4), back = Vector3(-0.8, 0.8, 4)}[view]
	# Close enough to stay clear of the course's walls.
	camera.look_at_from_position(middle + from, middle)
	camera.near = 0.05 if view != "side" else 2.6


func _go(from: Vector3, vel: Vector3, t: float, stance := STAND, yaw := 0.0, pitch := 0.0) -> Array:
	return [from + vel * t, Basis.IDENTITY, vel, stance, yaw, pitch]


func _jump(t: float) -> Array:
	var air := t - 0.5
	var y := maxf(0.0, 3.0 * air - 4.9 * air * air) if air > 0 else 0.0
	return [Vector3(0, y, 6 - 2.0 * t), Basis.IDENTITY, Vector3(0, 3.0 - 9.8 * air if y > 0 else 0.0, -2.0),
			FALL if y > 0 else STAND, 0.0, 0.0]


## The mover lifts a person a whole step at a time; the rig has to make that look right.
func _stairs(t: float, way: int) -> Array:
	var start := -1.2 if way < 0 else -5.6
	var z := start + 0.75 * way * t
	var y := Course.RISE * clampi(ceili((-2 - (z - 0.12)) / Course.RUN), 0, Course.STEPS)
	return [Vector3(1.7, y, z), Basis.IDENTITY if way < 0 else Basis(Vector3.UP, PI), Vector3(0, 0, 0.75 * way), STAND, 0.0, 0.0]


func _ramp(t: float) -> Array:
	var foot := -2 - Course.RUN * Course.STEPS + 3.4
	var z := foot + 1.0 - 1.1 * t
	var on := z < foot
	var rise := Course.TOP / 3.4
	return [Vector3(3.7, maxf(0, foot - z) * rise, z), Basis.IDENTITY, Vector3(0, 1.1 * rise if on else 0.0, -1.1), STAND, 0.0, 0.0]


func _swim(t: float, y: float, vel: Vector3) -> Array:
	return _go(Vector3(-6.5, y, -3.8), vel, t, SWIM)
