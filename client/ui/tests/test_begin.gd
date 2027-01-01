extends UiTest

const FakeGame := preload("res://ui/tests/test_root.gd").FakeGame


func _ui() -> UiRoot:
	tree.root.size = Vector2i(1440, 810)
	var ui: UiRoot = load("res://ui/ui_root.tscn").instantiate()
	tree.root.add_child(ui)
	ui.link.attach(FakeGame.new())
	return ui


func _now(ui: UiRoot, more: Dictionary) -> void:
	var now := {"connected": true, "context": "foot"}
	now.merge(more)
	ui.link.game.now = now
	await frames(3)


func _tap(ui: UiRoot, code: Key) -> void:
	ui.controls.feed(key(code))
	ui.controls.feed(key(code, false))
	await frames(3)


## A press as the menus hear it.
func _press(action: String) -> void:
	for down in [true, false]:
		var e := InputEventAction.new()
		e.action = action
		e.pressed = down
		tree.root.push_input(e)
	await frames(2)


func _words(n: Node) -> String:
	return " ".join(n.find_children("*", "Label", true, false).map(func(l: Label) -> String: return l.text))


func test_opens_by_itself_and_only_when_there_is_a_choice() -> void:
	var ui := _ui()
	await _now(ui, {"begin": []})
	same(ui.screen_name, "", "nothing to choose, nothing opens")
	await _now(ui, {"begin": UiDemo.begin()})
	same(ui.screen_name, "begin", "opens with the choice")
	await _tap(ui, KEY_ESCAPE)
	if ui.screen_name == "begin": # Back may step from the button to the list first
		await _tap(ui, KEY_ESCAPE)
	same(ui.screen_name, "", "Back closes it")
	await frames(3)
	same(ui.screen_name, "", "and it stays shut")
	ui.free()


func test_opens_when_the_choice_comes_with_the_connection() -> void:
	var ui := _ui()
	ui.state.take({"begin": UiDemo.begin(), "context": "foot", "connected": true})
	same(ui.screen_name, "begin", "open")
	ui.state.take({"connected": false})
	same(ui.screen_name, "title", "closed by the disconnect")
	check(ui.state.begin.is_empty(), "forgotten with the world")
	ui.free()


func test_not_over_another_screen() -> void:
	var ui := _ui()
	await _now(ui, {})
	ui.open("settings")
	await _now(ui, {"begin": UiDemo.begin()})
	same(ui.screen_name, "settings", "left alone")
	ui.close()
	await frames(3)
	same(ui.screen_name, "begin", "and comes up once that is closed")
	ui.close()
	same(ui.screen_name, "", "but only once")
	ui.free()


func test_every_entry_can_be_reached_and_says_its_facts() -> void:
	for size: float in [1.0, 2.0]:
		UiSettings.shared().set_value("text_scale", size)
		var ui := _ui()
		await _now(ui, {"begin": UiDemo.begin()})
		var s: UiBeginScreen = ui.screen
		same(s._rows.get_child_count(), 7, "a row each")
		for i in 7:
			var e: Dictionary = UiDemo.begin()[i]
			var f := ui.get_viewport().gui_get_focus_owner()
			same(str(f.get_meta("key")), e["key"], "reached by going down")
			var shown := _words(s._detail)
			for fact: String in [e["about"], e["ship"], e["maker"], e["ship_about"], e["job"], e["job_about"], "%s m" % UiWords.number(e["length"]), UiWords.credits(e["pay"])]:
				check(fact in shown, "%s shows %s" % [e["key"], fact])
			check(s.get_global_rect().encloses(s._start.get_global_rect()), "the button stays on screen")
			if i < 6:
				await _press("ui_down")
		await _press("ui_right")
		same(ui.get_viewport().gui_get_focus_owner(), s._start, "right leads to the button")
		same(s._start.text, "Start as a bounty hunter", "names the job")
		ui.free()


func test_the_request_and_a_refusal() -> void:
	var ui := _ui()
	await _now(ui, {"begin": UiDemo.begin()})
	var s: UiBeginScreen = ui.screen
	await _press("ui_accept")
	same(ui.get_viewport().gui_get_focus_owner(), s._start, "choosing a row goes to the button")
	same(s._start.text, "Start as a courier", "lower case")
	await _press("ui_accept")
	same(ui.link.game.calls, [["request", {"type": "Begin", "start": "courier"}]], "sent once")
	await _press("ui_accept")
	same(ui.link.game.calls.size(), 1, "not again while waiting")
	ui.link.answered.emit("NotAllowed")
	check(UiWords.refusal("NotAllowed") in _words(s._foot), "the refusal is beside the button")
	s.start()
	s._process(UiBeginScreen.WAIT_S + 1.0)
	check("No answer yet" in _words(s._foot), "and a silence is too")
	s.start()
	same(ui.link.game.calls.size(), 3, "can try again")
	ui.link.answered.emit("")
	await _now(ui, {"begin": []})
	same(ui.screen_name, "", "closes itself once there is nothing to choose")
	ui.free()


func test_a_vowel_takes_an() -> void:
	var ui := _ui()
	await _now(ui, {"begin": [{"key": "a", "title": "Assayer"}]})
	same((ui.screen as UiBeginScreen)._start.text, "Start as an assayer", "an")
	ui.free()


func test_the_job_board_leads_here_until_chosen() -> void:
	var ui := _ui()
	await _now(ui, {"begin": UiDemo.begin()})
	ui.close_all()
	await _now(ui, {"begin": UiDemo.begin(), "terminal": "jobs"})
	same(ui.screen_name, "begin", "the terminal")
	await _now(ui, {"begin": UiDemo.begin(), "terminal": ""})
	same(ui.screen_name, "", "walking away closes it")
	ui.open("jobs")
	same(ui.screen_name, "begin", "any other way in")
	check(not ui.link.game.calls.has(["request", {"type": "ListJobs"}]), "the board is not asked for")
	await _now(ui, {"begin": []})
	ui.open("jobs")
	same(ui.screen_name, "jobs", "the board once chosen")
	ui.free()


func test_the_hud_says_to_choose() -> void:
	var ui := _ui()
	await _now(ui, {"begin": UiDemo.begin()})
	ui.close_all()
	await frames(3)
	var shown := _words(ui.hud.objective)
	check("Choose your first job" in shown and "job board" in shown, "says so: %s" % shown)
	await _now(ui, {"begin": [], "objective": {"title": "First delivery", "steps": []}})
	shown = _words(ui.hud.objective)
	check("First delivery" in shown and not "Choose" in shown, "then the job's own: %s" % shown)
	ui.free()
