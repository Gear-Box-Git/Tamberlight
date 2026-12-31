extends SceneTree
## Plays the interface against the real Game node, from title to flying and back.
## godot --headless --path client -s res://ui/tests/live.gd [-- OUT.png]
## Needs the built client library. run.gd does not include it.

func _initialize() -> void:
	_run.call_deferred()


func _run() -> void:
	UiSettings.shared().path = "user://test_settings.cfg"
	UiBindings.shared().path = "user://test_settings.cfg"
	var game := root.get_node("Game")
	var ui: UiRoot = load("res://ui/ui_root.tscn").instantiate()
	root.add_child(ui)
	await _wait(0.3)
	var ok := _say(ui.screen_name == "title", "title screen first")
	ui.open("servers")
	ui.screen.join.emit("example.org", "Sam")
	await _wait(0.2)
	ok = _say(ui.screen_name == "servers" and ui.screen.status.text != "" and not ui.screen.busy, "refused join: " + ui.screen.status.text) and ok
	ui.close()
	ui.screen.play_here.emit("Sam")
	await _wait(1.5)
	ok = _say(ui.screen_name == "" and ui.hud.visible, "in the game, HUD up, context " + ui.state.context) and ok
	ok = _say(not ui.state.ship.is_empty(), "ship: %s" % ui.state.ship) and ok
	var out := OS.get_cmdline_user_args()
	if not out.is_empty():
		await RenderingServer.frame_post_draw
		root.get_texture().get_image().save_png(out[0])
	ui.open("pause")
	ui.screen.leave_game.emit()
	await _wait(0.3)
	ok = _say(ui.screen_name == "title" and not ui.screen.status.text.contains("lost"), "left cleanly") and ok
	ok = _say(not game.local_state().get("connected", false), "game stopped") and ok
	quit(0 if ok else 1)


func _wait(s: float) -> void:
	await create_timer(s).timeout


func _say(good: bool, what: String) -> bool:
	print("ok    " if good else "FAIL  ", what)
	return good
