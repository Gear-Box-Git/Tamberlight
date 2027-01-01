## Pictures of a gun being loaded, from the holder's eyes and from beside them:
## godot --path client -s res://gear/dev/loads.gd -- OUT_DIR [--full] [--times=8] gun gun ...
extends SceneTree

const CELL := Vector2i(480, 340)
const HZ := 60.0


func _initialize() -> void:
	_run.call_deferred()


func _run() -> void:
	var args := OS.get_cmdline_user_args()
	var out := args[0]
	var full := "--full" in args
	var times := 8
	var ids := []
	for a in args.slice(1):
		if a.begins_with("--times="):
			times = int(a.get_slice("=", 1))
		elif not a.begins_with("--"):
			ids.append(a)
	root.size = CELL
	var env := WorldEnvironment.new()
	env.environment = Environment.new()
	env.environment.background_mode = Environment.BG_COLOR
	env.environment.background_color = Color("9fb0b8")
	env.environment.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR
	env.environment.ambient_light_color = Color(0.75, 0.75, 0.75)
	root.add_child(env)
	var sun := DirectionalLight3D.new()
	sun.rotation = Vector3(-0.9, 0.5, 0)
	root.add_child(sun)
	var camera := Camera3D.new()
	camera.near = 0.02
	root.add_child(camera)
	camera.make_current()
	var book: Object = root.get_node("Game")
	for id: String in ids:
		await _gun(id, book.call("gun", id, PackedStringArray()), out, camera, times, full)
	quit()


func _gun(id: String, spec: Dictionary, out: String, camera: Camera3D, times: int, full: bool) -> void:
	var rows: Array[Image] = [Image.create(CELL.x * times, CELL.y * 2, false, Image.FORMAT_RGB8)]
	for row in 2:
		var rig := PersonRig.new()
		root.add_child(rig)
		rig.set_look("res://assets/character/body_f.glb", "res://assets/character/suit_dray_body_f.glb", false)
		rig.set_first_person(row == 0)
		rig.set_process(false)
		var gun := GunModel.new()
		rig.tool_mount().add_child(gun)
		gun.build(id)
		gun.set_feed(spec["feed"], spec["ammo"])
		gun.loading.own_eyes = row == 0
		var eye := gun.eye_shouldered(false, false)
		var left := gun.point("hand_left")
		var tick := func() -> void:
			rig.set_motion(Vector3.ZERO, Basis.IDENTITY, Vector3.ZERO, 0, 0.0, 0.0)
			rig.set_gun(gun.to_local(left.global_position), eye, 1.0, 0.0)
			var l := gun.loading
			l.step(1.0 / HZ, rig.left_mount())
			rig.set_loading(l.turn, l.shift, l.hand, l.fingers, l.palm, l.away, l.belt, l.grasp, l.look)
			rig.advance(1.0 / HZ)
		for i in 60:
			tick.call()
		var seconds: float = spec["reload"]
		var rounds := 2 if spec["feed"] == "Tube" else 1
		var events: Array = {"Magazine": [[0.3, "MagazineOut"], [0.7, "MagazineIn"]] + ([] if full else [[0.9, "Worked"]]) + [[0.86 if full else 1.0, "ReloadDone"]],
			"Break": [[0.25, "Opened"], [0.75, "RoundIn"], [1.0, "Closed"], [1.0, "ReloadDone"]],
			"Tube": [[1.0, "RoundIn"], [2.0, "RoundIn"], [2.0, "Worked"], [2.0, "ReloadDone"]]}[spec["feed"]].duplicate()
		gun.loading.begin(not full, seconds)
		var total := seconds * rounds + 0.25
		var shot := 0
		var at := 0.0
		while shot < times:
			while not events.is_empty() and at >= events[0][0] * seconds:
				gun.show_event(events.pop_front()[1])
			tick.call()
			at += 1.0 / HZ
			if at < total * (shot + 0.5) / times:
				continue
			if row == 0:
				camera.global_transform = rig.eye_transform()
				camera.fov = 68
			else:
				camera.fov = 34
				camera.global_position = Vector3(-1.15, 1.75, -0.95)
				camera.look_at(Vector3(0, 1.32, -0.28))
			for i in 2:
				await RenderingServer.frame_post_draw
			var got := root.get_texture().get_image()
			got.convert(Image.FORMAT_RGB8)
			rows[0].blit_rect(got, Rect2i(Vector2i.ZERO, CELL), Vector2i(CELL.x * shot, CELL.y * row))
			shot += 1
		rig.free()
	rows[0].save_png("%s/%s%s.png" % [out, id, "_full" if full else ""])
	print(id)
