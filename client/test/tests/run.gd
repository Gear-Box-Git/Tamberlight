extends SceneTree
## godot --headless --path client -s res://test/tests/run.gd
## The test menu against a stand-in for the game: every button asks for the right thing.
## live.gd does it for real.

var failed := 0
var checks := 0


class FakeGame:
	extends RefCounted
	var asked: Array = []
	var on: Array = ["trade", "outposts"]
	func local_state() -> Dictionary: return {}
	func request(a: Dictionary) -> int:
		asked.append(a["value"])
		return 1
	func has_preview(n: String) -> bool: return n in on
	func test_places() -> Array:
		return [{"id": "a/b", "name": "Your flat", "group": "Corrin Ring", "foot": true, "ship": false},
			{"id": "fort", "name": "Rimwatch", "group": "Outposts on Oru", "foot": true, "ship": true}]
	func test_jobs() -> Array:
		return [{"key": "a", "title": "A", "line": "Mining", "about": "Dig.", "station": "vantry", "seated": false, "fights": false},
			{"key": "b", "title": "B", "line": "Bounty hunting", "about": "Hunt.", "station": "corrin", "seated": true, "fights": true}]
	func test_ships() -> Array:
		return [{"model": "tern", "name": "Tern", "maker": "Dray & Sons"}, {"model": "teapot", "name": "Teapot", "maker": "Nobody"}]


func _initialize() -> void:
	_run.call_deferred()


func _run() -> void:
	root.size = Vector2i(UiStyle.REF)
	var game := FakeGame.new()
	var state := UiState.new()
	var link := UiGameLink.new(state)
	link.attach(game)
	root.add_child(link)
	TestScreen.page = TestScreen.FIRST
	var s := TestScreen.new()
	s.setup(state, link, UiControls.new())
	root.add_child(s)
	await process_frame
	await process_frame
	expect(s.pages(), ["Try this", "Corrin Ring", "Outposts on Oru", "Jobs", "Ships", "Your look", "Repairs and supplies", "Time of day"])
	expect(root.gui_get_focus_owner(), s._buttons["Try this"])

	# A small first ship cannot hold them, and then the whole row is refused.
	for row: Dictionary in TryList.ALL:
		var kinds: Array = row["asks"].map(func(a: Array) -> String: return a[0])
		if "crates" in kinds and not ("model" in kinds and kinds.find("model") < kinds.find("crates")):
			expect(row["title"], "a row with crates that asks for a ship to hold them")

	# Only what this world has can be started.
	var ready := TryList.ALL.filter(func(r: Dictionary) -> bool: return TryList.ready(r, game.has_preview))
	expect(ready.size() >= 8, true)
	expect(ways(s).size(), ready.size())
	var closed := []
	s.done.connect(func() -> void: closed.append(true))
	ways(s)[0].pressed.emit()
	expect(game.asked, ["Mend", "EmptyHold", "Begin"])
	expect(closed.size(), 1)

	# A story in hand comes first, and goes on wherever it is.
	expect(words(s).has("Take me there"), false)
	state.story = {"following": "marrow", "stories": [{"id": "marrow", "title": "Find the Marrow"}]}
	s.open_page("Corrin Ring")
	s.open_page("Try this")
	expect(words(s)[0], "Take me there")
	game.asked.clear()
	ways(s)[0].pressed.emit()
	expect(game.asked, [{"type": "Go", "to": "story", "ship": false}])
	closed.clear()

	s.open_page("Corrin Ring")
	expect(ways(s).size(), 1)
	s.open_page("Outposts on Oru")
	expect(words(s), ["On foot", "In your ship"])
	game.asked.clear()
	ways(s)[1].pressed.emit()
	expect(game.asked, [{"type": "Go", "to": "fort", "ship": true}])
	# A job begins at its own port, on foot or at the controls as its first step means.
	s.open_page("Jobs")
	s.open_page("Ships")
	s.open_page("Jobs")
	expect(ways(s).size(), 1) # fighting jobs need combat too, and there is no job to skip a step of
	game.asked.clear()
	ways(s)[0].pressed.emit()
	expect(game.asked.slice(2), [{"type": "Go", "to": "pad/7/0", "ship": true}, {"type": "Money", "amount": 50000}, {"type": "Job", "key": "a"}, {"type": "Go", "to": "vantry/term_jobs_vantry", "ship": false}])
	s.open_page("Ships")
	expect(words(s), ["Fly it"]) # and no teapot, which has no model

	# Changing a look: all of it from here, or at the nearest counter for it.
	var opened := []
	s.go.connect(func(to: String) -> void: opened.append(to))
	for near: Array in [["corrin", "corrin_hall/term_stylist"], ["oru", "vantry/term_stylist"]]:
		state.here = near[0]
		s.open_page("Ships")
		s.open_page("Your look")
		game.asked.clear()
		for b: Button in ways(s):
			b.pressed.emit()
		var to: Array = game.asked.filter(func(a: Variant) -> bool: return a is Dictionary and a["type"] == "Go").map(func(a: Dictionary) -> String: return a["to"])
		expect(to, [near[1], "vantry/term_clinic"])
	expect(opened, ["look", "look"])

	s.open_page("Repairs and supplies")
	game.asked.clear()
	for b in ways(s):
		b.pressed.emit()
	expect(game.asked.has("Mend") and game.asked.has("Upright") and game.asked.has("EmptyHold"), true)
	expect(game.asked.has({"type": "Safe", "on": true}) and TestScreen.safe, true)
	TestScreen.safe = false
	s.open_page("Time of day")
	game.asked.clear()
	ways(s)[3].pressed.emit()
	expect(game.asked, [{"type": "Hour", "value": "Night"}])
	s.controls.free()
	s.free()

	print("%d checks of the test menu, %d failed" % [checks, failed])
	quit(1 if failed > 0 else 0)


func ways(s: TestScreen) -> Array:
	return s._list.find_children("*", "Button", true, false)


func words(s: TestScreen) -> Array:
	return ways(s).map(func(b: Button) -> String: return b.text)


func expect(got: Variant, wanted: Variant) -> void:
	checks += 1
	if got != wanted:
		failed += 1
		printerr("FAIL  got %s, wanted %s, at %s" % [got, wanted, get_stack()])
