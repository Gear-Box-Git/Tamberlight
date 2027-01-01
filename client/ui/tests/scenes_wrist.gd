extends RefCounted
## Capture scenes for the map, job board and wrist device.


static func _screen(root: Node, s: UiScreen, fill := "foot") -> UiScreen:
	var state := UiState.new()
	UiDemo.fill(state, fill)
	var link := UiGameLink.new(state)
	var controls := UiControls.new()
	root.add_child(link)
	root.add_child(controls)
	var cover := ColorRect.new()
	cover.color = Color(UiStyle.DARK, s.cover)
	cover.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	root.add_child(cover)
	root.add_child(s.setup(state, link, controls))
	return s


static func map(root: Node) -> void:
	_screen(root, UiMapScreen.new())


static func map_wick(root: Node) -> void:
	var m := UiMapScreen.new()
	_screen(root, m)
	m.state.take({"wick": {"glass": 92.0, "warm_s": 60.0, "to": "", "trouble": ""}, "route": "",
		"places": {"oru": {"trip_min": 3.7, "fuel": 0.11, "wick": {"cost": 28.0, "trouble": ""}}}})


static func jobs(root: Node) -> void:
	var j := UiJobsScreen.new()
	j.chosen = 11
	_screen(root, j)


static func wrist(root: Node) -> void:
	_screen(root, UiWristFlat.new())


static func wrist_map(root: Node) -> void:
	_app(root, "Map")


static func wrist_health(root: Node) -> void:
	_app(root, "Health")


static func wrist_ship(root: Node) -> void:
	_app(root, "Ship")


static func wrist_crew(root: Node) -> void:
	_app(root, "Crew")


static func wrist_news(root: Node) -> void:
	var w := UiWristFlat.new()
	w.start_app = "News"
	_screen(root, w)
	w.state.take({"news": UiDemo.news()})


static func _app(root: Node, name: String) -> void:
	var w := UiWristFlat.new()
	w.start_app = name
	_screen(root, w)


static func wrist_3d(root: Node) -> void:
	for c in root.get_children():
		if c is ColorRect:
			c.hide()
	var state := UiState.new()
	UiDemo.fill(state)
	var link := UiGameLink.new(state)
	root.add_child(link)
	var world := Node3D.new()
	root.add_child(world)
	var env := WorldEnvironment.new()
	env.environment = Environment.new()
	env.environment.background_mode = Environment.BG_COLOR
	env.environment.background_color = Color("4a4640")
	env.environment.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR
	env.environment.ambient_light_color = Color("a0a4a8")
	env.environment.ambient_light_energy = 0.7
	world.add_child(env)
	var sun := DirectionalLight3D.new()
	sun.rotation_degrees = Vector3(-50, 35, 0)
	world.add_child(sun)
	var arm := MeshInstance3D.new() # a stand-in; the real arm belongs to the character
	var cyl := CylinderMesh.new()
	cyl.top_radius = 0.045
	cyl.bottom_radius = 0.052
	cyl.height = 0.5
	arm.mesh = cyl
	arm.rotation.z = PI / 2
	arm.position = Vector3(0, -0.066, 0)
	world.add_child(arm)
	var slate := UiWristSlate.make(state, link)
	slate.fold = 1.0
	world.add_child(slate)
	var half := UiWristSlate.new().screen_only()
	half.fold = 0.5
	half.position = Vector3(0.30, 0, -0.10)
	world.add_child(half)
	var shut := UiWristSlate.new().screen_only()
	shut.position = Vector3(-0.30, 0, -0.10)
	world.add_child(shut)
	var cam := Camera3D.new()
	cam.fov = 50
	world.add_child(cam)
	cam.look_at_from_position(Vector3(0.03, 0.16, 0.33), Vector3(0, 0.06, 0))
	cam.current = true
