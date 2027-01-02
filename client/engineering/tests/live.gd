extends SceneTree
## A part comes out of a Stoat and goes in again in the running game, on a real server and with real keys: its hatch is opened,
## the unit pulled, carried, put down, picked up and fitted. Prints HATCHES OK.
##
##   XDG_DATA_HOME=$(mktemp -d) godot --headless --path client -s res://engineering/tests/live.gd
##
## With a screen, `-- --pictures=FOLDER` saves what the player sees.

const KIND := "AirPlant"

var ok := true
var boot: Node
var ui: Node
var game: Node
var legs: RefCounted ## a Walkabout
var all: Node3D ## the EngineeringRoot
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
	for n in boot.get_children():
		if n.get_script() == load("res://engineering/engineering_root.gd"):
			all = n
	game.replied.connect(func(_seq: int, why: String) -> void:
		if why != "": print("refused: ", why))
	await _wait(0.5)
	ui.screen.test_here.emit("Tester", true)
	await _until(func() -> bool: return ui.state.connected and ui.state.testing, 60)
	await _wait(1.0)
	for ask: Array in [["mend"], ["ship", "flight/far"], ["model", "stoat"]]:
		game.request(TryList.ask(ask))
		await _wait(1.5)
	legs = load("res://boot/walkabout.gd").new()
	legs.boot = boot
	legs.me = game.local_state()["id"]
	legs.ship = game.ship_of(legs.me)
	game.request({"type": "LeaveSeat"})
	await _wait(1.5)
	say(all.bays.size() == 8, "a Stoat with %d hatches" % all.bays.size())
	say(await legs._go([0.35, -2.0]), "walks to the air plant")
	await _aim(_bay()["hatch"]["at"])
	say(_offers() == ["Open the air plant hatch"], "is offered to open it: %s" % [_offers()])
	await _picture("1_shut")
	await _do(KEY_F, func() -> bool: return _bay()["open"] and all.bays[KIND].open == 1.0)
	say(all.bays[KIND].open == 1.0, "the cover is open")
	say(_offers() == ["Pull out the air plant", "Shut the air plant hatch"], "then to pull the unit or shut it: %s" % [_offers()])
	await _picture("2_open")
	await _do(KEY_F, func() -> bool: return _bay()["out"])
	await _wait(1.0)
	var carried: Variant = _me()["person"]["carrying"]
	say(carried != null and boot.entities.units.has(carried) and boot.entities.units[carried].get_parent() == boot.entities.people[legs.me], "it is out, and in the hands")
	await _picture("3_in_hands")
	boot.outside = true
	await _picture("4_from_behind")
	boot.outside = false
	say("Put down" in _offers() and not "Strap it down" in _offers(), "offered: %s" % [_offers()])
	await _do(KEY_G, func() -> bool: return _me()["person"]["carrying"] == null)
	await _wait(0.5)
	var lies: Array = _me()["combat"]["loose"]
	say(lies.size() == 1 and lies[0]["held"] == null and boot.entities.units.is_empty() and all.loose[int(lies[0]["id"])].node.visible, "then on the deck")
	await _aim(lies[0]["at"])
	await _picture("5_on_deck")
	say(_offers() == ["Pick up the air plant"], "offered: %s" % [_offers()])
	await _do(KEY_F, func() -> bool: return _me()["person"]["carrying"] != null)
	await _aim(_bay()["hatch"]["at"])
	say("Fit the air plant" in _offers(), "offered: %s" % [_offers()])
	await _do(KEY_F, func() -> bool: return not _bay()["out"])
	await _wait(1.0)
	say(not _bay()["out"] and all.bays[KIND].out == 0.0 and all.loose.is_empty() and boot.entities.units.is_empty(), "it is home again")
	say("Shut the air plant hatch" in _offers(), "offered: %s" % [_offers()])
	await _do(KEY_U if _offers().find("Shut the air plant hatch") == 1 else KEY_F, func() -> bool: return not _bay()["open"] and all.bays[KIND].open == 0.0)
	say(all.bays[KIND].open == 0.0, "and shut")
	game.leave()
	await _wait(0.5)
	legs = null
	ui = null
	boot.queue_free()
	await _wait(0.5)
	print("HATCHES OK" if ok else "HATCHES FAILED")
	quit(0 if ok else 1)


func _me() -> Dictionary:
	return game.local_state()


func _bay() -> Dictionary:
	return _me()["combat"]["bays"].filter(func(b: Dictionary) -> bool: return b["kind"] == KIND)[0]


func _offers() -> Array:
	return ui.state.prompts.filter(func(p: Dictionary) -> bool: return p["action"] in ["use", "bay_other", "put_down", "strap"]).map(func(p: Dictionary) -> String: return p["text"])


func _do(key: Key, done: Callable) -> void:
	for again in 2: # a slow computer can miss a key
		boot._press(key, true)
		await _wait(0.15)
		boot._press(key, false)
		await _until(done, 9.0)
		if done.call():
			break
	await _wait(0.4)


## Turns the eyes to a place in the ship's axes.
func _aim(at: Vector3) -> void:
	for i in 40:
		var way: Vector3 = boot.camera.global_transform.affine_inverse() * (game.transform_of(legs.ship) * at)
		ui.controls.yaw += clampf(atan2(-way.x, -way.z), -0.5, 0.5) * 0.7
		ui.controls.pitch = clampf(ui.controls.pitch + clampf(atan2(way.y, Vector2(way.x, way.z).length()), -0.3, 0.3) * 0.7, -1.4, 1.4)
		await _wait(0.05)
	await _wait(0.3)


func _picture(title: String) -> void:
	if pictures == "":
		return
	RenderingServer.render_loop_enabled = true
	for i in 14:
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
