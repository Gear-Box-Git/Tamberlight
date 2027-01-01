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
	same(told.call({"type": "Here", "model": "tern", "station": 5, "pad": 11, "hangar": 12}), "Your Tern is in Hangar 12. Take any lift.", "which hangar, and how to get there")
	same(told.call({"type": "Here", "model": "wren", "station": 7, "pad": 0}), "Your Wren is down on pad 1", "Vantry's open pads are pads")
	same(told.call({"type": "Stored", "model": "tern", "station": 7}), "Your Tern is in the store at Vantry. Call it at a ship desk for nothing.", "put away")
	same(told.call(UiDemo.fleet()), "", "nothing when the screen asked")
	same(told.call(UiDemo.fleet().merged({"told": true}, true)), "Your Tern is at Vantry. Open Your ships in the menu to have it flown to you", "after prison")
	same(told.call(UiDemo.fleet().merged({"told": true, "port": null}, true)), "Your Tern is at Vantry. At a port you can have it flown to you, under Your ships in the menu", "away from a port")
	check("Someone is aboard" in told.call({"type": "Off", "model": "tern", "why": "Aboard"}), "why it does not come")


## A ship in the store under a port, and one that waits for a hangar.
func test_the_store_and_the_queue() -> void:
	var o: Array = await _open()
	var s: UiShipsScreen = o[0]
	var ship := func(id: String, station: int, call: Variant) -> Dictionary:
		return {"ship": id, "model": "tern", "at": {"type": "Store", "station": station}, "hull": 1.0, "fuel": 1.0, "crates": 0, "call": call}
	s.state.take({"fleet": {"type": "Yours", "port": 5, "told": false, "ships": [
		ship.call("1", 5, {"type": "Can", "fee": 0, "seconds": 4, "mend": false, "unload": false}),
		ship.call("2", 7, {"type": "Can", "fee": 120, "seconds": 40, "mend": false, "unload": false}),
		ship.call("3", 5, {"type": "Queued", "place": 3})]}})
	var rows := func() -> Array:
		return s._rows.find_children("*", "Label", true, false).map(func(l: Label) -> String: return l.text)
	check("In the store here" in rows.call() and "In the store at Vantry" in rows.call(), "where each is: %s" % [rows.call()])
	check("3rd in line for a hangar" in rows.call(), "and its place in the queue")
	_choose(s, "1")
	check(_says(s, "In the store here") and _says(s, "Free"), "a ship below costs nothing")
	_press(o, "Call it up. Free")
	same(o[1].asked.back(), {"type": "Call", "ship": "1", "at_most": 0}, "asked for nothing")
	s.waiting = false
	_choose(s, "2")
	check(_says(s, "In the store at Vantry"), "one in another store")
	same(s._foot.get_children().filter(func(c: Node) -> bool: return c is Button).map(func(b: Button) -> String: return b.text), ["Bring it here for 120 credits"], "is flown in for a fee")
	_choose(s, "3")
	check(_says(s, "3rd in line"), "says how many are before it")
	_press(o, "Call it off")
	same(o[1].asked.back(), {"type": "CallOff", "ship": "3"}, "and can be called off")
	o[2]._shut(s)


func test_places_in_a_queue_and_a_lift_with_nowhere_to_go() -> void:
	same([1, 2, 3, 4, 11, 12, 13, 21, 22, 103, 111].map(UiWords.ordinal), ["1st", "2nd", "3rd", "4th", "11th", "12th", "13th", "21st", "22nd", "103rd", "111th"], "ordinals")
	same(UiWords.REFUSALS["NoHangar"], "No ship of yours is in a hangar here. Call one at a ship desk first.", "what a lift says")
