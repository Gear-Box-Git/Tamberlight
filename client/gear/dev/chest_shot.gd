## Development only: every chest plate loaded to the last loop, from the front and both sides, standing and aiming.
## xvfb-run -a godot --path client -s res://gear/dev/chest_shot.gd -- OUT_FOLDER [maker ...]
extends SceneTree


func _initialize() -> void:
	await process_frame
	var args := OS.get_cmdline_user_args()
	root.size = Vector2i(1500, 1000)
	var env := WorldEnvironment.new()
	env.environment = Environment.new()
	env.environment.background_mode = Environment.BG_COLOR
	env.environment.background_color = Color(0.42, 0.45, 0.48)
	env.environment.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR
	env.environment.ambient_light_color = Color(0.8, 0.8, 0.82)
	env.environment.ambient_light_energy = 0.55
	root.add_child(env)
	var sun := DirectionalLight3D.new()
	sun.rotation_degrees = Vector3(-35, 150, 0)
	sun.light_energy = 1.3
	root.add_child(sun)
	var camera := Camera3D.new()
	camera.projection = Camera3D.PROJECTION_ORTHOGONAL
	camera.size = 0.62
	root.add_child(camera)
	var makers := args.slice(1) if args.size() > 1 else PackedStringArray(["ostrell", "harrow", "dray", "reefwright", "calloway"])
	for maker: String in makers:
		for weight: String in ["light", "medium", "heavy"]:
			var person := (load("res://assets/character/suit_dray_body_m.glb") as PackedScene).instantiate() as Node3D
			root.add_child(person)
			var skeleton := person.find_children("*", "Skeleton3D", true, false)[0] as Skeleton3D
			var plate: Node3D
			for slot: String in ["chest", "arms", "legs"]:
				for h in ArmourModel.wear(skeleton, ArmourModel.BONES, maker, weight, slot, [], 0.2, 0.05, "body_m", 47 if slot == "chest" else -1):
					if h.name.begins_with("chest_chest"):
						plate = h.get_child(0)
			var loops := []
			for n in ChestLoad.PLACES[weight]:
				loops.append(["mag:ostrell_p9", "mag:dray_courier", "mag:volt_spark", "mag:reef_tide", "ostrell_frag", "dray_smoke", "ostrell_flash", "dressing"][n % 8])
			plate.add_child(ChestLoad.make(maker, weight, loops))
			var shots: Array[Image] = []
			for pose: String in ["stand", "aim"]:
				GearPoses.strike(skeleton, pose)
				for turn: float in [0.0, -80.0, 80.0]:
					var at := Vector3(0, 1.22, 0)
					camera.position = at + Vector3(0, 0, -3).rotated(Vector3.UP, deg_to_rad(turn))
					camera.look_at(at)
					for i in 4:
						await process_frame
					var shot := root.get_texture().get_image()
					shots.append(shot.get_region(Rect2i(250, 0, 1000, 1000)))
			var sheet := Image.create(1500, 1000, false, shots[0].get_format())
			for i in shots.size():
				shots[i].resize(500, 500, Image.INTERPOLATE_LANCZOS)
				sheet.blit_rect(shots[i], Rect2i(0, 0, 500, 500), Vector2i(500 * (i % 3), 500 * (i / 3)))
			sheet.save_png("%s/chest_%s_%s.png" % [args[0], maker, weight])
			person.queue_free()
			await process_frame
	quit()
