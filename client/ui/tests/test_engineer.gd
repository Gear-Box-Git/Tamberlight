extends UiTest
## The engineer's screen, the keys that move power, and the dock that sells parts: what each button asks for, what is grey
## and why, and that a refusal is told in words.

const Fight := preload("res://ui/tests/test_combat.gd")

var dock: UiDemo.Dock
var s: UiState
var link: UiGameLink
var controls: UiControls


func _put(screen: UiScreen, change := {}) -> UiScreen:
	tree.root.size = Vector2i(UiStyle.REF)
	dock = UiDemo.Dock.new()
	s = UiState.new()
	UiDemo.fill(s)
	s.combat = Fight.fight().merged({"role": "Engineer", "fine": true, "docked": {"price": 0, "seconds": 0, "left": null}}, true).merged(change, true)
	link = UiGameLink.new(s)
	link.attach(dock)
	link.set_process(false)
	controls = UiControls.new()
	tree.root.add_child(link)
	tree.root.add_child(controls)
	screen.setup(s, link, controls)
	tree.root.add_child(screen)
	return screen


func _away(screen: UiScreen) -> void:
	screen.free()
	link.free()
	controls.free()


func _order(o: Dictionary) -> Dictionary:
	return {"type": "Order", "value": o}


func _button(screen: UiScreen, key: String) -> Button:
	for b: Button in screen.find_children("*", "Button", true, false):
		if str(b.get_meta("key", "")) == key and not b.is_queued_for_deletion(): return b
	return null


func _words(under: Node) -> String:
	return "\n".join(under.find_children("*", "Label", true, false).filter(func(l: Label) -> bool: return l.is_visible_in_tree()).map(func(l: Label) -> String: return l.text))


func test_the_engineers_buttons_ask_for_the_right_thing() -> void:
	var screen: UiSystemsScreen = _put(UiSystemsScreen.new(), {"shield": [0.5, 1.2], "shield_now": ["charging", ""]})
	await frames(2)
	screen._presets["Run"].pressed.emit()
	screen._rows["Guns"].more.pressed.emit()
	screen._rows["Guns"].less.pressed.emit()
	screen._side_rows[0].push.pressed.emit()
	screen._side_rows[1].feed.pressed.emit()
	screen._pumps[0].pressed.emit()
	screen._level.pressed.emit()
	same(dock.asked.slice(0, 5), [_order({"type": "Preset", "value": "Run"}), _order({"type": "MoveBlock", "from": null, "to": "Guns"}), _order({"type": "MoveBlock", "from": "Guns", "to": null}),
		_order({"type": "ShiftShield", "from": 1, "to": 0, "amount": 100.0}), _order({"type": "FocusShield", "value": 1})], "power and shield")
	var pumped: Array = dock.asked[5]["value"]["value"]
	check(dock.asked[5]["value"]["type"] == "Trim" and is_equal_approx(pumped[2], 0.15) and pumped[0] == 0.0, "a quarter of the way forward from 30 cm back: %s" % [dock.asked[5]])
	same(dock.asked[6], _order({"type": "Trim", "value": [0.0, 0.0, 0.0]}), "spread evenly")
	s.combat["focus"] = 1
	await frames(2)
	screen._side_rows[1].feed.pressed.emit()
	same(dock.asked[-1], _order({"type": "FocusShield", "value": null}), "the same button stops feeding it")
	check("fed first" in screen._side_rows[1].said.text, "and it says so: %s" % screen._side_rows[1].said.text)
	var opened := []
	screen.go.connect(func(to: String) -> void: opened.append(to))
	screen._fit.pressed.emit()
	check(screen._fit.visible and opened == ["fitting"], "parts and guns: %s" % [opened])
	s.combat["docked"] = null
	await frames(2)
	check(not screen._fit.visible and not screen._dock.visible, "only at a dock")
	_away(screen)


func test_what_to_fix_is_numbered_and_says_where() -> void:
	var screen: UiSystemsScreen = _put(UiSystemsScreen.new())
	await frames(2)
	var said := _words(screen._first)
	check(said.begins_with("1\nPut out the fire\nEngine room, here\n2\nFit the scanner\nCockpit, 31 m"), said)
	var bays := _words(screen._bays)
	for w: String in ["Scanner bay", "Empty", "Cooler bay", "Standing open", "Loose: cooler, Calloway & Finch B, size 2", "100%, on the deck"]:
		check(w in bays, "'%s' in %s" % [w, bays])
	check("The reactor gives 24 blocks, 24 are asked for." == screen._supply.text, screen._supply.text)
	check("78%" in screen._heat.text, screen._heat.text)
	var parts: Array = screen._cut.names.map(func(n: Dictionary) -> String: return n["words"])
	check(parts.size() == 8 and "Cooler: 30%, hot, open" in parts and "Scanner: empty bay" in parts and "Reactor: warm" in parts, "each part's heat in a word: %s" % [parts])
	s.combat.merge({"supply": 12.0, "first": []}, true)
	await frames(2)
	check("weaker" in screen._supply.text and "Nothing needs mending." in _words(screen._first), "a weak reactor, and nothing to do: %s" % screen._supply.text)
	_away(screen)


func test_grey_buttons_say_why() -> void:
	var screen: UiSystemsScreen = _put(UiSystemsScreen.new(), {"role": "Gunner", "fine": false})
	await frames(2)
	for b: Button in [screen._presets["Fight"], screen._rows["Guns"].more, screen._side_rows[1].push, screen._side_rows[0].feed, screen._pumps[0], screen._level]:
		check(b.disabled, "a gunner cannot: %s" % b.text)
	check("fuse panel" in screen._why.text and "fuse panel" in screen._shield_why.text and "fuse panel" in screen._trim_why.text and not screen._press.visible, "and is told who can")
	s.combat.merge({"role": "Pilot", "shield": [0.5, 0.9], "shield_now": ["", ""]}, true)
	await frames(2)
	check(not screen._side_rows[0].push.disabled and screen._side_rows[0].feed.disabled and "engineer's work" in screen._shield_why.text, "a pilot pushes but does not feed: %s" % screen._shield_why.text)
	check("engineer" in screen._why.text and "engineer's work" in screen._trim_why.text, "single blocks and fuel")
	s.combat.merge({"role": "Engineer", "fine": true, "shield": [0.0, 1.6], "shield_now": ["back in 12 s", ""], "spare": 0, "trim": {"x": 0.0, "z": 0.6, "most_x": 0.2, "most_z": 0.6}}, true)
	await frames(2)
	check("The front has gone down and takes nothing yet, back in 12 s." in screen._shield_why.text and "The back holds all it can." in screen._shield_why.text, screen._shield_why.text)
	check("take a block from something else" in screen._why.text, screen._why.text)
	check(screen._pumps[1].disabled and not screen._pumps[0].disabled and "No more fuel can go back" in screen._trim_why.text, screen._trim_why.text)
	s.combat["supply"] = 0.0
	await frames(2)
	check("no power" in screen._trim_why.text and "no power" in screen._shield_why.text, "a dead reactor")
	_away(screen)
	check(UiSystemsScreen.giver([0.2, 0.3, 0.9, 0.1], 2) == 1 and UiSystemsScreen.giver([0.2, 0.3, 0.9, 0.1], 0) == 2, "four sides: from the fullest other one")


## Press, and hold, with the clock the game uses.
func _press_key(k: Key, held := false) -> void:
	controls.feed(key(k))
	await frames(2)
	if held:
		var began := Time.get_ticks_msec()
		while Time.get_ticks_msec() < began + BlockKeys.HOLD + 60: await frames(1)
	controls.feed(key(k, false))
	await frames(2)


func test_one_key_moves_a_block_with_the_screen_up() -> void:
	var screen: UiSystemsScreen = _put(UiSystemsScreen.new())
	controls.blocked = true # as `UiRoot` sets it under any screen
	await frames(2)
	check(screen._rows["Guns"].key.visible and screen._rows["Guns"].key.shown().begins_with("4"), "the row shows its key: %s" % screen._rows["Guns"].key.shown())
	await _press_key(KEY_4)
	await _press_key(KEY_9)
	same(dock.asked, [_order({"type": "MoveBlock", "from": null, "to": "Guns"}), _order({"type": "MoveBlock", "from": null, "to": "Cooling"})], "a press gives one")
	dock.asked.clear()
	await _press_key(KEY_5, true)
	same(dock.asked, [_order({"type": "MoveBlock", "from": "Shield", "to": null})], "holding takes one, once")
	dock.asked.clear()
	var told := []
	s.notice.connect(func(text: String, _tone: String) -> void: told.append(text))
	await _press_key(KEY_7, true)
	s.combat["spare"] = 0
	await _press_key(KEY_4)
	check(dock.asked.is_empty() and told == ["Long drive has no blocks to take.", "No blocks to spare. Take one from something else first."], "what cannot be done is said and not sent: %s" % [told])
	s.combat.merge({"spare": 2, "fine": false}, true)
	await _press_key(KEY_4)
	check(dock.asked.is_empty() and not screen._rows["Guns"].key.visible, "nobody else's keys do anything")
	_away(screen)


func test_one_key_moves_a_block_from_the_seat() -> void:
	var ui := UiRoot.new()
	tree.root.add_child(ui)
	ui.set_process(false)
	dock = UiDemo.Dock.new()
	ui.link.attach(dock)
	ui.link.set_process(false)
	ui.close_all()
	ui.screen = null
	controls = ui.controls
	var fight := CombatRoot.new(ui, null)
	fight.state = Fight.fight().merged({"role": "Engineer", "fine": true}, true)
	var told := []
	ui.state.notice.connect(func(text: String, _tone: String) -> void: told.append(text))
	controls.blocked = false
	for at: Array in [["station", 1], ["foot", 0]]:
		dock.asked.clear()
		controls.context = at[0]
		for down: bool in [true, false]:
			controls.feed(key(KEY_6, down))
			controls.poll()
			fight._buttons()
		same(dock.asked.size(), at[1], "in context %s: %s" % [at[0], dock.asked])
	same(told, ["Engines 7, 1 to spare"], "the seat shows no blocks, so it is said")
	fight.free()
	ui.free()


func _shop(change := {}) -> FittingScreen:
	var screen: FittingScreen = _put(FittingScreen.new(), change)
	await frames(3)
	return screen


func _choose(screen: FittingScreen, keys: Array) -> void:
	for k: String in keys:
		var b := _button(screen, k)
		check(b != null, "there is a '%s'" % k)
		if b == null: return
		if k.begins_with("row:") or k.begins_with("unit:"): b.grab_focus()
		else: b.pressed.emit()
		await frames(2)


func test_fitting_shows_every_slot_and_what_would_change() -> void:
	var screen := await _shop()
	same(screen.places().size(), 10, "eight bays and two mounts")
	check(screen._stage.labels.laid.size() == 10, "each has its name on the ship: %d" % screen._stage.labels.laid.size())
	for i in screen._stage.labels.laid.size():
		for j in i:
			check(not (screen._stage.labels.laid[i]["box"] as Rect2).intersects(screen._stage.labels.laid[j]["box"]), "two names overlap")
	var column := _words(_button(screen, "bay:Cooler"))
	for w: String in ["Cooler", "Dray & Sons C", "Keeps her cool", "Weight", "120 kg", "Power", "30%", "Price", "3,600"]:
		check(w in column, "'%s' in the column: %s" % [w, column])
	check("Empty" in _words(_button(screen, "bay:Scanner")), "an empty bay says so")
	check(not "Better" in _words(screen._lines), "nothing is compared yet")
	await _choose(screen, ["bay:Reactor", "group:Halloran", "row:CHalloran:2"])
	var lines := _words(screen._lines)
	check("Better, +3.6 blocks\n27.6 blocks" in lines and "Worse, −20%\n80%" in lines and "Better, −0.05 t" in lines, "before and after, in words too: %s" % lines)
	check("runs hot" in screen._words.text, screen._words.text)
	check(screen.back() and screen.slot == "" and not screen.back(), "back goes to the slots first")
	await frames(2)
	same(screen._focus_key(), "bay:Reactor", "and to the slot it came from")
	_away(screen)


func test_what_the_dock_is_asked_for() -> void:
	var screen := await _shop()
	await _choose(screen, ["bay:Reactor", "group:Ostrell", "size:1", "row:BOstrell:1"])
	var what := {"type": "Part", "kind": "Reactor", "part": {"maker": "Ostrell", "grade": "B", "size": 1}, "fit": true}
	check(_button(screen, "buy").text == "Buy and fit, 2,916 credits" and "on the deck beside you" in _words(screen._foot), "price, and where the old one goes: %s" % _button(screen, "buy").text)
	_button(screen, "buy").pressed.emit()
	same(dock.asked, [{"type": "Refit", "value": what}], "buy and fit")
	check(_button(screen, "buy").disabled and "Asking the dock" in _words(screen._foot), "not twice while it waits")
	dock.replied.emit(1, "")
	check(not _button(screen, "buy").disabled and "Fitted." in _words(screen._foot), _words(screen._foot))
	_button(screen, "spare").pressed.emit()
	same(dock.asked[-1], {"type": "Refit", "value": what.merged({"fit": false}, true)}, "a spare")
	dock.replied.emit(2, "")
	screen._open("")
	await _choose(screen, ["mount:1", "row:Mender:1"])
	check(_button(screen, "spare") == null and _button(screen, "off").text == "Take the Pike Single off, you get 450 credits", "no spare guns")
	_button(screen, "buy").pressed.emit()
	same(dock.asked[-1], {"type": "Refit", "value": {"type": "Gun", "mount": 1, "gun": [2, 1]}}, "a gun")
	dock.replied.emit(3, "")
	_button(screen, "off").pressed.emit()
	same(dock.asked[-1], {"type": "Refit", "value": {"type": "Gun", "mount": 1, "gun": null}}, "take it off")
	dock.replied.emit(4, "")
	screen._open("")
	await _choose(screen, ["loose", "unit:5"])
	check(_button(screen, "sell").text == "Sell, 5,832 credits", _button(screen, "sell").text)
	_button(screen, "sell").pressed.emit()
	same(dock.asked[-1], {"type": "Refit", "value": {"type": "Sell", "unit": 5}}, "sell")
	dock.replied.emit(5, "")
	await _choose(screen, ["unit:4"])
	check("for nothing" in _button(screen, "sell").text and "Only parts that somebody paid for" in _words(screen._foot), "what nobody paid for")
	_away(screen)


func test_the_dock_says_why_not() -> void:
	var screen := await _shop()
	await _choose(screen, ["bay:Reactor"])
	await _choose(screen, ["row:CDray:2"])
	check(_button(screen, "buy").disabled and "That is what she has now." in _words(screen._foot) and not _button(screen, "spare").disabled, "the same part again, but a spare is fine")
	await _choose(screen, ["row:ADray:2"])
	check(_button(screen, "buy").disabled and "You need 2,350 more credits." in _words(screen._foot), _words(screen._foot))
	s.take({"money": 20000})
	check(not _button(screen, "buy").disabled and "20,000" in screen._sub.text, "the money came: %s" % screen._sub.text)
	var told := []
	s.notice.connect(func(text: String, _tone: String) -> void: told.append(text))
	_button(screen, "buy").pressed.emit()
	dock.replied.emit(1, "NotEnoughMoney")
	check("You do not have enough credits." in _words(screen._foot), _words(screen._foot))
	_button(screen, "buy").pressed.emit()
	dock.replied.emit(2, "NotAllowed")
	check(_button(screen, "buy").disabled and "Only her owner" in _words(screen._foot), _words(screen._foot))
	check(told.size() == 2 and "Only her owner" in told[1], "the notice has the same words: %s" % [told])
	screen._not_mine = false
	s.combat["docked"]["left"] = 31.0
	screen._next_look = 0
	await frames(3)
	check(_button(screen, "buy").disabled and "The dock is working on her. Wait 31 s." in _words(screen._foot), _words(screen._foot))
	s.combat["docked"]["left"] = null
	check(screen.cannot(null, "No room") == "No room" and screen.cannot(-300) == "", "what the rules refuse, and what the dock pays for")
	same(FittingScreen.price_words({"price": -300}), "Pays 300", "a price below nothing")
	s.combat = {}
	_away(screen)
	screen = await _shop({"docked": null})
	screen.link.game = null
	screen._next_look = 0
	await frames(3)
	check("at a dock" in screen._sub.text and _button(screen, "back") != null, screen._sub.text)
	_away(screen)


## With fifty-six parts a slot nobody should have to scroll far, and a controller's A goes from the row to the button.
func test_a_page_is_short_and_works_without_a_mouse() -> void:
	var screen := await _shop()
	for p: Dictionary in screen.places():
		screen._open(p["key"])
		await frames(2)
		check(screen.goods(screen.place()).size() in range(1, 7), "%s shows %d at once" % [p["key"], screen.goods(screen.place()).size()])
	screen._open("bay:Tanks")
	await _choose(screen, ["row:DDray:2"])
	for down: bool in [true, false]: tree.root.push_input(pad_button(JOY_BUTTON_A, down))
	await frames(2)
	same(screen._focus_key(), "buy", "A goes on to the button")
	_away(screen)
