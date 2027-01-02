extends SceneTree
## Pictures of a rover with two people in it, in plain daylight: from every side, from the driver's eyes, with the
## wheels turned and the springs at both ends, and at night with its lamps on.
##   xvfb-run -a godot --path client --rendering-driver vulkan -s res://vehicles/lab/rover_shots.gd -- out=FOLDER model=ox

var out := "/tmp/rover"
var model := "cob"
var cam := Camera3D.new()
var sun := DirectionalLight3D.new()
var air := Environment.new()


func _initialize() -> void:
	_run.call_deferred()


func _run() -> void:
	for a in OS.get_cmdline_user_args():
		if a.begins_with("out="):
			out = a.trim_prefix("out=")
		elif a.begins_with("model="):
			model = a.trim_prefix("model=")
	DirAccess.make_dir_recursive_absolute(out)
	RenderingServer.render_loop_enabled = false
	sun.rotation_degrees = Vector3(-42, 35, 0)
	sun.shadow_enabled = true
	root.add_child(sun)
	air.background_mode = Environment.BG_COLOR
	air.background_color = Color("9fb0bd")
	air.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR
	air.ambient_light_color = Color("aab4be")
	air.ambient_light_energy = 0.6
	air.tonemap_mode = Environment.TONE_MAPPER_AGX
	var sky := WorldEnvironment.new()
	sky.environment = air
	root.add_child(sky)
	var floor_mesh := MeshInstance3D.new()
	floor_mesh.mesh = PlaneMesh.new()
	floor_mesh.mesh.size = Vector2(80, 80)
	var sand := StandardMaterial3D.new()
	sand.albedo_color = Color("a5825e")
	floor_mesh.material_override = sand
	root.add_child(floor_mesh)
	root.add_child(cam)
	cam.current = true
	var rover: Node3D = load("res://vehicles/rover_model.gd").create(model)
	rover.set_process(false)
	rover.own = true
	root.add_child(rover)
	var people := []
	for s: Dictionary in rover.shape["seats"]:
		var seat: String = s["name"]
		var rig := PersonRig.new()
		rover.add_child(rig)
		var body := "body_m" if seat == "seat_driver" else "body_f"
		rig.set_look("res://assets/character/%s.glb" % body, "res://assets/character/suit_dray_%s.glb" % body, true)
		rig.set_seat(rover.seat_height(seat))
		rig.set_astride(rover.seat_astride(seat))
		rig.set_motion(Vector3(s["pos"][0], s["floor"], s["pos"][2]), Basis(), Vector3.ZERO, 6, 0.0, 0.0)
		rig.auto_update = false
		people.append(rig)
	rover.driver = people[0]
	var rest := {"wheels": [0.0, 0.0, 0.0, 0.0], "steer": 0.0, "speed": 0.0, "lamps": 0, "charge": 83.0}
	await _pose(rover, people, rest)
	for side: Array in [["front", -2.6, 1.5, -4.0], ["left", -4.6, 1.3, 0.0], ["back", 2.6, 1.8, 4.0], ["top", -1.5, 5.0, -0.5]]:
		await _shot(side[0], Vector3(side[1], side[2], side[3]), Vector3(0, 0.85, 0))
	var crates := []
	for at: Vector3 in rover.beds():
		var crate := CargoCrate.create("tea_and_coffee")
		rover.add_child(crate)
		crate.transform.origin = at
		crate.set_strapped(true)
		crates.append(crate)
	if not crates.is_empty():
		for side: Array in [["loaded_left", -3.6, 1.6, 2.4], ["loaded_back", 1.4, 1.9, 3.6], ["loaded_top", -0.6, 3.6, 1.6]]:
			await _shot(side[0], Vector3(side[1], side[2], side[3]), Vector3(0, 0.9, 0.8))
	crates.map(func(c: Node) -> void: c.queue_free())
	# From the driver's hips.
	var sits := RoverModel.vec(rover.seat("seat_driver")["pos"])
	await _shot("hands", sits + Vector3(-1.17, 0.97, -0.85), sits + Vector3(0, 0.32, -0.3))
	await _shot("feet", sits + Vector3(-1.37, 0.22, -0.3), sits + Vector3(0, -0.18, -0.4))
	await _pose(rover, people, rest.merged({"steer": deg_to_rad(rover.shape["steer_max_deg"]), "speed": 6.0, "wheels": [1.0, -1.0, -1.0, 1.0].map(func(w: float) -> float: return w * rover.shape["suspension"]["up" if w > 0.0 else "down"])}, true))
	await _shot("full_lock", Vector3(-2.6, 1.0, -3.2), Vector3(0, 0.7, -0.3))
	await _shot("hands_turned", sits + Vector3(-1.17, 0.97, -0.85), sits + Vector3(0, 0.32, -0.3))
	await _pose(rover, people, rest.merged({"speed": 12.4}, true))
	people[0].set_first_person(true)
	cam.set_cull_mask_value(20, false)
	var eye: Vector3 = people[0].eye_transform().origin
	print("eyes at ", eye)
	await _shot("eyes", eye, eye + Vector3(0, -0.12, -1), 75.0)
	await _shot("eyes_down", eye, eye + Vector3(0.05, -0.75, -1), 75.0)
	people[0].set_first_person(false)
	cam.set_cull_mask_value(20, true)
	sun.visible = false
	air.background_color = Color("04060a")
	air.ambient_light_energy = 0.05
	await _pose(rover, people, rest.merged({"lamps": 2}, true))
	await _shot("night", Vector3(-4.5, 2.6, 5.5), Vector3(0, 0.6, -4.0))
	await _shot("night_front", Vector3(-2.6, 1.5, -4.0), Vector3(0, 0.85, 0))
	print("DONE")
	OS.kill(OS.get_process_id())


func _pose(rover: Node3D, people: Array, look: Dictionary) -> void:
	rover.look = look
	for i in 40:
		rover._drawn = 1.0
		rover.show_look(0.016)
		for p: Node3D in people:
			p.advance(0.033)
		if i % 20 == 0:
			await process_frame


func _shot(called: String, from: Vector3, to: Vector3, wide := 45.0) -> void:
	cam.fov = wide
	cam.look_at_from_position(from, to, Vector3.UP if absf((to - from).normalized().y) < 0.99 else Vector3.FORWARD)
	RenderingServer.render_loop_enabled = true
	for i in 3:
		await RenderingServer.frame_post_draw
	root.get_texture().get_image().save_jpg("%s/%s.jpg" % [out, called], 0.9)
	RenderingServer.render_loop_enabled = false
