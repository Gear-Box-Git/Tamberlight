extends SceneTree
## What a base costs to draw, for the budgets in docs/PERFORMANCE.md: draws, triangles and lamps, with shadows, from a
## few places round the largest base anyone may build and a middling one.
##
##   godot --path client -s res://bases/tests/cost.gd

const KINDS: Array[String] = ["living", "store", "workshop", "greenhouse", "rover_bay", "tent", "wind_tower", "sun_field", "generator", "water_works", "drill", "watch_mast", "gun_post", "shield", "landing_pad"]


func _initialize() -> void:
	_run.call_deferred()


## As many of each as the rules allow, up to `most`, packed as close as they go in `across` by `across` cells.
static func pack(most: int, across: int) -> Array:
	var out := []
	var taken := {}
	BaseModel.load_spec()
	for key in KINDS:
		var f := BaseModel.footprint(key, 0)
		for n in mini(BaseBook.all().modules[key].most, most):
			var at := _free(taken, f, across)
			if at.x < 0:
				break
			for x in f.x:
				for z in f.y:
					taken[at + Vector2i(x, z)] = true
			out.append({"id": out.size() + 1, "key": key, "cell": at, "turn": 0, "level": BaseBook.all().modules[key].levels.size(), "running": true, "on": true, "health": 1.0})
	return out


static func _free(taken: Dictionary, f: Vector2i, across: int) -> Vector2i:
	for z in across - f.y + 1:
		for x in across - f.x + 1:
			var clear := true
			for i in f.x * f.y:
				clear = clear and not taken.has(Vector2i(x + i % f.x, z + i / f.x))
			if clear:
				return Vector2i(x, z)
	return Vector2i(-1, -1)


func _run() -> void:
	var world := Node3D.new()
	root.add_child(world)
	var sun := DirectionalLight3D.new()
	sun.shadow_enabled = true
	sun.rotation_degrees = Vector3(-50, 30, 0)
	sun.directional_shadow_max_distance = 200.0
	world.add_child(sun)
	var cam := Camera3D.new()
	cam.fov = 75.0
	cam.far = 4000.0
	world.add_child(cam)
	cam.current = true
	for t: Array in [["middling", 2, 16], ["largest", 99, 32]]:
		var modules := pack(t[1], t[2])
		var b := BaseModel.new()
		b.ground = func(_x: float, _z: float) -> float: return 1.5
		var from := Time.get_ticks_usec()
		b.build(modules)
		var took := (Time.get_ticks_usec() - from) / 1000.0
		world.add_child(b)
		print("%s: %d modules, built in %.0f ms, %d kinds of piece, %d lamps" % [t[0], modules.size(), took, b.laid.size(), b.find_children("*", "OmniLight3D", true, false).size()])
		var hall := BaseModel.where(modules[0]).origin
		for v: Array in [["gate", Vector3(-40, 1.0, -95), Vector3(20, 3, 20)], ["above", Vector3(-70, 60, -70), Vector3(30, 0, 30)], ["inside", hall + Vector3(0, 1.6, -5), hall + Vector3(0, 1.6, 5)], ["among", hall + Vector3(5, 0.2, -11), hall + Vector3(30, 3, 12)]]:
			cam.look_at_from_position(v[1], v[2])
			for i in 6:
				await process_frame
			var lit := 0
			for l: OmniLight3D in b.find_children("*", "OmniLight3D", true, false):
				if l.global_position.distance_to(cam.position) < l.distance_fade_begin + l.distance_fade_length and (l.global_position - cam.position).dot(-cam.basis.z) > -l.omni_range:
					lit += 1
			var seen := RenderingServer.VIEWPORT_RENDER_INFO_TYPE_VISIBLE
			var dark := RenderingServer.VIEWPORT_RENDER_INFO_TYPE_SHADOW
			var info := func(kind: int, what: int) -> int: return RenderingServer.viewport_get_render_info(root.get_viewport_rid(), kind, what)
			var draws := RenderingServer.VIEWPORT_RENDER_INFO_DRAW_CALLS_IN_FRAME
			var tris := RenderingServer.VIEWPORT_RENDER_INFO_PRIMITIVES_IN_FRAME
			print("  %-7s %4d draws, %4d for shadows; %7d triangles, %7d for shadows; %d lamps" % [v[0], info.call(seen, draws), info.call(dark, draws), info.call(seen, tris), info.call(dark, tris), lit])
		b.queue_free()
		await process_frame
	quit()
