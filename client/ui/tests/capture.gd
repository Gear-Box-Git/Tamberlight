extends SceneTree
## Draws one interface scene to a picture, with demo data.
## xvfb-run -a godot --path client --resolution 1440x810 -s res://ui/tests/capture.gd -- SCENE OUT.png [text_scale]
## SCENE is the name of any `static func NAME(root: Window)` in ui/tests/scenes_*.gd.

func _initialize() -> void:
	_run.call_deferred()


func _run() -> void:
	UiSettings.shared().path = "user://test_settings.cfg"
	UiBindings.shared().path = "user://test_settings.cfg"
	UiSettings.shared().reset()
	var a := OS.get_cmdline_user_args()
	if a.size() > 2:
		UiSettings.shared().set_value("text_scale", float(a[2]))
	root.content_scale_size = Vector2i(UiStyle.REF)
	root.content_scale_mode = Window.CONTENT_SCALE_MODE_CANVAS_ITEMS
	root.content_scale_aspect = Window.CONTENT_SCALE_ASPECT_EXPAND
	var back := ColorRect.new()
	back.color = Color("5b5148")
	back.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	root.add_child(back)
	var found := false
	for f in DirAccess.get_files_at("res://ui/tests"):
		if f.begins_with("scenes_") and f.ends_with(".gd"):
			var s: GDScript = load("res://ui/tests/" + f)
			for m in s.get_script_method_list():
				if m["name"] == a[0]:
					s.call(a[0], root)
					found = true
	if not found:
		printerr("ERROR: no scene called %s" % a[0])
	for i in 8:
		await process_frame
	await RenderingServer.frame_post_draw
	root.get_texture().get_image().save_png(a[1])
	quit()
