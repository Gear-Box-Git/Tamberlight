extends Node3D
## Measures how much landing dust and entry glow hide at each quality, by drawing them.
## The same view is drawn over black and over grey: whatever differs is what still shows through.
## xvfb-run -a godot --path client --fixed-fps 12 --resolution 320x180 res://vfx/lab/cover.tscn
## Without --fixed-fps the clouds have another age on every computer. Fails if low or ultra lets clearly more through than high. Needs a renderer, so CI does not run it.

const VIEWS := {
	"landing, from the side": [{"lift": 0.7, "air_density": 0.9, "height": 7.0}, Vector3(48, 0, 44), Vector3(0, 1, 0)],
	"landing, standing in it": [{"lift": 0.7, "air_density": 0.9, "height": 7.0}, Vector3(24, -5.3, 18), Vector3(0, -3, 0)],
	"hovering at 20 m": [{"lift": 0.7, "air_density": 0.9, "height": 20.0}, Vector3(48, -8, 44), Vector3(0, -17, 0)],
	"entry, from the front": [{"skin_temp": 1900.0, "air_density": 0.01, "speed": 2500.0, "velocity": Vector3(0, -600, -2400)}, Vector3(30, 5, -45), Vector3(0, 0, 0)],
}
const GREY := 0.5
const SHOTS := 8
const MOST_DIFFERENCE := 0.05

var _env := Environment.new()
var _patch: Array[int] = []
var _floor := MeshInstance3D.new()


func _ready() -> void:
	_env.background_mode = Environment.BG_COLOR
	_env.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR
	_env.ambient_light_energy = 0.2
	var world := WorldEnvironment.new()
	world.environment = _env
	add_child(world)
	var eye := Camera3D.new()
	add_child(eye)
	var ship := ShipVfx.new()
	add_child(ship)
	var bare := Node3D.new()
	ship.add_child(bare)
	ship.setup(bare)
	# Dust only lies where there is ground, so there is some, in the colour of whatever is behind it.
	_floor.mesh = PlaneMesh.new()
	_floor.mesh.size = Vector2(4000, 4000)
	_floor.material_override = StandardMaterial3D.new()
	_floor.material_override.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	add_child(_floor)
	var good := true
	for view: String in VIEWS:
		var seen: Dictionary[int, Vector3] = {}
		_floor.visible = VIEWS[view][0].has("height")
		_floor.position.y = -float(VIEWS[view][0].get("height", 0.0))
		for level: int in [2, 0, 1, 3]:
			ship.quality = level
			ship.update({}, 0.0)
			eye.look_at_from_position(VIEWS[view][1], VIEWS[view][2])
			seen[level] = await _measure(ship, VIEWS[view][0])
			print("%-26s quality %d: shows through %.3f, share easily seen through %.3f, own light %.3f" % [view, level, seen[level].x, seen[level].y, seen[level].z])
		if _patch.is_empty():
			print("nothing was drawn")
			good = false
		for level in [0, 1, 3]:
			for k in 3:
				# Hiding a little more is fine for low. Showing more is not.
				var more: float = seen[level][k] - seen[2][k]
				good = good and more < MOST_DIFFERENCE and more > -2.5 * MOST_DIFFERENCE
	print("COVER OK" if good else "COVER DIFFERS")
	get_tree().quit(0 if good else 1)


func _measure(ship: ShipVfx, state: Dictionary) -> Vector3:
	for i in 60: # let the cloud fill
		ship.update(state, 1.0 / 12.0)
		await get_tree().process_frame
	var through := PackedFloat32Array()
	var light := 0.0
	for shot in SHOTS:
		var both: Array[Image] = []
		for back in [0.0, GREY]:
			_env.background_color = Color(back, back, back).linear_to_srgb()
			_floor.material_override.albedo_color = _env.background_color
			get_tree().paused = true
			await RenderingServer.frame_post_draw
			await RenderingServer.frame_post_draw
			both.append(get_viewport().get_texture().get_image())
			get_tree().paused = false
		for y in range(0, both[0].get_height(), 2):
			for x in range(0, both[0].get_width(), 2):
				var dark := both[0].get_pixel(x, y).srgb_to_linear()
				var pale := both[1].get_pixel(x, y).srgb_to_linear()
				through.append((pale.g - dark.g) / GREY)
				light += dark.g
		for i in 8:
			ship.update(state, 1.0 / 12.0)
			await get_tree().process_frame
	# Judge every quality over the same patch of view: where high quality hides anything on average.
	var size := through.size() / SHOTS
	if ship.quality == 2:
		_patch.clear()
		for i in size:
			var sum := 0.0
			for shot in SHOTS:
				sum += through[shot * size + i]
			if sum / SHOTS < 0.93:
				_patch.append(i)
	var mean := 0.0
	var clear := 0.0
	for shot in SHOTS:
		for i in _patch:
			mean += through[shot * size + i]
			clear += float(through[shot * size + i] > 0.7)
	var n := maxf(_patch.size() * SHOTS, 1.0)
	return Vector3(mean / n, clear / n, light / through.size())
