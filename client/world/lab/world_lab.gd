extends Node3D
## Saves captures of the world on its own: godot --path client res://world/lab/world_lab.tscn -- <folder> [names]

# Frame, camera x y z, look direction (heading from +X towards +Z, pitch), degrees, field of view, seconds.
const SHOTS := {
	"canyon": [7, -60.0, 45.0, -330.0, 101.0, -4.0, 60.0, 0.0],
	"canyon_floor": [7, -200.0, -225.0, -900.0, 92.0, 6.0, 65.0, 0.0],
	"rim": [7, 420.0, 330.0, -500.0, 118.0, -14.0, 60.0, 0.0],
	"north": [7, -160.0, 120.0, -600.0, 94.0, 6.0, 50.0, 0.0],
	"foot": [2, 40.0, 20.0, 1.7, 120.0, -12.0, 65.0, 0.0],
	"salt": [2, 10.0, 40.0, 10000.0, 0.0, -20.0, 65.0, 0.0],
	"descent": [7, -9000.0, 9000.0, -14000.0, 60.0, -18.0, 65.0, 0.0],
	"high": [7, 0.0, 60000.0, -60000.0, 90.0, -25.0, 65.0, 0.0],
	"orbit": [7, -150000.0, 420000.0, -200000.0, 55.0, -62.0, 60.0, 0.0],
	"sunset": [7, -60.0, 45.0, -330.0, 40.0, 5.0, 65.0, 2900.0],
	"night": [7, -60.0, 45.0, -330.0, 90.0, 8.0, 65.0, 5000.0],
	# Other moons: latitude, degrees west of noon, height above ground, compass heading, pitch, view, seconds.
	"sill": [3, 20.0, 55.0, 12.0, 30.0, -2.0, 65.0, 0.0],
	"sill_high": [3, 14.0, 40.0, 9000.0, 330.0, -25.0, 60.0, 0.0],
	"hale": [4, 20.0, 60.0, 25.0, 30.0, -4.0, 65.0, 0.0],
	"hale_high": [4, 14.0, 50.0, 8000.0, 330.0, -28.0, 60.0, 0.0],
	# Site 21 is the Harrow pithead: its level yard and pit, with nothing built on it. Needs --sites.
	"pit": [21, 75.0, 45.0, 95.0, -128.0, -24.0, 65.0, 3300.0],
	"corrin": [5, 900.0, 300.0, 900.0, -65.0, -10.0, 65.0, 0.0],
}

@onready var _world: World = $World
@onready var _camera: Camera3D = $Camera


func _ready() -> void:
	var args := OS.get_cmdline_user_args()
	for a in args:
		if a.begins_with("--quality="):
			_world.set_quality(int(a[-1]), int(a[-1]))
		elif a == "--fine":  # no coarser ground, to compare with
			get_viewport().mesh_lod_threshold = 0.0
		elif a == "--look":  # with the game's grade, glow and fog
			UiSettings.shared().set_value("graphics", "ultra")
			var look := Look.new()
			look.world = _world
			add_child(look)
		elif a == "--sites":
			$World/Ground.open_sites()
	var folder := args[0] if args.size() > 0 else "user://"
	# Any other view: NAME=frame,x,y,z,heading,pitch,view,seconds, the same numbers as in SHOTS.
	var asked := Array(args).slice(1).filter(func(a: String) -> bool: return a.contains("=") and not a.begins_with("--"))
	for a: String in asked:
		var s: Array = Array(a.get_slice("=", 1).split_floats(","))
		s[0] = int(s[0])
		await _take(a.get_slice("=", 0), s, folder)
	for shot: String in SHOTS:
		if args.size() < 2 or shot in args.slice(1):
			await _take(shot, SHOTS[shot], folder)
	get_tree().quit()


func _take(shot: String, s: Array, folder: String) -> void:
	var a := deg_to_rad(s[4])
	var b := deg_to_rad(s[5])
	var eye := Vector3(7, 3, 5)
	var place := [s[1], s[2], s[3]]
	if s[0] in [2, 3, 4]:
		var ground := $World/Ground
		var noon: Vector3 = ground.place_of(0, s[0], 0.0, 0.0, 0.0, s[7]).origin
		var lat := deg_to_rad(s[1])
		var lon := atan2(-noon.z, noon.x) - deg_to_rad(s[2])
		var up := Vector3(cos(lat) * cos(lon), sin(lat), -cos(lat) * sin(lon))
		var r: float = {2: 200000.0, 3: 125000.0, 4: 90000.0}[s[0]] + s[3]
		r += ground.ground_height(s[0], up.x * r, up.y * r, up.z * r)
		place = [up.x * r, up.y * r, up.z * r]
		var east := Vector3.UP.cross(up).normalized()
		var flat := up.cross(east) * cos(a) + east * sin(a)
		_camera.look_at_from_position(eye, eye + flat * cos(b) + up * sin(b), up)
	else:
		_camera.look_at_from_position(eye, eye + Vector3(cos(a) * cos(b), sin(b), sin(a) * cos(b)))
	_camera.fov = s[6]
	_world.position = _camera.position
	# Load with drawing off, because software rendering is slow.
	RenderingServer.viewport_set_disable_3d(get_viewport().get_viewport_rid(), true)
	var quiet := 0
	while quiet < 3:
		_world.set_view(s[0], place[0], place[1], place[2], s[7])
		quiet = quiet + 1 if _world.surroundings.unfinished == 0 else 0
		await get_tree().process_frame
	RenderingServer.viewport_set_disable_3d(get_viewport().get_viewport_rid(), false)
	# The light from the sky builds up over many frames, and at night there is little else.
	for i in 24 if shot.begins_with("night") else 3:
		await get_tree().process_frame
	await RenderingServer.frame_post_draw
	get_viewport().get_texture().get_image().save_png(folder.path_join(shot + ".png"))
	var v := get_viewport().get_viewport_rid()
	var count := func(kind: int, what: int) -> int: return RenderingServer.viewport_get_render_info(v, kind, what)
	print(shot, " altitude ", _world.surroundings.get("altitude", -1), " seen: draws ", count.call(0, 2), " triangles ", count.call(0, 1), " shadows: draws ", count.call(1, 2), " triangles ", count.call(1, 1))
