extends Node3D
## Saves captures of the belt: godot --path client res://world/lab/belt_lab.tscn -- <folder> [names]

# Kind of place, then its numbers. "rock": the nearest rock to the station of a radius in a range,
# seen from so many radii above its surface, `side` degrees round from full sunlight, looking `off`
# degrees past its middle. "station": metres from the station along belt axes, looking at a
# body or, with -1, at the station.
const SHOTS := {
	"giant": {"rock": [900.0, 2000.0], "above": 1.6, "side": 65.0, "off": 12.0},
	"skim": {"rock": [900.0, 2000.0], "above": 0.05, "side": 50.0, "off": 72.0, "stand": true},
	"eyes": {"rock": [150.0, 400.0], "above": 0.012, "side": 45.0, "off": 68.0, "stand": true},
	"mid": {"rock": [150.0, 400.0], "above": 1.8, "side": 80.0, "off": 14.0},
	"small": {"rock": [12.0, 25.0], "above": 3.0, "side": 60.0, "off": 10.0},
	"field": {"station": [0.0, 4000.0, 30000.0], "look": 1},
	"above": {"station": [0.0, 900000.0, 2500000.0], "look": 1},
	"outside": {"station": [-9000000.0, 2500000.0, 6000000.0], "look": -1},
	"corrin": {"body": 5, "at": [900.0, 300.0, 900.0], "turn": 75.0},
}

@onready var _world: World = $World
@onready var _belt: BeltView = $Belt
@onready var _camera: Camera3D = $Camera


func _ready() -> void:
	var args := OS.get_cmdline_user_args()
	var folder := args[0] if args.size() > 0 else "user://"
	for shot: String in SHOTS:
		if args.size() < 2 or shot in args.slice(1):
			await _take(shot, SHOTS[shot], folder)
	get_tree().quit()


func _take(shot: String, s: Dictionary, folder: String) -> void:
	var rocks: Node3D = $Belt/Rocks
	var home: Array = rocks.station()
	var frame := -1
	var at := home
	var look := Vector3.FORWARD
	var up := Vector3.UP
	if s.has("rock"):
		var best := {}
		for r: Dictionary in rocks.rocks(home[0], home[1], home[2], 40.0 * s.rock[0] + 16000.0, s.rock[0]):
			if r.radius < s.rock[1] and (best.is_empty() or _apart(r.at, home) < _apart(best.at, home)):
				best = r
		var sun := -Vector3(best.at[0], best.at[1], best.at[2]).normalized()
		var side := sun.cross(Vector3.UP).normalized()
		var out := sun.rotated(Vector3.UP, deg_to_rad(s.side)).rotated(side, 0.25).normalized()
		var surface: float = rocks.rock_surface(best.id, best.at[0] + out.x * 1e4, best.at[1] + out.y * 1e4, best.at[2] + out.z * 1e4, 0.0)
		var r: float = surface + best.radius * s.above
		at = [best.at[0] + out.x * r, best.at[1] + out.y * r, best.at[2] + out.z * r]
		look = (-out).rotated(Vector3.UP, deg_to_rad(s.off))
		if s.has("stand"):
			up = out
		print(shot, " rock ", best.id, " radius ", best.radius, " grade ", best.grade)
	elif s.has("station"):
		at = rocks.near_station(s.station[0], s.station[1], s.station[2])
		look = Vector3(home[0] - at[0], home[1] - at[1], home[2] - at[2]).normalized()
		if s.look >= 0:
			look = $World/Ground.place_of(s.look, -1, at[0], at[1], at[2], 0.0).origin.normalized()
	else:
		frame = s.body
		at = s.at
		var there: Array = rocks.convert(-1, home[0], home[1], home[2], frame, 0.0)
		look = Vector3(there[0] - at[0], there[1] - at[1], there[2] - at[2]).normalized().rotated(Vector3.UP, deg_to_rad(s.turn))
	var eye := Vector3(7, 3, 5)
	_camera.look_at_from_position(eye, eye + look, up)
	_camera.fov = 60.0
	_world.position = eye
	_belt.position = eye
	# Load with drawing off, because software rendering is slow.
	RenderingServer.viewport_set_disable_3d(get_viewport().get_viewport_rid(), true)
	var quiet := 0
	while quiet < 4:
		_world.set_view(frame, at[0], at[1], at[2], 0.0)
		_belt.set_view(frame, at[0], at[1], at[2], 0.0)
		quiet = quiet + 1 if _belt.surroundings.unfinished + _world.surroundings.unfinished == 0 else 0
		await get_tree().process_frame
	RenderingServer.viewport_set_disable_3d(get_viewport().get_viewport_rid(), false)
	for i in 3:
		await get_tree().process_frame
	await RenderingServer.frame_post_draw
	get_viewport().get_texture().get_image().save_png(folder.path_join(shot + ".png"))
	print(shot, " danger ", _belt.surroundings.danger, " draws ", RenderingServer.get_rendering_info(RenderingServer.RENDERING_INFO_TOTAL_DRAW_CALLS_IN_FRAME), " triangles ", RenderingServer.get_rendering_info(RenderingServer.RENDERING_INFO_TOTAL_PRIMITIVES_IN_FRAME),
		" of which the camera sees ", RenderingServer.viewport_get_render_info(get_viewport().get_viewport_rid(), RenderingServer.VIEWPORT_RENDER_INFO_TYPE_VISIBLE, RenderingServer.VIEWPORT_RENDER_INFO_PRIMITIVES_IN_FRAME))


func _apart(a: Array, b: Array) -> float:
	return Vector3(a[0] - b[0], a[1] - b[1], a[2] - b[2]).length()
