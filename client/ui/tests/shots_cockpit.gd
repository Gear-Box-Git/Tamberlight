extends SceneTree
## Pictures of the cockpit screens from the pilot's seat, as a 1920 x 1080 game shows them.
## xvfb-run -a godot --path client --rendering-method gl_compatibility --rendering-driver opengl3 --resolution 1920x1080 \
##   --fixed-fps 60 -s res://ui/tests/shots_cockpit.gd -- FOLDER SHIP...
## Two pictures a ship: looking ahead, and with the head turned down to the pilot's screens.

const Reading := preload("res://ui/tests/test_cockpit_reading.gd")


func _initialize() -> void:
	_run.call_deferred()


func _run() -> void:
	UiSettings.shared().path = "user://test_settings.cfg"
	UiSettings.shared().reset()
	var args := OS.get_cmdline_user_args()
	var world := WorldEnvironment.new()
	world.environment = Environment.new()
	world.environment.background_mode = Environment.BG_COLOR
	world.environment.background_color = Color("5b6a74")
	world.environment.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR
	world.environment.ambient_light_color = Color("8a8a8a")
	root.add_child(world)
	var sun := DirectionalLight3D.new()
	sun.rotation = Vector3(-0.9, 0.5, 0)
	sun.light_energy = 0.8
	root.add_child(sun)
	var camera := Camera3D.new()
	camera.fov = Reading.FOV
	camera.near = 0.05
	root.add_child(camera)
	var state := UiState.new()
	UiDemo.fill(state, "air")
	for name in args.slice(1):
		var ship := ShipModel.create(name)
		root.add_child(ship)
		ship.set_aboard(true)
		ship.draw_every_room = true
		UiCockpitScreens.fit(ship, state)
		var eye := ship.data.eye("pilot")
		var middle := Vector3.ZERO
		var n := 0
		for s: Dictionary in Reading.screens(ship):
			var to: Vector3 = s["glass"]["middle"]
			if Reading.pixels(eye, s["glass"]) > 0.0 and eye.origin.distance_to(to) <= 1.8: # the panel in front, not a station beside the seat
				middle += to
				n += 1
		var down := Transform3D(Basis.looking_at(middle / n - eye.origin), eye.origin)
		for view: Array in [["ahead", eye], ["screens", down]]:
			camera.global_transform = view[1]
			camera.make_current()
			# Drawing is the slow part without a graphics card, so only the last frames are drawn. Needs --fixed-fps 60.
			RenderingServer.render_loop_enabled = false
			for i in 40:
				await process_frame
			RenderingServer.render_loop_enabled = true
			for i in 6:
				await process_frame
			await RenderingServer.frame_post_draw
			root.get_texture().get_image().save_jpg("%s/%s_%s.jpg" % [args[0], name, view[0]], 0.9)
		ship.free()
	quit()
