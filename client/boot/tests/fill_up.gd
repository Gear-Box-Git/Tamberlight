extends SceneTree
## Fills a ship up from inside in the running game: from the pilot's seat of a Tern in a hangar,
## with the real key. Prints FILL UP OK.
##
##   XDG_DATA_HOME=$(mktemp -d) godot --headless --path client -s res://boot/tests/fill_up.gd

var ok := true
var boot: Node
var game: Node


func _initialize() -> void:
	_run.call_deferred()


func _run() -> void:
	RenderingServer.render_loop_enabled = false
	var asks: Object = load("res://test/try_list.gd")
	game = root.get_node("Game")
	boot = load("res://boot/boot.tscn").instantiate()
	root.add_child(boot)
	await _wait(0.5)
	boot.ui.screen.test_here.emit("Tester", true)
	await _until(func() -> bool: return boot.ui.state.connected and boot.ui.state.testing, 60)
	await _wait(1.0)
	for ask: Array in [["mend"], ["empty"], ["model", "tern"], ["money", 5000], ["ship", "flight/near"]]:
		game.request(asks.ask(ask))
	say(await _until(func() -> bool: return boot.ui.state.context == "pilot", 20), "in the pilot's seat")
	await _wait(2.0)
	say(not _says("Fill the tank"), "nothing to fill up from in flight: %s" % [_prompts()])
	# Flying uses some.
	game.request(asks.ask(["safe", false]))
	boot._press(KEY_SHIFT, true)
	var burnt := await _until(func() -> bool: return float(boot.ui.state.ship.get("fuel", 1.0)) < 0.97, 90)
	boot._press(KEY_SHIFT, false)
	say(burnt, "the engines have used some: %s left" % boot.ui.state.ship.get("fuel"))
	game.request(asks.ask(["ship", "pad/5/0"]))
	say(await _until(func() -> bool: return _says("Fill the tank for "), 20), "down in a hangar the seat offers it: %s" % [_prompts()])
	var money: int = boot.ui.state.money
	var price := int(game.local_state().get("pump", {}).get("price", 0))
	boot._press(KEY_N, true)
	await _wait(0.2)
	boot._press(KEY_N, false)
	say(await _until(func() -> bool: return not _says("Fill the tank"), 5), "the key fills it, and then there is nothing to fill: %s" % [_prompts()])
	await _wait(0.5)
	say(boot.ui.state.money == money - price, "%d credits paid of %d, asked %d" % [money - boot.ui.state.money, money, price])
	say(not boot.ui.controls.autoland, "and the landing computer stays off")
	game.leave()
	await _wait(0.5)
	boot.queue_free()
	await _wait(0.5)
	print("FILL UP OK" if ok else "FILL UP FAILED")
	quit(0 if ok else 1)


func _prompts() -> Array:
	return boot.ui.state.prompts.map(func(p: Dictionary) -> String: return p["text"])


func _says(words: String) -> bool:
	return _prompts().any(func(t: String) -> bool: return t.begins_with(words))


func say(good: bool, what: String) -> void:
	print("ok    " if good else "FAIL  ", what)
	ok = ok and good


func _until(done: Callable, seconds: float) -> bool:
	var end := Time.get_ticks_msec() + seconds * 1000.0
	while not done.call() and Time.get_ticks_msec() < end:
		await process_frame
	return done.call()


func _wait(seconds: float) -> void:
	await create_timer(seconds).timeout
