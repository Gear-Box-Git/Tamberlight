extends SceneTree
## Plays the interface against real servers: a full server, a silent address, a dropped
## connection, a server that never comes back, a different server at the same address, being
## signed in twice, and playing here. Takes about three minutes; `-- quick` leaves out the
## two minute wait for a server that never comes back.
##
##   XDG_DATA_HOME=$(mktemp -d) godot --headless --path client -s res://ui/tests/live.gd
##
## It needs both programs in client/bin (tools/build/build.py puts them there) and an empty
## player folder, because it makes several players. run.gd does not include it.

const PORT := 28311
const ADDRESS := "127.0.0.1:28311"

var ui: Node ## a UiRoot. Naming it here would load it before Godot knows the name Game.
var game: Node
var ok := true
var _servers: Array[int] = []


func _initialize() -> void:
	_run.call_deferred()


func _run() -> void:
	if FileAccess.file_exists("user://identity.txt"):
		print("FAIL  Set XDG_DATA_HOME to an empty folder first. This one belongs to a real player.")
		quit(1)
		return
	UiSettings.shared().path = "user://test_settings.cfg"
	UiBindings.shared().path = "user://test_settings.cfg"
	game = root.get_node("Game")
	ui = load("res://ui/ui_root.tscn").instantiate()
	root.add_child(ui)
	await _wait(0.3)
	_say(ui.screen_name == "title", "title screen first")

	print("-- a full server")
	var server := _serve("a", 1)
	await _wait(1.5)
	var other: Node = ClassDB.instantiate("GameLink")
	root.add_child(other)
	other.connect_to(ADDRESS, "Ari")
	await _until(func() -> bool: return other.local_state().get("connected", false), 10)
	DirAccess.rename_absolute("user://identity.txt", "user://ari.txt") # so that we are someone else
	ui.open("servers")
	_try(ADDRESS)
	await _until(func() -> bool: return not ui.screen.busy, 15)
	_say(ui.screen_name == "servers" and ui.screen.status.text == "The server is full.", "told: " + ui.screen.status.text)
	other.leave()

	print("-- joining")
	# Someone who leaves keeps their place for a while, so start again with more room.
	OS.kill(server)
	server = _serve("a", 4)
	await _wait(1.5)
	_try(ADDRESS)
	await _until(_playing, 15)
	_say(_playing() and ui.hud.visible, "in the game, HUD up, context %s, screen says: %s" % [ui.state.context, _status()])
	_say(not ui.state.ship.is_empty(), "ship: %s" % ui.state.ship)

	print("-- the server dies and comes back")
	ui.open("jobs")
	OS.kill(server)
	await _until(func() -> bool: return ui.state.retrying, 15)
	_say(ui.state.retrying and ui.state.connected and ui.screen_name == "jobs", "told it is being retried, still where we were")
	server = _serve("a", 4)
	var seen := {}
	ui.screen_changed.connect(func(n: String) -> void: seen[n] = true)
	await _until(func() -> bool: return not ui.state.retrying, 20)
	_say(ui.state.connected and not ui.state.retrying and not seen.has("title"), "back in the game without a trip to the title")
	_say("Connected again" in ui.hud.warnings.notices(), "and told so")
	await _wait(1.0)
	_say(ui.state.context in ["foot", "pilot"], "context " + ui.state.context)

	print("-- signed in from somewhere else")
	other.connect_to(ADDRESS, "Sam")
	await _until(func() -> bool: return ui.screen_name == "title", 10)
	_say(ui.screen_name == "title", "title says: " + _status())
	other.leave()
	other.free()
	await _wait(1.0)

	if not "quick" in OS.get_cmdline_user_args():
		print("-- the server dies for good")
		ui.open("servers")
		_try(ADDRESS)
		await _until(_playing, 15)
		OS.kill(server)
		await _until(func() -> bool: return ui.screen_name == "title", 150)
		_say(ui.screen_name == "title" and not ui.state.retrying, "title says: " + _status())

	print("-- nobody at the address")
	OS.kill(server)
	ui.open("servers")
	_try(ADDRESS)
	await _until(func() -> bool: return not ui.screen.busy, 20)
	_say(ui.screen.status.text.begins_with("The server did not answer."), "told: " + ui.screen.status.text)

	print("-- a different server at the same address")
	server = _serve("b", 4)
	await _wait(1.5)
	_try(ADDRESS)
	await _until(func() -> bool: return not ui.screen.busy, 15)
	_say(ui.screen.status.text.contains("different server"), "told: " + ui.screen.status.text)

	print("-- giving up while waiting, then a clean join")
	OS.kill(server)
	_try("127.0.0.1:1")
	ui.screen._stop()
	await _wait(0.5)
	_say(not ui.screen.busy and ui.screen.status.text == "Stopped.", "stopped")

	print("-- playing here")
	ui.close()
	ui.screen.play_here.emit("Sam")
	await _until(_playing, 20)
	_say(_playing(), "in the game, context " + ui.state.context)
	_say(ui.state.solo, "and it knows we are alone")
	_say(not ui.state.social.get("open", false), "so there are no friends or parties")
	await _wait(1.0)
	var time: float = game.local_state()["time"]
	if ui.state.context == "pilot":
		game.request({"type": "LeaveSeat"})
	await _until(func() -> bool: return ui.state.context == "foot", 5)
	ui.open("pause")
	ui.screen.bring_back.emit()
	ui.close()
	await _until(func() -> bool: return "You are back" in ui.hud.warnings.notices(), 14)
	_say("You are back" in ui.hud.warnings.notices(), "brought back when stuck: %s" % [ui.hud.warnings.notices()])
	ui.open("pause")
	ui.screen.leave_game.emit()
	await _wait(0.3)
	_say(ui.screen_name == "title" and _status() == "", "left cleanly")
	_say(not game.local_state().get("connected", false), "game stopped")
	var mine := _identity("user://solo/identity.txt")
	_say(mine != "" and mine != _identity("user://identity.txt"), "single player has a character of its own")
	_say(FileAccess.file_exists("user://solo/world/world.tlsave") and not DirAccess.dir_exists_absolute("user://world"), "and a world of its own; no shared one was made")

	print("-- hosting, which is another world")
	var before := FileAccess.get_md5("user://solo/world/world.tlsave")
	ui.screen.go.emit("servers")
	ui.screen.host.emit("Sam")
	await _until(_playing, 20)
	_say(_playing() and not ui.state.solo, "in the shared world")
	_say(ui.state.open_port == 28250, "open to friends at port %d" % ui.state.open_port)
	ui._leave()
	await _wait(0.3)
	_say(FileAccess.file_exists("user://world/world.tlsave"), "saved in its own place")
	_say(FileAccess.get_md5("user://solo/world/world.tlsave") == before, "single player untouched")

	print("-- back to single player")
	var shared := FileAccess.get_md5("user://world/world.tlsave")
	ui.close_all()
	ui.open("title")
	ui.screen.play_here.emit("Sam")
	await _until(_playing, 20)
	_say(_playing() and ui.state.solo and _identity("user://solo/identity.txt") == mine, "same character")
	await _wait(0.4) # less than the time played before, so a new world would show
	_say(game.local_state()["time"] > time, "same world: its clock went on from %.1f s to %.1f s" % [time, game.local_state()["time"]])
	ui._leave()
	await _wait(0.3)
	_say(FileAccess.get_md5("user://world/world.tlsave") == shared, "shared world untouched")
	for pid in _servers:
		OS.kill(pid)
	print("LIVE OK" if ok else "LIVE FAILED")
	quit(0 if ok else 1)


func _serve(world: String, players: int) -> int:
	var exe := ProjectSettings.globalize_path("res://bin/tamberlight-server" + (".exe" if OS.has_feature("windows") else ""))
	var pid := OS.create_process(exe, ["--port", str(PORT), "--bind", "127.0.0.1", "--players", str(players), "--start", "seat",
		"--save", OS.get_user_data_dir().path_join("server_" + world), "--data", ProjectSettings.globalize_path("res://../data")])
	_servers.append(pid)
	return pid


func _identity(path: String) -> String:
	return FileAccess.get_file_as_string(path) if FileAccess.file_exists(path) else ""


func _try(address: String) -> void:
	ui.screen.name_edit.text = "Sam"
	ui.screen.address_edit.text = address
	ui.screen._join()


func _playing() -> bool:
	return ui.state.connected and ui.screen_name in ["", "begin"] # a new player has a first job to choose


func _status() -> String:
	return ui.screen.status.text if ui.screen != null and "status" in ui.screen and ui.screen.status.visible else ""


func _until(what: Callable, seconds: float) -> void:
	var end := Time.get_ticks_msec() + seconds * 1000.0
	while not what.call() and Time.get_ticks_msec() < end:
		await process_frame


func _wait(s: float) -> void:
	await create_timer(s).timeout


func _say(good: bool, what: String) -> void:
	print("ok    " if good else "FAIL  ", what)
	ok = ok and good
