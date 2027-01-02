extends SceneTree
## Two players become friends, party up, talk and lend a ship through the real screens, on a real server
## as everybody starts it. About 15 seconds. It starts itself again as the second player.
##
##   XDG_DATA_HOME=$(mktemp -d) godot --headless --path client -s res://ui/tests/live_people.gd
##
## Needs both programs in client/bin, like live.gd.

const PORT := 28313

var ui: CanvasLayer ## a UiRoot, but naming it here would load it before the Game node is known
var ok := true
var heard: Array = []
var second := "bob" in OS.get_cmdline_user_args()


func _initialize() -> void:
	_run.call_deferred()


func _run() -> void:
	if FileAccess.file_exists("user://identity.txt"):
		print("FAIL  Set XDG_DATA_HOME to an empty folder first. This one belongs to a real player.")
		quit(1)
		return
	UiSettings.shared().path = "user://test_settings.cfg"
	UiBindings.shared().path = "user://test_settings.cfg"
	ui = load("res://ui/ui_root.tscn").instantiate()
	root.add_child(ui)
	ui.state.said.connect(func(d: Dictionary) -> void: heard.append([d["who"], d["text"]]))
	var pids: Array = []
	if not second:
		var exe := ProjectSettings.globalize_path("res://bin/tamberlight-server" + (".exe" if OS.has_feature("windows") else ""))
		pids.append(OS.create_process(exe, ["--port", str(PORT), "--bind", "127.0.0.1", "--start", "seat",
			"--save", OS.get_user_data_dir().path_join("server_people"), "--data", ProjectSettings.globalize_path("res://../data")]))
		await create_timer(1.5).timeout
		var home := OS.get_user_data_dir().path_join("bob")
		DirAccess.make_dir_recursive_absolute(home)
		# Not OS.set_environment: a child does not get what that sets. So this runs on Linux only.
		pids.append(OS.create_process("env", ["XDG_DATA_HOME=" + home, OS.get_executable_path(), "--headless", "--path", ProjectSettings.globalize_path("res://"), "-s", "res://ui/tests/live_people.gd", "--", "bob"]))
	root.get_node("Game").connect_to("127.0.0.1:%d" % PORT, "Bob" if second else "Ann")
	await _until(func() -> bool: return ui.state.connected and ui.state.social.get("open", false))
	_say(ui.state.social.get("open", false), "the server says it is open")
	if second:
		await _bob()
	else:
		await _ann()
	for p: int in pids:
		OS.kill(p)
	print("LIVE PEOPLE OK" if ok else "LIVE PEOPLE FAILED")
	quit(0 if ok else 1)


func _ann() -> void:
	ui.open("people")
	var s: UiPeopleScreen = ui.screen
	await _until(func() -> bool: return "Bob" in ui.link.names.values())
	_say("Bob" in ui.link.names.values(), "Bob is in sight")
	_group(UiPeopleScreen.NEAR)
	_press("Ask to be friends")
	await _until(func() -> bool: return not ui.state.social["friends"].is_empty())
	_say(ui.state.social["friends"].size() == 1 and ui.state.social["friends"][0]["online"], "friends with %s. %s" % [ui.state.social["friends"], s.answer])
	_group(UiPeopleScreen.FRIENDS)
	_press("Invite to your party")
	await _until(func() -> bool: return ui.state.crew.size() == 2)
	_say(ui.state.crew.size() == 2, "the crew list has both: %s" % [ui.state.crew])
	await _until(func() -> bool: return ui.state.crew.size() == 2 and ui.state.crew[1]["where"] != "" and ui.state.crew[1]["doing"] != "")
	_say(ui.state.crew[1]["where"] == "Corrin Ring" and ui.state.crew[1]["doing"] == "Flying", "and where Bob is")
	ui.link.look_up_trips()
	var ring: Dictionary = ui.state.places.get("corrin", {})
	_say(ring.get("crew") == ["Bob"] and ui.state.places["oru"]["crew"] == [], "the map has him at the same place: %s" % ring)
	_group(UiPeopleScreen.PARTY)
	_press("Let the party fly your ships")
	await _until(func() -> bool: return ui.state.social["lends"])
	_say(ui.state.social["lends"], "ships are lent")
	await _until(func() -> bool: return not s.waiting)
	_press("Mark where you are")
	await _until(func() -> bool: return not s.waiting)
	_say(s.answer == "", "marked. %s" % s.answer)
	ui.link.say("Ready?", "Party")
	await _until(func() -> bool: return ["Bob", "Ready."] in heard)
	_say(["Bob", "Ready."] in heard, "party talk both ways: %s" % [heard])
	_group(UiPeopleScreen.FRIENDS)
	_row("add")
	for c in s._foot.get_children():
		if c is LineEdit:
			c.text_changed.emit("Nobody")
	_press("Ask them")
	await _until(func() -> bool: return not s.waiting)
	_say(s.answer.begins_with("Nobody with that name"), "a refusal is told: %s" % s.answer)
	_say("Others know you as Ann" in s._sub.text, "and what others call her: %s" % s._sub.text)
	_group(UiPeopleScreen.LESSONS)
	_press("Ask for a mentor")
	await _until(func() -> bool: return ui.state.social["lessons"]["asking"] and not s.waiting)
	_say(ui.state.social["lessons"]["asking"] and not ui.state.social["lessons"]["may_teach"], "Ann waits for a mentor, and is too new to teach")


func _bob() -> void:
	await _until(func() -> bool: return not UiPeopleScreen.waiting_for(ui.state).is_empty())
	ui.open("people")
	_press("Say yes")
	await _until(func() -> bool: return ui.state.social.get("invites", []).size() > 0)
	_group(UiPeopleScreen.WAITING)
	_press("Join")
	await _until(func() -> bool: return ["Ann", "Ready?"] in heard)
	# The others are told within a second.
	var marked := func() -> bool: return ui.state.markers.any(func(m: Dictionary) -> bool: return m["name"] == "Ann's mark")
	await _until(marked)
	_say(ui.state.markers.any(func(m: Dictionary) -> bool: return m["name"] == "Ann's mark"), "Bob sees the mark: %s" % [ui.state.markers.map(func(m: Dictionary) -> String: return m["name"])])
	_say(ui.state.social["parties"][0]["members"].any(func(m: Dictionary) -> bool: return m["name"] == "Ann" and m["lends"]), "and that Ann lends her ships")
	if ok:
		ui.link.say("Ready.", "Party") # Ann fails without it
	await create_timer(3.0).timeout


func _group(name: String) -> void:
	for c in ui.screen._side.get_children():
		if c.get_meta("key", "") == "group:" + name:
			c.grab_focus()
			c.pressed.emit()
			return
	_say(false, "no group called %s" % name)


func _row(key: String) -> void:
	for c in ui.screen._rows.get_children():
		if c.get_meta("key", "") == key:
			c.grab_focus()
			return
	_say(false, "no row called %s" % key)


func _press(words: String) -> void:
	for c in ui.screen._foot.get_children():
		if c is Button and c.text == words and not c.disabled:
			c.pressed.emit()
			return
	_say(false, "no button says \"%s\", only %s" % [words, ui.screen._foot.get_children().filter(func(c: Node) -> bool: return c is Button).map(func(b: Button) -> String: return b.text)])


func _until(what: Callable) -> void:
	var end := Time.get_ticks_msec() + 15000
	while not what.call() and Time.get_ticks_msec() < end:
		await process_frame


func _say(good: bool, what: String) -> void:
	print("ok    " if good else "FAIL  ", "Bob: " if second else "Ann: ", what)
	ok = ok and good
