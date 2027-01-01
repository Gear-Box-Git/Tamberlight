extends SceneTree
## Shows what the reflections aboard a ship cost while she flies: triangles drawn in each frame, at rest and then moving.
##   godot --path client --resolution 320x180 -s res://look/lab/probe_costs.gd -- ship=tern level=high
## Godot takes a probe's picture again whenever it has moved, all six sides in one frame. So peaks while moving are bad.

func _initialize() -> void:
	var arg := {"ship": "tern", "level": "high"}
	for a in OS.get_cmdline_user_args():
		arg[a.get_slice("=", 0)] = a.get_slice("=", 1)
	UiSettings.shared().set_value("graphics", arg.level)
	var ship := ShipModel.create(arg.ship)
	root.add_child(ship)
	var seat: Vector3 = ship.data.seat("pilot").pos + Vector3(0, 1.2, 0)
	var cam := Camera3D.new()
	ship.add_child(cam)
	cam.position = seat
	ship.set_aboard(true)
	for i in 90:
		await process_frame
	for moving: bool in [false, true]:
		var all := []
		var times := []
		for i in 30:
			if moving:
				ship.position.z -= 1.0
			await process_frame
			var from := Time.get_ticks_usec()
			await RenderingServer.frame_post_draw
			all.append(RenderingServer.get_rendering_info(RenderingServer.RENDERING_INFO_TOTAL_PRIMITIVES_IN_FRAME))
			times.append((Time.get_ticks_usec() - from) / 1000)
		print("moving " if moving else "at rest", "  least %d  most %d  " % [all.min(), all.max()], times)
	quit()
