## godot --headless --path client -s res://gear/tests/hand_tool_test.gd
## Each head must end up on the working line, whichever way the drum was turned.
extends SceneTree


func _initialize() -> void:
	var tool := HandTool.new()
	root.add_child(tool)
	await process_frame
	var failed := 0
	for kind: StringName in [&"Patch", &"Med", &"Drill", &"Beam", &"Scan", &"Cutter"]:
		tool.select(kind)
		await create_timer(HandTool.SWAP_SECONDS + 0.1).timeout
		var tip := (tool.find_child("head_%d" % HandTool.HEADS.find(kind), true, false) as Node3D).global_position
		var off := Vector2(tip.x, tip.y).distance_to(Vector2(tool.nozzle().origin.x, tool.nozzle().origin.y))
		if off > 0.001:
			failed += 1
			printerr("FAIL %s is %.1f mm off the working line" % [kind, off * 1000])
	print("hand tool: %d of 6 heads wrong" % failed)
	quit(1 if failed else 0)
