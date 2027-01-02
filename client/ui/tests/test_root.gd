extends UiTest


class FakeGame:
	extends RefCounted
	signal event(e: Dictionary)
	signal connected(you: int)
	signal connection_lost()
	signal disconnected(reason: String)
	var calls: Array = []
	var now := {}
	func local_state() -> Dictionary: return now
	func request(a: Dictionary) -> void: calls.append(["request", a])
	func play_solo(n: String) -> void: calls.append(["play_solo", n])
	func host_local(n: String) -> void: calls.append(["host_local", n])
	func connect_to(a: String, n: String) -> void: calls.append(["connect_to", a, n])
	func leave() -> void: calls.append(["leave"])
	func set_course(p: String) -> void: calls.append(["set_course", p])
	func set_crossing(p: String) -> void: calls.append(["set_crossing", p])


func _ui() -> UiRoot:
	tree.root.size = Vector2i(1440, 810)
	var ui: UiRoot = load("res://ui/ui_root.tscn").instantiate()
	tree.root.add_child(ui)
	ui.link.attach(FakeGame.new())
	return ui


func _tap(ui: UiRoot, code: Key) -> void:
	ui.controls.feed(key(code))
	ui.controls.feed(key(code, false))
	await frames(3)


func _join(ui: UiRoot) -> void:
	ui.link.game.now = {"connected": true, "context": "foot"}
	await frames(2)


func test_starts_at_title_and_plays_alone() -> void:
	var ui := _ui()
	same(ui.screen_name, "title", "first screen")
	ui.screen.play_here.emit("Sam")
	same(ui.link.game.calls, [["play_solo", "Sam"]], "the single-player world, not the shared one")
	await _join(ui)
	same(ui.screen_name, "", "menus close once connected")
	check(ui.hud.visible, "HUD shows")
	ui.free()


func test_hosting_is_not_single_player() -> void:
	var ui := _ui()
	ui.open("servers")
	ui.screen.host.emit("Sam")
	same(ui.link.game.calls, [["host_local", "Sam"]], "the shared world")
	ui.free()


func test_engines_stop_when_a_burn_ends() -> void:
	var ui := _ui()
	await _join(ui)
	var said := []
	ui.state.notice.connect(func(t: String, _k: String) -> void: said.append(t))
	var burn := func(b: Dictionary) -> void:
		ui.link.game.now = {"connected": true, "context": "pilot", "burn": b}
		ui.controls.throttle = 1.0
		await frames(3)
	await burn.call({"to": "Oru", "state": "align"})
	ui._set_course("")
	await burn.call({})
	same([ui.controls.throttle, said], [1.0, []], "giving up before it starts changes nothing")
	await burn.call({"to": "Oru", "state": "burning"})
	await burn.call({})
	same([ui.controls.throttle, said.size()], [0.0, 1], "lever shut, or the ship flies on past")
	await burn.call({"to": "Oru", "state": "burning", "left_s": 90.0})
	await burn.call({})
	same([ui.controls.throttle, said[-1]], [0.0, "The burn stopped early. You left travel mode"], "a failed burn is not a finished one")
	for end: Array in [["arrived", "The burn is over. Engines off"], ["no_fuel", "The burn stopped early. No fuel"]]:
		await burn.call({"to": "Oru", "state": "burning", "left_s": 90.0})
		ui.link.game.now = {"connected": true, "context": "pilot", "burn": {}, "ship": {"burn_ended": end[0]}}
		await frames(3)
		same(said[-1], end[1], "as the game says")
	await burn.call({"to": "Corrin Ring", "round": "Oru", "state": "burning", "left_s": 1.0})
	ui.link.game.now = {"connected": true, "context": "pilot", "burn": {}, "ship": {"burn_ended": "arrived"}}
	await frames(3)
	same([ui.controls.throttle, said[-1]], [1.0, "Round Oru. Now on to Corrin Ring"], "half way round the lever stays open for the second burn")
	ui._next_by = 1
	await frames(3)
	same([ui.controls.throttle, said[-1]], [0.0, "No way on from here. Set the course again on the map"], "but not for ever")
	ui.link.game.now["ship"] = {}
	await frames(2)
	ui._set_course("oru")
	await burn.call({"to": "Oru", "state": "align"})
	await burn.call({})
	same(said[-1], "The course to Oru was dropped. Set it again on the map", "a course does not go in silence")
	ui.free()


func test_engines_stop_after_a_crossing() -> void:
	var ui := _ui()
	await _join(ui)
	var said := []
	ui.state.notice.connect(func(t: String, _k: String) -> void: said.append(t))
	var wick := func(w: Dictionary) -> void:
		ui.link.game.now = {"connected": true, "context": "pilot", "burn": {}, "wick": w}
		ui.controls.throttle = 1.0
		await frames(3)
	await wick.call({"to": "Oru", "state": "align"})
	await wick.call({"trouble": ""})
	same([ui.controls.throttle, said], [1.0, []], "giving up before it is lit costs nothing")
	await wick.call({"to": "Oru", "state": "warming"})
	await wick.call({"dark_s": 8.0})
	same([ui.controls.throttle, said], [0.0, ["You are across"]], "lever shut on arrival")
	await wick.call({"to": "Oru", "state": "warming"})
	await wick.call({"dark_s": 0.0, "trouble": "harbour"})
	same(said[-1], "The wick went out and its glass is lost. Too near the station, fly 10 km out", "and why, when it went out")
	await wick.call({"to": "Oru", "state": "warming"})
	ui.link.game.now = {"connected": true, "context": "foot", "burn": {}}
	await frames(3)
	same(said[-1], "The wick went out and its glass is lost. It needs a pilot in the seat", "also when the pilot stands up")
	await wick.call(UiDemo.flame(Vector2.ZERO, "Steady", 0.9))
	same(said[-1], "A damper is on you. Steer to hold the flame in the ring", "a damper takes hold")
	await wick.call({"dark_s": 14.0, "short": true})
	same(said[-1], "Pulled out short of Oru by a damper", "and wins")
	await wick.call(UiDemo.flame(Vector2.ZERO, "Steady", 0.05))
	await wick.call({"dark_s": 0.0, "trouble": ""})
	same(said[-1], "The wick went out and its glass is lost. Another ship's damper put it out", "outright")
	ui.free()


func test_a_knock_is_spoken_of() -> void:
	var ui := _ui()
	await _join(ui)
	var said := []
	ui.state.notice.connect(func(t: String, _k: String) -> void: said.append(t))
	for hull: float in [1.0, 0.98, 0.8, 0.79, 1.0, 0.2, 0.0]:
		ui.link.game.now = {"connected": true, "context": "pilot", "ship": {"hull": hull}}
		await frames(3)
	same(said, ["The hull took a knock, 80% left", "The hull took a knock, 20% left"], "each knock once, not every scratch")
	ui.link.game.now = {"connected": true, "context": "pilot", "ship": {"hull": 0.5}}
	await frames(3)
	same(said[-1], "Towed to port and patched up", "and the tow")
	ui.free()


func test_a_stuck_ship_hears_of_the_tow() -> void:
	var ui := _ui()
	await _join(ui)
	var said := []
	ui.state.notice.connect(func(t: String, _k: String) -> void: said.append(t))
	ui.link.game.now = {"connected": true, "context": "pilot", "here": "corrin", "ship": {"hull": 0.9, "speed": 0.0}, "landing": {"state": "cleared"}}
	await frames(2)
	ui.controls.throttle = 1.0
	ui._watch_stuck(11.0)
	same(said, [], "on its legs it is not stuck")
	ui.controls.lift_engines = true
	ui._watch_stuck(6.0)
	ui._watch_stuck(6.0)
	ui._watch_stuck(6.0)
	same(said.size(), 1, "told once")
	check("/tow" in said[0], "and what to type")
	ui.free()


func test_failed_join_says_why() -> void:
	var ui := _ui()
	ui.open("servers")
	ui.screen.join.emit("example.org", "Sam")
	ui.join_failed("That server is full.")
	same(ui.screen.status.text, "That server is full.", "reason shown")
	check(not ui.screen.busy, "can try again")
	ui.free()


func test_menu_keys() -> void:
	var ui := _ui()
	await _join(ui)
	await _tap(ui, KEY_ESCAPE)
	same(ui.screen_name, "pause", "Esc opens the menu")
	check(ui.controls.blocked, "walking stops")
	check(not tree.paused, "the game never pauses")
	ui.screen.go.emit("controls")
	same(ui.screen_name, "settings", "controls page")
	await _tap(ui, KEY_ESCAPE)
	if ui.screen_name == "settings": # the page list may take one step back first
		await _tap(ui, KEY_ESCAPE)
	same(ui.screen_name, "pause", "back to where we came from")
	await _tap(ui, KEY_ESCAPE)
	same(ui.screen_name, "", "back to the game")
	check(not ui.controls.blocked, "walking works again")
	ui.free()


func test_speech_shows_over_menus() -> void:
	var ui := _ui()
	await _join(ui)
	ui.open("settings")
	ui.state.said.emit({"who": "Ari", "text": "Raiders behind us.", "kind": "speech"})
	await frames(3)
	check(ui.hud.speech.is_visible_in_tree(), "still shown")
	check(ui.hud.get_index() > ui.screen.get_index(), "on top of the menu")
	check(ui.hud.speech.position.y > 600.0, "at the bottom, clear of the title: %s" % ui.hud.speech.position)
	ui.free()


class FakeDirector:
	extends RefCounted
	signal captioned(text: String)
	var played: Array = []
	func play(id: String) -> void: played.append(id)


func test_menu_sounds_and_captions() -> void:
	var ui := _ui()
	await _join(ui)
	var d := FakeDirector.new()
	ui.sound._script = null
	ui.sound.director = d
	ui.open("pause")
	await frames(5)
	same(d.played, [], "opening is quiet")
	ui.screen.find_next_valid_focus().find_next_valid_focus().grab_focus()
	same(d.played, ["ui/move"], "moving")
	await _tap(ui, KEY_ESCAPE)
	same(d.played[-1], "ui/back", "going back")
	ui.state.notice.emit("You are too far away.", "attention")
	same(d.played[-1], "ui/refuse", "refused")
	UiSettings.shared().set_value("sound_captions", true)
	d.captioned.emit("Stall warning")
	same(ui.hud.speech.lines()[-1], "[Stall warning]", "described when asked for")
	ui.free()


func test_wrist_toggles() -> void:
	var ui := _ui()
	await _join(ui)
	await _tap(ui, KEY_TAB)
	same(ui.screen_name, "wrist", "Tab opens")
	await _tap(ui, KEY_TAB)
	same(ui.screen_name, "", "Tab closes")
	ui.open("wrist")
	ui.screen.course_chosen.emit("oru")
	same(ui.link.game.calls[-1], ["set_course", "oru"], "course reaches the game")
	ui._set_course("oru", "set_crossing")
	same(ui.link.game.calls[-1], ["set_crossing", "oru"], "and a crossing")
	ui.free()


func test_the_game_goes_on_behind_the_wrist() -> void:
	var ui := _ui()
	await _join(ui)
	ui.open("wrist")
	check(ui.is_reading() and ui.screen is UiWristFlat, "the flat one counts as reading too")
	for page: String in UiWristApps.APPS:
		ui.screen.apps.open_app(page)
		ui.link.game.now = {"connected": true, "context": "foot", "money": page.length() * 100}
		await frames(2)
		check(not tree.paused and ui.link.can_process(), "%s does not pause" % page)
		same(ui.state.money, page.length() * 100, "and news comes in behind %s" % page)
	ui.close()
	check(not ui.is_reading(), "put away")
	ui.free()


func test_slate_replaces_flat_wrist() -> void:
	var ui := _ui()
	await _join(ui)
	var slate := UiWristSlate.make(ui.state, ui.link)
	tree.root.add_child(slate)
	ui.use_slate(slate)
	await _tap(ui, KEY_TAB)
	same(ui.screen_name, "", "no flat screen")
	check(slate.raised(), "the arm slate opens")
	check(ui.controls.blocked, "keys go to the slate")
	check(ui.is_reading(), "which the others are told")
	await _tap(ui, KEY_TAB)
	check(not slate.raised() and not ui.is_reading(), "and closes")
	check(not ui.controls.blocked, "walking works again")
	ui.free()
	slate.free()


func test_refused_join_from_the_game() -> void:
	var ui := _ui()
	ui.open("servers")
	ui.screen.join.emit("example.org", "Sam")
	ui.link._on_ended("That server is full.")
	same(ui.screen.status.text, "That server is full.", "the game's own reason")
	ui.free()


func test_lost_connection() -> void:
	var ui := _ui()
	await _join(ui)
	ui.open("map")
	ui.link.game.now = {"connected": false, "context": "menu"}
	await frames(2)
	same(ui.screen_name, "title", "back to the title")
	check(ui.screen.status.text.contains("lost"), "and told why")
	ui.free()


func test_reconnect_keeps_the_game_up() -> void:
	var ui := _ui()
	await _join(ui)
	ui.open("jobs")
	var game: FakeGame = ui.link.game
	game.connection_lost.emit()
	await frames(2)
	check(ui.state.retrying, "retrying")
	var shown := ui.hud.warnings.find_children("*", "Label", true, false).map(func(l: Label) -> String: return l.text)
	check("Connection lost. Trying again" in shown, "says so over a menu: %s" % [shown])
	var asked := game.calls.size()
	ui.link.request({"type": "ListJobs"})
	same(game.calls.size(), asked, "nothing is asked of a server that cannot hear")
	game.now = {"connected": false, "context": "menu"} # let in, body not here yet
	game.connected.emit(4)
	await frames(2)
	same(ui.screen_name, "jobs", "no jump to the title")
	game.now = {"connected": true, "context": "foot"}
	await frames(2)
	check(not ui.state.retrying, "back")
	same(ui.screen_name, "jobs", "the same screen is still open")
	same(game.calls[-1], ["request", {"type": "ListJobs"}], "the job board is read again")
	ui.free()


func test_giving_up_after_retrying() -> void:
	var ui := _ui()
	await _join(ui)
	ui.link.game.connection_lost.emit()
	await frames(2)
	ui.link.game.now = {"connected": false, "context": "menu"}
	ui.link.game.disconnected.emit("The server did not answer.")
	await frames(2)
	same(ui.screen_name, "title", "back to the title")
	same(ui.screen.status.text, "The server did not answer.", "with the reason")
	check(not ui.state.retrying, "no longer retrying")
	ui.free()


func test_leaving_is_not_a_lost_connection() -> void:
	var ui := _ui()
	await _join(ui)
	ui.open("pause")
	ui.link.game.now = {"connected": false, "context": "menu"}
	ui.screen.leave_game.emit()
	same(ui.link.game.calls[-1], ["leave"], "tells the game")
	same(ui.screen_name, "title", "title")
	check(not ui.screen.status.text.contains("lost"), "no false alarm")
	ui.free()


func test_terminal_opens_jobs() -> void:
	var ui := _ui()
	await _join(ui)
	ui.link.game.now = {"connected": true, "context": "foot", "terminal": "jobs"}
	await frames(2)
	same(ui.screen_name, "jobs", "job board opens")
	same(ui.link.game.calls[-1], ["request", {"type": "ListJobs"}], "asks for the latest jobs")
	ui.link.game.now = {"connected": true, "context": "foot", "terminal": ""}
	await frames(2)
	same(ui.screen_name, "", "walking away closes it")
	ui.free()


func test_typing_does_not_play() -> void:
	var ui := _ui()
	await _join(ui)
	await _tap(ui, KEY_ENTER)
	check(ui.controls.typing, "chat has the keyboard")
	ui.controls.feed(key(KEY_V))
	ui.controls.poll()
	same(ui.controls.strength("view"), 0.0, "V does not change the view")
	ui.free()


func test_every_screen_opens_with_no_facts() -> void:
	var ui := _ui()
	await _join(ui)
	for s in UiRoot.SCREENS:
		ui.open(s)
		await frames(2)
		same(ui.screen_name, s, "opens")
		check(ui.get_viewport().gui_get_focus_owner() != null, "%s has focus for a controller" % s)
	ui.free()


func test_cockpit_and_hud_horizons_agree() -> void:
	# Roll left is positive in tl-core. The drawn horizon then turns clockwise, right end down.
	var t := UiCockpitPanel.horizon(0.0, 10.0, Vector2.ZERO)
	check((t * Vector2(100, 0)).y > 0.0, "rolling left drops the right end")
	check((UiCockpitPanel.horizon(5.0, 0.0, Vector2.ZERO) * Vector2.ZERO).y > 0.0, "nose up lowers the horizon")


func test_real_tern_screens() -> void:
	var ship := ShipModel.create("tern")
	check(ship != null, "the Tern loads")
	tree.root.add_child(ship)
	var s := UiState.new()
	UiDemo.fill(s, "air")
	var c := UiCockpitScreens.fit(ship, s)
	same(c.count(), 4, "all four screens lit")
	for n in ship.screen_names():
		check(ship.screen_material(n).albedo_texture != null, "%s shows something" % n)
	await frames(4)
	c.free()
	for n in ship.screen_names():
		check(ship.screen_material(n).albedo_texture == null, "%s blank again" % n)
	ship.free()


func test_screens_by_name() -> void:
	same(["screen_ship", "screen_helm_1", "screen_helm_2", "screen_helm_6", "screen_passage_b", "screen_crew_4", "screen_bogus"].map(UiCockpitScreens.kind_of),
		["systems", "main", "course", "main", "crew", "crew", "systems"], "kinds by name")
	for k in UiCockpitScreens.OTHER_NAMES:
		for kind in UiCockpitScreens.OTHER_NAMES[k]:
			check(kind in UiCockpitPanel.KINDS, "%s shows a kind we have: %s" % [k, kind])


func test_belly_view() -> void:
	# Straight down, nose (-Z) at the top of the picture, ship's right (+X) on the right.
	var t := UiCockpitScreens.below(Transform3D.IDENTITY, Vector3(0, -2, -3))
	same([-t.basis.z, t.basis.y, t.basis.x], [Vector3.DOWN, Vector3.FORWARD, Vector3.RIGHT], "looks down, nose up")
	same(UiCockpitPanel.middle(Vector3(0, -2, -10), 22.0), Vector2(320, 400), "10 m behind a camera 20 m up is halfway to the edge, below the middle")
	var ship := ShipModel.create("relay")
	tree.root.add_child(ship)
	var s := UiState.new()
	UiDemo.fill(s, "air")
	s.ship["gear"] = 0.0
	s.ship["lift"] = 0.0
	var c := UiCockpitScreens.fit(ship, s)
	same(c.count(), 3, "main, crew and engineer")
	var p := c._panel_below
	check(not p.shows_below(), "gear up: the flight screen")
	s.ship["gear"] = 1.0
	check(p.shows_below(), "gear down: the ground")
	c._film(1.0)
	same(c._eye.cull_mask & (ShipModel.OWN_HULL_LAYER | ShipModel.INSIDE_LAYER), 0, "without our own hull")
	var mark: Vector3 = ship.data.raw["marks"]["cam_belly"]
	check(c._eye.global_position.is_equal_approx(mark) and mark.y < 0.0, "from the ship's own mark at %s: %s" % [mark, c._eye.global_position])
	await frames(6)
	ship.free()


func test_cockpit_screens_found_by_name() -> void:
	var ship := Node3D.new()
	for n in ["screen_course", "screen_load", "screen_systems", "screen_bogus", "door_ramp"]:
		var m := MeshInstance3D.new()
		m.name = n
		m.mesh = QuadMesh.new()
		ship.add_child(m)
	tree.root.add_child(ship)
	var s := UiState.new()
	var c := UiCockpitScreens.fit(ship, s)
	same(c.count(), 4, "every screen lit")
	await frames(4) # draws with an empty state
	UiDemo.fill(s, "air")
	await frames(6)
	ship.free()


func test_landing_computer_only_with_a_pad() -> void:
	var ui := _ui()
	await _join(ui)
	var said := []
	ui.state.notice.connect(func(t: String, _k: String) -> void: said.append(t))
	var at := func(l: Dictionary) -> void:
		ui.link.game.now = {"connected": true, "context": "pilot", "landing": l}
		await frames(3)
	await at.call({})
	ui.controls.autoland = true
	await frames(2)
	same([ui.controls.autoland, said.size()], [false, 1], "refused in words without a pad")
	ui.state.prompts = [{"action": "autoland", "text": "Fill the tank for 96 credits"}]
	ui.controls.autoland = true
	await frames(2)
	same([ui.controls.autoland, said.size()], [false, 1], "the same key fills the tank beside a pump, without a word")
	ui.state.prompts = []
	await at.call({"state": "cleared", "distance": 9000.0})
	ui.controls.autoland = true
	await frames(2)
	same([ui.controls.autoland, said.size()], [true, 1], "on with one")
	ui.controls.throttle = 0.5
	ui.controls.gear_down = false
	await at.call({"state": "landed"})
	same([ui.controls.autoland, said.size()], [false, 1], "off again once down")
	same([ui.controls.throttle, ui.controls.gear_down], [0.0, true], "and it does not take off again")
	await at.call({"state": "cleared", "distance": 5.0, "leaving": false})
	ui.controls.autoland = true
	await frames(2)
	await at.call({"state": "cleared", "distance": 0.1, "leaving": true})
	same([ui.controls.autoland, said.size()], [false, 1], "and says nothing when a port has caught the ship")
	await at.call({"state": "open"})
	ui.controls.flight_mode = "Travel"
	ui.controls.panels_open = true
	ui.controls.autoland = true
	await frames(2)
	same([ui.controls.autoland, said.size(), ui.controls.flight_mode, ui.controls.panels_open], [true, 2, "Air", false], "over a moon it finds open ground, and says so once")
	ui.controls.lift_engines = true
	await at.call({"state": "down"})
	same([ui.controls.autoland, said.size(), ui.controls.lift_engines], [false, 2, false], "at rest once down")
	await at.call({"state": "open", "base": "Dust & Tea"})
	ui.controls.autoland = true
	await frames(2)
	check("at Dust & Tea" in str(said.back()), "it says which base it goes to: %s" % [said.back()])
	await at.call({"state": "down"})
	ui.controls.autoland = true
	await frames(2)
	same([ui.controls.autoland, ui.controls.gear_down], [false, true], "and nothing to land when standing")
	ui.free()


func test_pushing_against_a_wall_tells_of_stuck() -> void:
	var ui := _ui()
	await _join(ui)
	var said := []
	ui.state.notice.connect(func(t: String, _k: String) -> void: said.append(t))
	ui.controls.feed(key(KEY_W))
	for x: float in [0.0, 1.0, 2.0, 2.1]:
		ui.link.game.now = {"connected": true, "context": "foot", "pose": {"pos": [x, 0, 0]}}
		await frames(2)
		ui._watch_stuck(3.0)
	same(said, [], "still getting somewhere")
	ui._watch_stuck(5.0)
	check(said.size() == 1 and "/back" in said[0], "told how to get out")
	ui.free()


func test_a_ship_shaking_in_a_doorway_is_stuck() -> void:
	var ui := _ui()
	await _join(ui)
	var said := []
	ui.state.notice.connect(func(t: String, _k: String) -> void: said.append(t))
	ui.controls.lift_engines = true
	for d: float in [20.0, 60.0, 60.4, 59.8, 60.9]:
		ui.link.game.now = {"connected": true, "context": "pilot", "here": "corrin", "ship": {"hull": 0.9, "speed": 2.0}, "landing": {"state": "cleared", "distance": d}}
		await frames(2)
		ui.controls.throttle = 1.0
		ui._watch_stuck(3.5)
	check(said.size() == 1 and "/tow" in said[0], "told of the tow: %s" % [said])
	ui.free()


func test_tips_come_once_and_can_be_turned_off() -> void:
	var known := UiSettings.shared()
	known.tips_seen.clear()
	var c := UiControls.new()
	tree.root.add_child(c)
	var t := UiTips.make(c)
	tree.root.add_child(t)
	var s := UiState.new()
	s.context = "foot"
	var pass_time := func(secs: float) -> void:
		for i in int(secs * 4.0): t.tick(s, true, 0.25)
	pass_time.call(6.0)
	same(t.showing, "walk", "the first thing to know")
	for id: String in UiTips.TIPS:
		for d in ["keys", "pad", "stick"]:
			c.device = d
			check(not "{" in t.words(id), "%s names its keys on %s: %s" % [id, d, t.words(id)])
		for a: String in UiTips.TIPS[id][2]:
			check(UiActions.ALL.has(a), "%s is an action" % a)
	c.device = "keys"
	c._live = {"foot_forward": 1.0}
	pass_time.call(0.5)
	same([t.showing, known.tips_seen], ["", ["walk"]], "gone once done")
	c._live = {}
	pass_time.call(12.0)
	same(t.showing, "wrist", "then the next")
	t.tick(s, false, 0.1)
	check(not t.visible and t.showing == "wrist", "waits behind a menu")
	pass_time.call(15.0)
	check("wrist" in known.tips_seen, "goes by itself")
	var on_moon := UiState.new()
	on_moon.context = "foot"
	on_moon.making = {"bases": true}
	on_moon.place = "Oru"
	check(t._helps("base", on_moon), "on open ground it says how to build")
	on_moon.place = "Vantry"
	check(not t._helps("base", on_moon), "not at a port")
	known.set_value("tips", false)
	pass_time.call(30.0)
	same(t.showing, "", "none when turned off")
	known.set_value("tips", true)
	same(known.tips_seen, [], "turning them on again starts over")
	s.context = "pilot"
	s.landing = {"state": "cleared", "leaving": true, "door_s": 5.0}
	c.lift_engines = true
	pass_time.call(12.0)
	same(t.showing, "view_ship", "nothing about sliding while the door is shut")
	s.landing["door_s"] = 0.0
	pass_time.call(0.5)
	same([t.showing, "view_ship" in known.tips_seen], ["slide", false], "but at once when it opens")
	t.free()
	c.free()


func test_keys_that_do_nothing_are_not_offered() -> void:
	var ui := _ui()
	ui.open("settings", "keys")
	await frames(2)
	check(ui.screen.rows.has("fire"), "the guns are listed")
	for id in UiActions.NOT_YET:
		check(UiActions.ALL.has(id) and not ui.screen.rows.has(id), "%s is not" % id)
	ui.free()


func test_a_controller_chooses_and_goes_back() -> void:
	var ui := _ui()
	await _join(ui)
	var press := func(b: JoyButton) -> void:
		for down in [true, false]:
			Input.parse_input_event(pad_button(b, down))
			await frames(3)
	await press.call(JOY_BUTTON_START)
	same(ui.screen_name, "pause", "the menu")
	for i in 12:
		if (tree.root.gui_get_focus_owner() as Button).text == "Settings": break
		await press.call(JOY_BUTTON_DPAD_DOWN)
	await press.call(JOY_BUTTON_A)
	same(ui.screen_name, "settings", "A presses what has focus")
	await press.call(JOY_BUTTON_B)
	same(ui.screen_name, "pause", "B goes back")
	var crouched: bool = ui.controls._crouch
	Input.parse_input_event(pad_button(JOY_BUTTON_B))
	await frames(4)
	same([ui.screen_name, ui.controls._crouch], ["", crouched], "and out, without crouching")
	Input.parse_input_event(pad_button(JOY_BUTTON_B, false))
	await frames(2)
	await press.call(JOY_BUTTON_B)
	same(ui.controls._crouch, not crouched, "where the next press does")
	ui.free()


## Presses a thing as the player's own device does, and lets go.
func _hit(down: InputEvent, up: InputEvent) -> void:
	for e: InputEvent in [down, up]:
		Input.parse_input_event(e)
		await frames(3)


func test_the_full_map_from_the_key_to_the_map_and_back() -> void:
	var k := func(code: Key) -> Array: return [key(code), key(code, false)]
	var b := func(code: JoyButton) -> Array: return [pad_button(code), pad_button(code, false)]
	var s := func(code: JoyButton) -> Array: # a stick's hat and its first two buttons count as these
		var both := [pad_button(code), pad_button(code, false)]
		for e: InputEvent in both: e.remove_meta("pad")
		return both
	# What opens the wrist device, turns its page, goes up, chooses and goes back.
	var ways := {
		"keys": [k.call(KEY_TAB), k.call(KEY_E), k.call(KEY_UP), k.call(KEY_ENTER), k.call(KEY_ESCAPE)],
		"pad": [[], b.call(JOY_BUTTON_RIGHT_SHOULDER), b.call(JOY_BUTTON_DPAD_UP), b.call(JOY_BUTTON_A), b.call(JOY_BUTTON_B)],
		"stick": [[], [], s.call(JOY_BUTTON_DPAD_UP), s.call(JOY_BUTTON_A), s.call(JOY_BUTTON_B)],
	}
	for device: String in ways:
		for context: String in ["foot", "pilot"]:
			var way: Array = ways[device]
			var said := "%s, %s" % [device, context]
			var ui := _ui()
			ui.link.game.now = {"connected": true, "context": context, "place": "Corrin Ring", "here": "corrin", "route": "oru"}
			await frames(3)
			if way[0].is_empty():
				ui.open("wrist")
				await frames(3)
			else:
				await _hit(way[0][0], way[0][1])
			same(ui.screen_name, "wrist", said + ": the wrist device")
			if way[1].is_empty():
				# A stick has no button for the next page: along the names, and choose.
				for code: JoyButton in [JOY_BUTTON_DPAD_RIGHT, JOY_BUTTON_A]:
					var turn: Array = s.call(code)
					await _hit(turn[0], turn[1])
			else:
				await _hit(way[1][0], way[1][1])
			same(ui.screen.apps.app, "Map", said + ": its map")
			await _hit(way[2][0], way[2][1])
			same(tree.root.gui_get_focus_owner().get("text"), "Full map", said + ": one press up from the page's name")
			await _hit(way[3][0], way[3][1])
			same(ui.screen_name, "map", said + ": the full map")
			await _hit(way[4][0], way[4][1])
			same([ui.screen_name, ui.screen.apps.app if ui.screen is UiWristFlat else ""], ["wrist", "Map"], said + ": back to the page it came from")
			await _hit(way[4][0], way[4][1])
			same([ui.screen_name, ui.controls.blocked], ["", false], said + ": and to the game")
			ui.free()


func test_the_full_map_from_the_slate_on_the_arm() -> void:
	var ui := _ui()
	await _join(ui)
	var slate := UiWristSlate.make(ui.state, ui.link)
	tree.root.add_child(slate)
	ui.use_slate(slate)
	ui.open("wrist", "Map")
	await frames(3)
	for b: Button in slate.apps.find_children("*", "Button", true, false):
		if b.text == "Full map":
			b.pressed.emit()
			break
	await frames(3)
	same([ui.screen_name, slate.raised()], ["map", false], "the map, with the arm down")
	await _tap(ui, KEY_ESCAPE)
	same([ui.screen_name, ui.controls.blocked], ["", false], "then the game")
	ui.free()
	slate.free()


func test_looking_at_the_settings_does_not_stop_a_game_that_starts() -> void:
	var ui := _ui()
	ui.screen.play_here.emit("Sam")
	for name in ["settings", "credits"]:
		ui.open(name)
		await frames(2)
		ui.close()
		same([ui.screen_name, ui._joining, ui.link.game.calls], ["title", true, [["play_solo", "Sam"]]], "back from %s" % name)
		same(ui.screen.status.text, "Starting your system.", "and it still says what goes on")
	ui.open("settings")
	ui.join_failed("The world would not open.")
	ui.close()
	same(ui.screen.status.text, "The world would not open.", "a failure meanwhile is told on the way back")
	ui.open("credits")
	ui.close()
	same(ui.screen.status.visible, false, "once")
	ui.open("servers")
	ui.screen.join.emit("example.org", "Sam")
	ui.close()
	same([ui.link.game.calls[-1], ui._joining], [["leave"], false], "leaving the servers does stop it")
	ui.free()
