extends UiTest


func _open(screen: UiScreen, context := "menu") -> UiScreen:
	UiServersScreen.path = "user://test_servers.cfg"
	DirAccess.remove_absolute(ProjectSettings.globalize_path(UiServersScreen.path))
	tree.root.size = Vector2i(UiStyle.REF) # headless windows start tiny
	var s := UiState.new()
	s.context = context
	screen.setup(s, UiGameLink.new(s), UiControls.new())
	tree.root.add_child(screen)
	await frames(3)
	return screen


func _shut(screen: UiScreen) -> void:
	screen.link.free()
	screen.controls.free()
	screen.free()
	for p in [UiServersScreen.path, UiSettings.shared().path]:
		DirAccess.remove_absolute(ProjectSettings.globalize_path(p))


func _press(action: String) -> void:
	for down in [true, false]:
		var e := InputEventAction.new()
		e.action = action
		e.pressed = down
		tree.root.push_input(e)
	await frames(1)


func _owner() -> Control:
	return tree.root.gui_get_focus_owner()


## Everything focusable must be reachable with only the four directions.
func _walk(screen: UiScreen, label: String) -> void:
	var want: Array[Control] = []
	for c in screen.find_children("*", "Control", true, false):
		if c.focus_mode == Control.FOCUS_ALL and c.is_visible_in_tree() and not (c is BaseButton and c.disabled):
			want.append(c)
	check(_owner() != null and screen.is_ancestor_of(_owner()), label + ": something has focus at the start")
	var seen := {_owner(): true}
	var todo := [_owner()]
	while not todo.is_empty():
		var at: Control = todo.pop_back()
		if at == null: continue
		for side in [SIDE_TOP, SIDE_BOTTOM, SIDE_LEFT, SIDE_RIGHT]:
			# Setting rows use left and right to change the value.
			if at is UiSettingsScreen.Row and at.kind != "bind" and side in [SIDE_LEFT, SIDE_RIGHT]: continue
			var n := at.find_valid_focus_neighbor(side)
			if n != null and not seen.has(n):
				seen[n] = true
				todo.append(n)
	for c in want:
		check(seen.has(c), "%s: cannot reach %s" % [label, c.text if c is Button else c.key if c is UiSettingsScreen.Row else str(c)])


func test_focus_reaches_everything() -> void:
	for made in [UiTitleScreen, UiServersScreen, UiPauseScreen, UiCreditsScreen]:
		var s := await _open(made.new())
		await _walk(s, made.get_global_name())
		_shut(s)
	var s: UiSettingsScreen = await _open(UiSettingsScreen.new())
	for p in UiSettingsScreen.page_names():
		s.open_page(p)
		await frames(2)
		s.first_focus()
		await _walk(s, p)
	_shut(s)


func test_nothing_cut_at_double_text() -> void:
	UiSettings.shared().set_value("text_scale", 2.0)
	for made in [UiTitleScreen, UiServersScreen, UiPauseScreen, UiSettingsScreen, UiCreditsScreen]:
		var s := await _open(made.new())
		var pages: Array = [""]
		if s is UiSettingsScreen: pages = UiSettingsScreen.page_names()
		for p in pages:
			if p != "":
				s.open_page(p)
				await frames(2)
			for l in s.find_children("*", "Label", true, false):
				if not l.is_visible_in_tree(): continue
				var r: Rect2 = l.get_global_rect()
				check(r.position.x >= -1 and r.end.x <= tree.root.get_visible_rect().size.x + 1, "%s %s: '%s' runs off the side" % [made.get_global_name(), p, l.text.left(30)])
				check(l.size.x + 1 >= l.get_minimum_size().x, "%s: '%s' is squeezed" % [p, l.text.left(30)])
			for b in s.find_children("*", "Button", true, false):
				var sc := b.get_parent()
				while sc != null and not (sc is ScrollContainer): sc = sc.get_parent()
				if sc != null:
					check(b.get_global_rect().end.x <= sc.get_global_rect().end.x + 1, "%s %s: button '%s' is cut" % [made.get_global_name(), p, b.text])
		_shut(s)


func test_hints_name_the_device_in_hand() -> void:
	var s := await _open(UiSettingsScreen.new())
	var caps := func() -> Array: return s.hints.get_children().filter(func(c: Node) -> bool: return c is UiKeyHint and c.visible).map(func(k: UiKeyHint) -> String: return k.fixed)
	same(caps.call(), ["Enter", "Left / Right", "Page Up / Down", "Esc"], "keyboard")
	s.controls._use_device("pad")
	same(caps.call(), ["A", "D-pad", "LB / RB", "B"], "controller")
	s.controls._use_device("stick")
	same(caps.call(), ["Button 1", "Hat", "Button 2"], "flight stick")
	_shut(s)


func test_title_words() -> void:
	var t: UiTitleScreen = await _open(UiTitleScreen.new())
	var went := []
	t.go.connect(func(w: String) -> void: went.append(w))
	t.play_here.connect(func(n: String) -> void: went.append("play " + n))
	t.test_here.connect(func(n: String, fresh: bool) -> void: went.append("test %s %s" % [n, fresh]))
	for b in t.find_children("*", "Button", true, false):
		b.pressed.emit()
	same(went, ["play Pilot", "servers", "settings", "credits", "quit"], "each word goes somewhere")
	went.clear()
	t.confirm.no.pressed.emit()
	same(went, ["test Pilot false"], "going on in the test world is the safe answer")
	t._chosen("Test mode")
	t.confirm.yes.pressed.emit()
	same(went[-1], "test Pilot true", "and a new one the other")
	t._chosen("Test mode")
	check(t.back() and went.size() == 2, "back out of it starts nothing")
	_shut(t)


func test_addresses() -> void:
	var good := {
		" 192.168.1.20 ": "192.168.1.20", "Play.Example.org:7000": "play.example.org:7000", "localhost": "localhost",
		"::1": "::1", "[::1]:7000": "[::1]:7000", "[2001:db8::5]": "2001:db8::5", "my-pc:65535": "my-pc:65535"}
	for a in good:
		var r := UiServersScreen.parse_address(a)
		same(r["error"], "", a)
		same(r["text"], good[a], a)
	for a in ["", "   ", "https://example.org", "example.org/x", "1.2.3", "300.1.1.1", "two words", "a:0", "a:70000", "a:port", "a:",
			"[::1", "[::1]7000", "[nope]", "1:2:3", "-bad.org", "bad-.org", "a..b", "a:-5", "x".repeat(300)]:
		check(UiServersScreen.parse_address(a)["error"] != "", "refused: '%s'" % a)


func test_names() -> void:
	same(UiServersScreen.clean_name("  Sam   the  Pilot "), "Sam the Pilot", "tidied")
	same(UiServersScreen.clean_name("S"), "", "too short")
	same(UiServersScreen.clean_name("x".repeat(25)), "", "too long")


func test_join_and_recent() -> void:
	var s: UiServersScreen = await _open(UiServersScreen.new())
	var asked := []
	s.join.connect(func(a: String, n: String) -> void: asked.append([a, n]))
	s.host.connect(func(n: String) -> void: asked.append(["host", n]))
	s.stop.connect(func() -> void: asked.append("stop"))
	s.join_button.pressed.emit()
	same(asked, [], "no name, no join")
	s.name_edit.text = "Sam"
	s.address_edit.text = "bad address"
	s.join_button.pressed.emit()
	same(asked, [], "bad address, no join")
	s.address_edit.text = "10.0.0.2:7000"
	s.join_button.pressed.emit()
	s.join_button.pressed.emit()
	same(asked, [["10.0.0.2:7000", "Sam"]], "joined once, even when pressed twice")
	check(s.back(), "back stops the attempt first")
	same(asked[-1], "stop", "and says so")
	s.host_button.pressed.emit()
	same(asked[-1], ["host", "Sam"], "hosting")
	s.set_busy(false)
	check(not s.back(), "then back leaves")
	for i in 9:
		UiServersScreen.remember("10.0.0.%d" % i, "Sam")
	same(UiServersScreen.recent().size(), UiServersScreen.KEEP, "short list")
	same(UiServersScreen.recent()[0], "10.0.0.8", "newest first")
	UiServersScreen.forget("10.0.0.8")
	same(UiServersScreen.recent()[0], "10.0.0.7", "forgotten")
	same(UiServersScreen.saved_name(), "Sam", "name kept")
	_shut(s)


func test_leaving_needs_an_answer() -> void:
	var p: UiPauseScreen = await _open(UiPauseScreen.new())
	var left := [0]
	p.leave_game.connect(func() -> void: left[0] += 1)
	p._ask_leave()
	await frames(1)
	same(_owner(), p.confirm.no, "the safe answer has focus")
	for a in ["ui_up", "ui_down", "ui_left", "ui_left", "ui_focus_next"]:
		await _press(a)
		check(p.confirm.is_ancestor_of(_owner()), "focus stays in the question after " + a)
	check(p.back(), "back closes the question")
	await frames(1)
	same(left[0], 0, "and does not leave")
	check(_owner() != null, "focus returns")
	p._ask_leave()
	p.confirm.yes.pressed.emit()
	same(left[0], 1, "yes leaves")
	_shut(p)


func test_bring_me_back_is_for_people_on_foot_and_asks_first() -> void:
	var p: UiPauseScreen = await _open(UiPauseScreen.new())
	var texts := func(s: UiPauseScreen) -> Array: return s.find_children("*", "Button", true, false).map(func(b: Button) -> String: return b.text)
	check(not "Bring me back" in texts.call(p), "not from a seat")
	_shut(p)
	p = await _open(UiPauseScreen.new(), "foot")
	check("Bring me back" in texts.call(p), "on foot")
	var asked := [0]
	p.bring_back.connect(func() -> void: asked[0] += 1)
	p._ask_back()
	same(asked[0], 0, "asks first")
	p.confirm.yes.pressed.emit()
	same(asked[0], 1, "yes")
	_shut(p)


func test_leaving_says_what_happens_to_the_world() -> void:
	for solo in [true, false]:
		var p: UiPauseScreen = await _open(UiPauseScreen.new())
		p.state.solo = solo
		for ask in [p._ask_leave, p._ask_quit]:
			ask.call()
			var words := " ".join(p.confirm.find_children("*", "Label", true, false).map(func(l: Label) -> String: return l.text))
			same("carries on without you" in words, not solo, "a shared world goes on, single player: %s" % solo)
			same("stops until you come back" in words, solo, "our own waits, single player: %s" % solo)
			UiPauseScreen.Confirm.dismiss(p.confirm)
			await frames(1)
		_shut(p)


func test_a_host_is_told_what_friends_type_in() -> void:
	var p := UiPauseScreen.new()
	p.state = UiState.new()
	p.state.open_port = 28250
	var words := p._how_to_join(["127.0.0.1", "fe80:0:0:0:1:2:3:4", "169.254.1.1", "172.40.0.1", "192.168.1.20", "10.0.0.5"])
	same("can join at 192.168.1.20 or 10.0.0.5." in words and "28250" in words, true, words)
	same("28250" in p._how_to_join(["127.0.0.1"]), true, "no known address")
	var networks := [{"name": "3", "friendly": "vEthernet (WSL)", "addresses": ["172.20.0.1"]}, {"name": "docker0", "friendly": "docker0", "addresses": ["172.17.0.1"]},
		{"name": "5", "friendly": "Wi-Fi", "addresses": ["192.168.1.20"]}]
	same(p._own_addresses(networks), PackedStringArray(["192.168.1.20"]), "not the networks inside this computer")
	same("stops for everyone" in p._what_is_kept(), true, "hosting ends with the host")
	p.free()


func test_settings_rows() -> void:
	var s: UiSettingsScreen = await _open(UiSettingsScreen.new())
	var opts := UiSettings.shared()
	var shown := 0
	for p in UiSettings.pages():
		s.open_page(p)
		shown += s.rows.size()
	same(shown, UiSettings.SPEC.size(), "every setting has a row")
	s.open_page("Reading")
	await frames(1)
	s.rows["text_scale"].grab_focus()
	await _press("ui_right")
	same(opts.get_value("text_scale"), 1.1, "right makes text bigger")
	same(s.rows["text_scale"].value_text(), "110%", "and says so")
	s.rows["subtitles"].grab_focus()
	await _press("ui_accept")
	same(opts.get_value("subtitles"), false, "accept switches")
	s._save()
	var again := UiSettings.new()
	again.path = opts.path
	again.load_file()
	same(again.get_value("subtitles"), false, "saved")
	s._ask_reset()
	s.confirm.yes.pressed.emit()
	same(opts.get_value("subtitles"), true, "page put back")
	await frames(1)
	s.open_page("Controls")
	await frames(1)
	s.rows["layout"].grab_focus()
	await _press("ui_right")
	same(opts.get_value("layout"), "standard", "layout waits for an answer")
	s.confirm.yes.pressed.emit()
	same(opts.get_value("layout"), "left", "then changes")
	same(UiBindings.shared().get_binding("use", "keys"), "key:E", "with its keys")
	_shut(s)


func test_rebinding() -> void:
	var s: UiSettingsScreen = await _open(UiSettingsScreen.new())
	var b := UiBindings.shared()
	s.open_page("keys")
	await frames(1)
	s.rows["lamp"].grab_focus()
	await _press("ui_accept")
	check(s.is_listening(), "listening")
	tree.root.push_input(key(KEY_F))
	same(b.get_binding("lamp", "keys"), "key:F", "lamp is F")
	check("Use or pick up" in s._note.text, "names what lost its key: " + s._note.text)
	check(s._missing.visible and "Use or pick up" in s._missing.text, "and lists it as empty")
	check(s.is_listening(), "root still ignores that same press")
	await frames(4)
	check(not s.is_listening(), "then not")

	s.listen("gear")
	tree.root.push_input(key(KEY_ESCAPE))
	same(b.get_binding("gear", "keys"), "key:G", "Esc cancels")
	check(s.back(), "and the same Esc does not close the screen")
	s.listen("gear")
	s._process(UiSettingsScreen.LISTEN_SECONDS + 1.0)
	same(b.get_binding("gear", "keys"), "key:G", "time out changes nothing")

	s._pick_device("pad")
	s.listen("gear")
	tree.root.push_input(key(KEY_K))
	same(b.get_binding("gear", "keys"), "key:G", "wrong device ignored")
	tree.root.push_input(axis(JOY_AXIS_RIGHT_X, 0.2))
	check(s._listening != "", "noise ignored")
	tree.root.push_input(pad_button(JOY_BUTTON_RIGHT_SHOULDER))
	check(s._listening != "", "a held button waits for a partner")
	tree.root.push_input(pad_button(JOY_BUTTON_Y))
	same(b.get_binding("gear", "pad"), "pad:rb+y", "a pair")
	s.listen("gear")
	tree.root.push_input(pad_button(JOY_BUTTON_GUIDE))
	tree.root.push_input(pad_button(JOY_BUTTON_GUIDE, false))
	same(b.get_binding("gear", "pad"), "pad:guide", "one button alone")

	s._pick_device("stick")
	s.listen("pitch_up")
	s._rest["7/3"] = 0.9
	tree.root.push_input(axis(3 as JoyAxis, 0.95, false))
	check(s._listening != "", "a lever resting at one end is not a choice")
	tree.root.push_input(axis(2 as JoyAxis, -0.9, false))
	same(b.get_binding("pitch_up", "stick"), "stick:a2-", "stick axis")
	s._pick_device("keys")
	s._wipe("menu")
	same(b.get_binding("menu", "keys"), "key:Escape", "menu key stays")
	_shut(s)


func test_credits_have_licences() -> void:
	var c: UiCreditsScreen = await _open(UiCreditsScreen.new())
	for want in [["Barlow fonts", "SIL OPEN FONT LICENSE"], ["Godot Engine", "Permission is hereby granted"], ["Libraries in Godot", "FreeType"]]:
		c.open_page(want[0])
		var all := ""
		for l in c._text.get_children():
			all += l.text
		check(want[1].to_lower() in all.to_lower(), "%s shows its text" % want[0])
	_shut(c)


func _all_words(under: Node) -> String:
	var out := PackedStringArray()
	for c in under.find_children("*", "Control", true, false):
		if (c is Label or c is Button) and c.is_visible_in_tree():
			out.append(c.text)
	return " | ".join(out)


func test_the_job_board_takes_only_an_answer_for_an_answer() -> void:
	var j := UiJobsScreen.new()
	await _open(j, "foot")
	j.state.take({"connected": true, "offers": [{"id": 1, "title": "Tea", "pay": 900}]})
	j.waiting = 1
	j.state.notice.emit("The hull took a knock, 80% left", "attention")
	same([j.waiting, j.answer], [1, ""], "a knock is no answer")
	j.state.notice.emit(UiWords.refusal("Gone"), "attention")
	same([j.waiting, j.answer], [null, UiWords.refusal("Gone")], "a refusal is")
	j.take()
	same(j.waiting, null, "nor is there a wait for what could not be sent")
	check(j.answer != "", "which it says: " + j.answer)
	_shut(j)


func test_the_job_board_offers_only_what_is_there() -> void:
	for where: String in ["Corrin Ring", "Vantry", "Rimwatch", "Open space"]:
		var j := UiJobsScreen.new()
		await _open(j, "foot")
		j.state.take({"connected": true, "place": where, "deals": {"open": true}, "making": {"open": true}})
		var port := where in ["Corrin Ring", "Vantry"]
		var words := _all_words(j)
		same(["Workshop |" in words + " |", "Buy and sell" in words, "workshops at Corrin Ring and Vantry" in words], [port, port, not port], where)
		check("Player contracts" in words and "Against the law" in words and "Pay, credits" in words, "what is everywhere")
		check("no jobs open" in words and "runs short" in words and "another port" in words, "why it is empty and what to do")
		_shut(j)


func test_the_map_offers_to_fly_along_with_a_friend() -> void:
	var m := UiMapScreen.new()
	await _open(m, "pilot")
	var g := AlongGame.new()
	m.link.game = g
	m.state.take({"place": "Corrin Ring", "here": "corrin", "places": {"oru": {"trip_min": 9.0, "fuel": 0.3}},
		"shell": {"with": [], "leads": false, "offers": [{"ship": 7, "name": "Ann", "to": "Vantry"}]}})
	m.view.select("oru")
	await frames(2)
	same(m._along.map(func(b: Button) -> String: return b.text), ["Fly along with Ann to Vantry"], "offered")
	m._along[0].pressed.emit()
	same(g.asked, [{"type": "FlyAlong", "with": 7}], "asked")
	m.state.take({"burn": {"to": "Oru", "state": "align", "waits": true}, "shell": {"with": ["Ann"], "leads": false, "offers": []}})
	await frames(2)
	same(m._along.map(func(b: Button) -> String: return b.text), ["Do not fly along with Ann"], "and a way out")
	m._along[0].pressed.emit()
	same(g.asked[-1], "", "which gives up the course")
	m.state.take({"shell": {}, "burn": {}})
	await frames(2)
	same(m._along.size(), 0, "nothing to offer")
	_shut(m)
	g.free()


class AlongGame:
	extends Node
	var asked := []
	func request(a: Dictionary) -> int:
		asked.append(a)
		return asked.size()
	func set_course(place: String) -> int:
		asked.append(place)
		return asked.size()


func test_the_map_says_why_not() -> void:
	var m := UiMapScreen.new()
	await _open(m, "pilot")
	m.view.select("oru")
	check(m._go.disabled and "until your position is known" in _all_words(m._foot), "no course from nowhere")
	var went := []
	m.course_chosen.connect(func(to: String) -> void: went.append(to))
	m._choose()
	same(went, [], "nor with the key")
	check("Back" in _all_words(m.hints), "how to leave")
	m.state.take({"place": "Corrin Ring", "here": "corrin", "ship": {"fuel": 0.1}, "wick": {"glass": 1.0}, "places": {
		"oru": {"trip_min": 9.0, "fuel": 0.3, "wick": {"cost": 9.0, "trouble": "no_glass"}},
		"sill": {"note": "Something is in the way from here. Fly round it first.", "wick": {"trouble": "blocked"}},
		"hale": {"trip_min": 9.0, "fuel": 0.05, "wick": {"cost": 0.5, "trouble": ""}}}})
	await frames(2)
	var words := _all_words(m._foot)
	check("Not enough fuel" in words and "Not enough lampglass" in words and not m._go.disabled, "both reasons, by the buttons: " + words)
	m.view.select("sill")
	words = _all_words(m._foot)
	check("in the way from here" in words and "in the way of a crossing" in words, "blocked: " + words)
	m.view.select("hale")
	same(_all_words(m._foot), "Set course | Cross with the Wick", "nothing in the way, nothing said")
	_shut(m)
