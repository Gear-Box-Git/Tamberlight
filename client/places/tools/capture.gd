extends SceneTree
## Saves pictures of a place from the cameras listed in its .json file.
##   godot --path client -s res://places/tools/capture.gd -- place=vantry out=/tmp/shots [views=a,b] [size=1280x720] [open=door_a,door_b] [hide=group] [show=standin_ship]
##   world=1 uses the real ground, sky and sun from client/world (needs the Rust library); time=<seconds>.
##   quality=0 to 3 sets the place's graphics level, from Low to Ultra. Left out, it is 2, High.
##   look=1 adds the game's own grade, glow and reflections from client/look (needs world=1).
##   People stand where they are at `time`.
##   ship=tern parks the real ship, gear down and doors open, on ship_tern and pad_1.
##   place=corrin_ring shows hub, wheel and hangars together. cam=x,y,z,tx,ty,tz,fov uses a camera of your own, or several with ; between.

var arg := {"place": "kit_yard", "out": "/tmp/shots", "views": "", "size": "1280x720", "open": "", "hide": "", "show": "standin_ship", "cam": "", "world": "", "ship": "", "quality": "2", "look": "", "time": "0"}

const FRAMES := {"vantry": [7, Vector3.ZERO], "corrin_ring": [5, Vector3.ZERO], "corrin_hangar": [5, Vector3(0, 60, -63)],
	"corrin_hall": [6, CorrinRing.HALL.origin, CorrinRing.HALL.basis],
	"corrin_yards": [67, Vector3.ZERO]}


func _initialize() -> void:
	for a in OS.get_cmdline_user_args():
		var kv := a.split("=", true, 1)
		arg[kv[0]] = kv[1]
	_run()


func _run() -> void:
	await process_frame
	var wh: PackedStringArray = arg.size.split("x")
	root.size = Vector2i(int(wh[0]), int(wh[1]))
	root.content_scale_size = root.size
	var p := Place.new()
	var views: Array = []
	if arg.place == "corrin_ring":
		root.add_child(CorrinRing.new())
	else:
		p.place = arg.place
		root.add_child(p)
		views = p.data.views
	if arg.cam != "":
		views = []
		for one: String in arg.cam.split(";", false):
			var c: PackedFloat64Array = one.split_floats(",")
			views.append({"name": "cam" if views.is_empty() else "cam%d" % views.size(), "at": [c[0], c[1], c[2]], "look": [c[3], c[4], c[5]], "fov": c[6]})
	for g in arg.show.split(",", false):
		p.show_group(g, true)
	if arg.quality != "":
		p.set_quality(int(arg.quality), int(arg.quality), int(arg.quality))
	if arg.ship != "":
		p.show_group("standin_ship", false)
		for sp: Dictionary in p.data.get("spawns", []):
			if sp.name in ["ship_tern", "pad_1"]:
				_park(p, sp)
	var world: Node3D = null
	if arg.world != "":
		world = load("res://world/world.tscn").instantiate()
		root.add_child(world)
		if FRAMES[arg.place][0] > 7:
			world.get_node("Ground").open_sites()
		world.get_node("OndraLight").light_cull_mask &= ~Look.ROOMS
		if arg.look != "":
			UiSettings.shared().set_value("graphics", ["low", "medium", "high", "ultra"][int(arg.quality)])
			Quality.shared().apply_to(root)
			var look: Node = load("res://look/look.gd").new()
			look.world = world
			root.add_child(look)
	else:
		_sky(arg.place.begins_with("vantry"))
	for d in arg.open.split(",", false):
		p.set_point(d, 1.0, 0.0)
	for g in arg.hide.split(",", false):
		p.show_group(g, false)
	var cam := Camera3D.new()
	cam.near = 0.05
	cam.far = 6000.0 if world == null else 1000000.0
	root.add_child(cam)
	cam.current = true
	DirAccess.make_dir_recursive_absolute(arg.out)
	for v: Dictionary in views:
		if arg.views != "" and not arg.views.split(",").has(v.name):
			continue
		cam.fov = v.fov
		cam.keep_aspect = Camera3D.KEEP_WIDTH
		cam.look_at_from_position(Place._v(v.at), Place._v(v.look))
		if world:
			await _settle(world, cam)
		# People load one a frame and take a second to fall into step; nothing needs drawing for that.
		RenderingServer.viewport_set_disable_3d(root.get_viewport_rid(), true)
		var clock := float(arg.time) - 2.0
		while clock < float(arg.time):
			clock += 1.0 / 30.0
			p.run_to(clock, cam.global_position)
			await process_frame
		RenderingServer.viewport_set_disable_3d(root.get_viewport_rid(), false)
		for i in 10:
			p.run_to(clock + i / 30.0, cam.global_position)
			await process_frame
		var file := "%s/%s_%s.png" % [arg.out, arg.place, v.name]
		root.get_texture().get_image().save_png(file)
		print(file, "  draws ", RenderingServer.get_rendering_info(RenderingServer.RENDERING_INFO_TOTAL_DRAW_CALLS_IN_FRAME),
			"  triangles ", RenderingServer.get_rendering_info(RenderingServer.RENDERING_INFO_TOTAL_PRIMITIVES_IN_FRAME))
	if world:  # the world's threads can hold up a normal quit
		OS.kill(OS.get_process_id())
	quit()


func _park(p: Place, spot: Dictionary) -> void:
	var ship := ShipModel.create(arg.ship)
	p.add_child(ship)
	ship.position = Place._v(spot.at) + Vector3.UP * -ShipData.load_ship(arg.ship).ground
	ship.rotation_degrees.y = spot.yaw
	for g: StringName in [&"gear", &"door_side", &"door_cargo"]:
		ship.set_group(g, 1.0)


## Waits, without drawing, until the ground round the camera is built.
func _settle(world: Node3D, cam: Camera3D) -> void:
	var f: Array = FRAMES[arg.place]
	var turned: Basis = f[2] if f.size() > 2 else Basis.IDENTITY
	var at: Vector3 = f[1] + turned * cam.position
	world.transform = Transform3D(turned.inverse(), cam.position)
	RenderingServer.viewport_set_disable_3d(root.get_viewport_rid(), true)
	var quiet := 0
	while quiet < 3:
		world.set_view(f[0], at.x, at.y, at.z, float(arg.time))
		quiet = quiet + 1 if world.surroundings.unfinished == 0 else 0
		await process_frame
	RenderingServer.viewport_set_disable_3d(root.get_viewport_rid(), false)


## Stand-in sun and sky. In play these come from client/world.
func _sky(air: bool) -> void:
	var e := Environment.new()
	e.tonemap_mode = Environment.TONE_MAPPER_AGX
	e.ssao_enabled = true
	e.ssao_intensity = 2.5
	e.glow_enabled = true
	e.glow_intensity = 0.4
	e.glow_bloom = 0.02
	var sun := DirectionalLight3D.new()
	sun.shadow_enabled = true
	sun.directional_shadow_max_distance = 500.0 if air else 150.0
	if air:
		var sky := ProceduralSkyMaterial.new()
		sky.sky_top_color = Color("#8d939a")
		sky.sky_horizon_color = Color("#c9b7a4")
		sky.ground_horizon_color = Color("#b59a84")
		sky.ground_bottom_color = Color("#7a5a45")
		e.background_mode = Environment.BG_SKY
		e.sky = Sky.new()
		e.sky.sky_material = sky
		e.ambient_light_source = Environment.AMBIENT_SOURCE_SKY
		e.ambient_light_energy = 0.8
		e.fog_enabled = true
		e.fog_light_color = Color("#bfa48f")
		e.fog_density = 0.00055
		e.fog_sky_affect = 0.3
		sun.light_color = Color("#ffdcb4")
		sun.light_energy = 2.2
		# Morning sun from the east (-X), a little north, about 38 degrees up.
		sun.look_at_from_position(Vector3(-1.0, 0.85, 0.45), Vector3.ZERO)
	else:
		e.background_mode = Environment.BG_COLOR
		e.background_color = Color.BLACK
		e.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR
		e.ambient_light_color = Color("#8a8078")
		e.ambient_light_energy = 0.12
		if arg.place == "kit_yard":
			e.background_color = Color("#40464a")
			e.ambient_light_energy = 0.9
		sun.light_energy = 2.5
		sun.look_at_from_position(Vector3(-0.6, 0.5, -0.9), Vector3.ZERO)
	var we := WorldEnvironment.new()
	we.environment = e
	root.add_child(we)
	root.add_child(sun)
