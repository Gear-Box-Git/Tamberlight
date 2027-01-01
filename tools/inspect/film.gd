extends SceneTree
## Filmstrips of how people move: one picture, the same person at a row of moments, left to right.
## Stiffness, sliding and jumps show up here and not in single pictures. Built library needed.
##
##   xvfb-run -a $G --path client --rendering-method gl_compatibility --fixed-fps 60 --audio-driver Dummy -s "$PWD/tools/inspect/film.gd" -- out=/tmp/film acts=walk,stand
##
## acts: any of ACTS below. from=, step= seconds, frames=, body=m|f|m2|f2, wear=work|dray, doing=<n>, seed=<n>, turn=<degrees round them>

## Name: [speed, heading in degrees, stance, first moment, seconds between, what they do (Manner)]
const ACTS := {
	"walk": [1.4, 0.0, 0, 3.0, 0.12], "stroll": [0.9, 0.0, 0, 3.0, 0.15], "run": [4.5, 0.0, 0, 3.0, 0.075],
	"back": [1.2, 180.0, 0, 3.0, 0.12], "side": [1.4, 90.0, 0, 3.0, 0.12], "crouch": [0.8, 0.0, 1, 3.0, 0.15],
	"start": [1.4, 0.0, 0, 0.9, 0.12], "stop": [1.4, 0.0, 0, 2.9, 0.12], "turn": [0.0, 0.0, 0, 1.0, 0.12],
	"swim": [1.0, 0.0, 4, 3.0, 0.15], "float": [0.0, 0.0, 5, 3.0, 0.8], "fall": [0.0, 0.0, 2, 0.1, 0.1],
	"sit": [0.0, 0.0, 6, 3.0, 2.0], "stand": [0.0, 0.0, 0, 4.0, 2.5],
}
const DT := 1.0 / 60.0

var _rig: Node3D
var _opt := {"out": "/tmp/film", "acts": "walk", "frames": "10", "body": "m", "wear": "work", "turn": "70", "size": "190x420", "doing": "0", "seed": "1"}


func _initialize() -> void:
	for a in OS.get_cmdline_user_args():
		var kv := a.split("=", true, 1)
		if kv.size() == 2:
			_opt[kv[0]] = kv[1]
	_run.call_deferred()


func _run() -> void:
	var size: PackedStringArray = _opt.size.split("x")
	root.size = Vector2i(int(size[0]), int(size[1]))
	DirAccess.make_dir_recursive_absolute(_opt.out)
	var env := WorldEnvironment.new()
	env.environment = Environment.new()
	env.environment.background_mode = Environment.BG_COLOR
	env.environment.background_color = Color(0.62, 0.66, 0.7)
	env.environment.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR
	env.environment.ambient_light_color = Color(0.75, 0.8, 0.9)
	env.environment.ambient_light_energy = 0.6
	root.add_child(env)
	var sun := DirectionalLight3D.new()
	sun.rotation_degrees = Vector3(-50, 35, 0)
	sun.shadow_enabled = true
	root.add_child(sun)
	var ground := MeshInstance3D.new()
	ground.mesh = PlaneMesh.new()
	ground.mesh.size = Vector2(60, 60)
	root.add_child(ground)
	var cam := Camera3D.new()
	cam.projection = Camera3D.PROJECTION_ORTHOGONAL
	root.add_child(cam)
	for act: String in _opt.acts.split(","):
		for turn: String in _opt.turn.split(","):
			await _film(act, float(turn), cam)
	quit()


func _film(act: String, turn: float, cam: Camera3D) -> void:
	var a: Array = ACTS[act]
	var n := int(_opt.frames)
	var from := float(_opt.get("from", a[3]))
	var step := float(_opt.get("step", a[4]))
	if _rig == null:
		_rig = ClassDB.instantiate("PersonRig")
		_rig.auto_update = false
		_rig.always_animate = true
		_rig.set_ground_probe(_floor)
		root.add_child(_rig)
		_rig.set_look("res://assets/character/body_%s.glb" % _opt.body, "res://assets/character/%sbody_%s.glb" % ["work_" if _opt.wear == "work" else "suit_dray_", _opt.body], false)
	if _rig.has_method("set_manner"):
		Manners.equip(_rig, int(_opt.doing) if int(_opt.doing) != Manners.Doing.TOAST else Manners.Doing.DRINK)
		Manners.set_doing(_rig, int(_opt.seed), int(_opt.doing))
	_rig.set_motion(Vector3(0, 0, 500), Basis.IDENTITY, Vector3.ZERO, a[2], 0.0, 0.0)  # far off: forgets what it did before
	_rig.advance(DT)
	var across := Basis(Vector3.UP, deg_to_rad(turn))
	cam.size = 2.15
	var strip := Image.create(root.size.x * n, root.size.y, false, Image.FORMAT_RGB8)
	var at := Vector3.ZERO
	var k := 0
	for i in n:
		# Nothing is drawn while it plays. This switch wants --fixed-fps, and no GPU particles in the scene.
		RenderingServer.render_loop_enabled = false
		while k * DT <= from + i * step:
			var m := _motion(act, a, k * DT)
			at += m.vel * DT
			_rig.set_motion(at, Basis(Vector3.UP, m.yaw), m.vel, a[2], 0.0, 0.0)
			_rig.advance(DT)
			k += 1
		cam.position = at + across * Vector3(0, 0.6, -6.0) + Vector3.UP * 0.9
		cam.look_at(at + Vector3.UP * 0.92)
		RenderingServer.render_loop_enabled = true
		await process_frame
		await RenderingServer.frame_post_draw
		var shot := root.get_texture().get_image()
		shot.convert(Image.FORMAT_RGB8)
		strip.blit_rect(shot, Rect2i(Vector2i.ZERO, root.size), Vector2i(root.size.x * i, 0))
	strip.save_png("%s/%s_%s_%s_%d.png" % [_opt.out, act, _opt.body, _opt.doing, int(turn)])


func _motion(act: String, a: Array, t: float) -> Dictionary:
	var speed: float = a[0]
	var yaw := 0.0
	match act:
		"start":
			speed *= clampf((t - 1.0) * 1.15, 0.0, 1.0)
		"stop":
			speed *= clampf(1.0 - (t - 3.0) * 1.15, 0.0, 1.0)
		"turn":
			yaw = smoothstep(1.0, 2.0, t) * 2.0
	return {"vel": Basis(Vector3.UP, yaw + deg_to_rad(a[1])) * Vector3.FORWARD * speed, "yaw": yaw}


func _floor(from: Vector3, delta: Vector3) -> Dictionary:
	if delta.y >= 0.0 or from.y < 0.0 or from.y + delta.y > 0.0:
		return {}
	return {"position": from + delta * (-from.y / delta.y), "normal": Vector3.UP}
