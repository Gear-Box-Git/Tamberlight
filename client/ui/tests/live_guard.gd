extends SceneTree
## Two players on a real server: one hires a bodyguard through the real screens, the other signs, stays close
## and is paid. Takes five minutes, the shortest time that the screen offers.
##
##   XDG_DATA_HOME=$(mktemp -d) godot --headless --path client -s res://ui/tests/live_guard.gd
##
## This program is the one who hires. It starts the server and the second player, who runs it with `-- --guard`.

const PORT := 28313
const MINUTES := 5
const PAY := 300

var ui: CanvasLayer ## a UiRoot, but naming it here would load it before the Game node is known
var ok := true
var guard := false
var who := ""


func _initialize() -> void:
	guard = "--guard" in OS.get_cmdline_user_args()
	who = "guard " if guard else "client"
	_run.call_deferred()


func _run() -> void:
	if not guard and FileAccess.file_exists("user://identity.txt"):
		print("FAIL  Set XDG_DATA_HOME to an empty folder first. This one belongs to a real player.")
		quit(1)
		return
	UiSettings.shared().path = "user://test_settings.cfg"
	UiBindings.shared().path = "user://test_settings.cfg"
	ui = load("res://ui/ui_root.tscn").instantiate()
	root.add_child(ui)
	var started: Array[int] = []
	if not guard:
		var exe := ProjectSettings.globalize_path("res://bin/tamberlight-server" + (".exe" if OS.has_feature("windows") else ""))
		started.append(OS.create_process(exe, ["--port", str(PORT), "--bind", "127.0.0.1", "--test", "--players", "2", "--start", "vantry:18,10",
			"--save", OS.get_user_data_dir().path_join("server_guard"), "--data", ProjectSettings.globalize_path("res://../data")]))
		await create_timer(1.5).timeout
	root.get_node("Game").connect_to("127.0.0.1:%d" % PORT, "Bo" if guard else "Sam")
	await _until(func() -> bool: return ui.state.connected and ui.state.money != null and ui.state.deals.get("open", false))
	_say(ui.state.deals.get("open", false), "on the server, with %s credits" % ui.state.money)
	if ok:
		if guard:
			await _keep_watch()
		else:
			await _hire(started)
	started.reverse()
	started.map(func(pid: int) -> void: OS.kill(pid))
	print("%s LIVE GUARD %s" % [who, "OK" if ok else "FAILED"])
	quit(0 if ok else 1)


func _hire(started: Array[int]) -> void:
	await _first_job()
	var purse: int = ui.state.money
	ui.open("contract")
	await _until(func() -> bool: return not ui.screen.waiting)
	ui.screen.group = ui.screen.GUARD
	ui.screen._pick("")
	ui.screen.minutes = MINUTES
	ui.screen.refresh()
	_press("Post it, and set %d credits aside" % PAY)
	await _until(func() -> bool: return not ui.screen.waiting)
	_say(ui.state.money == purse - PAY, "posted, with %d set aside. %s" % [purse - ui.state.money, ui.screen.answer])
	ui.close_all()
	# The second player has a folder of their own, so they are someone else.
	OS.set_environment("XDG_DATA_HOME", OS.get_user_data_dir().path_join("second"))
	started.append(OS.create_process(OS.get_executable_path(), ["--headless", "--path", ProjectSettings.globalize_path("res://"), "-s", "res://ui/tests/live_guard.gd", "--", "--guard"]))
	await _until(func() -> bool: return not OS.is_process_running(started[-1]), MINUTES * 60.0 + 60.0)
	_say(not OS.is_process_running(started[-1]) and OS.get_process_exit_code(started[-1]) == 0, "the bodyguard says it went well")
	_say(ui.state.money == purse - PAY, "it cost %d in all" % (purse - ui.state.money))


func _keep_watch() -> void:
	var purse: int = ui.state.money
	ui.open("contract")
	await _until(func() -> bool: return not ui.screen.waiting)
	var open: Array = ui.state.deals["contracts"]["open"]
	_say(open.size() == 1, "one contract to sign: %s" % [open])
	if open.is_empty():
		return
	ui.screen._pick(str(open[0]["id"]) if ui.screen.chosen is String else open[0]["id"])
	ui.screen.refresh()
	_press("Sign")
	await _until(func() -> bool: return not ui.state.jobs.is_empty())
	var job := func() -> Dictionary: return ui.state.jobs[0] if not ui.state.jobs.is_empty() else {}
	_say(job.call().get("guard", 0) != 0, "signed. %s, %s, to stay near %s" % [job.call().get("title"), job.call().get("notes"), job.call().get("guard")])
	ui.close_all()
	var last := ""
	var end := Time.get_ticks_msec() + (MINUTES * 60 + 30) * 1000
	while not job.call().is_empty() and Time.get_ticks_msec() < end:
		if job.call()["now"] != last:
			last = job.call()["now"]
			print("       %s after %d s: %s" % [who, Time.get_ticks_msec() / 1000, last])
		await process_frame
	await _until(func() -> bool: return ui.state.money != purse)
	_say(job.call().is_empty() and ui.state.money == purse + PAY, "paid %d" % (ui.state.money - purse))


## Nobody hires anybody before they finished a job, so this skips through a short one, as the test menu would.
func _first_job() -> void:
	var game := root.get_node("Game")
	game.request(TryList.ask(["job", "repair_sparks_in_the_street"]))
	await _until(func() -> bool: return ui.state.jobs.size() == 1)
	for i in 20:
		if ui.state.jobs.is_empty():
			break
		game.request({"type": "Test", "value": "Skip"})
		await create_timer(0.3).timeout
	_say(ui.state.jobs.is_empty(), "a first job is done")


func _press(words: String) -> void:
	for c in ui.screen._foot.get_children():
		if c is Button and c.text == words and not c.disabled:
			c.pressed.emit()
			return
	_say(false, "no button says \"%s\", only %s" % [words, ui.screen._foot.get_children().filter(func(c: Node) -> bool: return c is Button).map(func(b: Button) -> String: return b.text)])


func _until(what: Callable, seconds := 10.0) -> void:
	var end := Time.get_ticks_msec() + seconds * 1000
	while not what.call() and Time.get_ticks_msec() < end:
		await process_frame


func _say(good: bool, what: String) -> void:
	print("%s %s %s" % ["ok   " if good else "FAIL ", who, what])
	ok = ok and good
