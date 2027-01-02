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
	for scale: float in [1.0, 2.0]:
		UiSettings.shared().set_value("text_scale", scale)
		await _names_on_every_gun(scale)
		await _figure_fits(scale)
	UiSettings.shared().reset()
	_words()
	_change_words()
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


## Every gun there is, bare and with a part in every place that takes one: each name on its own, inside the picture,
## clear of the title and the purse, and the whole gun in sight. Turned a little too, as a player may.
func _names_on_every_gun(scale: float) -> void:
	WorkbenchScreen.start_with({})
	var s := WorkbenchScreen.new()
	await _open(s)
	var guns := Array(DirAccess.get_files_at("res://assets/gear/guns")).filter(func(f: String) -> bool: return f.ends_with(".glb.import"))
	_check(guns.size() > 20, "found the guns: %d" % guns.size())
	for file: String in guns:
		var id := file.trim_suffix(".glb.import")
		var full := {}
		for part: String in GearBook.parts_for(id):
			full[GearBook.part(part)["slot"]] = part
		for parts: Array in [[], full.values()]:
			WorkbenchScreen.kept = {}
			s.from = {}
			s.show_guns([{"id": id, "parts": parts, "seed": 3, "condition": 1.0}], [], [], 0)
			await _wait()
			for turned: float in [0.0, 0.8, 2.4]:
				s.stage.turn(turned - s.stage.turned())
				var picture := Rect2(Vector2.ZERO, s.stage.size)
				var what := "%s with %d parts, text %s, turned %s" % [id, parts.size(), scale, turned]
				var plates: Array = s._labels.laid_out().map(func(l: Array) -> Rect2: return l[2])
				_check(plates.size() == GearBook.bench(id, PackedStringArray(parts), 3, 500, "", "")["slots"].filter(
						func(p: Dictionary) -> bool: return (s.stage.turntable.get_child(0) as GunModel).point(WorkbenchScreen.MARKS.get(p["slot"], "mount_" + p["slot"])) != null).size(), "a name for every place: " + what)
				for i in plates.size():
					_check(plates[i].size != Vector2.ZERO and picture.grow(0.5).encloses(plates[i]), "a name is off the picture: %s %s" % [what, plates[i]])
					for c: Control in s._labels.keep_off:
						if c.is_visible_in_tree():
							_check(not plates[i].intersects(Rect2(c.global_position - s.stage.global_position, c.size)), "a name lies on the words above: " + what)
					for j in i:
						_check(not plates[i].intersects(plates[j]), "two names lie over each other: " + what)
				_check(picture.encloses(s._labels.gun_rect()), "the gun does not fit: %s %s in %s" % [what, s._labels.gun_rect(), s.stage.size])
	s.free()


## A light suit and the heaviest ones, from head to foot and side to side, and filling most of the height.
func _figure_fits(scale: float) -> void:
	var s := SuitLockerScreen.new()
	await _open(s)
	for set_name: String in ["dray_light", "harrow_heavy", "ostrell_heavy", "reefwright_heavy", "calloway_heavy", "ostrell_powered"]:
		var worn: Array = ["dray_light_skin", "ostrell_light_pressure"]
		for slot in ArmourModel.SLOTS:
			if not GearBook.piece("%s_%s" % [set_name, slot], null).is_empty():
				worn.append("%s_%s" % [set_name, slot])
		s.show_kit(worn.map(func(id: String) -> Dictionary: return {"id": id, "sides": [1.0, 1.0, 1.0, 1.0]}), [], [], 0.0)
		await _wait()
		var seen := Rect2()
		for m: MeshInstance3D in s.stage.turntable.find_children("*", "MeshInstance3D", true, false):
			if not m.is_visible_in_tree():
				continue
			var box := m.get_aabb()
			for i in 8:
				var at := s.stage.camera.unproject_position(m.global_transform * box.get_endpoint(i))
				seen = Rect2(at, Vector2.ZERO) if seen == Rect2() else seen.expand(at)
		var what := "%s, text %s: %s in %s" % [set_name, scale, seen, s.stage.size]
		_check(Rect2(Vector2.ZERO, s.stage.size).encloses(seen), "the figure is cut off: " + what)
		_check(seen.size.y > s.stage.size.y * 0.7 and s.stage.size.y > root.size.y * 0.65, "the figure is small: " + what)
	s.free()


## What changed is said in words, so that the colour is not needed.
func _change_words() -> void:
	for w: Array in [["plain", 2.0, 1.62, true, "Down 19%, better"], ["share", 0.2, 0.25, true, "Up 5%, better"], ["kg", 37.4, 41.6, false, "Up 4.2 kg, worse"],
			["seconds", 0.35, 0.39, false, "Up 0.04 s, worse"], ["metres", 180.0, 60.0, true, "Down 120 m, better"], ["share", 0.2, 0.2, true, ""]]:
		var got := GearLines.change_words(w[0], {"before": w[1], "after": w[2], "better": w[3]})
		_check(got == w[4], "%s said as '%s'" % [w, got])
	var lines := GearLines.new()
	root.add_child(lines)
	lines.fill([{"name": "Kick", "before": 2.0, "after": 1.0, "better": true}, {"name": "Noise", "before": 180.0, "after": 180.0, "better": null}])
	_check(lines.find_children("*", "Label", true, false).any(func(l: Label) -> bool: return l.text == "Down 50%, better"), "the line says which way and whether it is good")
	var bars := lines.find_children("*", "UiBar", true, false)
	_check(bars.size() == 2 and bars.all(func(b: UiBar) -> bool: return b.mark >= 0), "every bar is marked with how it was")
	lines.free()
