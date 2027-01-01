extends SceneTree
## Both sides of a damper in the running game, with real keys, started from the test menu's own rows: hold
## the flame against a raider's damper, then put one on a raider who is crossing away. Prints
## INTERDICTION OK. build.py --smoke runs it. About four minutes.
##
##   XDG_DATA_HOME=$(mktemp -d) godot --headless --path client -s res://boot/tests/interdiction.gd
##
## With a screen, `-- --pictures=FOLDER` saves what the player sees. `-- hold` or `-- stop` runs one half,
## and `--model=conger` flies another ship in the first.

var ok := true
var boot: Node
var ui: Node
var game: Node
var pictures := ""
var model := ""
var news: Array[String] = []
var _down := {}


func _initialize() -> void:
	_run.call_deferred()


func _run() -> void:
	var halves: Array[String] = []
	for a in OS.get_cmdline_user_args():
		if a.begins_with("--pictures="):
			pictures = a.trim_prefix("--pictures=")
		elif a.begins_with("--model="):
			model = a.trim_prefix("--model=")
		elif a in ["hold", "stop"]:
			halves.append(a)
	RenderingServer.render_loop_enabled = false
	game = root.get_node("Game")
	boot = load("res://boot/boot.tscn").instantiate()
	root.add_child(boot)
	ui = boot.ui
	game.replied.connect(func(_seq: int, why: String) -> void:
		if why != "": say(false, "refused: %s" % why))
	game.connection_lost.connect(func() -> void: say(false, "the connection was lost"))
	await _wait(0.5)
	ui.screen.test_here.emit("Tester", true)
	await _until(func() -> bool: return ui.state.connected and ui.state.testing, 60)
	ui.state.notice.connect(func(words: String, _tone: String) -> void:
		news.append(words)
		print("notice: ", words))
	await _wait(1.0)
	if halves.is_empty() or "hold" in halves:
		await _hold()
	if halves.is_empty() or "stop" in halves:
		await _stop()
	game.leave()
	await _wait(0.5)
	ui = null
	boot.queue_free()
	await _wait(0.5)
	print("INTERDICTION OK" if ok else "INTERDICTION FAILED")
	quit(0 if ok else 1)


func _begin(title: String) -> void:
	news.clear()
	var row: Dictionary = TryList.ALL.filter(func(r: Dictionary) -> bool: return r["title"] == title)[0]
	say(TryList.ready(row, game.has_preview), "%s can be tried" % title)
	for ask: Array in row["asks"]:
		if ask[0] == "interdict":
			await _wait(2.0)
			await _warm_up()
		game.request(TryList.ask(ask))
		if ask[0] == "ship" and model != "" and title.ends_with("own"):
			game.request(TryList.ask(["model", model]))
	await _wait(1.0)


## The first picture takes a slow computer so long that a flame would go out meanwhile.
func _warm_up() -> void:
	var me: int = game.local_state()["id"]
	var thread: Node = boot.find_children("*", "DamperThreads", true, false)[0]
	thread.on_event({"type": "Damper", "by": game.ship_of(me), "on": me})
	for out: bool in [true, false, true, false]:
		boot.outside = out
		await _picture("0_first")
	thread.on_event({"type": "Damper", "by": game.ship_of(me), "on": null})
	# It may still be making shaders, at a frame now and then, and nobody could fly like that.
	var end := Time.get_ticks_msec() + 200000
	while pictures != "" and Time.get_ticks_msec() < end:
		var began := Time.get_ticks_msec()
		for i in 30:
			await process_frame
		print("30 frames, ms: ", Time.get_ticks_msec() - began)
		if Time.get_ticks_msec() - began < 1500:
			break


func _hold() -> void:
	await _begin("Interdiction: hold your own")
	game.set_crossing("oru")
	await _wait(0.5)
	say(ui.state.wick.get("to", "") != "", "a crossing to Oru is plotted") # it may name the town there
	await _tap(KEY_M, func() -> bool: return ui.controls.flight_mode == "Travel")
	_press(KEY_SHIFT, true)
	await _until(func() -> bool: return ui.controls.throttle > 0.99, 10)
	_press(KEY_SHIFT, false)
	await _until(_lit, 60)
	say(_lit(), "the flame burns once the ship is lined up")
	if not _lit():
		print(ui.state.wick, " ", ui.controls.throttle, " ", ui.controls.flight_mode, " ", ui.state.ship)
		return
	await _wait(1.0)
	await _picture("1_left_alone")
	say(_lit() and not ui.state.wick["flame"]["in_hand"], "and the drive keeps it")
	await _steer(func() -> bool: return ui.state.wick.get("damped") is Dictionary, 60)
	say(ui.state.wick.get("damped") is Dictionary, "a raider's damper takes hold, %d%% warm" % (100.0 * ui.state.wick.get("warmed", 0.0)))
	await _steer(func() -> bool: return false, 3.0)
	say(ui.state.markers.any(func(m: Dictionary) -> bool: return m["name"] == "Damper"), "and the raider is marked: %s" % [ui.state.wick.get("damped_by")])
	await _picture("2_damped")
	boot.outside = true
	await _steer(func() -> bool: return false, 0.5)
	await _picture("3_damped_outside")
	boot.outside = false
	var worst := [1.0]
	await _steer(func() -> bool:
		if "trace" in OS.get_cmdline_user_args() and ui.state.wick.get("warmed", 1.0) > 0.99: print(Engine.get_process_frames(), " ", ui.state.wick.get("warmed"), " ", ui.state.wick.get("dark_s"), " ", game.true_place(Vector3.ZERO))
		if _lit(): worst[0] = minf(worst[0], ui.state.wick["flame"]["grip"])
		return not _lit(), 60)
	for i in (60 if "trace" in OS.get_cmdline_user_args() else 0):
		await process_frame
		print(Engine.get_process_frames(), " ", ui.state.wick.get("warmed"), " ", ui.state.wick.get("dark_s"), " ", game.true_place(Vector3.ZERO))
	await _wait(0.5)
	await _picture("4_after")
	say("You are across" in news, "tended, she gets across. The worst grip was %.2f" % worst[0])


func _stop() -> void:
	await _begin("Interdiction: stop a raider")
	await _until(func() -> bool: return _prey().get("reaches", false), 30)
	say(_prey().get("reaches", false), "the raider lighting up is seen: %s" % _prey())
	say(UiFlightHints.of(ui.state, ui.controls).any(func(h: Dictionary) -> bool: return h["action"] == "damper"), "and the key is told")
	await _picture("5_lighting_up")
	_press(KEY_5, true)
	await _wait(0.1)
	_press(KEY_5, false)
	await _until(func() -> bool: return ui.state.damper.get("holds") != null, 5)
	say(ui.state.damper.get("holds") != null, "the damper has hold of her")
	await _wait(4.0)
	await _picture("6_damping")
	boot.outside = true
	await _wait(0.2)
	await _picture("7_damping_outside")
	boot.outside = false
	var least := [1.0]
	await _until(func() -> bool:
		if ui.state.damper.get("grip") != null: least[0] = minf(least[0], ui.state.damper["grip"])
		return ui.state.damper.get("holds") == null, 70)
	await _wait(1.0)
	await _picture("8_stopped")
	say(least[0] < 0.5 and UiWords.DAMPED["Damped"][0] in news, "her hold on the crossing goes, and her wick is out: %.2f" % least[0])


func _prey() -> Dictionary:
	return ui.state.damper["prey"] if ui.state.damper.get("prey") is Dictionary else {}


func _lit() -> bool:
	return ui.state.wick.get("flame") is Dictionary


## Steers the flame with the keys, as a person who looks at the arrow would.
func _steer(done: Callable, seconds: float) -> void:
	var end := Time.get_ticks_msec() + seconds * 1000.0
	while Time.get_ticks_msec() < end and not done.call():
		var want := Vector2.ZERO
		if _lit():
			var f: Dictionary = ui.state.wick["flame"]
			want = -Vector2(f["at"][0], f["at"][1]) * 2.5 - Vector2(f["next"][0], f["next"][1])
		_press(KEY_O, want.x > 0.2)
		_press(KEY_J, want.x < -0.2)
		_press(KEY_K, want.y > 0.2)
		_press(KEY_I, want.y < -0.2)
		await process_frame
	for key: Key in [KEY_O, KEY_J, KEY_K, KEY_I]:
		_press(key, false)


func _press(key: Key, on: bool) -> void:
	if _down.get(key, false) != on:
		_down[key] = on
		boot._press(key, on)


func _tap(key: Key, done: Callable) -> void:
	for i in 4:
		if done.call():
			return
		_press(key, true)
		await _wait(0.15)
		_press(key, false)
		await _wait(0.15)


func say(good: bool, what: String) -> void:
	ok = ok and good
	print("ok    " if good else "FAIL  ", what)


func _picture(name: String) -> void:
	if pictures == "":
		return
	RenderingServer.render_loop_enabled = true
	var began := Time.get_ticks_msec()
	for i in 2:
		await RenderingServer.frame_post_draw
	print("picture ", name, ", ms: ", Time.get_ticks_msec() - began)
	root.get_texture().get_image().save_png("%s/%s.png" % [pictures, name])
	RenderingServer.render_loop_enabled = false


func _until(done: Callable, seconds: float) -> bool:
	var end := Time.get_ticks_msec() + seconds * 1000.0
	while not done.call() and Time.get_ticks_msec() < end:
		await process_frame
	return done.call()


func _wait(seconds: float) -> void:
	await create_timer(seconds).timeout
