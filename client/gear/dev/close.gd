## Development only: one bone of one person in a mix of armour, close up from six sides, for each pose.
## xvfb-run -a godot --path client -s res://gear/dev/close.gd -- out.png body mix bone metres pose [pose ...]
## A mix is written as for mixes.gd. LOAD=1 in the environment fills the chest plate's loops as well.
extends "res://gear/dev/mixes.gd"

const SIDE := Vector2i(360, 400)
const LOOPS := ["mag:ostrell_p9", "mag:dray_courier", "ostrell_frag", "mag:volt_spark", "dressing", "dray_smoke", "mag:reef_tide", "mag:ostrell_p9"]


func _initialize() -> void:
	await process_frame
	var args := OS.get_cmdline_user_args()
	var poses := args.slice(5)
	var sheet := Image.create(SIDE.x * 6, SIDE.y * poses.size(), false, Image.FORMAT_RGB8)
	var studio = SHOT.new()
	var view: SubViewport = studio.call("_studio_in", SIDE, root)
	var camera := view.get_node("Camera") as Camera3D
	camera.fov = 20
	view.render_target_update_mode = SubViewport.UPDATE_DISABLED
	for row in poses.size():
		var rig := await _posed(view, args[1], poses[row], args[2])
		var skeleton := rig.get_skeleton()
		if OS.has_environment("LOAD"):
			var w := args[2].split("+")[1].split("_")
			var loops := range(ChestLoad.PLACES[w[1]]).map(func(n: int) -> String: return LOOPS[n % LOOPS.size()])
			for h in skeleton.find_children("chest_chest*", "", true, false):
				h.get_child(0).add_child(ChestLoad.make(w[0], w[1], loops))
		var at := skeleton.global_transform * _origin(skeleton, args[3])
		for i in 6:
			# From in front, then round to the person's right and behind.
			var from := Vector3(0, 0.15, -1).normalized().rotated(Vector3.UP, deg_to_rad(-60.0 * i - 10.0)) * (float(args[4]) / 0.35)
			camera.look_at_from_position(at + from, at)
			view.render_target_update_mode = SubViewport.UPDATE_ONCE
			await RenderingServer.frame_post_draw
			var image := view.get_texture().get_image()
			image.convert(Image.FORMAT_RGB8)
			sheet.blit_rect(image, Rect2i(Vector2i.ZERO, SIDE), Vector2i(i, row) * SIDE)
		rig.free()
	sheet.save_png(args[0])
	quit()
