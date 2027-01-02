extends SceneTree
## A new player's first minutes in the running game, with real keys: awake in the arrivals hall, choosing
## to be a courier, calling their ship at a desk, by lift to her hangar, and into the pilot's seat of a ship of their own.
## Prints FIRST DAY OK. build.py --smoke runs it.
##
##   XDG_DATA_HOME=$(mktemp -d) godot --headless --path client -s res://boot/tests/first_day.gd
##
## With a screen, `-- --pictures=FOLDER` saves what the player sees.

var ok := true
var boot: Node
var ui: Node
var game: Node
var legs: RefCounted ## a Walkabout
var pictures := ""


func _initialize() -> void:
	_run.call_deferred()


func _run() -> void:
	for a in OS.get_cmdline_user_args():
		if a.begins_with("--pictures="):
			pictures = a.trim_prefix("--pictures=")
	RenderingServer.render_loop_enabled = false
	game = root.get_node("Game")
	boot = load("res://boot/boot.tscn").instantiate()
	root.add_child(boot)
	ui = boot.ui
	game.replied.connect(func(_seq: int, why: String) -> void:
		if why != "": say(false, "refused: " + why))
	await _wait(0.5)
	ui.screen.play_here.emit("Newcomer")
	await _until(func() -> bool: return ui.screen_name == "begin", 60)
	say(ui.screen_name == "begin" and ui.state.begin.size() >= 6, "the choice comes up by itself, %d ways to begin" % ui.state.begin.size())
	say(boot.entities.ships.is_empty() or ui.state.offers.is_empty(), "nothing else is on offer yet")
	legs = load("res://boot/walkabout.gd").new()
	legs.boot = boot
	legs.me = game.local_state()["id"]
	legs.hall = boot.scenery.ring.hall
	say(ui.state.context == "foot" and legs._at(0).length() < 60.0, "awake in the arrivals hall, %s" % legs._at(0))
	await _wait(2.0)
	await _picture("1_choose")
	await _press(KEY_ENTER)
	await _wait(0.3)
	await _press(KEY_ENTER)
	await _until(func() -> bool: return ui.state.begin.is_empty(), 10)
	await _wait(1.0)
	say(ui.state.begin.is_empty() and ui.screen_name == "", "chosen with Enter, and the screen shuts")
	say(ui.state.objective.get("title", "") != "", "the first job is under way: %s" % [ui.state.objective.get("title", "none")])
	await _picture("2_hall")
	await _until(func() -> bool: return _marked() == "Ship desk", 5)
	say(_marked() == "Ship desk", "the marker leads to a ship desk: %s" % _marked())
	# Along the gallery from where they woke, down the stair and up the hall to a ship desk.
	say(await legs._go([10.3, legs._at(0).z + 1.0], [9.85, 34.0], [9.85, 38.0], [9.85, 42.0], [9.85, 47.3], [5.5, 47.0], [5.0, 30.0], [5.0, 13.0]), "finds the way down to the hall")
	say(await legs._go([5.3, 10.0], [3.75, 10.0]) and await legs._use("Ship desk", 2.0), "opens a ship desk")
	await _picture("3_desk")
	var button := _button("Call it up")
	say(button != null, "her ship waits below, to be called for nothing")
	if button == null:
		await _end()
		return
	button.pressed.emit()
	await _until(func() -> bool: return ui.state.fleet.get("ships", []).any(func(f: Dictionary) -> bool: return f.get("at") is Dictionary and "Pad" in f["at"]), 20)
	await _wait(2.0)
	ui.close_all()
	await _wait(0.5)
	say(_marked() == "Lift", "then to the lift: %s" % _marked())
	# Straight from the desk to the lift there is a pillar.
	say(await legs._go([6.0, 10.0], [6.0, 4.0], [10.5, 4.5]) and await legs._use("Open the door", 2.5) and await legs._go([12.3, 4.5]) and await legs._use("Go to your hangar", 15.0), "takes the lift")
	legs.hall = null
	await _wait(1.0)
	var near := func(id: int) -> float: return game.transform_of(id).origin.distance_to(game.transform_of(legs.me).origin)
	var ships: Array = boot.entities.ships.keys().filter(func(id: int) -> bool: return near.call(id) < 80.0)
	say(ships.size() == 1 and boot.entities.ships[ships[0]].data.name == "wren", "one small ship stands there")
	if ships.is_empty():
		await _end()
		return
	legs.ship = ships[0]
	await _picture("4_hangar")
	say(_marked() in ["Your ship", "Pilot's seat"], "and in the hangar to her: %s" % _marked())
	say(await legs._go([0.0, 15.0], [7.0, 12.0], [10.5, 5.0], [10.0, -1.9], [3.4, -1.9]) and await legs._use("Open the door", 4.5), "walks round to her door")
	await _picture("5_door")
	say(await legs._go([3.4, -1.4], [0.0, -1.4]) and legs._aboard(true), "climbs in")
	say(await legs._go([0.0, -2.7]) and await _look_at("seat_pilot") and await legs._use("Take the pilot's seat") and legs._is("pilot"), "sits down at the controls")
	await _wait(1.0)
	await _picture("6_seat")
	await _end()


## What the first marker on the screen points at.
func _marked() -> String:
	return ui.state.markers[0]["name"] if not ui.state.markers.is_empty() else "nothing"


func _end() -> void:
	game.leave()
	await _wait(0.5)
	legs = null
	ui = null
	boot.queue_free()
	await _wait(0.5)
	print("FIRST DAY OK" if ok else "FIRST DAY FAILED")
	quit(0 if ok else 1)


## Turns towards a seat, as somebody would who wants to sit in it.
func _look_at(seat: String) -> bool:
	var s: Dictionary = boot.entities.ships[legs.ship].data.seats.filter(func(d: Dictionary) -> bool: return d["name"] == seat)[0]
	var to := Vector3()
	for i in 12:
		to = game.transform_of(legs.ship).affine_inverse() * boot.camera.global_position
		to = Vector3(s["pos"][0], s["pos"][1], s["pos"][2]) - to
		legs._face(Vector3(to.x, 0.0, to.z))
		ui.controls.pitch = atan2(to.y, Vector2(to.x, to.z).length())
		await _wait(0.1)
	return true


func _button(words: String) -> Button:
	for b: Button in ui.find_children("*", "Button", true, false):
		if b.is_visible_in_tree() and words in b.text:
			return b
	return null


func _press(code: Key) -> void:
	for down in [true, false]:
		var e := InputEventKey.new()
		e.keycode = code
		e.physical_keycode = code
		e.pressed = down
		root.push_input(e)
		await _wait(0.1)


func _picture(title: String) -> void:
	if pictures == "":
		return
	RenderingServer.render_loop_enabled = true
	for i in 8:
		await RenderingServer.frame_post_draw
	root.get_texture().get_image().save_png(pictures.path_join(title + ".png"))
	RenderingServer.render_loop_enabled = false


func _until(done: Callable, seconds: float) -> void:
	var end := Time.get_ticks_msec() + seconds * 1000.0
	while not done.call() and Time.get_ticks_msec() < end:
		await process_frame


func _wait(seconds: float) -> void:
	await create_timer(seconds).timeout


func say(good: bool, what: String) -> void:
	print("ok    " if good else "FAIL  ", what)
	ok = ok and good
