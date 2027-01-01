extends SceneTree
## A spacewalk in the running game, with real keys: out through the Tern's airlock, along the hull, held on,
## let go, flown home, and in again. Prints SPACEWALK OK. build.py --smoke runs it.
##
##   XDG_DATA_HOME=$(mktemp -d) godot --headless --path client -s res://boot/tests/spacewalk.gd
##
## With a screen, `-- --pictures=FOLDER` saves what the player sees.

var ok := true
var boot: Node
var ui: Node
var game: Node
var legs: RefCounted ## a Walkabout
var pictures := ""
var news: Array[String] = []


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
		if why != "": print("refused: ", why))
	await _wait(0.5)
	ui.screen.test_here.emit("Tester", true)
	await _until(func() -> bool: return ui.state.connected and ui.state.testing, 60)
	ui.state.notice.connect(func(words: String, _tone: String) -> void:
		news.append(words)
		print("notice: ", words))
	await _wait(1.0)
	for ask: Array in [["mend"], ["empty"], ["ship", "flight/far"]]:
		game.request(TryList.ask(ask))
	await _wait(2.0)
	legs = load("res://boot/walkabout.gd").new()
	legs.boot = boot
	legs.me = game.local_state()["id"]
	legs.ship = game.ship_of(legs.me)
	game.request({"type": "LeaveSeat"})
	await _wait(1.5)
	say(await _to_the_lock(), "walks into the airlock")
	var model: Node3D = boot.entities.ships[legs.ship]
	say(await _ask("door_side"), "asks for the outer door")
	await _picture("1_airlock_pumping")
	await _until(func() -> bool: return model.group_value("door_side") > 0.9, 15)
	say(model.group_value("door_side") > 0.9 and model.group_value("door_airlock") < 0.01, "the air goes and the outer door opens, with the inner one shut")
	say(_body().get("helmet_on", false), "the helmet shut by itself")
	await _picture("2_open_door")
	await _turn(Vector3.RIGHT)
	boot._press(KEY_W, true)
	await _until(func() -> bool: return _here().x > 5.5, 12)
	boot._press(KEY_W, false)
	await _wait(1.5)
	say(_body()["stance"] == "Float" and game.ship_of(legs.me) < 0, "floats outside, %s" % _here())
	boot.outside = true
	await _picture("3_outside")
	# Hull is solid: thrust back at it for a while.
	await _turn(Vector3(-1, 0, 0.3))
	boot._press(KEY_W, true)
	await _wait(5.0)
	boot._press(KEY_W, false)
	say(_here().x > 1.5 and _here().y < 6.0, "the hull stops them, %s" % _here())
	boot._press(KEY_ALT, true)
	await _wait(1.0)
	var held := _here()
	say(_body().get("holding", false), "holds on")
	await _picture("4_holding")
	await _wait(3.0)
	say(_here().distance_to(held) < 0.1, "and stays, %.3f m" % _here().distance_to(held))
	boot._press(KEY_ALT, false)
	await _turn(Vector3(1, 0, 0))
	boot._press(KEY_W, true)
	await _wait(8.0)
	boot._press(KEY_W, false)
	say(_here().length() > 20.0, "flies off, %s" % _here())
	await _picture("5_away")
	boot._press(KEY_O, true)
	await _until(func() -> bool: return game.ship_of(legs.me) == legs.ship, 60)
	boot._press(KEY_O, false)
	say(game.ship_of(legs.me) == legs.ship, "the jets bring them home and in, %s" % _here())
	await _wait(1.0)
	await _picture("6_home")
	boot.outside = false
	say(await legs._go([0.6, -15.0]) and await _ask("door_airlock"), "asks for the inner door")
	await _until(func() -> bool: return model.group_value("door_airlock") > 0.9, 25)
	say(model.group_value("door_airlock") > 0.9 and model.group_value("door_side") < 0.01, "it opens once the outer one is shut and there is air")
	await _wait(5.0)
	say(not _body().get("helmet_on", true), "the helmet opens by itself")
	await _over_a_moon()
	game.leave()
	await _wait(0.5)
	legs = null
	ui = null
	boot.queue_free()
	await _wait(0.5)
	print("SPACEWALK OK" if ok else "SPACEWALK FAILED")
	quit(0 if ok else 1)


func _to_the_lock() -> bool:
	return await legs._go([0.0, -15.0]) and await legs._open("door_cockpit") and await legs._go([0.0, -13.0], [0.0, -9.6], [-1.75, -9.6], [-1.75, -13.5], [0.6, -13.3]) and await legs._open("door_airlock") and await legs._go([0.6, -15.0], [1.2, -15.6])


## High over a moon with the ship in flight and nobody at her controls, in a hurry: the button twice.
func _over_a_moon() -> void:
	game.request(TryList.ask(["ship", "flight/hale"]))
	await _wait(3.0)
	legs.ship = game.ship_of(legs.me)
	game.request({"type": "LeaveSeat"})
	await _wait(1.5)
	say(await _to_the_lock(), "over a moon: walks into the airlock")
	var model: Node3D = boot.entities.ships[legs.ship]
	say(await _ask("door_side"), "asks for the outer door")
	say(_offer().begins_with("Open it now"), "is offered to open it now")
	for again in 3:
		if not _offer().begins_with("Open it now"):
			break
		await legs._press_use(0.3)
		await _until(func() -> bool: return model.group_value("door_side") > 0.9, 5)
	say(model.group_value("door_side") > 0.9, "it opens at once")
	await _turn(Vector3.RIGHT)
	boot._press(KEY_W, true)
	await _until(func() -> bool: return _here().x > 5.5, 12)
	boot._press(KEY_W, false)
	await _wait(4.0)
	say(_body()["stance"] == "Float" and game.ship_of(legs.me) < 0, "floats beside the ship over the moon, %s" % _here())
	await _picture("7_over_a_moon")
	boot._press(KEY_O, true)
	await _until(func() -> bool: return game.ship_of(legs.me) == legs.ship, 60)
	boot._press(KEY_O, false)
	say(game.ship_of(legs.me) == legs.ship, "and flies home, %s" % _here())


func _offer() -> String:
	return boot.hands.use.get("text", "")


## Asks for a door of the airlock until it is heard: air is moved first, or it opens. A computer that
## stands still for a moment can miss a key, as in `Walkabout._open`. Once it is heard the words change, so it is never
## pressed twice.
func _ask(door: String) -> bool:
	var model: Node3D = boot.entities.ships[legs.ship]
	# The words for the door that was meant: the other one of the airlock is in reach too.
	var words := "Open it now" if door == "door_side" else "Stop."
	var heard := func() -> bool: return _offer().begins_with(words) or model.group_value(door) > 0.05
	for again in 3:
		if not await legs._use("Open the door", 0.3, door):
			return false
		await _until(heard, 4)
		if heard.call():
			return true
		print("%s did not hear: offered '%s' at %s, doors side %.2f and inner %.2f" % [door, _offer(), _here(), model.group_value("door_side"), model.group_value("door_airlock")])
	return false


func _turn(way: Vector3) -> void:
	for i in 10:
		legs._face(way)
		await _wait(0.1)


func _body() -> Dictionary:
	return game.local_state()["person"]


func _here() -> Vector3:
	return game.transform_of(legs.ship).affine_inverse() * game.transform_of(legs.me).origin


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
