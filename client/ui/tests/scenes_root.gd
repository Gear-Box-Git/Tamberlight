extends RefCounted


static func _state(scene: String) -> UiState:
	var s := UiState.new()
	UiDemo.fill(s, scene)
	return s


## The five cockpit screens side by side, in space and in air.
static func cockpit(root: Window) -> void:
	var grid := GridContainer.new()
	grid.columns = 3
	root.add_child(grid)
	var list := [["course", "space"], ["flight", "air"], ["systems", "air"], ["course", "air"], ["load", "air"], ["radar", "space"]]
	for x in list:
		var p := UiCockpitPanel.make(x[0], _state(x[1]))
		p.custom_minimum_size = UiCockpitPanel.SIZE
		var hold := Control.new()
		hold.custom_minimum_size = Vector2(476, 400)
		p.scale = Vector2.ONE * 0.73
		hold.add_child(p)
		grid.add_child(hold)


## Three screens on a dash seen from the pilot's seat.
static func cockpit_3d(root: Window) -> void:
	var ship := Node3D.new()
	root.add_child(ship)
	var x := -0.36
	for k in ["course", "flight", "systems"]:
		var m := MeshInstance3D.new()
		m.name = "screen_" + k
		var q := QuadMesh.new()
		q.size = Vector2(0.32, 0.24)
		m.mesh = q
		m.position = Vector3(x, -0.28, -0.85)
		m.rotation_degrees.x = -20
		ship.add_child(m)
		x += 0.36
	UiCockpitScreens.fit(ship, _state("air"))
	var cam := Camera3D.new()
	cam.fov = 60
	ship.add_child(cam)
	for c in root.get_children():
		if c is ColorRect: c.hide()


## The real Tern from the pilot's eye.
static func cockpit_tern(root: Window) -> void:
	var ship := ShipModel.create("tern")
	root.add_child(ship)
	ship.set_aboard(true)
	ship.apply_visible({"throttle": 0.0, "lift": 0.0, "skin_temp": 290.0})
	for g in ship.data.lamps:
		ship.set_lights(str(g), true)
	UiCockpitScreens.fit(ship, _state("air"))
	var sun := DirectionalLight3D.new()
	sun.rotation_degrees = Vector3(-35, 150, 0)
	root.add_child(sun)
	var cam := Camera3D.new()
	cam.near = 0.05
	cam.fov = 75
	cam.transform = ship.data.eye("pilot")
	if OS.get_environment("UI_LOOK_DOWN") != "":
		cam.rotate_object_local(Vector3.RIGHT, -deg_to_rad(float(OS.get_environment("UI_LOOK_DOWN"))))
	root.add_child(cam)
	for c in root.get_children():
		if c is ColorRect: c.hide()


static func _root(root: Window, scene: String) -> UiRoot:
	var pic := TextureRect.new()
	pic.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	var g := GradientTexture2D.new()
	g.gradient = Gradient.new()
	g.gradient.colors = [Color("bcb7b3"), Color("7a5236")]
	g.fill_to = Vector2(0, 1)
	pic.texture = g
	# Set UI_BACK to a picture to judge the HUD over a real view.
	if OS.get_environment("UI_BACK") != "":
		pic.texture = ImageTexture.create_from_image(Image.load_from_file(OS.get_environment("UI_BACK")))
		pic.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	root.add_child(pic)
	var ui: UiRoot = load("res://ui/ui_root.tscn").instantiate()
	root.add_child(ui)
	UiDemo.fill(ui.state, scene)
	return ui


static func root_foot(root: Window) -> void:
	_root(root, "foot")


static func root_air(root: Window) -> void:
	var ui := _root(root, "air")
	ui.state.said.emit.call_deferred({"who": "Juno", "text": "Wind is picking up. Keep it under the rim.", "kind": "speech"})


static func root_space(root: Window) -> void:
	_root(root, "space")


static func root_title(root: Window) -> void:
	var ui := _root(root, "foot")
	ui.state.take({"connected": false, "context": "menu"})


static func root_jobs(root: Window) -> void:
	var ui := _root(root, "foot")
	ui.open("jobs")
	ui.state.said.emit.call_deferred({"who": "Ari", "text": "I will watch the ramp.", "kind": "speech"})


static func root_pause(root: Window) -> void:
	_root(root, "air").open("pause")


static func root_wrist(root: Window) -> void:
	_root(root, "foot").open("wrist", "Ship")
