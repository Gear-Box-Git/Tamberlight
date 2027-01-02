extends SceneTree
## Gets into a rover in the running game with the real keys, drives it, looks at it from both views and gets out
## again, and does the same in a ship's hold. Prints ROVER OK.
##
##   XDG_DATA_HOME=$(mktemp -d) godot --headless --path client -s res://boot/tests/rover.gd
##
## With a screen, `-- --pictures=FOLDER` saves what the player sees. ROVER_ROWS names rows of the test menu to start, one a line.

const ROWS := "Driving a rover\nHauling with the tug\nA snow bike on Sill"

var ok := true
var boot: Node
var game: Node
var pictures := ""


func _initialize() -> void:
	_run.call_deferred()


func _run() -> void:
	for a in OS.get_cmdline_user_args():
		if a.begins_with("--pictures="):
			pictures = a.trim_prefix("--pictures=")
	RenderingServer.render_loop_enabled = false
	if pictures != "": # without a graphics card, the far ground takes half a minute a frame with these
		load("res://ui/settings/ui_settings.gd").shared().set_value("graphics", "low")
		root.use_taa = false
		root.anisotropic_filtering_level = Viewport.ANISOTROPY_DISABLED
	var asks: Object = load("res://test/try_list.gd")
	game = root.get_node("Game")
	boot = load("res://boot/boot.tscn").instantiate()
	root.add_child(boot)
	await _wait(0.5)
	boot.ui.screen.test_here.emit("Tester", true)
	await _until(func() -> bool: return boot.ui.state.connected and boot.ui.state.testing, 60)
	await _wait(1.0)
	var only := OS.get_environment("ROVER_ROWS")
	for title: String in (only if only else ROWS).split("\n", false):
		var row: Dictionary = asks.ALL.filter(func(r: Dictionary) -> bool: return r["title"] == title)[0]
		for a: Array in row["asks"]:
			game.request(asks.ask(a))
			await _wait(0.6)
		if title in ["Loading a rover", "Hauling with the tug"]:
			if say(await _until(func() -> bool: return boot.entities.rovers.size() == 1, 20), title + ": one stands there"):
				await _wait(2.0)
				await _load(title.to_snake_case().replace(" ", "_"))
			if title == "Hauling with the tug":
				for a: Array in row["asks"].slice(-2): # in front of it again
					game.request(asks.ask(a))
					await _wait(0.6)
				await _drive("driving_the_tug")
		elif title == "Buying a rover":
			await _buy("buying_a_rover")
		else:
			await _drive(title.to_snake_case().replace(" ", "_"))
	game.leave()
	await _wait(0.5)
	boot.queue_free()
	await _wait(0.5)
	print("ROVER OK" if ok else "ROVER FAILED")
	quit(0 if ok else 1)


func _drive(title: String) -> void:
	if not say(await _until(func() -> bool: return boot.entities.rovers.size() == 1, 20), title + ": a rover stands there"):
		return
	await _wait(2.0)
	await _shot(title + "_0_found")
	var offered := func() -> bool: return boot.hands.use.get("text", "") in ["Drive", "Sit beside the driver", "Sit behind the driver"]
	_press(KEY_W, true)
	var near: bool = await _until(offered, 6)
	_press(KEY_W, false)
	say(near, title + ": a seat is offered: " + str(boot.hands.use.get("text", "nothing")))
	await _shot(title + "_1_offer")
	await _tap(KEY_F)
	if not say(await _until(func() -> bool: return boot.ui.state.context == "drive", 5), title + ": at the wheel, " + boot.ui.state.context):
		return
	await _wait(1.0)
	await _tap(KEY_L)
	await _wait(0.5)
	var rover: Node3D = boot.entities.rovers.values()[0]
	say(rover.own and rover.look.get("lamps") == 1, title + ": the lamps are on")
	await _shot(title + "_2_seat")
	var from: Vector3 = game.transform_of(rover.id).origin
	_press(KEY_W, true)
	await _wait(3.5)
	_press(KEY_A, true)
	await _wait(0.5)
	await _shot(title + "_3_driving")
	await _tap(KEY_V)
	await _wait(0.6)
	await _shot(title + "_4_behind")
	_press(KEY_A, false)
	_press(KEY_W, false)
	var speed: float = boot.ui.state.rover["speed"]
	say(speed > 5.0, title + ": goes at %.1f m/s" % speed)
	var me: int = game.local_state()["id"]
	var off: float = boot.entities.people[me].global_position.distance_to(boot.entities.rovers[rover.id].global_transform * _under(rover))
	say(off < 0.05, title + ": the driver is %.3f m from the seat" % off)
	say(boot.ui.hud.status._bars["air"].visible and not boot.ui.hud.status._bars["fuel"].visible, title + ": shows the driver's own air")
	say(not boot.ui.state.markers.is_empty(), title + ": marks the way back to the ship")
	boot.ui.controls.wheel_look = Vector2(2.4, 0.1)
	await _wait(0.3)
	await _shot(title + "_5_side")
	_press(KEY_SPACE, true)
	await _until(func() -> bool: return absf(boot.ui.state.rover.get("speed", 0.0)) < 0.1, 20)
	_press(KEY_SPACE, false)
	say(game.transform_of(rover.id).origin.distance_to(from) > 12.0, title + ": went %.0f m" % game.transform_of(rover.id).origin.distance_to(from))
	await _tap(KEY_V)
	await _tap(KEY_F)
	say(await _until(func() -> bool: return boot.ui.state.context == "foot" and boot.ui.state.person.get("stance") == "Stand", 5), title + ": out again")
	say(rover.driver == null, title + ": nobody at the wheel")
	await _wait(1.0)
	await _shot(title + "_6_out")


## The floor under the driver of one, in its own axes.
func _under(rover: Node3D) -> Vector3:
	var s: Dictionary = rover.seat("seat_driver")
	return Vector3(s["pos"][0], s["floor"], s["pos"][2])


## Takes a crate off a rover with the real keys, and straps it on again.
func _load(title: String) -> void:
	var rover: Node3D = boot.entities.rovers.values()[0]
	var aboard := func() -> int: return boot.entities.loads.values().filter(func(on: Array) -> bool: return on[0] == rover.id).size()
	if not say(await _until(func() -> bool: return aboard.call() == ceili(rover.beds().size() / 2.0), 5), title + ": half its places are taken"):
		return
	var had: int = aboard.call()
	var was: Dictionary = boot.entities.loads.duplicate()
	# Round to its back: the row puts the player at its left side.
	_press(KEY_D, true)
	await _wait(1.4)
	_press(KEY_D, false)
	var offered := func() -> bool: return boot.hands.use.get("text", "") == "Pick up the crate"
	_press(KEY_W, true)
	var near: bool = await _until(offered, 4)
	_press(KEY_W, false)
	if not say(near, title + ": the crate is offered: " + str(boot.hands.use.get("text", "nothing"))):
		return
	await _tap(KEY_F)
	say(await _until(func() -> bool: return aboard.call() == had - 1 and game.local_state()["person"]["carrying"] != null, 5), title + ": in hand")
	await _wait(0.5)
	say(boot.ui.state.prompts.any(func(p: Dictionary) -> bool: return p["text"] == "Strap it on the " + rover.shape["name"]), title + ": can go back on")
	await _shot(title + "_in_hand")
	var crate: int = was.keys().filter(func(c: int) -> bool: return not boot.entities.loads.has(c))[0]
	await _tap(KEY_R)
	say(await _until(func() -> bool: return aboard.call() == had, 5), title + ": strapped on again")
	await _wait(0.5)
	var off: Vector3 = boot.entities.nodes[crate].global_position - rover.global_transform * (rover.beds()[boot.entities.loads[crate][1]] as Vector3)
	say(off.length() < 0.02, title + ": %.3f m from its place" % off.length())


## Opens the seller's desk with the real key, buys a Cob and has it brought, all with the buttons of the screen.
func _buy(title: String) -> void:
	await _until(func() -> bool: return str(boot.hands.use.get("text", "")) != "", 5)
	print("the desk says: ", boot.hands.use.get("text", "nothing"))
	await _tap(KEY_F)
	var yard := func() -> UiYardScreen:
		var open: Array = boot.ui.find_children("*", "", true, false).filter(func(n: Node) -> bool: return n is UiYardScreen and n.is_visible_in_tree())
		return open[0] if not open.is_empty() else null
	if not say(await _until(func() -> bool: return yard.call() != null and not yard.call().listed(UiYardScreen.SALE).is_empty(), 8), title + ": the seller's screen opens"):
		return
	var screen: UiYardScreen = yard.call()
	var choose := func(wanted: String) -> void:
		for r in screen._rows.get_children():
			if str(r.get_meta("key", "")) == wanted:
				r.grab_focus()
	var press := func(words: String) -> bool:
		for c in screen._foot.get_children():
			if c is Button and c.text.begins_with(words) and not c.disabled:
				c.pressed.emit()
				return true
		return false
	var had: Array = screen.ships().get("my_rovers", []).map(func(o: Dictionary) -> String: return o["rover"]) # from another row
	var mine := func() -> Array: return screen.ships().get("my_rovers", []).filter(func(o: Dictionary) -> bool: return o["rover"] not in had)
	choose.call("cob")
	say(press.call("Buy for"), title + ": can be bought")
	if not say(await _until(func() -> bool: return mine.call().size() == 1, 5), title + ": is theirs: " + screen.answer):
		return
	say(mine.call()[0]["in_store"], title + ": waits in store")
	screen._pick_group(UiYardScreen.YOURS)
	choose.call(mine.call()[0]["rover"])
	say(press.call("Bring it"), title + ": can be brought")
	say(await _until(func() -> bool: return mine.call().size() == 1 and not mine.call()[0]["in_store"], 5), title + ": stands by the ship: " + screen.answer)


func _tap(key: Key) -> void:
	_press(key, true)
	await _wait(0.2)
	_press(key, false)
	await _wait(0.1)


func _press(code: Key, down: bool) -> void:
	var key := InputEventKey.new()
	key.physical_keycode = code
	key.pressed = down
	Input.parse_input_event(key)


func _shot(called: String) -> void:
	if pictures == "":
		return
	RenderingServer.render_loop_enabled = true
	for i in 3:
		await RenderingServer.frame_post_draw
	root.get_texture().get_image().save_png("%s/%s.png" % [pictures, called])
	RenderingServer.render_loop_enabled = false


func say(good: bool, what: String) -> bool:
	print(("ok      " if good else "FAILED  ") + what)
	ok = ok and good
	return good


func _wait(seconds: float) -> void:
	await create_timer(seconds).timeout


func _until(done: Callable, seconds: float) -> bool:
	var end := Time.get_ticks_msec() + seconds * 1000.0
	while Time.get_ticks_msec() < end:
		if done.call():
			return true
		await process_frame
	return false
