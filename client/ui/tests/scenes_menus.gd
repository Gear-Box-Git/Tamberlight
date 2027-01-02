extends RefCounted
## Capture scenes for the menus. Each builds one screen on `root`.


static func _put(root: Node, screen: UiScreen) -> UiScreen:
	var s := UiState.new()
	UiDemo.fill(s)
	var c := UiControls.new()
	root.add_child(c)
	var l := UiGameLink.new(s)
	root.add_child(l)
	screen.setup(s, l, c)
	root.add_child(screen)
	if screen.cover > 0.0:
		var dark := ColorRect.new()
		dark.color = Color(UiStyle.DARK, screen.cover)
		dark.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
		dark.mouse_filter = Control.MOUSE_FILTER_IGNORE
		root.add_child(dark)
		root.move_child(dark, screen.get_index())
	return screen


static func title(root: Node) -> void:
	_put(root, UiTitleScreen.new())


static func servers(root: Node) -> void:
	UiServersScreen.path = "user://test_servers.cfg"
	UiServersScreen.remember("192.168.1.20", "Sam")
	UiServersScreen.remember("play.example.org:7000", "Sam")
	var s: UiServersScreen = _put(root, UiServersScreen.new())
	s.address_edit.text = "play example"
	s._join()


static func pause(root: Node) -> void:
	_put(root, UiPauseScreen.new())


static func pause_confirm(root: Node) -> void:
	var p: UiPauseScreen = _put(root, UiPauseScreen.new())
	p._ask_leave.call_deferred()


static func pause_back(root: Node) -> void:
	var p: UiPauseScreen = _put(root, UiPauseScreen.new())
	p._ask_back.call_deferred()


static func settings_reading(root: Node) -> void:
	var s: UiSettingsScreen = _put(root, UiSettingsScreen.new())
	s.rows["text_scale"].grab_focus.call_deferred()


static func settings_graphics(root: Node) -> void:
	var s: UiSettingsScreen = _put(root, UiSettingsScreen.new())
	s.open_page("Graphics")
	s.rows["graphics"].grab_focus.call_deferred()


static func settings_controls(root: Node) -> void:
	var s: UiSettingsScreen = _put(root, UiSettingsScreen.new())
	s.open_page(UiSettingsScreen.KEYS_PAGE)
	s.rows["talk"].grab_focus.call_deferred()
	s.listen("talk")
	var e := InputEventKey.new()
	e.physical_keycode = KEY_V
	e.pressed = true
	s.hear(e)


static func credits(root: Node) -> void:
	_put(root, UiCreditsScreen.new())


## The longest facts the server allows, on the screens with the most of them.
static func far_jobs(root: Node) -> void:
	_extreme(root, UiJobsScreen.new())


static func far_map(root: Node) -> void:
	_extreme(root, UiMapScreen.new())


## A friend near by is about to leave, with a long name.
static func map_shell(root: Node) -> void:
	var m := UiMapScreen.new()
	_put(root, m)
	m.state.take({"context": "pilot", "burn": {}, "shell": {"with": [], "leads": false, "offers": [{"ship": 7, "name": "Annabel Quillfeather", "to": "Vantry"}]}})


static func far_wrist(root: Node) -> void:
	var w := UiWristFlat.new()
	w.start_app = "Crew"
	_extreme(root, w)


static func _extreme(root: Node, screen: UiScreen) -> void:
	_put(root, screen)
	preload("res://ui/tests/test_everywhere.gd").extreme(screen.state)
	screen.state.changed.emit("jobs")
	screen.state.changed.emit("places")


static func _look(root: Node, page: String) -> UiLookScreen:
	var s: UiLookScreen = _put(root, UiLookScreen.new())
	s.open_page(page)
	return s


static func look_body(root: Node) -> void:
	_look(root, "Body")


static func look_face(root: Node) -> void:
	_look(root, "Face")


static func look_eyes(root: Node) -> void:
	_look(root, "Eyes")


static func look_hair(root: Node) -> void:
	_look(root, "Hair")


static func look_skin(root: Node) -> void:
	_look(root, "Skin")


static func look_marks(root: Node) -> void:
	_look(root, "Marks")


## An outfitter with something bought and something else tried on.
static func clothes(root: Node, kind := "outerwear", shop := true) -> UiClothesScreen:
	var s := UiClothesScreen.new()
	s.at_shop = shop
	_put(root, s)
	s.state.take({"counter": {"target": 1, "point": "term_outfitter"}, "money": 420, "wardrobe": {"owned": ["jumper", "cap"],
		"rows": PersonClothes.data()["items"].filter(func(i: Dictionary) -> bool: return "corrin_hall" in i["shops"])}})
	s.open_kind("shirt")
	s.pick("jumper")
	s.open_kind("headgear")
	s.pick("cap")
	s.open_kind("outerwear")
	s.pick("bomber")
	s.dye(3)
	s.open_kind(kind)
	return s


static func clothes_patch(root: Node) -> void:
	clothes(root, "patch").pick("patch_ondra")


static func clothes_home(root: Node) -> void:
	clothes(root, "headgear", false)


static func look_ask(root: Node) -> void:
	var s := _look(root, "Face")
	s.state.look_known = true
	s.back.call_deferred()
