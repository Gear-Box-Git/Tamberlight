extends UiTest
## Marks, warnings, buttons and the systems screen from made-up reports of a fight.


## What `Game.local_state()["combat"]` holds in the middle of a fight.
static func fight() -> Dictionary:
	var raider := {"id": 7, "name": "Loose Tooth", "raider": true, "status": "Working", "far": 900.0, "position": Vector3(40, 10, -900), "lead": Vector3(60, 10, -900), "off": 0.05, "x": 40.0, "y": 900.0, "in_range": true}
	return {
		"ship": 1, "role": "Pilot", "turret": null, "eye": null, "held": false, "preset": null, "engineer": false, "lock": 0.6, "target": 7,
		"contacts": [raider, raider.merged({"id": 8, "name": "Short Shift", "status": "Disabled", "far": 1400.0, "position": Vector3(-300, 60, -1300)}, true)],
		"incoming": [{"id": 9, "far": 800.0, "model": "Tally", "answer": "Chaff", "position": Vector3(200, 0, -600)}, {"id": 10, "far": 1900.0, "model": "Ember", "answer": "Flare", "position": null}],
		"guns": [{"name": "nose gun", "model": "Pike Single", "kind": "shell", "rounds": 212, "most": 260, "heat": 0.4, "hot": false, "mine": true, "aim": Vector3.FORWARD, "at": Vector3.ZERO, "range": 2200.0, "crew": true}],
		"missiles": 2, "missile": "Tally", "decoys": {"Flare": 6, "Chaff": 2, "Blinder": 7},
		"shield": [0.0, 0.7], "shield_now": ["back in 12 s", "charging"], "shield_note": {"text": "Shield starts to come back in 12 s", "tone": "attention"}, "hull": 0.62, "status": "Working",
		"power": [{"id": "Guns", "name": "Guns", "blocks": 5, "normal": 4, "most": 6}, {"id": "Shield", "name": "Shield", "blocks": 6, "normal": 5, "most": 8}, {"id": "Engines", "name": "Engines", "blocks": 6, "normal": 6, "most": 10},
			{"id": "LongDrive", "name": "Long drive", "blocks": 0, "normal": 4, "most": 6}, {"id": "Air", "name": "Air", "blocks": 2, "normal": 2, "most": 3}, {"id": "Cooling", "name": "Cooling", "blocks": 5, "normal": 5, "most": 8}],
		"spare": 2,
		"parts": [{"name": "Reactor", "state": 1.0, "note": "", "at": Vector3(-0.6, -1.05, 4.3), "room": 0}, {"name": "Cooler", "state": 0.3, "note": "3 of 8 fuses, hot", "at": Vector3(1.58, -1.72, 5.4), "room": 0}, {"name": "Scanner", "state": 0.7, "note": "patched", "at": Vector3(0, 1.93, -17.16), "room": 10},
			{"name": "Shield", "state": 1.0, "note": "", "at": Vector3(1.58, -1.14, 4.62), "room": 0}, {"name": "Long drive", "state": 1.0, "note": "", "at": Vector3(0.95, -0.9, 5.55), "room": 0}, {"name": "Air plant", "state": 1.0, "note": "", "at": Vector3(1.58, -0.55, 4.62), "room": 0},
			{"name": "Engines", "state": 0.75, "note": "6 of 8 fuses", "at": Vector3(0, -1.3, 5.54), "room": 0}, {"name": "Tanks", "state": 1.0, "note": "", "at": Vector3(-1.54, -1.3, 5.36), "room": 0}],
		"rooms": [
			{"name": "engine room", "at": Vector3(0, -0.97, 4.1), "half": Vector3(2.56, 1.07, 1.8), "fire": 0.6, "air": 0.9, "smoke": 0.3, "breach": false, "vent": false, "people": 1},
			{"name": "hold", "at": Vector3(0, -0.97, -4.1), "half": Vector3(2.56, 1.07, 6.4), "fire": 0.0, "air": 0.8, "smoke": 0.0, "breach": true, "vent": false, "people": 0},
			{"name": "galley", "at": Vector3(0, 1.4, -2.7), "half": Vector3(2.6, 1.15, 1.5), "fire": 0.0, "air": 1.0, "smoke": 0.0, "breach": false, "vent": false, "people": 0},
			{"name": "cockpit", "at": Vector3(0, 2.26, -16.7), "half": Vector3(2.48, 1.11, 2.3), "fire": 0.0, "air": 1.0, "smoke": 0.0, "breach": false, "vent": false, "people": 2}],
		"half": Vector3(11.65, 4.1, 20.0), "stores": {"fuses": 9, "patches": 12}, "runaway": null, "fix": null, "doing": null, "docked": null,
	}.merged(UiDemo.engineering())


## A ship out of view has an arrow at the edge of the sights. Its words are beside it, never across it.
func test_words_keep_off_the_arrow() -> void:
	for turn in 16:
		var way := Vector2.from_angle(TAU * turn / 16)
		for words: Vector2 in [Vector2(180, 20), Vector2(560, 40)]:
			var at := UiMarkers.to_edge(Rect2(UiStyle.REF * 0.24, UiStyle.REF * 0.52), way)
			var box := Rect2(CombatHud.beside_pointer(at, way, words, UiStyle.REF.x) - words / 2.0, words)
			check(not box.intersects(Rect2(at - Vector2(12, 12), Vector2(24, 24))), "clear of the arrow towards %s" % way)
			check(box.position.x >= 0.0 and box.end.x <= UiStyle.REF.x, "on the screen towards %s" % way)


## In a fight with large text the trip panel goes, and what is written round the sights does not overlap.
func test_the_sights_stay_clear() -> void:
	for text in [1.0, 1.5, 2.0]:
		UiSettings.shared().set_value("text_scale", text)
		var world := Node3D.new()
		tree.root.size = Vector2i(UiStyle.REF)
		tree.root.add_child(world)
		load("res://ui/tests/scenes_combat.gd").combat_hud(world)
		await frames(4)
		var fight: CombatHud = world.find_children("*", "CombatHud", true, false)[0]
		var hud: UiHud = world.find_children("*", "UiHud", true, false)[0]
		var said := fight.words_at
		check(said.size() >= 5, "%s: there is something to check, %d" % [text, said.size()])
		for i in said.size():
			for j in i:
				check(not said[i].grow(-1).intersects(said[j].grow(-1)), "%s: words %s and %s overlap" % [text, said[j], said[i]])
			for b in hud.blocks():
				check(not said[i].grow(-1).intersects(b), "%s: words %s run into the HUD at %s" % [text, said[i], b])
		for b in hud.blocks():
			check(not b.has_point(hud.size / 2.0), "%s: the HUD covers the middle, %s" % [text, b])
		world.free()


func test_a_fight_on_foot_stays_clear() -> void:
	for text in [1.0, 2.0]:
		UiSettings.shared().set_value("text_scale", text)
		tree.root.size = Vector2i(UiStyle.REF)
		var before := tree.root.get_children()
		load("res://ui/tests/scenes_root.gd").root_fight(tree.root)
		await frames(5)
		var fight: Fight = tree.root.get_meta("fight")
		var rows: Array = [fight.hud._gun, fight.hud._mine, fight.hud._busy].map(func(c: Control) -> Rect2:
			check(c.visible, "%s: it shows" % text)
			return c.get_global_rect())
		for i in 3:
			for o in rows.slice(0, i) + fight.ui.hud.blocks():
				check(not rows[i].grow(-1).intersects(o), "%s: %s overlaps %s" % [text, rows[i], o])
			check(rows[i].end.y < UiStyle.REF.y, "%s: %s is off the screen" % [text, rows[i]])
		tree.root.remove_meta("fight")
		fight._entities.free()
		for c in [fight.people, fight.fx, fight]: c.free()
		for c in tree.root.get_children():
			if not c in before: c.free()


func test_decoys_and_sights() -> void:
	var f := fight()
	check(CombatRoot.best_decoy(f) == "Chaff", "the nearest missile decides the decoy")
	check(CombatRoot.best_decoy(f.merged({"incoming": []}, true)) == "Blinder", "with none coming, what we have most of")
	check(CombatHud.armed(f) and CombatHud.hostile(f).size() == 1, "one raider still fights")
	check(not CombatHud.armed(f.merged({"role": null}, true)), "no sights for somebody walking about")


func test_the_missile_button_works_the_clamps() -> void:
	var c := UiControls.new()
	for now: Array in [["ready", "Clamp on to her"], ["held", "Let go of her"]]:
		var s := UiState.new()
		s.take({"connected": true, "context": "pilot", "combat": fight().merged({"clamp": now[0]}, true)})
		var said := UiFlightHints.of(s, c)
		check(said.size() == 1 and said[0]["action"] == "missile" and said[0]["text"] == now[1], "the hint: %s" % [said])
	c.free()


func test_the_mark_says_what_keeps_the_clamps_off() -> void:
	for now: Array in [["ready", 3.0, ""], ["held", 0.0, ""], [null, 0.0, ""], ["far", 3.0, ". Come nearer to clamp on"],
			["far", 90.2, ". Passing at 90 m/s, come nearer and slow to 25 to clamp on"], ["fast", 40.0, ". Passing at 40 m/s, slow to 25 to clamp on"]]:
		var said := CombatHud.clamp_words({"clamp": now[0], "clamp_drift": now[1], "clamp_slow": 25.0})
		check(said == now[2], "%s: %s" % [now, said])


func test_a_cut_goes_once_round_the_door() -> void:
	var door := {"pos": Vector3(2, -1, 5), "size": Vector2(1.0, 2.0)}
	var at := [0.0, 0.25, 0.5, 0.75, 1.0].map(func(p: float) -> Vector3: return CombatClamps.edge(door, p) - door["pos"])
	check(at[0].is_equal_approx(Vector3(0, 0, -0.5)) and at[4].is_equal_approx(at[0]), "it ends where it began: %s" % [at])
	check(at[1].is_equal_approx(Vector3(0, 1.5, -0.5)) and at[2].is_equal_approx(Vector3(0, 2, 0.5)), "up, and over: %s" % [at])


func test_warnings_name_the_danger() -> void:
	var f := fight()
	var s := UiState.new()
	s.take({"connected": true, "context": "pilot", "combat": f})
	var said := UiWarnings.of(s).map(func(w: Dictionary) -> String: return w["text"])
	check(str(said[0]).begins_with("Missile coming"), "the missile comes first: %s" % [said])
	check("Fire in the engine room" in said and "Hole in the hold" in said, "rooms are named: %s" % [said])


func test_every_working_seat_says_what_it_can_do() -> void:
	var f := fight().merged({"tubes": 1, "tube_lock": 0.2, "load": null, "next_turret": {"order": 3, "name": "belly"}}, true)
	var words := func(change: Dictionary) -> Array: return Hands._station(f.merged(change, true)).map(func(p: Dictionary) -> String: return p["action"])
	same(words.call({"role": "Scanner"}), ["seat_target", "seat_decoy", "seat_turret", "seat_leave"], "the scanner's seat")
	same(words.call({"role": "Engineer", "next_turret": null}), ["systems", "seat_leave"], "the engineer's seat")
	same(words.call({"role": "Engineer", "next_turret": null, "fix": "Swap a fuse for the cooler"}), ["systems", "seat_load", "seat_leave"], "with a dead fuse")
	same(words.call({"role": "Loader", "load": 0}), ["seat_load", "seat_torpedo", "seat_target", "seat_turret", "seat_leave"], "the loader's seat")
	for p: Dictionary in Hands._station(f.merged({"role": "Loader", "load": 0}, true)):
		check(UiActions.ALL.has(p["action"]), "%s is a real action" % p["action"])
	check(UiState.at_station(f.merged({"role": "Scanner"}, true), "foot", {"stance": "Seated"}), "a seat")
	check(not UiState.at_station(f.merged({"role": "Engineer"}, true), "foot", {"stance": "Stand"}), "standing at the fuse panel still walks away")
	check(not UiState.at_station({}, "foot", {"stance": "Seated"}), "nothing changes with combat off")
	check(not CombatRoot.tube_next(f), "a missile first")
	check(CombatRoot.tube_next(f.merged({"tube_lock": 1.0}, true)), "a torpedo while the next missile looks for its lock")
	check(CombatRoot.tube_next(f.merged({"missiles": 0}, true)), "a torpedo when there is nothing else")


func test_a_gunner_turns_the_gun_and_not_the_ship() -> void:
	# A gunner turns the gun with the mouse and nothing they press flies the ship.
	var c := UiControls.new()
	c.context = "gunner"
	tree.root.add_child(c)
	c.set_process(false)
	var push := InputEventMouseMotion.new()
	push.relative = Vector2(200, -100)
	c.feed(push)
	var shoot := InputEventMouseButton.new()
	shoot.button_index = MOUSE_BUTTON_LEFT
	shoot.pressed = true
	c.feed(shoot)
	c.poll()
	var g := c.gunner_input(0.02)
	check(g["aim"].x > 0.1 and g["aim"].y > 0.1 and g["trigger"] == 1, "right, up and firing: %s" % g)
	check(g.keys() == ["aim", "trigger"], "flying is left alone")
	c.blocked = true
	c.poll()
	check(c.gunner_input(0.02)["trigger"] == 0, "a menu lets go of the trigger")
	c.free()


func test_only_the_engineer_moves_single_blocks() -> void:
	var f := fight()
	var s := UiState.new()
	s.take({"connected": true, "context": "pilot", "combat": f})
	# The screen follows the reports and gives the engineer alone the single blocks.
	var screen := UiSystemsScreen.new()
	screen.setup(s, UiGameLink.new(s), null)
	tree.root.add_child(screen)
	await frames()
	check(screen._rows["Guns"].more.disabled and not screen._presets["Fight"].disabled, "a pilot has the presets only")
	s.take({"combat": f.merged({"role": "Engineer", "fine": true, "status": "Disabled", "docked": {"price": 1234, "seconds": 40, "left": null}}, true)})
	await frames()
	check(not screen._rows["Guns"].more.disabled and screen._rows["LongDrive"].less.disabled, "the engineer has both")
	check("1,234" in screen._dock.text and screen._tow.visible, "bill and tow show: %s" % screen._dock.text)
	var scroll: ScrollContainer = screen._power.get_parent().get_parent()
	check(not scroll.is_ancestor_of(screen._dock) and not scroll.is_ancestor_of(screen._tow), "what costs money is not in the list that scrolls")
	var said: Array = screen.find_children("*", "Label", true, false).map(func(l: Label) -> String: return l.text)
	check("2 blocks of power not in use" in said and "9 fuses, 12 patches" in said, "spares in words: %s" % [said])
	screen.free()


func test_a_burning_room_can_be_vented() -> void:
	var f := fight()
	var s := UiState.new()
	s.take({"connected": true, "context": "pilot", "combat": f})
	var screen := UiSystemsScreen.new()
	screen.setup(s, UiGameLink.new(s), null)
	tree.root.add_child(screen)
	await frames()
	var b: Button = screen._vents.get_child(0)
	var shown := screen._vents.get_children().filter(func(v: Button) -> bool: return v.visible)
	check(shown == [b] and b.text == "Vent the engine room" and not b.disabled, "only the burning room: %s" % b.text)
	b.pressed.emit()
	await frames()
	check("Press again" in b.text, "somebody is in it: %s" % b.text)
	f["role"] = null
	await frames()
	check(b.disabled and "from inside the room" in screen._vent_why.text, "not from another room, and it says so")
	f["rooms"][0]["here"] = true
	f["rooms"][0]["vent"] = true
	await frames()
	check(not b.disabled and b.text == "Stop venting the engine room", b.text)
	screen.free()


func test_holes_and_patches_stay_where_they_were() -> void:
	var ship := Node3D.new()
	tree.root.add_child(ship)
	var w := CombatWounds.new()
	tree.root.add_child(w)
	var f := fight()
	var hits := [{"at": Vector3(11, -1, -6), "out": Vector3.RIGHT}]
	w.show_state(f, ship, hits)
	var at: Vector3 = w.hole_of(1, f["rooms"][1])["at"]
	check(at.is_equal_approx(Vector3(2.56, -1, -6)), "on the wall the shot came through: %s" % at)
	check(w._shown.keys() == ["hole 1"], "%s" % [w._shown.keys()])
	f["rooms"][1]["breach"] = false
	f["parts"][0]["patched"] = true
	f["parts"][1]["health"] = 0.1
	w.show_state(f, ship, [])
	check(w._shown.keys() == ["sealed 1", "patch Reactor", "burnt Cooler"], "%s" % [w._shown.keys()])
	check(w._shown["sealed 1"].position.is_equal_approx(at) and w.sparking().size() == 1, "the patch is over the hole")
	f["hull"] = 1.0
	f["parts"][0]["patched"] = false
	f["parts"][1]["health"] = 1.0
	w.show_state(f, ship, [])
	check(w._shown.is_empty(), "a dock leaves no trace")
	w.free()
	ship.free()


## What somebody under the wing of a hurt ship is offered.
func test_a_jammed_flap_is_offered_outside() -> void:
	var all: Node3D = load("res://boot/entities.gd").new()
	tree.root.add_child(all)
	all.set_process(false)
	var tern := ShipModel.create("tern")
	all.add_child(tern)
	all.ships[4] = tern
	var root := CombatRoot.new(null, all)
	root._looks[4] = {"marks": [], "mend": [{"point": "mend_flap_right", "at": Vector3(7.75, -2.28, 13.91), "half": Vector3(2.73, 0.25, 0.99), "reach": 1.9, "text": "Free the jammed flap"}]}
	same(root.outside_work(Vector3(-7.7, -4, 14)), [], "the other wing")
	var got := root.outside_work(Vector3(7.7, -4, 14))
	check(got.size() == 1 and got[0]["text"] == "Free the jammed flap" and got[0]["at"].distance_to(Vector3(7.7, -4, 14)) < 0.1, "%s" % [got])
	same(got[0]["action"], {"type": "Interact", "target": 4, "point": "mend_flap_right"}, "what it asks")
	all.locks["4/mend_flap_right"] = [0.5, 0.0]
	check("50%" in root.outside_work(Vector3(7.7, -4, 14))[0]["text"], "how far it is")
	root.free()
	all.free()


func test_parts_that_need_work_are_marked() -> void:
	var world := Node3D.new()
	tree.root.size = Vector2i(UiStyle.REF)
	tree.root.add_child(world)
	load("res://ui/tests/scenes_combat.gd").combat_repairs(world)
	await frames(4)
	var hud: CombatHud = world.find_children("*", "CombatHud", true, false)[0]
	check(hud.words_at.size() == 2, "both are named: %s" % [hud.words_at])
	world.free()


func test_the_pilot_is_told_to_ready_the_power() -> void:
	var s := UiState.new()
	var c := UiControls.new()
	var told := func(change: Dictionary) -> Array:
		s.take({"connected": true, "context": "pilot", "combat": fight().merged(change, true)})
		return UiFlightHints.of(s, c).map(func(p: Dictionary) -> String: return p["text"])
	var far: Dictionary = fight()["contacts"][0].merged({"far": 9000.0}, true)
	var beaten: Dictionary = fight()["contacts"][1]
	var prey: Dictionary = fight()["contacts"][0].merged({"raider": false, "trader": true}, true)
	same(told.call({}), ["Power to guns and shields"], "a raider is near")
	same(told.call({"contacts": [far]}), [], "a raider is far off")
	same(told.call({"contacts": [prey]}), ["Power to guns and shields"], "a freighter she marked herself")
	same(told.call({"contacts": [prey], "target": null}), [], "a freighter passing by")
	same(told.call({"preset": "Fight"}), [], "it is set")
	same(told.call({"preset": "Fight", "contacts": [far], "target": null}), [], "one is still about")
	same(told.call({"preset": "Fight", "contacts": [beaten]}), ["Power back to work"], "it is over")
	same(told.call({"preset": "Work", "contacts": [beaten]}), [], "and set back")
	same(told.call({"engineer": true}), [], "an engineer sees to it")
	same(told.call({"held": true}), [], "guns are locked near a port")
	c.free()


func test_a_stop_stays_clear_of_the_hud() -> void:
	for scene: String in ["root_stopped", "root_stopped_wanted", "root_stopped_flying"]:
		for text: float in [1.0, 2.0]:
			UiSettings.shared().set_value("text_scale", text)
			tree.root.size = Vector2i(UiStyle.REF)
			var before := tree.root.get_children()
			load("res://ui/tests/scenes_root.gd").call(scene, tree.root)
			await frames(5)
			var fight: Fight = tree.root.get_meta("fight")
			var panel: Rect2 = fight.hud._stop.get_global_rect()
			check(fight.hud._stop.visible and fight.hud._stop_rows.get_child_count() > 2, "%s %s: it shows" % [scene, text])
			check(Rect2(Vector2.ZERO, UiStyle.REF).encloses(panel), "%s %s: %s is off the screen" % [scene, text, panel])
			for o: Rect2 in fight.ui.hud.blocks() + [fight.hud._gun.get_global_rect()]:
				check(not panel.grow(-1).intersects(o), "%s %s: %s overlaps %s" % [scene, text, panel, o])
			tree.root.remove_meta("fight")
			fight._entities.free()
			for c in [fight.people, fight.fx, fight]: c.free()
			for c in tree.root.get_children():
				if not c in before: c.free()


## A part's mark does not sit on the word that says its room is on fire.
func test_marks_keep_off_the_words() -> void:
	var f := fight()
	var room: Dictionary = f["rooms"][0]
	f["parts"] = [{"name": "Reactor", "state": 0.3, "note": "", "at": room["at"] + Vector3(0, room["half"].y - 0.25, 0), "room": 0}]
	var s := UiState.new()
	s.take({"connected": true, "context": "pilot", "combat": f})
	var screen := UiSystemsScreen.new()
	screen.setup(s, UiGameLink.new(s), null)
	tree.root.add_child(screen)
	await frames(4)
	var cut: UiSystemsScreen.Cutaway = screen._cut
	check(cut.marks.size() == 1 and cut.said.size() > 0, "there is a mark and a word")
	for word: Rect2 in cut.said:
		for m: Vector2 in cut.marks:
			check(not word.grow(6).has_point(m), "the mark at %s is on the word at %s" % [m, word])
	screen.free()


## Aboard a real ship the engineer sees her cut open: her picture, with every room inside it, drawn a few times and then left alone.
func test_the_ship_is_cut_open() -> void:
	var s := UiState.new()
	var f := fight()
	f["ship"] = 7
	s.take({"connected": true, "context": "pilot", "combat": f})
	var link := UiGameLink.new(s)
	link.ships[7] = {"model": "tern", "state": {}}
	var screen := UiSystemsScreen.new()
	screen.setup(s, link, null)
	tree.root.add_child(screen)
	await frames(8)
	var side: ShipSide = screen._cut.side
	check(side.box.has_volume(), "there is no picture of the Tern")
	for r: Dictionary in ShipData.load_ship("tern").rooms:
		check(side.box.grow(0.3).encloses(AABB(r.min, r.max - r.min)), "the %s sticks out of the picture" % r.name)
	check(side._due == 0, "the picture is still being drawn")
	screen._refresh()
	await frames(2)
	check(side._due == 0, "the same ship is drawn again at each update")
	screen.free()
	link.free()
