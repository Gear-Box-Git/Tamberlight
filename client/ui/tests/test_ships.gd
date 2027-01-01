extends UiTest
## Your ships, and calling one.

const Deals := preload("res://ui/tests/test_deals.gd")


func _open() -> Array:
	var t: UiTest = Deals.new()
	t.tree = tree
	var s := UiShipsScreen.new()
	var g: Variant = await t._deal(s)
	s.state.take({"fleet": UiDemo.fleet()})
	failures.append_array(t.failures)
	return [s, g, t]


func _choose(s: UiShipsScreen, id: String) -> void:
	s.chosen = id
	s.refresh()


func _press(o: Array, starts: String) -> void:
	(o[2]._button(o[0], starts) as Button).pressed.emit()
	failures.append_array(o[2].failures)
	o[2].failures.clear()


func _says(s: UiShipsScreen, words: String) -> bool:
	return s._detail.find_children("*", "Label", true, false).any(func(l: Label) -> bool: return words in l.text)


func test_calls_the_ship_for_the_price_it_shows() -> void:
	var o: Array = await _open()
	var s: UiShipsScreen = o[0]
	_choose(s, "1")
	check(_says(s, "At Vantry") and _says(s, "and its cargo"), "says where it is")
	_press(o, "Bring it here for 720 credits")
	same(o[1].asked.back(), {"type": "Call", "ship": "1", "at_most": 720}, "asks at that price")
	s.state.take({"fleet": {"type": "Yours", "port": 5, "told": false, "ships": []}})
	s.state.take({"fleet": UiDemo.fleet()})
	_choose(s, "2")
	check(_says(s, "cannot fly as it is"), "a wreck is repaired first")
	_choose(s, "3")
	_press(o, "Call it off")
	same(o[1].asked.back(), {"type": "CallOff", "ship": "3"}, "calls it off")
	s.waiting = false
	_choose(s, "6")
	check(_says(s, "put down at Vantry"), "says what stays behind")
	o[2]._shut(s)


func test_only_a_ship_desk_fills_the_tank() -> void:
	var o: Array = await _open()
	var s: UiShipsScreen = o[0]
	_choose(s, "5")
	same(s._foot.get_children().filter(func(c: Node) -> bool: return c is Button).size(), 0, "nothing to press away from the desk")
	s.pump = {"type": "Interact", "target": 9, "point": "term_ship"}
	_choose(s, "5")
	_press(o, "Fill its tank")
	same(o[1].asked.slice(-2), [null, "List"], "fills it and looks again")
	o[2]._shut(s)


func test_words_for_everything_the_server_tells() -> void:
	var told := func(v: Variant) -> String: return (UiShipsScreen.news(UiGameLink.variant(v)) + [""])[0]
	same(told.call({"type": "Here", "model": "tern", "station": 5, "pad": 1}), "Your Tern is down in hangar 2", "Corrin has hangars")
	same(told.call({"type": "Here", "model": "wren", "station": 7, "pad": 0}), "Your Wren is down on pad 1", "Vantry has pads")
	same(told.call(UiDemo.fleet()), "", "nothing when the screen asked")
	same(told.call(UiDemo.fleet().merged({"told": true}, true)), "Your Tern is at Vantry. Open Your ships in the menu to have it flown to you", "after prison")
	same(told.call(UiDemo.fleet().merged({"told": true, "port": null}, true)), "Your Tern is at Vantry. At a port you can have it flown to you, under Your ships in the menu", "away from a port")
	check("Someone is aboard" in told.call({"type": "Off", "model": "tern", "why": "Aboard"}), "why it does not come")
