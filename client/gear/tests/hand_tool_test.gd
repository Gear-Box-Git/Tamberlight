## godot --headless --path client -s res://gear/tests/hand_tool_test.gd
## Each head must end up on the working line, whichever way the drum was turned, and the drum goes the short way
## round, also past the end of the row and when another head is chosen while it is still turning.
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
	failed += await _short_way(tool)
	print("hand tool: %d of 6 heads wrong" % failed)
	quit(1 if failed else 0)


func _short_way(tool: HandTool) -> int:
	var failed := 0
	# Wait this long after each choice, and then it may have turned this many heads at most, with a little swing past.
	for c: Array in [[&"Med", 0.5, 3.4], [&"Beam", 0.5, 1.4], [&"Med", 0.5, 1.4], [&"Patch", 0.5, 2.4], [&"Med", 0.12, 2.4], [&"Beam", 0.5, 3.4]]:
		tool.select(c[0])
		var turned := 0.0
		var was := tool._drum.basis
		var left: float = c[1]
		while left > 0.0:
			await process_frame
			left -= root.get_process_delta_time()
			turned += was.get_rotation_quaternion().angle_to(tool._drum.basis.get_rotation_quaternion())
			was = tool._drum.basis
		if turned / (TAU / 6) > c[2]:
			failed += 1
			printerr("FAIL the drum turned %.1f heads to get to %s" % [turned / (TAU / 6), c[0]])
	return failed
