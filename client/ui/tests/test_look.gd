extends UiTest
## The character creator.

const Everywhere := preload("res://ui/tests/test_everywhere.gd")


class FakeGame:
	extends RefCounted
	signal event(e: Dictionary)
	signal connected(you: int)
	signal spawned(id: int, info: Dictionary)
	signal replied(seq: int, refusal: String)
	var calls: Array = []
	var now := {}
	func local_state() -> Dictionary: return now
	func request(a: Dictionary) -> int:
		calls.append(a)
		return calls.size()


func _open(look := {}, counter := "", money := 1000) -> UiLookScreen:
	var r := tree.root
	r.size = Vector2i(UiStyle.REF) # headless windows start tiny
	var s := UiState.new()
	s.take({"connected": true, "context": "foot", "look": look, "look_known": true, "money": money, "counter": {"target": 9, "point": counter} if counter != "" else {}})
	var link := UiGameLink.new(s)
	link.attach(FakeGame.new())
	var controls := UiControls.new()
	var screen := UiLookScreen.new()
	screen.at_counter = counter != ""
	screen.setup(s, link, controls)
	tree.root.add_child(link)
	link.set_process(false)
	tree.root.add_child(screen)
	await frames(4)
	return screen


func _shut(screen: UiLookScreen) -> void:
	screen.link.free()
	screen.controls.free()
	screen.free()


func _press(action: String) -> void:
	for down in [true, false]:
		var e := InputEventAction.new()
		e.action = action
		e.pressed = down
		tree.root.push_input(e)
	await frames(1)


func _total(s: UiLookScreen) -> Array:
	var all: Array = s.look["heads"].values()
	return [all.reduce(func(a: int, b: int) -> int: return a + b), all.filter(func(x: int) -> bool: return x > 0).size()]


func test_heads_never_pass_four_or_a_hundred() -> void:
	var s := await _open()
	var rng := RandomNumberGenerator.new()
	rng.seed = 5
	for i in 200:
		s.edit("heads." + PersonLook.HEADS[rng.randi() % PersonLook.HEADS.size()], rng.randi_range(0, 100), i % 3 == 0)
		var t := _total(s)
		check(t[0] <= 100 and t[1] <= PersonLook.MOST_HEADS, "after %d changes: %s" % [i, s.look["heads"]])
	s.start_again()
	s.edit("heads.ada", 60)
	s.edit("heads.bela", 20)
	s.edit("heads.chen", 60)
	same([s.look["heads"]["ada"], s.look["heads"]["bela"], s.look["heads"]["chen"]], [30, 10, 60], "the others go down in proportion")
	s.edit("heads.chen", 100)
	s.edit("heads.chen", 0, true)
	same(s.look["heads"]["ada"] + s.look["heads"]["bela"], 40, "dragged out and back, they are as they were")
	s.start_again()
	for h: String in ["ada", "bela", "chen", "dov"]:
		s.edit("heads." + h, 10)
	s.edit("heads.emil", 10)
	same(s.look["heads"]["emil"], 0, "a fifth is not taken")
	check(s.note.visible, "and it says why")
	_shut(s)


func test_a_slider_by_key_and_by_drag_with_undo_and_redo() -> void:
	var s := await _open()
	s.open_page("Face")
	var nose: Control = s.rows["shape.nose"]
	nose.grab_focus()
	await _press("ui_right")
	await _press("ui_right")
	same(s.look["shape"]["nose"], 10, "right moves it")
	s.undo()
	same(s.look["shape"]["nose"], 5, "a press is a step")
	s.redo()
	same([s.look["shape"]["nose"], nose.value], [10, 10], "and back")
	var click := InputEventMouseButton.new()
	click.button_index = MOUSE_BUTTON_LEFT
	click.pressed = true
	click.position = Vector2(nose.size.x * 0.2, nose.size.y - 8)
	nose._gui_input(click)
	for x: float in [0.4, 0.7, 0.9]:
		var motion := InputEventMouseMotion.new()
		motion.button_mask = MOUSE_BUTTON_MASK_LEFT
		motion.position = Vector2(nose.size.x * x, click.position.y)
		nose._gui_input(motion)
	click = click.duplicate()
	click.pressed = false
	nose._gui_input(click)
	check(s.look["shape"]["nose"] > 60, "dragged far up: %s" % s.look["shape"]["nose"])
	s.undo()
	same(s.look["shape"]["nose"], 10, "the whole drag is one step")
	var erase := key(KEY_DELETE)
	nose._gui_input(erase)
	same(s.look["shape"]["nose"], 0, "Delete puts it in the middle")
	check(s.redo_button.disabled, "a new change ends what could be done again")
	_shut(s)


func test_dragging_a_handle_moves_two_features() -> void:
	var s := await _open()
	s.open_page("Face")
	var began := Time.get_ticks_msec() # the camera comes close in its own time
	while s.stage._near < 0.97 and Time.get_ticks_msec() < began + 4000:
		await frames(1)
	await frames(3)
	for h: String in LookStage.HANDLES:
		var at := s.stage.places(h)
		same(at.size(), 2 if h in LookStage.MIRRORED else 1, h + " shows")
		for p in at:
			check(Rect2(Vector2.ZERO, s.stage.size).has_point(p), "%s is on the stage: %s" % [h, p])
			same(s.stage.handle_at(p)[0], h, "and can be taken")
	s.stage.grabbed.emit("Tip of the nose")
	s.stage.dragged.emit("Tip of the nose", Vector2(0.05, -0.02))
	s.stage.dragged.emit("Tip of the nose", Vector2(0.1, -0.05))
	s.stage.let_go.emit()
	same([s.look["shape"]["nose_wide"], s.look["shape"]["nose_tip"]], [60, -30], "sideways and down")
	s.undo()
	same([s.look["shape"]["nose_wide"], s.look["shape"]["nose_tip"]], [0, 0], "one drag, one step")
	_shut(s)


func test_a_change_of_body_keeps_what_was_touched() -> void:
	var s := await _open()
	s.edit("skin", 60)
	s.edit("shape.jaw", -20)
	s.set_body("body_m2")
	var usual := PersonLook.plain("body_m2")
	same([s.look["body"], s.look["skin"], s.look["shape"]["jaw"]], ["body_m2", 60, -20], "what was set stays")
	same([s.look["hair"], s.look["grey"], s.look["marks"]["stubble"]], [usual["hair"], usual["grey"], usual["marks"]["stubble"]], "the rest is the build's")
	_shut(s)
	var old := PersonLook.plain("body_f")
	old["hair"] = "bob"
	s = await _open(old)
	s.set_body("body_f2")
	same([s.look["hair"], s.look["skin"]], ["bob", PersonLook.plain("body_f2")["skin"]], "also for a look from before")
	s.start_again()
	same(s.look, PersonLook.plain("body_f2"), "start again")
	_shut(s)


func test_done_sends_a_whole_look_and_a_refusal_keeps_it_open() -> void:
	var s := await _open()
	var closed := [0]
	s.closed.connect(func() -> void: closed[0] += 1)
	s.surprise()
	s.edit("heads.ada", 33.0)
	s.edit("shape.nose", 20.0)
	s.done_button.pressed.emit()
	var sent: Array = s.link.game.calls
	same(sent.size(), 1, "one request")
	same([sent[0].keys(), sent[0]["type"]], [["type", "value"], "Look"], "a Look")
	var value: Dictionary = sent[0]["value"]
	var want := PersonLook.plain()
	same(value.keys(), want.keys(), "the fields of Look")
	for k: String in want:
		same(typeof(value[k]), typeof(want[k]), k)
		if want[k] is Dictionary:
			same(value[k].keys(), want[k].keys(), k)
		if want[k] is Dictionary or want[k] is Array:
			# The server's numbers are whole, and one with a point in it is refused.
			var all: Array = value[k].values() if value[k] is Dictionary else value[k]
			check(all.all(func(x: Variant) -> bool: return x is int), k + " is all whole numbers: %s" % [all])
	s.done_button.pressed.emit()
	same(sent.size(), 1, "not sent twice while waiting")
	s.link._on_reply(1, "NotAllowed")
	same(closed[0], 0, "refused, so it stays")
	check(not s.back(), "and Esc lets them out, as Done may never go through")
	check(s.note.visible and s.note.text.ends_with("."), "and says so plainly: %s" % s.note.text)
	s.done_button.pressed.emit()
	s.link._on_reply(2, "")
	same([closed[0], s.state.look], [1, value], "agreed, so it closes and is remembered")
	_shut(s)


func test_leaving_asks_only_somebody_without_a_look() -> void:
	var s := await _open()
	check(s.back(), "no look yet, so Esc asks")
	same([s.confirm.yes.text, s.confirm.no.text], ["Keep it", "Go on choosing"], "the two answers")
	check(s.back(), "Esc again closes the question")
	s.back()
	s.confirm.yes.pressed.emit()
	same(s.link.game.calls.size(), 1, "keeping it sends it")
	_shut(s)
	var old := PersonLook.plain("body_f")
	s = await _open(old)
	same(s.look, old, "the screen starts from the look they have")
	s.edit("skin", 70)
	check(not s.back(), "Esc leaves")
	same([s.state.look, s.link.game.calls], [old, []], "as it was")
	_shut(s)


func test_opens_by_itself_once_for_somebody_new() -> void:
	tree.root.size = Vector2i(UiStyle.REF)
	var was := UiRoot.ask_for_look
	check(not was, "not under a script")
	for case: Array in [["new", true, false, null, true], ["test world", true, true, null, false],
			["has a look", true, false, PersonLook.plain("body_f"), false], ["a capture", false, false, null, false]]:
		UiRoot.ask_for_look = case[1]
		var ui: UiRoot = load("res://ui/ui_root.tscn").instantiate()
		tree.root.add_child(ui)
		var game := FakeGame.new()
		ui.link.attach(game)
		var done := [0]
		ui.look_done.connect(func() -> void: done[0] += 1)
		game.connected.emit(7)
		game.spawned.emit(7, {"kind": {"type": "Person", "name": "Sam", "player": true, "look": case[3]}})
		game.now = {"connected": true, "context": "foot", "testing": case[2]}
		await frames(4)
		same(ui.screen_name, "look" if case[4] else "", case[0])
		if case[4]:
			ui.screen.done_button.pressed.emit()
			game.replied.emit(1, "")
			await frames(4)
			same([ui.screen_name, done[0]], ["", 1], "closes, and says the first look is chosen")
			game.event.emit({"type": "Look", "who": 7, "look": PersonLook.plain("body_m2")})
			same(ui.state.look["body"], "body_m2", "a change of it is heard")
			ui.open("pause")
			await frames(2)
			var row: Array = ui.screen.find_children("*", "Button", true, false).filter(func(b: Button) -> bool: return b.text == "Your look")
			same(row.size(), 1, "the menu has it on foot")
			row[0].pressed.emit()
			same(ui.screen_name, "pause", "and says where to go, now that there is a look")
			check(is_instance_valid(ui.screen.confirm), "in a question over the menu")
			ui.screen.confirm.yes.pressed.emit()
			await frames(2)
			same(ui.screen_name, "map", "which leads to the map")
			game.now = {"connected": true, "context": "foot", "testing": true}
			await frames(2)
			ui.open("pause")
			await frames(2)
			ui.screen.find_children("*", "Button", true, false).filter(func(b: Button) -> bool: return b.text == "Your look")[0].pressed.emit()
			same(ui.screen_name, "look", "a test world opens it from anywhere")
			ui.screen.done_button.pressed.emit()
			game.replied.emit(2, "")
			await frames(4)
			same(done[0], 1, "only the first time")
		ui.free()
	UiRoot.ask_for_look = was


## Each counter shows only what it does, takes the price, and leaves the rest of somebody alone.
func test_a_stylist_and_a_clinic_each_do_their_part_for_a_price() -> void:
	var came := PersonLook.plain("body_f")
	came["hair"] = "curls"
	came["skin"] = 77
	var seen := {}
	for point: String in UiLookScreen.WORKS:
		var s := await _open(came, point)
		var price: int = UiLookScreen.prices()[point]
		same(s.done_button.text, "Pay %d credits" % price, point)
		check(s.done_button.disabled, point + ": nothing to pay for yet")
		for p in s.pages():
			s.open_page(p)
			for path: String in s.rows:
				if path != "tones":
					check(s.may(path), "%s: %s is not done here" % [point, path])
					check(not seen.has(path), "%s is done at one counter only" % path)
					seen[path] = true
		s.surprise()
		s.surprise()
		for path in UiLookScreen.paths(came) + ["body"]:
			if not s.may(path):
				same(UiLookScreen.value_at(s.look, path), UiLookScreen.value_at(UiLookScreen.tidy(came), path), "%s leaves %s" % [point, path])
		if point == "term_clinic":
			s.set_body("body_m2" if s.look["body"] != "body_m2" else "body_m")
			same([s.look["hair"], s.look["beard"]], ["curls", came["beard"]], "another body keeps the hair")
		s.start_again()
		same(s.look, UiLookScreen.tidy(came), point + ": start again is how they came")
		s.edit("hair" if point == "term_stylist" else "skin", "bob" if point == "term_stylist" else 12)
		check(not s.done_button.disabled, point + ": now there is")
		check(s.back(), point + ": asks before the choices are lost")
		s.confirm.no.pressed.emit()
		await frames(2)
		s.done()
		var sent: Dictionary = s.link.game.calls[-1]
		same([sent["type"], sent["target"], sent["point"], sent["look"]], ["Restyle", 9, point, s.look], point)
		s.link.game.replied.emit(s.link.game.calls.size(), "TooFar")
		check(not s.chosen and "counter" in s.note.text, point + ": a refusal is said")
		s.done()
		s.link.game.replied.emit(s.link.game.calls.size(), "")
		check(s.chosen, point + ": done")
		same(s.state.look, s.look, point)
		_shut(s)
		s = await _open(came, point, price - 1)
		s.edit("hair" if point == "term_stylist" else "skin", "bob" if point == "term_stylist" else 12)
		check(s.done_button.disabled, point + ": not for somebody short of money")
		s.done()
		check(s.link.game.calls.is_empty() and "costs" in s.note.text, point + ": and says why")
		_shut(s)
	for path in UiLookScreen.paths(came) + ["body"]:
		check(seen.has(path), "%s can be changed somewhere" % path)


func test_the_menu_names_the_places_that_change_a_look() -> void:
	var s := UiState.new()
	s.take({"sites": [{"body": 1, "name": "Corrin Ring", "at": "corrin", "looks": ["Stylist"]}, {"body": 2, "name": "Vantry", "at": "oru", "looks": ["Stylist", "Clinic"]}, {"body": 3, "name": "Sill Camp", "at": "sill"}]})
	var words := UiLookScreen.where_to(s)
	check("a stylist at Corrin Ring and Vantry, for 40 credits" in words, words)
	check("a clinic at Vantry, for 250 credits" in words, words)
	check(not "Sill" in words, words)


func test_everything_can_be_reached_with_the_four_directions() -> void:
	var walker := Everywhere.new()
	walker.tree = tree
	var s := await _open()
	for p: String in UiLookScreen.PAGES:
		s.open_page(p)
		s.first_focus()
		await frames(3)
		for why: String in await walker._out_of_reach(s):
			check(false, "%s: %s" % [p, why])
	_shut(s)
	for point: String in UiLookScreen.WORKS:
		s = await _open(PersonLook.plain(), point)
		for p in s.pages():
			s.open_page(p)
			s.first_focus()
			await frames(3)
			for why: String in await walker._out_of_reach(s):
				check(false, "%s, %s: %s" % [point, p, why])
		_shut(s)


func test_nothing_cut_or_covered_at_any_text_size() -> void:
	var r := tree.root
	r.content_scale_size = Vector2i(UiStyle.REF)
	r.content_scale_mode = Window.CONTENT_SCALE_MODE_CANVAS_ITEMS
	r.content_scale_aspect = Window.CONTENT_SCALE_ASPECT_EXPAND
	var told := {}
	for text: float in [0.8, 1.0, 2.0]:
		UiSettings.shared().set_value("text_scale", text)
		var s := await _open()
		for dims: Vector2i in [Vector2i(1280, 720), Vector2i(3840, 2160)]:
			r.size = dims
			for p: String in UiLookScreen.PAGES:
				s.open_page(p)
				s._say("Your look could not be sent. There is no connection to a game just now." if p == "Marks" else "")
				await frames(4)
				for why: String in Everywhere.faults(s, r.get_visible_rect()):
					if not told.has(p + why):
						told[p + why] = true
						check(false, "%s, %s, text %s: %s" % [p, dims, text, why])
		_shut(s)
	r.size = Vector2i(UiStyle.REF)


func test_the_face_comes_before_the_first_job() -> void:
	var was := UiRoot.ask_for_look
	UiRoot.ask_for_look = true
	for first: String in ["face", "job"]:
		var ui: UiRoot = load("res://ui/ui_root.tscn").instantiate()
		tree.root.add_child(ui)
		var game := FakeGame.new()
		ui.link.attach(game)
		game.connected.emit(7)
		game.now = {"connected": true, "context": "foot", "testing": false}
		var tell := [func() -> void: game.spawned.emit(7, {"kind": {"type": "Person", "name": "Sam", "player": true, "look": null}}),
			func() -> void: ui.state.take({"begin": UiDemo.begin()})]
		if first == "job":
			tell.reverse()
		for t: Callable in tell:
			t.call()
			await frames(4)
		same(ui.screen_name, "look", "the face first, when the %s is heard of first" % first)
		ui.screen.done_button.pressed.emit()
		game.replied.emit(1, "")
		await frames(4)
		same(ui.screen_name, "begin", "then the first job")
		ui.free()
	UiRoot.ask_for_look = was
