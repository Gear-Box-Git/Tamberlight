extends Node3D
## Saves captures of the world on its own: godot --path client res://world/lab/world_lab.tscn -- <folder> [names]

# Frame, camera x y z, look direction (heading from +X towards +Z, pitch), degrees, field of view, seconds.
const SHOTS := {
	"canyon": [7, -60.0, 45.0, -330.0, 101.0, -4.0, 60.0, 0.0],
	"canyon_floor": [7, -200.0, -225.0, -900.0, 92.0, 6.0, 65.0, 0.0],
	"rim": [7, 420.0, 260.0, -500.0, 118.0, -14.0, 60.0, 0.0],
	"north": [7, -160.0, 120.0, -600.0, 94.0, 6.0, 50.0, 0.0],
	"foot": [7, 1900.0, 192.5, 1500.0, 60.0, 0.0, 65.0, 0.0],
	"descent": [7, -9000.0, 9000.0, -14000.0, 60.0, -18.0, 65.0, 0.0],
	"high": [7, 0.0, 60000.0, -60000.0, 90.0, -25.0, 65.0, 0.0],
	"orbit": [7, -150000.0, 420000.0, -200000.0, 55.0, -62.0, 60.0, 0.0],
	"sunset": [7, -60.0, 45.0, -330.0, 40.0, 5.0, 65.0, 2900.0],
	"night": [7, -60.0, 45.0, -330.0, 90.0, 8.0, 65.0, 5000.0],
	"corrin": [5, 900.0, 300.0, 900.0, -65.0, -10.0, 65.0, 0.0],
}

@onready var _world: World = $World
@onready var _camera: Camera3D = $Camera


func _ready() -> void:
	var args := OS.get_cmdline_user_args()
	var folder := args[0] if args.size() > 0 else "user://"
	for shot: String in SHOTS:
		if args.size() < 2 or shot in args.slice(1):
			await _take(shot, SHOTS[shot], folder)
	get_tree().quit()


func _take(shot: String, s: Array, folder: String) -> void:
	var a := deg_to_rad(s[4])
	var b := deg_to_rad(s[5])
	_camera.look_at_from_position(Vector3(7, 3, 5), Vector3(7, 3, 5) + Vector3(cos(a) * cos(b), sin(b), sin(a) * cos(b)))
	_camera.fov = s[6]
	_world.position = _camera.position
	# Load with drawing off, because software rendering is slow.
	RenderingServer.viewport_set_disable_3d(get_viewport().get_viewport_rid(), true)
	var quiet := 0
	while quiet < 3:
		_world.set_view(s[0], s[1], s[2], s[3], s[7])
		quiet = quiet + 1 if _world.surroundings.unfinished == 0 else 0
		await get_tree().process_frame
	RenderingServer.viewport_set_disable_3d(get_viewport().get_viewport_rid(), false)
	for i in 3:
		await get_tree().process_frame
	await RenderingServer.frame_post_draw
	get_viewport().get_texture().get_image().save_png(folder.path_join(shot + ".png"))
	print(shot, " altitude ", _world.surroundings.get("altitude", -1), " draws ", RenderingServer.get_rendering_info(RenderingServer.RENDERING_INFO_TOTAL_DRAW_CALLS_IN_FRAME), " triangles ", RenderingServer.get_rendering_info(RenderingServer.RENDERING_INFO_TOTAL_PRIMITIVES_IN_FRAME))
