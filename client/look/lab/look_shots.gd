extends SceneTree
## Saves game pictures framed like the artifact's, to put beside them.
##   godot --path client -s res://look/lab/look_shots.gd -- out=/tmp/shots shots=hangar,pad level=ultra size=1280x720
## `level` is low, medium, high or ultra. `look=off` leaves client/look out.
## `cam=x,y,z,tx,ty,tz,fov` tries another camera on the first shot. `env=ssr_enabled:false,...` tries Environment values, `sun=` the
## Sun's, and `off=Sun,OndraLight` puts those lights out.
## `inside=drudge:mess` with shots=hold shows any room of any ship.
## `place=lantern_long_acre:greenhouse` shows a view of another place: on Vantry's moon with shots=street, in space with
## shots=bench.
## `frame=3 at=0,1500,0` puts the shot somewhere else in the system: a body's number in data/world/system.ron, and metres.
## `time=6000` is night at Vantry, 3800 is dusk.
## `cost=1` also times each effect, with LookMeasure. Without a graphics card the times only hint at what is heavy.
## Needs the Rust library and a Vulkan driver.

## place: files in assets/places. frame, at: where the place's origin is in the world. cam, to, fov: across, 16:9.
## time: world clock, seconds. ship: name, position, turn in degrees, pose, state.
const SHOTS := {
	"hangar": {"like": "b_hangar", "place": "corrin_hangar", "frame": 5, "at": Vector3(0, 60, -63),
		"cam": Vector3(-20.4, 1.9, 27.3), "to": Vector3(1.5, 5.6, -6.0), "fov": 72.0, "time": 0.0,
		"ship": {"name": "tern", "at": Vector3(3, 0, 0), "yaw": 180.0, "gear": 1.0}},
	# Eye-level close-ups, where flat light and missing contact shows most.
	"bench": {"like": "b_hangar", "place": "corrin_hangar", "frame": 5, "at": Vector3(0, 60, -63),
		"cam": Vector3(12.0, 1.62, 29.6), "to": Vector3(10.2, 0.95, 31.6), "fov": 75.0, "time": 0.0},
	"wet": {"like": "b_hangar", "place": "corrin_hangar", "frame": 5, "at": Vector3(0, 60, -63),
		"cam": Vector3(-14.0, 1.62, 16.0), "to": Vector3(0.0, 0.6, 0.0), "fov": 75.0, "time": 0.0,
		"ship": {"name": "tern", "at": Vector3(3, 0, 0), "yaw": 180.0, "gear": 1.0}},
	"flat": {"like": "b_hangar", "place": "corrin_hangar", "frame": 5, "at": Vector3(0, 60, -63),
		"cam": Vector3(23.4, 1.62, 14.0), "to": Vector3(28.5, 1.1, 24.0), "fov": 78.0, "time": 0.0},
	"pad": {"like": "a_dray", "place": "vantry", "frame": 7, "at": Vector3.ZERO,
		"cam": Vector3(-24.0, 13.5, -33.0), "to": Vector3(0.0, 1.0, 2.0), "fov": 62.0, "time": 0.0,
		"ship": {"name": "tern", "at": Vector3.ZERO, "yaw": 90.0, "gear": 1.0}},
	"street": {"like": "r_street", "place": "vantry", "frame": 7, "at": Vector3.ZERO,
		"cam": Vector3(37.3, 1.95, 0.1), "to": Vector3(60.0, 2.9, 0.0), "fov": 70.0, "time": 0.0},
	"city": {"like": "r_city", "place": "vantry", "frame": 7, "at": Vector3.ZERO,
		"cam": Vector3(-52.0, 104.0, -350.0), "to": Vector3(-215.0, -8.0, 260.0), "fov": 66.0, "time": 0.0},
	"ring": {"like": "r_station2", "place": "corrin_ring", "frame": 5, "at": Vector3.ZERO,
		"cam": Vector3(-470.0, 210.0, 250.0), "to": Vector3(0.0, 10.0, 0.0), "fov": 60.0, "time": 0.0},
	"burn": {"like": "b_burn", "frame": 5, "at": Vector3(0, 0, -3000),
		"cam": Vector3(-16.0, 9.0, 38.0), "to": Vector3(4.0, 0.0, -10.0), "fov": 60.0, "time": 0.0,
		"ship": {"name": "tern", "at": Vector3.ZERO, "yaw": 0.0, "throttle": 1.0}},
	"hold": {"like": "b_hold", "frame": 5, "at": Vector3(0, 0, -3000), "room": "hold", "time": 0.0,
		"ship": {"name": "tern", "at": Vector3.ZERO, "yaw": 0.0}},
	"galley": {"like": "in_dray", "frame": 5, "at": Vector3(0, 0, -3000), "room": "galley", "time": 0.0,
		"ship": {"name": "tern", "at": Vector3.ZERO, "yaw": 0.0}},
	"cockpit": {"like": "r_in_dray", "place": "vantry", "frame": 7, "at": Vector3.ZERO, "seat": "pilot", "time": 0.0,
		"ship": {"name": "tern", "at": Vector3.ZERO, "yaw": 90.0, "gear": 1.0}},
}

var arg := {"out": "/tmp/shots", "shots": "", "level": "ultra", "look": "on", "size": "1280x720", "cam": "", "env": "", "sun": "", "time": "", "frames": "10", "tag": "", "off": "", "cost": "", "inside": "", "place": "", "frame": "", "at": ""}
var world: Node3D
var _cost: LookMeasure
var cam := Camera3D.new()


func _initialize() -> void:
	for a in OS.get_cmdline_user_args():
		var kv := a.split("=", true, 1)
		if not arg.has(kv[0]):
			push_error("no option " + kv[0])
		arg[kv[0]] = kv[1]
	_run()


func _run() -> void:
	await process_frame
	var wh: PackedStringArray = arg.size.split("x")
	root.size = Vector2i(int(wh[0]), int(wh[1]))
	root.content_scale_size = root.size
	DirAccess.make_dir_recursive_absolute(arg.out)
	world = load("res://world/world.tscn").instantiate()
	root.add_child(world)
	world.get_node("OndraLight").light_cull_mask &= ~Look.ROOMS
	cam.near = 0.05
	cam.far = 1000000.0
	cam.keep_aspect = Camera3D.KEEP_WIDTH
	root.add_child(cam)
	cam.current = true
	UiSettings.shared().set_value("graphics", arg.level)
	Quality.shared().apply_to(root)
	if arg.look == "on":
		var look: Node = load("res://look/look.gd").new()
		look.world = world
		root.add_child(look)
		if arg.cost != "":
			_cost = LookMeasure.new(look)
			_cost.settle = 5
			_cost.timed = 5
			_cost.write_file = false
			root.add_child(_cost)
	_try(world.get_node("Environment").environment, arg.env)
	_try(world.get_node("Sun"), arg.sun)
	for lamp in arg.off.split(",", false):  # lights that should not reach anything
		(world.get_node(NodePath(lamp)) as Light3D).light_cull_mask = 0
	for name: String in (arg.shots.split(",") if arg.shots else SHOTS.keys()):
		await _shot(name)
	OS.kill(OS.get_process_id())  # the world's threads can hold up a normal quit


func _try(on: Object, what: String) -> void:
	for pair in what.split(",", false):
		on.set(pair.get_slice(":", 0), str_to_var(pair.get_slice(":", 1)))


func _shot(name: String) -> void:
	var s: Dictionary = SHOTS[name]
	if arg.inside != "":
		s = s.duplicate(true)
		s.erase("seat")
		s.ship.name = arg.inside.get_slice(":", 0)
		s.room = arg.inside.get_slice(":", 1)
	if arg.place != "":
		s = s.duplicate(true)
		s.place = arg.place.get_slice(":", 0)
		var views: Array = JSON.parse_string(FileAccess.get_file_as_string("res://assets/places/%s.json" % s.place)).views
		for v: Dictionary in views:
			if v.name == arg.place.get_slice(":", 1):
				s.cam = Vector3(v.at[0], v.at[1], v.at[2])
				s.to = Vector3(v.look[0], v.look[1], v.look[2])
				s.fov = v.fov
	if arg.frame != "":
		s = s.duplicate(true)
		s.frame = int(arg.frame)
	if arg.at != "":
		var at: PackedFloat64Array = arg.at.split_floats(",")
		s = s.duplicate(true)
		s.at = Vector3(at[0], at[1], at[2])
	var stage := Node3D.new()
	root.add_child(stage)
	if s.get("place", "") == "corrin_ring":
		stage.add_child(CorrinRing.new())
	elif s.has("place"):
		var p := Place.new()
		p.place = s.place
		stage.add_child(p)
		if cam_far(s) > PlaceGlow.SPACE:  # as the game does
			if not p.is_built:
				await p.finished
			var light := PlaceGlow.from_space(p)
			if light:
				stage.add_child(light)
			p.visible = false
		p.show_group("standin_ship", false)
		p.show_group("standin_terrain", false)
	if s.has("ship"):
		_ship(stage, s)
	if s.has("cam"):
		cam.fov = s.fov
		cam.look_at_from_position(s.cam, s.to)
	if arg.cam != "":
		var c: PackedFloat64Array = arg.cam.split_floats(",")
		cam.look_at_from_position(Vector3(c[0], c[1], c[2]), Vector3(c[3], c[4], c[5]))
		cam.fov = c[6]
	await _settle(s)
	for i in int(arg.frames):
		for n in stage.get_children():  # as the game does: the lamps near the eye cast shadows, and people are about
			if n is Place and n.is_built:
				n.run_to(s.time, cam.global_position)
		await process_frame
	await RenderingServer.frame_post_draw
	var file := "%s/%s%s.png" % [arg.out, name, arg.tag]
	root.get_texture().get_image().save_png(file)
	print(file, "  draws ", RenderingServer.get_rendering_info(RenderingServer.RENDERING_INFO_TOTAL_DRAW_CALLS_IN_FRAME),
		"  triangles ", RenderingServer.get_rendering_info(RenderingServer.RENDERING_INFO_TOTAL_PRIMITIVES_IN_FRAME))
	if _cost:
		_cost.place = func() -> String: return name
		await _cost.run()
	stage.free()


func cam_far(s: Dictionary) -> float:
	var c: PackedFloat64Array = arg.cam.split_floats(",")
	return Vector3(c[0], c[1], c[2]).length() if arg.cam != "" else (s.get("cam", Vector3.ZERO) as Vector3).length()


func _ship(stage: Node3D, s: Dictionary) -> void:
	var want: Dictionary = s.ship
	var ship := ShipModel.create(want.name)
	stage.add_child(ship)
	ship.rotation_degrees.y = want.yaw
	ship.position = want.at
	if want.get("gear", 0.0) > 0.0:
		ship.position.y -= ship.data.ground
	ship.set_group("gear", want.get("gear", 0.0))
	ship.apply_visible({"throttle": want.get("throttle", 0.0), "lift": 0.0, "skin_temp": 290.0, "gear": want.get("gear", 0.0)})
	ship.set_lights("nav", true)
	var fx := ShipVfx.new()
	ship.add_child(fx)
	fx.setup(ship)
	for i in 60:
		fx.update({"mode": 1, "throttle": want.get("throttle", 0.0), "air_density": 0.0, "height": 1e6}, 0.1)
	var eye := Transform3D.IDENTITY
	if s.has("seat"):
		eye = ship.data.eye(s.seat)
		cam.fov = 85.0
	elif s.has("room"):
		var r := ship.data.room(s.room)
		if r == null:
			push_error("no room " + s.room)
			return
		eye.origin = Vector3((r.min.x + r.max.x) * 0.5, r.min.y + 1.65, r.max.z - 0.4)
		eye = eye.looking_at(Vector3(eye.origin.x, r.min.y + 1.2, r.min.z))
		cam.fov = 85.0
	else:
		return
	ship.set_aboard(true)
	cam.global_transform = ship.global_transform * eye


## Waits, without drawing, until the ground round the camera is built.
func _settle(s: Dictionary) -> void:
	var at: Vector3 = s.at + cam.global_position
	world.position = cam.global_position
	RenderingServer.viewport_set_disable_3d(root.get_viewport_rid(), true)
	var quiet := 0
	while quiet < 3:
		world.set_view(s.frame, at.x, at.y, at.z, float(arg.time) if arg.time != "" else s.time)
		quiet = quiet + 1 if world.surroundings.unfinished == 0 else 0
		await process_frame
	RenderingServer.viewport_set_disable_3d(root.get_viewport_rid(), false)
