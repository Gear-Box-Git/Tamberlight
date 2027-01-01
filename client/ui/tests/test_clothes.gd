extends UiTest
## The screen where clothes are tried on, bought and worn.

const Fake := preload("res://ui/tests/test_look.gd").FakeGame
const Everywhere := preload("res://ui/tests/test_everywhere.gd")
const THERE := {"target": 9, "point": "term_outfitter"}


static func _sold(shop: String) -> Array:
	return PersonClothes.data()["items"].filter(func(i: Dictionary) -> bool: return shop in i["shops"])


func _open(at_shop := true, money := 500, more := {}) -> UiClothesScreen:
	tree.root.size = Vector2i(UiStyle.REF)
	var s := UiState.new()
	s.take({"connected": true, "context": "foot", "look": PersonLook.plain("body_f"), "look_known": true, "money": money, "counter": THERE if at_shop else {},
		"wardrobe": {"owned": [], "rows": _sold("corrin_hall") if at_shop else []}})
	s.take(more)
	var link := UiGameLink.new(s)
	link.attach(Fake.new())
	var screen := UiClothesScreen.new()
	screen.at_shop = at_shop
	screen.setup(s, link, UiControls.new())
	tree.root.add_child(link)
	link.set_process(false)
	tree.root.add_child(screen)
	await frames(4)
	return screen


func _shut(s: UiClothesScreen) -> void:
	s.link.free()
	s.controls.free()
	s.free()


func test_all_nine_kinds_are_sold_and_can_be_tried_on() -> void:
	for shop: String in ["corrin_hall", "vantry"]:
		var s := await _open(true, 500, {"wardrobe": {"owned": [], "rows": _sold(shop)}})
		same(s._shop()["place"], shop, "it knows whose shop this is")
		check(s._title.text == s._shop()["name"], "and says so")
		for k: String in ["eyewear", "footwear", "gloves", "headgear", "legwear", "outerwear", "shirt", "belt", "patch"]:
			s.open_kind(k)
			same(s._tabs.values().filter(func(b: Button) -> bool: return b.button_pressed), [s._tabs[k]], "one kind is marked")
			var all := s.listed(k)
			check(not all.is_empty(), "%s sells %s" % [shop, k])
			for i: Dictionary in all:
				if s.worn.get(k, {}).get("id", "") != i["id"]:
					s.pick(i["id"])
				for c in i["colours"].size():
					s.dye(c)
				same(s.stage.outfit["worn"][k], {"id": i["id"], "colour": i["colours"].size() - 1}, i["id"])
		same(s.link.game.calls.size(), 0, "trying on asks the server for nothing")
		_shut(s)


func test_it_buys_what_is_not_yours_and_then_wears_all() -> void:
	var s := await _open(true, 500)
	var game: RefCounted = s.link.game
	s.open_kind("outerwear")
	s.pick("bomber")
	s.dye(2)
	s.open_kind("headgear")
	s.pick("cap")
	same(s.cost(), s.price("bomber") + s.price("cap"), "the price of both")
	s.wear_it()
	s.wear_it() # a second press is not a second order
	same(game.calls.size(), 1, "one at a time")
	game.replied.emit(1, "")
	game.replied.emit(2, "")
	same(game.calls.slice(0, 2), ["bomber", "cap"].map(func(id: String) -> Dictionary: return {"type": "Clothes", "value": {"type": "Buy", "id": id}.merged(THERE)}), "both bought")
	var want := {"on": true, "worn": {"shirt": {"id": "tee", "colour": 0}, "legwear": {"id": "trousers", "colour": 0}, "footwear": {"id": "work_boots", "colour": 0},
		"outerwear": {"id": "bomber", "colour": 2}, "headgear": {"id": "cap", "colour": 0}}}
	same(game.calls[2], {"type": "Clothes", "value": {"type": "Wear", "outfit": want}}, "then worn")
	game.replied.emit(3, "")
	same([s.state.outfit, s.unpaid().size(), s.suit_button.visible], [want, 0, true], "it is on")
	s.wear_suit()
	same([game.calls[3]["value"]["outfit"]["on"], game.calls[3]["value"]["outfit"]["worn"]], [false, want["worn"]], "the suit again, and the clothes are remembered")
	_shut(s)


func test_a_refusal_stops_it_and_says_why() -> void:
	var s := await _open(true, 500)
	s.open_kind("headgear")
	s.pick("cap")
	s.pick("cap")
	check(not s.worn.has("headgear"), "a second press takes a hat off")
	s.pick("cap")
	s.wear_it()
	s.link.game.replied.emit(1, "TooFar")
	check(s.note.visible and not s.do_button.disabled, "says why, and can be tried again")
	same([s.link.game.calls.size(), s.owns("cap"), s.state.outfit], [1, false, {}], "nothing was worn or taken as bought")
	s.state.take({"money": 3})
	check(s.do_button.disabled, "not with too little money")
	s.open_kind("shirt")
	s.pick("tee")
	check(s.worn["shirt"]["id"] == "tee", "a shirt stays on")
	_shut(s)


func test_at_home_there_is_only_what_is_yours() -> void:
	var s := await _open(false, 500, {"wardrobe": {"owned": ["cap"], "rows": []}, "outfit": {"on": true, "worn": {"headgear": {"id": "cap", "colour": 1.0}}}})
	same(s.worn["headgear"], {"id": "cap", "colour": 1}, "what is on already, in whole numbers")
	var ids := []
	for k: String in UiClothesScreen.KINDS:
		ids.append_array(s.listed(k).map(func(i: Dictionary) -> String: return i["id"]))
	ids.sort()
	same(ids, ["cap", "leather_belt", "tee", "trousers", "work_boots"], "the free ones and the cap")
	_shut(s)


func test_it_fits_at_every_text_size() -> void:
	for scale: float in [1.0, 1.6]:
		UiSettings.shared().set_value("text_scale", scale)
		for shop: bool in [true, false]:
			var s := await _open(shop, 500, {"fight": {"kit": {}}})
			for k: String in UiClothesScreen.KINDS:
				s.open_kind(k)
				if shop:
					s.pick(s.listed(k)[-1]["id"])
				await frames(2)
				same(Everywhere.faults(s, Rect2(Vector2.ZERO, UiStyle.REF)), [] as Array[String], "%s at %s" % [k, scale])
			_shut(s)
	UiSettings.shared().set_value("text_scale", 1.0)


func test_the_game_hears_of_clothes_and_the_menu_opens_them() -> void:
	var was := UiRoot.ask_for_look
	UiRoot.ask_for_look = false
	var ui: UiRoot = load("res://ui/ui_root.tscn").instantiate()
	tree.root.add_child(ui)
	var game := Fake.new()
	ui.link.attach(game)
	var outfit := {"on": true, "worn": {"headgear": {"id": "cap", "colour": 1}}}
	game.connected.emit(7)
	game.spawned.emit(7, {"kind": {"type": "Person", "name": "Sam", "player": true, "look": null, "outfit": outfit}})
	same(ui.state.outfit, outfit, "what we came in")
	game.event.emit({"type": "Wardrobe", "owned": ["cap"], "rows": []})
	same(ui.state.wardrobe, {"owned": ["cap"], "rows": []}, "what we own")
	game.event.emit({"type": "Clothes", "who": 8, "outfit": {"on": false, "worn": {}}})
	same(ui.state.outfit, outfit, "another's clothes are not ours")
	game.now = {"connected": true, "context": "foot"}
	await frames(4)
	ui.open("pause")
	await frames(2)
	var row: Array = ui.screen.find_children("*", "Button", true, false).filter(func(b: Button) -> bool: return b.text == "Your clothes")
	row[0].pressed.emit()
	same([ui.screen_name, ui.screen.at_shop], ["clothes", false], "at home")
	var asked := []
	ui.suits_asked.connect(func(there: Dictionary) -> void: asked.append(there))
	ui.state.take({"counter": THERE, "fight": {"kit": {}}})
	ui.open("outfitter")
	await frames(2)
	same(game.calls[-1], {"type": "Clothes", "value": {"type": "Browse"}.merged(THERE)}, "it asks what is sold")
	ui.screen.find_children("*", "Button", true, false).filter(func(b: Button) -> bool: return b.text == "Suits and armour")[0].pressed.emit()
	same(asked, [THERE], "the suits are behind the same counter")
	ui.free()
	UiRoot.ask_for_look = was
