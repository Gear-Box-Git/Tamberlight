## godot --headless --path client -s res://gear/tests/locker_screen_test.gd
## The suit locker and the workbench: what is shown before a choice, what each choice asks for, and getting about by keys.
extends SceneTree

const Shot := preload("res://gear/dev/locker_shot.gd")

var _wrong := 0
var _asked: Array = []


func _initialize() -> void:
	await process_frame
	UiSettings.shared().path = "user://test_settings.cfg"
	UiSettings.shared().reset()
	root.size = Vector2i(1440, 810)
	await _suit()
	await _bench()
	_words()
	print("locker screens: %d wrong" % _wrong)
	quit(1 if _wrong else 0)


func _check(ok: bool, what: String) -> void:
	if not ok:
		_wrong += 1
		printerr("FAIL " + what)


func _open(s: GearScreen) -> void:
	s.setup(UiState.new(), UiGameLink.new(), UiControls.new())
	root.add_child(s)
	Shot.fill(s)
	_asked = []
	s.asked.connect(func(a: Dictionary) -> void: _asked.append(a))
	await _wait()


func _wait() -> void:
	for i in 3:
		await process_frame


func _button(s: GearScreen, key: String) -> Button:
	for b: Button in s.list.find_children("*", "Button", true, false):
		if str(b.get_meta("key")) == key:
			return b
	_check(false, "no button '%s'" % key)
	return Button.new()


func _paint_button(s: SuitLockerScreen, key: String) -> Button:
	for b: Button in s._paints.find_children("*", "Button", true, false):
		if str(b.get_meta("key", "")) == key and not b.is_queued_for_deletion():
			return b
	_check(false, "no paint button '%s'" % key)
	return Button.new()


func _press(s: GearScreen, key: String) -> void:
	var b := _button(s, key)
	b.grab_focus()
	await _wait()
	b.pressed.emit()
	await _wait()


func _suit() -> void:
	var s := SuitLockerScreen.new()
	await _open(s)
	_check(s.list.get_child_count() == 8, "eight places to wear something")
	_check(s.lines.find_children("*", "UiBar", true, false).all(func(b: UiBar) -> bool: return b.mark < 0), "a change is marked before anything was tried")
	await _press(s, "slot:chest")
	_check(s.slot == "chest", "pressing a slot opens it")
	_check(root.gui_get_focus_owner() != null and s.is_ancestor_of(root.gui_get_focus_owner()), "nothing has focus after opening a slot")
	_check(s.stage._held.has("chest"), "opening the choices must not undress the figure")
	_button(s, "buy:harrow_heavy_chest").grab_focus()
	await _wait()
	_check(_asked.is_empty(), "looking at a piece must not buy it")
	_check(s.stage._wears["chest"][0] == "harrow", "the figure tries the piece on")
	_check(s.lines.find_children("*", "UiBar", true, false).any(func(b: UiBar) -> bool: return b.mark >= 0), "the change shows in the numbers")
	await _press(s, "buy:harrow_heavy_chest")
	await _press(s, "take:0")
	_check(s.note.text.contains("Ruck 2 will come off"), "a medium pack cannot stay on a light chest: '%s'" % s.note.text)
	await _press(s, "off")
	_check(_asked == [{"type": "Buy", "id": "harrow_heavy_chest", "count": 1}, {"type": "Take", "stored": 0}, {"type": "TakeOff", "slot": "chest"}], "asked for %s" % [_asked])
	_check(not s.stage._held.has("chest") and not s.stage._held.has("pack"), "taking the chest off takes the pack off the figure")
	_check(s.back() and s.slot == "", "back goes to the list of slots")
	await _wait()
	_check(str(root.gui_get_focus_owner().get_meta("key", "")) == "slot:chest", "and to the slot it came from")
	_check(s.stage._held.has("chest"), "leaving the choices puts the figure back as it was")
	_check(not s.back(), "back from the list leaves the screen")
	# A number: seen on the figure while it is typed, kept only on Enter, and only figures count.
	_asked = []
	var edit: LineEdit = s._paints.find_children("*", "LineEdit", true, false)[0]
	edit.text = "4x7"
	edit.text_changed.emit(edit.text)
	await _wait()
	_check(edit.text == "47" and _asked.is_empty(), "letters are dropped and typing asks nothing: '%s' %s" % [edit.text, _asked])
	var numbered := 0
	for slot: String in s.stage._held:
		for h: Node in s.stage._held[slot]:
			for m: MeshInstance3D in h.find_children("*", "MeshInstance3D", true, false):
				var mat := m.get_surface_override_material(0) as ShaderMaterial
				if mat != null and mat.shader == GearLook.NUMBERED:
					numbered += 1
					_check(mat.get_shader_parameter("figures") == Vector3i(4, 7, 0) and mat.get_shader_parameter("count") == 2, "47 is painted as 47")
	_check(numbered >= 4, "the chest, both shoulders and the pack carry it: %d" % numbered)
	edit.text_submitted.emit(edit.text)
	edit.text = ""
	edit.text_submitted.emit("")
	_check(_asked.map(func(a: Dictionary) -> Variant: return a["paint"]["number"]) == [47, null], "Enter keeps it, and nothing means none: %s" % [_asked])
	# Wear is painted like a colour, and a crew's coat can be saved and taken off.
	_asked = []
	_paint_button(s, "wear:60").pressed.emit()
	_check(_asked.size() == 1 and _asked[0]["paint"]["wear"] == 60, "wear is asked for: %s" % [_asked])
	var fresh := GearLook.surface("ostrell_grey", GearLook.paint_from({"colours": [null, null, null]}), 0.2, 0.05)
	var worn := GearLook.surface("ostrell_grey", GearLook.paint_from({"colours": [null, null, null], "wear": 60}), 0.2, 0.05)
	_check(worn.get_shader_parameter("wear") > fresh.get_shader_parameter("wear") + 0.5, "worn paint shows on top of the piece's own wear")
	s.crew = {"scheme": {"colours": [[150, 34, 28], null, null], "wear": 0, "number": null}, "company": false, "on": true, "party_has": true, "company_has": false, "leads": true, "may": false}
	s._fill_paints()
	_asked = []
	_paint_button(s, "crew:wear").pressed.emit()
	_paint_button(s, "crew:save:party").pressed.emit()
	_paint_button(s, "crew:drop:party").pressed.emit()
	_check(_asked.map(func(a: Dictionary) -> String: return a["type"]) == ["WearScheme", "CrewScheme", "CrewScheme"] and not _asked[0]["on"] and _asked[2]["paint"] == null, "crew paint is asked for: %s" % [_asked])
	s.crew = null
	s._fill_paints()
	# Something a player made says so, and is asked for by its item.
	var mine := {"id": "dray_medium_chest", "sides": [1.0, 1.0, 1.0, 1.0], "made": {"item": "900", "quality": 940, "by": "Ann"}}
	s.show_kit([{"id": "dray_light_pressure"}], [{"index": 3}.merged(mine)], [], 0.0, 100)
	_asked = []
	s.open_slot("chest")
	await _wait()
	_check(_button(s, "take:3").find_children("*", "Label", true, false).any(func(l: Label) -> bool: return "made by Ann, excellent" in l.text), "the maker's name is on it")
	await _press(s, "take:3")
	_check(_asked == [{"type": "TakeMade", "item": "900"}], "asked for %s" % [_asked])
	# Nothing to spend, nothing left, and a pack no chest here can hold.
	s.show_kit([{"id": "dray_light_pressure"}], [], [{"id": "dray_light_chest", "price": 500}, {"id": "dray_heavy_pack", "price": 1}, {"id": "dray_light_pack", "price": 1, "left": 0}], 0.0, 100)
	_asked = []
	s.open_slot("chest")
	await _wait()
	await _press(s, "buy:dray_light_chest")
	s.open_slot("pack")
	await _wait()
	await _press(s, "buy:dray_heavy_pack")
	_check(s.note.text.contains("heavier chest"), "says why not: '%s'" % s.note.text)
	await _press(s, "buy:dray_light_pack")
	_check(_asked.is_empty(), "asked for what it cannot have: %s" % [_asked])
	s.open_slot("")
	s.show_kit([], [], [], 0.0)
	await _wait()
	_check(s.list.find_children("*", "Label", true, false).any(func(l: Label) -> bool: return l.text == "You have no armour. The wardrobe in the lodgings over Corrin's hall sells some."), "with no armour at all it says where to buy it")
	s.free()


func _bench() -> void:
	WorkbenchScreen.start_with({})
	var s := WorkbenchScreen.new()
	await _open(s)
	_check(s.list.get_child_count() == 1 + GearBook.bench("ostrell_p9", [], 0, 500, "", "")["slots"].size(), "a line for the gun and for every place on it")
	for w in [1440.0, 700.0]:
		s.stage.size.x = w
		var end := -INF
		for l: Array in s._labels.laid_out():
			_check(l[2] >= end, "label '%s' lies over the one before" % l[0])
			end = l[2] + s._labels._wide(l[0])
	_check(not s._buy.visible and not s._reset.visible, "nothing to pay before anything is changed")
	# A part of theirs costs nothing, one from the counter costs its price, and nothing is asked before they pay.
	await _press(s, "slot:sight")
	_button(s, "fit:sight_scope26").grab_focus()
	await _wait()
	_check(s.parts == ["muzzle_hush34", "sight_window"], "looking at a part does not put it on")
	await _press(s, "fit:sight_ring")
	_check(s.slot == "" and "sight_ring" in s.parts and s.bill()["total"] == 0 and s._buy.text == "Put it together", "a part they have is free: %s" % s._buy.text)
	await _press(s, "slot:sight")
	await _press(s, "fit:sight_scope26")
	var scope: int = GearBook.part("sight_scope26")["price"]
	_check(s.bill()["total"] == scope and s._buy.disabled and "You need %s more" % UiWords.number(scope - 1000) in s._bill.text, "the scope is too dear: %s" % s._bill.text)
	s._range.pressed.emit()
	_check(RangeScreen.trying == {"id": "ostrell_p9", "parts": ["muzzle_hush34", "sight_scope26"], "seed": 3, "quality": 500}, "but can be tried: %s" % [RangeScreen.trying])
	s._buy.pressed.emit()
	_check(_asked.is_empty(), "nothing was asked for yet: %s" % [_asked])
	# Back from the range on a new screen, with more money.
	s.free()
	s = WorkbenchScreen.new()
	await _open(s)
	_check("sight_scope26" in s.parts, "the build is still on the bench: %s" % [s.parts])
	s.show_guns(s._guns, s._stored, s._for_sale, 90000)
	await _wait()
	await _press(s, "slot:muzzle")
	await _press(s, "off")
	_check((s.stage.turntable.get_child(0) as GunModel)._fitted.size() == 1, "taking the muzzle off takes it off the picture")
	s._buy.pressed.emit()
	_check(not _asked[0]["parts"].is_typed(), "the game takes no typed lists")
	_check(_asked == [{"type": "Build", "from": {"type": "Carried", "value": 0}, "parts": ["sight_scope26"], "at_most": scope}], "asked for %s" % [_asked])
	s._reset.pressed.emit()
	await _wait()
	_check(s.parts == ["muzzle_hush34", "sight_window"], "and it can all be undone: %s" % [s.parts])

	# A gun from the counter, which turns into the player's own once paid for.
	_asked = []
	await _press(s, "slot:gun")
	await _press(s, "gun:New:dray_steward")
	await _press(s, "slot:sight")
	await _press(s, "fit:sight_ring")
	_check(s.bill()["total"] == 980 and "You have: Ring sight" in s._bill.text, "only the gun is paid for: %s" % s._bill.text)
	s._buy.pressed.emit()
	_check(_asked == [{"type": "Build", "from": {"type": "New", "value": "dray_steward"}, "parts": ["sight_ring"], "at_most": 980}], "asked for %s" % [_asked])
	var more := s._guns + [{"id": "dray_steward", "parts": ["sight_ring"], "seed": 9, "condition": 1.0, "loaded": 0, "spare": 0}]
	s.show_guns(more, s._stored.slice(1), s._for_sale, 89000)
	await _wait()
	_check(s.from == {"type": "Carried", "value": 2} and not s._buy.visible, "the new gun is on the bench as theirs: %s" % [s.from])
	_check("It is yours, and with you. It has no rounds yet" in s._bill.text, "and it says so: %s" % s._bill.text)

	# One that is stored moves up the list when a part before it is used.
	var gun := {"index": 1, "id": "dray_steward", "parts": [], "seed": 5, "made": null}
	s.show_guns([], [{"index": 0, "id": "sight_ring"}, gun], [], 0)
	await _wait()
	_check(s.from == {"type": "Stored", "value": 1}, "with none carried, the stored one is on the bench: %s" % [s.from])
	await _press(s, "slot:sight")
	await _press(s, "fit:sight_ring")
	s._buy.pressed.emit()
	s.show_guns([], [gun.merged({"index": 0, "parts": ["sight_ring"]}, true)], [], 0)
	await _wait()
	_check(s.from == {"type": "Stored", "value": 0} and "Done" in s._bill.text, "it is followed: %s %s" % [s.from, s._bill.text])
	s.show_guns([], [], [])
	await _wait()
	s.open_slot("")
	_check(s.list.get_child(0) is Label and s.list.get_child_count() == 2, "with no gun it says so, and offers the way back")
	s.free()


func _words() -> void:
	for w: Array in [["kg", -4.25, false, "−4.3 kg"], ["share", 0.17, true, "+17%"], ["share", 0.0004, true, ""], ["degrees", -40.0, false, "−40 °C"], ["g", 0.0, false, "0.00 g"], ["metres", 60.0, false, "60 m"]]:
		_check(GearLines.words(w[0], w[1], w[2]) == w[3], "%s written as '%s'" % [w, GearLines.words(w[0], w[1], w[2])])
