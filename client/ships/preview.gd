extends Node3D
## Shows any ship. From the client folder:
##   godot --path . res://ships/preview.tscn -- ship=tern
##   ... -- ship=tern pose=gear:1,door_entry:1 "cam=20,5,-25>0,0,0@40" shot=/tmp/x.png
## cam: "x,y,z>x,y,z@fov" in ship axes, or seat:<name or role>, or room:<name>.
## Also throttle=1 lift=1 temp=1200 lights=nav,landing dark=1 space=1 aboard=0/1 screens=1 quality=0..3 dimmed=0.5 wick=1 crates=12 sight=1 solids=1 "aim=0.3,0.2,-1".
## Somebody's own paint: paint=9e462e,c4a878, number=42 wear=40, with an empty place for the maker's colour.
## With tour=file it takes many pictures in one go: each line of the file is "picture.png|cam". See art/ships/closeup.py.
## With shot= it saves the picture and quits. Without, drag to turn and roll the wheel to come closer.

var _camera := Camera3D.new()
var _target := Vector3.ZERO
var _turn := Vector2(-0.7, -0.25)
var _far := 60.0
var _free := true


func _ready() -> void:
	var opt := {}
	for a in OS.get_cmdline_user_args():
		opt[a.get_slice("=", 0)] = a.substr(a.find("=") + 1)
	var names := ShipData.names()
	var ship := ShipModel.create(opt.get("ship", names[0] if names else ""))
	if ship == null:
		get_tree().quit(1)
		return
	add_child(ship)
	_scenery(ship.data, opt)

	for p: String in opt.get("pose", "gear:1").split(",", false):
		if not ship.has_group(p.get_slice(":", 0)):
			push_warning("no group '%s'; there are: %s" % [p.get_slice(":", 0), ", ".join(ship.data.groups())])
		ship.set_group(p.get_slice(":", 0), p.get_slice(":", 1).to_float())
	ship.apply_visible({throttle = float(opt.get("throttle", 0)), lift = float(opt.get("lift", 0)), skin_temp = float(opt.get("temp", 290)), dimmed = float(opt.get("dimmed", 0))})
	ship.set_wick(float(opt.get("wick", 0)))
	for g: String in opt.get("lights", "").split(",", false):
		ship.set_lights(g, true)
	if opt.has("paint") or opt.has("number") or opt.has("wear"):
		var rgb: Array = [null, null, null]
		var named: PackedStringArray = opt.get("paint", "").split(",")
		for i in mini(named.size(), 3):
			if named[i] != "":
				var c := Color(named[i])
				rgb[i] = [c.r8, c.g8, c.b8]
		ship.wear_paint({"rgb": rgb, "wear": int(opt.get("wear", 0)), "number": int(opt.number) if opt.has("number") else null})
	if opt.has("screens"):
		for s in ship.screen_names():
			ship.set_screen_texture(s, _test_card())

	if opt.has("aim"):
		for t in ship.turret_names():
			var way: PackedFloat64Array = opt.aim.split_floats(",")
			ship.aim_turret(t, Vector3(way[0], way[1], way[2]))
		for i in 400:
			ship._process(0.02)

	var goods := ["cold_medicine", "air_filters", "seed_trays", "ship_parts", "tools", "tea_and_coffee", "vaccine"]
	var tops := {}
	for i in mini(int(opt.get("crates", 0)), ship.data.raw.crates.size()):
		var crate := CargoCrate.create(goods[i % goods.size()])
		var at: Vector3 = ship.data.raw.crates[i].pos
		var stack := Vector2(at.x, at.z)
		crate.position = Vector3(at.x, tops.get(stack, at.y), at.z)     # stacked as the server does
		tops[stack] = crate.position.y + crate.edge + 0.01
		crate.set_strapped(i % 2 == 0)
		ship.add_child(crate)
		ShipModel.light_inside(crate, true)
	if opt.has("solids"):                       # what people bump into, over the picture; solids=2 without it
		for s: Dictionary in ship.data.raw.solids:
			var on: bool = s.door == null or (ship.group_value(s.door) > 0.8) == (s.when == "open")
			if not on:
				continue
			var box := MeshInstance3D.new()
			box.mesh = BoxMesh.new()
			box.mesh.size = Vector3(s.half) * 2.0
			box.transform = Transform3D(Basis(s.quat), s.pos)
			var skin := StandardMaterial3D.new()
			skin.albedo_color = Color.from_hsv(fposmod(float(hash(s.pos)) * 0.618, 1.0), 0.6, 0.9, 0.55 if opt.solids == "1" else 1.0)
			skin.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA if opt.solids == "1" else BaseMaterial3D.TRANSPARENCY_DISABLED
			box.material_override = skin
			ship.add_child(box)
		if opt.solids == "2":
			for part: Node in ship.find_children("*", "MeshInstance3D", true, false):
				if not part.mesh is BoxMesh:
					part.visible = false
	add_child(_camera)
	_camera.near = 0.05
	_camera.far = 20000.0
	_camera.fov = 50.0
	_far = ship.data.length * 1.4
	_orbit()
	if opt.has("cam"):
		_place(ship.data, opt.cam)
	if opt.has("quality"):
		ship.set_quality(int(opt.quality), int(opt.quality), int(opt.quality))
	ship.set_aboard(opt.aboard == "1" if opt.has("aboard") else ship.data.room_at(_camera.position) != "")
	if opt.has("tour"):
		await _tour(ship, opt.tour)
		return
	if opt.has("shot"):
		for i in 4:
			await RenderingServer.frame_post_draw
		if opt.has("sight"):                    # as in the game a moment after boarding: only rooms in sight are lit
			ship.see_rooms_from(_camera.position)
			for i in 4:
				await RenderingServer.frame_post_draw
		var e := get_viewport().get_texture().get_image().save_png(opt.shot)
		print("saved " if e == OK else "could not save ", opt.shot)
		await get_tree().process_frame          # quitting in the middle of drawing can hang
		get_tree().quit(e)


func _tour(ship: ShipModel, list: String) -> void:
	for line in FileAccess.get_file_as_string(list).split("\n", false):
		_place(ship.data, line.get_slice("|", 1))
		ship.set_aboard(ship.data.room_at(_camera.position) != "")
		for i in 3:
			await RenderingServer.frame_post_draw
		if get_viewport().get_texture().get_image().save_png(line.get_slice("|", 0)) != OK:
			push_error("could not save " + line)
	print("tour done")
	await get_tree().process_frame
	get_tree().quit()


func _place(d: ShipData, cam: String) -> void:
	_free = false
	if cam.begins_with("seat:"):
		_camera.transform = d.eye(cam.trim_prefix("seat:"))
		_camera.fov = 75.0
		return
	if cam.begins_with("room:"):
		var r := d.room(cam.trim_prefix("room:"))
		if r:
			var size: Vector3 = r.max - r.min
			_camera.position = Vector3(r.min.x + size.x * 0.25, r.min.y + 1.65, r.max.z - 0.4)
			_camera.look_at(Vector3(r.max.x - size.x * 0.4, r.min.y + 1.1, r.min.z))
			_camera.fov = 80.0
		return
	var n := cam.replace(">", ",").replace("@", ",").split_floats(",")
	if n.size() < 6:
		push_error("cam needs x,y,z>x,y,z")
		return
	var from := Vector3(n[0], n[1], n[2])
	var to := Vector3(n[3], n[4], n[5])
	var up := Vector3.UP if absf((to - from).normalized().y) < 0.99 else Vector3.FORWARD
	_camera.look_at_from_position(from, to, up)
	if n.size() > 6:
		_camera.fov = n[6]


func _scenery(d: ShipData, opt: Dictionary) -> void:
	var dark := opt.has("dark")
	var env := Environment.new()
	env.tonemap_mode = Environment.TONE_MAPPER_AGX
	env.glow_enabled = true
	env.background_mode = Environment.BG_COLOR
	env.background_color = Color.BLACK
	env.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR
	env.ambient_light_color = Color(0.5, 0.6, 0.8)
	env.ambient_light_energy = 0.04
	if not dark and not opt.has("space"):
		env.background_mode = Environment.BG_SKY
		env.sky = Sky.new()
		env.sky.sky_material = ProceduralSkyMaterial.new()
		env.ambient_light_source = Environment.AMBIENT_SOURCE_SKY
		env.ambient_light_energy = 1.0
	var we := WorldEnvironment.new()
	we.environment = env
	add_child(we)
	if not dark:
		var sun := DirectionalLight3D.new()
		sun.rotation_degrees = Vector3(-42, -35, 0)
		sun.light_energy = 1.3
		sun.shadow_enabled = true
		sun.directional_shadow_max_distance = 200.0
		add_child(sun)
	if not opt.has("space"):
		var ground := MeshInstance3D.new()
		var plane := PlaneMesh.new()
		plane.size = Vector2(4000, 4000)
		var m := StandardMaterial3D.new()
		m.albedo_color = Color(0.33, 0.3, 0.26)
		m.roughness = 0.95
		plane.material = m
		ground.mesh = plane
		ground.position.y = d.ground
		add_child(ground)


## Red, green, blue and white corners from the top left, clockwise, so a flipped screen shows.
func _test_card() -> Texture2D:
	var im := Image.create(64, 32, false, Image.FORMAT_RGB8)
	im.fill_rect(Rect2i(0, 0, 32, 16), Color.RED)
	im.fill_rect(Rect2i(32, 0, 32, 16), Color.GREEN)
	im.fill_rect(Rect2i(32, 16, 32, 16), Color.BLUE)
	im.fill_rect(Rect2i(0, 16, 32, 16), Color.WHITE)
	return ImageTexture.create_from_image(im)


func _unhandled_input(e: InputEvent) -> void:
	if not _free:
		return
	if e is InputEventMouseMotion and e.button_mask != 0:
		_turn -= e.relative * 0.006
		_turn.y = clampf(_turn.y, -1.5, 1.5)
		_orbit()
	elif e is InputEventMouseButton and e.pressed:
		if e.button_index == MOUSE_BUTTON_WHEEL_UP:
			_far *= 0.9
		elif e.button_index == MOUSE_BUTTON_WHEEL_DOWN:
			_far *= 1.1
		_orbit()


func _orbit() -> void:
	_camera.basis = Basis.from_euler(Vector3(_turn.y, _turn.x + PI, 0))
	_camera.position = _target + _camera.basis.z * _far
