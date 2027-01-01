extends RefCounted


static func _state(scene: String) -> UiState:
	var s := UiState.new()
	UiDemo.fill(s, scene)
	return s


## The course screen through a crossing: lining up, warming, held up and dark.
static func cockpit_wick(root: Window) -> void:
	var at := Vector2(20, 20)
	for w: Dictionary in [UiDemo.wick(), UiDemo.wick(0.45), UiDemo.flame(), UiDemo.flame(Vector2(-0.5, 0.35), "Kicks", 0.4)]:
		var s := UiState.new()
		UiDemo.fill(s, "space")
		s.take({"burn": {}, "wick": w})
		var p := UiCockpitPanel.make("course", s)
		p.position = at
		p.scale = Vector2.ONE * 0.75
		root.add_child(p)
		at = Vector2(520, at.y) if at.x < 100 else Vector2(20, at.y + 380)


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


## Landing the Relay by hand, 30 m over a marked pad, with the belly camera on its main screen.
static func cockpit_belly(root: Window) -> void:
	var ship := ShipModel.create("relay")
	root.add_child(ship)
	ship.set_aboard(true)
	var state := _state("air")
	state.ship["gear"] = 1.0
	state.ship["height"] = 30.0
	state.ship["climb"] = -1.4
	state.landing = {}
	UiCockpitScreens.fit(ship, state)
	for i in 9: # 5 m squares; the red one is ahead of the ship, the white one under its middle
		for j in 9:
			var tile := MeshInstance3D.new()
			tile.mesh = PlaneMesh.new()
			tile.mesh.size = Vector2(4.8, 4.8)
			tile.position = Vector3((i - 4) * 5.0, -30, (j - 4) * 5.0)
			var paint := StandardMaterial3D.new()
			paint.albedo_color = Color.WHITE if i == 4 and j == 4 else (Color.RED if i == 4 and j == 1 else Color(0.35, 0.3, 0.25))
			tile.material_override = paint
			root.add_child(tile)
	var sun := DirectionalLight3D.new()
	sun.rotation_degrees = Vector3(-60, 150, 0)
	root.add_child(sun)
	var cam := Camera3D.new()
	cam.near = 0.02
	cam.fov = 45
	cam.transform = ship.data.eye("pilot")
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
	ui.link.game = null # or it would say that nobody is playing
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


## On foot with a gun in hand, in the prison mine, busy with a wound: everything the fight adds in the middle.
static func root_fight(root: Window) -> void:
	var ui := _root(root, "foot")
	var cam := Camera3D.new()
	root.add_child(cam)
	cam.make_current()
	var fight := Fight.new(ui, Node3D.new(), cam)
	fight.on = true
	fight.kit["guns"] = [{"id": "ostrell_p9", "name": "Ostrell P9", "parts": [], "mode": 0, "capacity": 30}]
	fight.kit["in_hand"] = 0
	fight.hands.merge({"loaded": 12, "spare": 48, "raised": 1.0, "cone": 1.0}, true)
	fight.prison = {"left": 1500.0, "block": 1, "dug": [1000.0, 1234000.0, 0.0, 0.0]}
	fight.doing = {"work": FightWords.WORK.keys()[0], "seconds": 6.0, "gone": 2.0}
	root.add_child(fight.hud)
	root.set_meta("fight", fight)
