extends SceneTree
## Pictures of every screen on every page, for somebody to look through: plain, with nothing known, with the longest
## facts at the largest text, and with a controller whose buttons (and keys that) have been changed.
## ALBUM=/tmp/album xvfb-run -a godot --path client --rendering-method gl_compatibility --rendering-driver opengl3 \
##   --resolution 1440x810 -s res://ui/tests/album.gd -- [test_menus_everywhere ...]
## The screens and their pages are those of test_everywhere.gd, so a page added there is in the album too.

func _initialize() -> void:
	_run.call_deferred()


func _run() -> void:
	UiSettings.shared().path = "user://test_settings.cfg"
	UiBindings.shared().path = "user://test_settings.cfg"
	UiSettings.shared().reset()
	root.content_scale_size = Vector2i(UiStyle.REF)
	root.content_scale_mode = Window.CONTENT_SCALE_MODE_CANVAS_ITEMS
	root.content_scale_aspect = Window.CONTENT_SCALE_ASPECT_EXPAND
	var back := ColorRect.new()
	back.color = Color("5b5148")
	back.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	root.add_child(back)
	var only := OS.get_cmdline_user_args()
	var a: UiTest = (load("res://ui/tests/album_pages.gd") as GDScript).new() # late, once the Game node is known
	a.tree = self
	for m in (a.get_script() as GDScript).get_script_method_list():
		if str(m["name"]).begins_with("test_") and (only.is_empty() or m["name"] in only):
			await a.call(m["name"])
	quit()
