extends SceneTree
## The whole game in a new test world: every row that can be started, a ship, a place on every moon
## and the time of day. Prints TEST MODE OK. build.py --smoke runs it.
##
##   XDG_DATA_HOME=$(mktemp -d) godot --headless --path client -s res://test/tests/live.gd
##
## With a screen, `-- --pictures=FOLDER` saves what the player sees in each place.

var ok := true
var ui: Node ## a UiRoot. Naming it here would load it before Godot knows the name Game.
var game: Node
var boot: Node
var refused: Array[String] = []
var pictures := ""


func _initialize() -> void:
	_run.call_deferred()


func _run() -> void:
	if DirAccess.dir_exists_absolute("user://test"):
		print("FAIL  Set XDG_DATA_HOME to an empty folder first. This one belongs to a real player.")
		quit(1)
		return
	for a in OS.get_cmdline_user_args():
		if a.begins_with("--pictures="):
			pictures = a.trim_prefix("--pictures=")
	# Frames nobody sees cost minutes without a graphics card.
	RenderingServer.render_loop_enabled = pictures == ""
	game = root.get_node("Game")
	boot = load("res://boot/boot.tscn").instantiate()
	root.add_child(boot)
	ui = boot.ui
	game.replied.connect(func(_seq: int, why: String) -> void:
		if why != "":
			refused.append(why))
	await _wait(0.5)
	ui.screen.test_here.emit("Tester", true)
	await _until(func() -> bool: return ui.state.connected and ui.state.testing, 30)
	say(ui.state.testing and ui.state.solo, "in a test world")
	await _wait(1.0)
	await _press("test_menu")
	say(ui.screen_name == "test", "the key opens the menu")
	await _picture("menu")
	await _press("test_menu")
	say(ui.screen_name == "", "and shuts it")

	for row: Dictionary in TryList.ALL:
		if TryList.ready(row, game.has_preview):
			await _do(row["title"], row["asks"])
			# A skip in time makes every player join again, and a slow computer needs longer for anything.
			var want := TryList.context_after(row["asks"])
			await _until(func() -> bool: return ui.state.connected and not ui.state.retrying and ui.state.context == want, 20)
			say(ui.state.context == want, "%s: %s, should be %s" % [row["title"], ui.state.context, want])
	for id: String in ["ostrell_canyon_fort", "reefwright_limpet", "harrow_depot", "burrow"]:
		await _do("on foot at " + id, [["foot", id]])
		var body: int = game.true_place(boot.camera.global_position)[0]
		await _until(func() -> bool: return boot.scenery.find(id, boot.camera.global_position) != null, 10)
		say(ui.state.context == "foot" and game.is_outpost(body) and boot.scenery.find(id, boot.camera.global_position) != null, "standing in %s, and it is drawn" % id)
	for id: String in ["wild/canyon_floor_south_of_vantry", "wild/southern_ice_plain", "wild/crater_rim"]:
		await _do("on foot at " + id, [["ship", id], ["foot", id]])
	await _do("by ship to Hale", [["ship", "harrow_depot"]])
	say(ui.state.context == "pilot", "at the controls")
	await _do("into the air", [["ship", "flight/sill"]])
	say(ui.controls.flight_mode == "Air" and not ui.controls.gear_down and ui.controls.throttle > 0.3, "the levers came along: %s, %.1f" % [ui.controls.flight_mode, ui.controls.throttle])

	var was: float = game.local_state()["time"]
	await _do("night", [["hour", "Night"]])
	await _until(func() -> bool: return not ui.state.retrying and game.local_state().get("time", 0.0) > was + 30.0, 20)
	say(ui.state.connected and not ui.state.retrying and ui.state.context == "pilot", "back in the seat after the skip")

	var script: GDScript = load("res://test/fault_report.gd")
	script.set("folder", ProjectSettings.globalize_path("user://faults"))
	var report: Node = boot.find_children("*", "Node", false, false).filter(func(n: Node) -> bool: return n.get_script() == script)[0]
	if DisplayServer.get_name() != "headless":
		say(FileAccess.file_exists(report.save()), "a fault report is saved")
	say("test" in report.lines()[2], "and says which world: " + " / ".join(report.lines()))
	game.leave()
	await _wait(0.5)
	say(not DirAccess.dir_exists_absolute("user://solo"), "the single-player world was not touched")
	# A sound that still plays when Godot closes counts as an error, so everything goes first.
	report = null
	ui = null
	boot.queue_free()
	await _wait(0.5)
	print("TEST MODE OK" if ok else "TEST MODE FAILED")
	quit(0 if ok else 1)


## Asks, then sees that nothing was refused and that the client agrees with the server afterwards.
func _do(what: String, asks: Array) -> void:
	refused.clear()
	for a: Array in asks:
		game.request(TryList.ask(a))
	await _wait(1.0)
	say(refused.is_empty(), "%s %s" % [what, refused])
	await _picture(what)


func _picture(name: String) -> void:
	if pictures == "":
		return
	await _wait(6.0) # outposts are built a little each frame
	RenderingServer.render_loop_enabled = true
	for i in 6:
		await RenderingServer.frame_post_draw
	root.get_texture().get_image().save_png(pictures.path_join(name.replace(" ", "_").replace("/", "_") + ".png"))
	RenderingServer.render_loop_enabled = false


func _press(action: String) -> void:
	var e := InputEventKey.new()
	e.physical_keycode = UiBindings.key_code(UiBindings.shared().get_binding(action, "keys").trim_prefix("key:"))
	for down: bool in [true, false]:
		var k: InputEventKey = e.duplicate()
		k.pressed = down
		Input.parse_input_event(k)
		await _wait(0.2)


func _until(done: Callable, seconds: float) -> void:
	var end := Time.get_ticks_msec() + seconds * 1000.0
	while not done.call() and Time.get_ticks_msec() < end:
		await process_frame


func _wait(seconds: float) -> void:
	await create_timer(seconds).timeout


func say(good: bool, what: String) -> void:
	print("ok    " if good else "FAIL  ", what)
	ok = ok and good
