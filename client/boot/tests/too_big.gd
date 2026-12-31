extends SceneTree
## Calls the towers at Vantry and Corrin from the pilot's seat of ships too big for their pads, with the
## real key, in the running game. Each has to say no in its own words. A Tern has to get a pad.
## Prints TOO BIG OK.
##
##   XDG_DATA_HOME=$(mktemp -d) godot --headless --path client -s res://boot/tests/too_big.gd
##
## With a screen, `-- --pictures=FOLDER` saves what the player sees. FLEET names the ships to try.

const BIG := ["commons", "gannet", "meridian", "nocturne", "patience", "shoal", "slow_lorry"]

var ok := true
var boot: Node
var game: Node
var words: Object
var asks: Object
var pictures := ""
var news: Array[String] = []
var lines: Array = []


func _initialize() -> void:
	_run.call_deferred()


func _run() -> void:
	for a in OS.get_cmdline_user_args():
		if a.begins_with("--pictures="):
			pictures = a.trim_prefix("--pictures=")
	RenderingServer.render_loop_enabled = false
	words = load("res://ui/model/ui_words.gd")
	asks = load("res://test/try_list.gd")
	game = root.get_node("Game")
	boot = load("res://boot/boot.tscn").instantiate()
	root.add_child(boot)
	await _wait(0.5)
	boot.ui.screen.test_here.emit("Tester", true)
	await _until(func() -> bool: return boot.ui.state.connected and boot.ui.state.testing, 60)
	boot.ui.state.notice.connect(func(text: String, _tone: String) -> void: news.append(text))
	game.event.connect(func(e: Dictionary) -> void:
		if e.get("type") == "Tower": lines.append(e["line"]))
	await _wait(1.0)
	game.request(asks.ask(["mend"]))
	game.request(asks.ask(["empty"]))
	var only := OS.get_environment("FLEET").split(" ", false)
	for ship: String in BIG + ["tern"]:
		if only and not ship in only:
			continue
		game.request(asks.ask(["model", ship]))
		await _wait(1.0)
		var lit := func() -> bool:
			var model: Node = boot.entities.ships.get(boot._aboard)
			return model != null and model.data.name == ship and is_instance_valid(boot._screens) and boot._screens.get_parent() == model
		say(await _until(lit, 20), "%s has working screens after changing into it" % ship)
		for place: Array in [["flight/vantry", "vantry", 7], ["flight/near", "corrin", 5]]:
			await _call(ship, place[0], place[1], place[2])
	game.leave()
	await _wait(0.5)
	boot.queue_free()
	await _wait(0.5)
	print("TOO BIG OK" if ok else "TOO BIG FAILED")
	quit(0 if ok else 1)


func _call(ship: String, spot: String, tower: String, station: int) -> void:
	game.request(asks.ask(["ship", spot]))
	if not await _until(func() -> bool: return boot.ui.state.context == "pilot" and int(game.local_state().get("tower", -1)) == station, 15):
		return say(false, "%s at %s: tower %s, %s" % [ship, spot, game.local_state().get("tower"), boot.ui.state.context])
	await _wait(0.5)
	news.clear()
	lines.clear()
	boot._press(KEY_T, true)
	await _wait(0.2)
	boot._press(KEY_T, false)
	var no: String = words.TOO_BIG[tower]
	await _until(func() -> bool: return no in news or not lines.is_empty(), 5)
	if ship in BIG:
		await _wait(0.3)
		say(game.local_state()["landing"].get("state", "") == "", "and the panel waits for no answer")
		say(no in news and lines.is_empty(), "%s is turned away at %s: %s %s" % [ship, tower, news, lines])
	else:
		say(not no in news and lines.any(func(l: Variant) -> bool: return l is Dictionary and l.get("type") == "Cleared"), "%s gets a pad at %s: %s %s" % [ship, tower, news, lines])
	if pictures != "":
		RenderingServer.render_loop_enabled = true
		for i in 8:
			await RenderingServer.frame_post_draw
		root.get_texture().get_image().save_png("%s/%s_%s.png" % [pictures, ship, tower])
		RenderingServer.render_loop_enabled = false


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
