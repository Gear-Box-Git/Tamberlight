extends "res://combat/tests/board.gd"
## Takes the job of bringing in a wreck in the running game, from the test menu's own row: it is on the board
## without anybody putting it there, its steps can be read, and a marker leads to her. Prints WRECK OK. Under a minute.
##
##   XDG_DATA_HOME=$(mktemp -d) godot --headless --path client -s res://combat/tests/wreck.gd
##
## With a screen, `-- --pictures=FOLDER` saves what the player sees.


func _run() -> void:
	for a in OS.get_cmdline_user_args():
		if a.begins_with("--pictures="):
			pictures = a.trim_prefix("--pictures=")
	RenderingServer.render_loop_enabled = false
	game = root.get_node("Game")
	boot = load("res://boot/boot.tscn").instantiate()
	root.add_child(boot)
	game.replied.connect(func(_seq: int, why: String) -> void:
		if why != "": print("refused: ", why))
	await _wait(0.5)
	boot.ui.screen.test_here.emit("Tester", true)
	await _until(func() -> bool: return boot.ui.state.connected and boot.ui.state.testing, 60)
	await _wait(1.0)
	var row: Dictionary = TryList.ALL.filter(func(r: Dictionary) -> bool: return r["title"] == "Bring in a wreck")[0]
	say(TryList.ready(row, game.has_preview), "it can be tried")
	for ask: Array in row["asks"]:
		game.request(TryList.ask(ask))
		await _wait(0.4)
	var hers := func(j: Dictionary) -> bool: return j["title"] == "Bring in a wrecked Wren"
	await _until(func() -> bool: return boot.ui.state.offers.any(hers), 20)
	var offers: Array = boot.ui.state.offers.filter(hers)
	say(offers.size() == 1, "on the board by itself")
	if offers.is_empty():
		await _end()
		return
	say(offers[0]["about"].contains("near Corrin Ring") and offers[0]["pay"] == 600, "%s, %s credits" % [offers[0]["about"], offers[0]["pay"]])
	game.request({"type": "AcceptJob", "offer": offers[0]["id"]})
	await _until(func() -> bool: return boot.ui.state.jobs.any(hers), 10)
	await _wait(3.0)
	var job: Dictionary = boot.ui.state.jobs.filter(hers)[0]
	say(job["steps"].size() == 4 and job["now"] == "Find the wrecked Wren", "now: %s" % job["now"])
	var marks: Array = game.local_state().get("markers", [])
	say(marks.any(func(m: Dictionary) -> bool: return m.get("text", m.get("name", "")) in ["Plain Dealing", "No Receipt", "Good Neighbour"]), "a marker leads to her: %s" % [marks])
	await _picture("1_marker")
	await _end()


func _end() -> void:
	print("WRECK OK" if ok else "WRECK FAILED")
	game.leave()
	await _wait(0.5)
	boot.queue_free()
	await _wait(0.5)
	quit(0 if ok else 1)
