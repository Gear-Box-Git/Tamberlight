extends Node3D
## Stills of the caves: godot --path client res://world/lab/cave_lab.tscn -- <folder> [names]

# Cave, eye in the cave's frame, look direction (degrees from +X towards +Z, pitch), field of view, lamp, seconds.
const SHOTS := {
	"sandstone": [0, Vector3(-32, 2.3, 13.5), -8.0, 4.0, 70.0, true, 0.0],
	"ice": [1, Vector3(-24.0, -3.0, 4.0), -8.0, 14.0, 72.0, true, 0.0],
	"flooded": [2, Vector3(-30.0, -3.6, -33.5), -28.0, -6.0, 70.0, true, 0.0],
	"under_water": [2, Vector3(-9.0, -9.0, -41.5), -5.0, 0.0, 72.0, true, 0.0],
	"lava": [3, Vector3(-52.0, 1.9, -55.0), -52.0, 3.0, 70.0, true, 0.0],
	"lava_mouth": [3, Vector3(-63.0, 1.9, -22.0), 96.0, 4.0, 72.0, true, 0.0],
	"sandstone_close": [0, Vector3(25.0, 0.0, -1.5), -90.0, 0.0, 65.0, true, 0.0],
	"ice_floor": [1, Vector3(11.0, -4.2, -8.0), 20.0, -35.0, 65.0, true, 0.0],
	"sandstone_hover": [0, Vector3(130.0, 30.0, -24.0), 165.0, -22.0, 65.0, false, 0.0],
	"sandstone_arrive": [0, Vector3(370.0, 110.0, -88.0), 165.0, -17.0, 65.0, false, 0.0],
	"sandstone_outside": [0, Vector3(74.0, 1.5, -9.0), 165.0, 4.0, 65.0, false, 0.0],
	"ice_outside": [1, Vector3(-78.0, -1.0, 6.0), -18.0, 10.0, 65.0, false, 0.0],
	"flooded_outside": [2, Vector3(-48.0, 2.0, 24.0), -110.0, 0.0, 65.0, false, 0.0],
	"lava_outside": [3, Vector3(-52.0, 3.5, 28.0), -115.0, 5.0, 65.0, false, 0.0],
}

@onready var _world: World = $World
@onready var _caves: CaveView = $Caves
@onready var _camera: Camera3D = $Camera


func _ready() -> void:
	var args := OS.get_cmdline_user_args()
	var folder := args[0] if args.size() > 0 else "user://"
	_caves.open(_world)
	for shot: String in SHOTS:
		if args.size() < 2 or shot in args.slice(1):
			await _take(shot, SHOTS[shot], folder)
	get_tree().quit()


func _take(shot: String, s: Array, folder: String) -> void:
	while _caves.place(0, Vector3.ZERO).is_empty():
		_caves.set_view(2, 0.0, 0.0, 0.0, s[6])
		await get_tree().process_frame
	var at := _caves.place(s[0], s[1])
	_camera.position = Vector3(7, 3, 5)
	_world.position = _camera.position
	_caves.position = _camera.position
	_camera.fov = s[4]
	$Camera/Lamp.visible = s[5]
	# Mid-morning at the cave, whatever the place.
	var seconds: float = _morning(at) + s[6]
	RenderingServer.viewport_set_disable_3d(get_viewport().get_viewport_rid(), true)
	var quiet := 0
	while quiet < 3:
		_world.set_view(int(at[3]), at[0], at[1], at[2], seconds)
		_caves.set_view(int(at[3]), at[0], at[1], at[2], seconds)
		quiet = quiet + 1 if _world.surroundings.unfinished == 0 and _caves.surroundings.unfinished == 0 else 0
		await get_tree().process_frame
	var axes := _caves.holder(s[0]).global_basis
	var look := Vector3(cos(deg_to_rad(s[2])) * cos(deg_to_rad(s[3])), sin(deg_to_rad(s[3])), sin(deg_to_rad(s[2])) * cos(deg_to_rad(s[3])))
	_camera.look_at(_camera.position + axes * look, axes.y)
	RenderingServer.viewport_set_disable_3d(get_viewport().get_viewport_rid(), false)
	# The sky needs a few frames to light a new moon.
	for i in 12:
		await get_tree().process_frame
	await RenderingServer.frame_post_draw
	get_viewport().get_texture().get_image().save_png(folder.path_join(shot + ".png"))
	var count := RenderingServer.get_rendering_info.bind(RenderingServer.RENDERING_INFO_TOTAL_PRIMITIVES_IN_FRAME)
	var all: int = count.call()
	# Once more with the cave alone and no shadow passes.
	$World/Ground.visible = false
	for lamp: Light3D in [$World/Sun, $Camera/Lamp]:
		lamp.shadow_enabled = false
	await get_tree().process_frame
	await RenderingServer.frame_post_draw
	print(shot, " ", _caves.surroundings, " altitude triangles: ", all, " with ground and shadow passes, ", count.call(), " of cave in view")
	$World/Ground.visible = true
	for lamp: Light3D in [$World/Sun, $Camera/Lamp]:
		lamp.shadow_enabled = true


## Seconds until the sun is well up over a place.
func _morning(at: Array) -> float:
	var up := Vector3(at[0], at[1], at[2]).normalized()
	var best := 0.0
	var close := 9.0
	for k in 200:
		var t := k * 45.0
		var sun: Vector3 = $World/Ground.place_of(0, int(at[3]), at[0], at[1], at[2], t).origin.normalized()
		var off := absf(sun.dot(up) - 0.62)
		if off < close:
			close = off
			best = t
	return best
