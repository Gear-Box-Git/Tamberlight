extends UiTest
## Shop, contracts and trade.

const Menus := preload("res://ui/tests/test_menus.gd")


class FakeGame:
	extends RefCounted
	var asked: Array = []
	func request(a: Dictionary) -> int:
		asked.append(a.get("value"))
		return 1


func _with_menus(call: Callable) -> void:
	var m: UiTest = Menus.new()
	m.tree = tree
	await call.call(m)
	failures.append_array(m.failures)


func _shut(screen: UiScreen) -> void:
	_with_menus(func(m: UiTest) -> void: m._shut(screen))


func _walk(screen: UiScreen, label: String) -> void:
	_with_menus(func(m: UiTest) -> void: m._walk(screen, label))


func _deal(screen: UiDealScreen, deals := UiDemo.deals()) -> FakeGame:
	await _with_menus(func(m: UiTest) -> void: await m._open(screen))
	var g := FakeGame.new()
	screen.link.game = g
	screen.state.take({"money": 8450, "connected": true, "deals": deals})
	await frames(2)
	screen.first_focus()
	await frames(1)
	return g


func _button(screen: UiDealScreen, starts: String) -> Button:
	for c in screen._foot.get_children():
		if c is Button and c.text.begins_with(starts):
			return c
	check(false, "no button that starts with '%s'" % starts)
	return Button.new()


func _choose(screen: UiDealScreen, key: String) -> void:
	for c in screen._rows.get_children():
		if str(c.get_meta("key", "")) == key:
			c.grab_focus()
			return
	check(false, "no row " + key)


func _set_amount(screen: UiDealScreen, words: String, to: int) -> void:
	for c in screen._foot.get_children():
		if c is UiAmount and c.get_meta("key") == "amount:" + words:
			c.set_to(to)
			return
	check(false, "no amount called " + words)


func test_buy_names_the_price_it_asks_for() -> void:
	var s := UiTradeScreen.new()
	var g: FakeGame = await _deal(s)
	_set_amount(s, "Crates", 3)
	await frames(1)
	var cost: int = UiDemo.deals()["shop"]["shelves"][0]["buy"][2]
	same(_button(s, "Buy").text, "Buy 3 crates for %d credits" % cost, "the button says what it does")
	_button(s, "Buy").pressed.emit()
	same(g.asked[-1], {"type": "Buy", "good": "tea_and_coffee", "crates": 3, "at_most": cost, "aboard": true}, "the request")
	check(_button(s, "Buy").disabled, "no second purchase while the first is on its way")
	var before := g.asked.size()
	s.link.on_event({"type": "Paid", "amount": -cost, "balance": 100})
	check(s.waiting and s.answer == "", "paying is not a refusal")
	s.link._on_reply(1, "NoSpace")
	same(s.answer, "There is no room for that many.", "a refusal shows by the button")
	same(g.asked.size(), before, "nothing is asked twice by itself")
	check(_button(s, "Buy").disabled, "and with 100 credits left three are too many")
	_shut(s)


func test_a_trip_is_worked_out_and_planned() -> void:
	var s := UiTradeScreen.new()
	await _deal(s)
	var said := func() -> String: return " ".join(s._detail.find_children("*", "Label", true, false).map(func(l: Label) -> String: return l.text))
	var row: Dictionary = UiDemo.deals()["shop"]["shelves"][0]
	s.state.take({"money": 200, "places": {"oru": {"trip_min": 6.0, "fuel": 0.14}}})
	same(s.best_trip(row)["crates"], 3, "no more than 200 credits buy")
	s.state.take({"money": 100000, "ship": {"cargo": {"crates": 20, "room": 24}}})
	var t := s.best_trip(row)
	same([t["crates"], t["cost"], t["gain"]], [4, row["buy"][3], row["trip"]["takes"][3] - row["buy"][3]], "no more than the ship has room for")
	s.state.take({"ship": {"cargo": {"crates": 24, "room": 24}}})
	same(s.best_trip(row), {}, "a full ship takes nothing along")
	s.state.take({"ship": {}})
	s.refresh()
	check("crates at Corrin Ring" in said.call() and "Sell at Vantry" in said.call(), "both ends: %s" % said.call())
	check("14%" in said.call() and "before fuel" in said.call(), "what it takes to get there")
	check("pays the most" in said.call() and "costs the least" in said.call(), "told in words as well as in colour")
	check("Between 58 and 72 in the last 12 hours" in said.call(), "the line in words")
	var to := []
	s.planned.connect(func(place: String) -> void: to.append(place))
	_button(s, "Plan this trip").pressed.emit()
	same(to, ["vantry"], "the map opens there")
	for id: String in UiTradeScreen.ON_MAP.values():
		check(UiMapView.PLACES.has(id), "%s is on the map" % id)
	_choose(s, "drinking_water")
	check("crates at Vantry" in said.call() and "Sell at Corrin Ring" in said.call(), "or the other way round: %s" % said.call())
	_choose(s, "hull_plate")
	check(not "You would make" in said.call() and not "Price here" in said.call(), "nothing is made up where nothing is known")
	_shut(s)


func test_the_map_opens_at_a_planned_trip() -> void:
	var m := UiMapScreen.new()
	m.look_at_first = "sill"
	await _with_menus(func(t: UiTest) -> void: await t._open(m))
	same(m.view.current, "sill", "the place that was asked for")
	_shut(m)


func test_a_moved_price_is_looked_up_again() -> void:
	var s := UiTradeScreen.new()
	var g: FakeGame = await _deal(s)
	_button(s, "Buy").pressed.emit()
	s.link._on_reply(1, "PriceMoved")
	same(g.asked[-1], "Shop", "asks for the new price")
	check(s.answer != "", "and says so")
	_shut(s)


func test_sell_and_load() -> void:
	var s := UiTradeScreen.new()
	var g: FakeGame = await _deal(s)
	s._pick_group(UiTradeScreen.MINE)
	_set_amount(s, "Crates", 2)
	_button(s, "Sell 2").pressed.emit()
	same(g.asked[-1], {"type": "Sell", "items": ["101", "102"], "at_least": 106}, "the first two, for what the shop said")
	s.state.take({"deals": UiDemo.deals().merged({"n": 1})})
	_button(s, "Load 2").pressed.emit()
	same(g.asked[-1], {"type": "Shift", "items": ["101", "102"], "aboard": true}, "both on the dock go aboard")
	_shut(s)


## Freight for a job goes aboard all at once, or a crate at a time.
func test_load_job_cargo() -> void:
	var s := UiTradeScreen.new()
	var deals := UiDemo.deals()
	var crates := []
	for item in ["7", "8", "9"]:
		crates.append({"item": item, "name": "Hull plate", "condition": 1.0, "aboard": false, "by_hand": false})
	deals["shop"]["cargo"] = crates
	var g: FakeGame = await _deal(s, deals)
	s._pick_group(UiTradeScreen.CARGO)
	_button(s, "Load 3").pressed.emit()
	same(g.asked[-1], {"type": "Shift", "items": ["7", "8", "9"], "aboard": true}, "all three")
	s.state.take({"deals": deals.merged({"n": 1})})
	_button(s, "Load only").pressed.emit()
	same(g.asked[-1], {"type": "Shift", "items": ["7"], "aboard": true}, "only the chosen one")
	_shut(s)


## What a person could carry is taken by the dock crew as well, and the screen says that it costs nothing.
func test_the_dock_crew_takes_light_crates() -> void:
	var s := UiTradeScreen.new()
	var deals := UiDemo.deals()
	deals["shop"]["cargo"] = [{"item": "7", "name": "Medicine", "condition": 1.0, "aboard": true, "by_hand": true}]
	var g: FakeGame = await _deal(s, deals)
	s._pick_group(UiTradeScreen.CARGO)
	_button(s, "Unload it").pressed.emit()
	same(g.asked[-1], {"type": "Shift", "items": ["7"], "aboard": false}, "the crew is sent for")
	var words := s.find_children("*", "Label", true, false).map(func(l: Label) -> String: return l.text)
	same(words.any(func(t: String) -> bool: return "free of charge" in t), true, "it is free")
	_shut(s)


func test_stall_and_order() -> void:
	var s := UiTradeScreen.new()
	var g: FakeGame = await _deal(s)
	_button(s, "Ask players").pressed.emit()
	_set_amount(s, "Credits for each", 70)
	_set_amount(s, "Crates", 4)
	_button(s, "Ask for 4").pressed.emit()
	same(g.asked[-1], {"type": "Order", "good": "tea_and_coffee_tonne", "price": 70, "crates": 4, "hours": 24}, "order")
	s.state.take({"deals": UiDemo.deals().merged({"n": 1})})
	s._pick_group(UiTradeScreen.MINE)
	_button(s, "Sell one").pressed.emit()
	_set_amount(s, "Your price in credits", 80)
	_button(s, "Put one up").pressed.emit()
	same(g.asked[-1], {"type": "List", "item": "101", "price": 80}, "stall")
	s.state.take({"deals": UiDemo.deals().merged({"n": 2})})
	s._pick_group(UiTradeScreen.WANTED)
	_button(s, "Hand one").pressed.emit()
	same(g.asked[-1], {"type": "Fill", "id": 6, "item": "101"}, "fill")
	_shut(s)


func test_made_gear_is_sold_under_its_makers_name() -> void:
	var s := UiTradeScreen.new()
	var g: FakeGame = await _deal(s)
	var said := func() -> String: return " ".join(s._detail.find_children("*", "Label", true, false).map(func(l: Label) -> String: return l.text))
	s._pick_group(UiTradeScreen.GEAR)
	check("Ari" in said.call() and "80%" in said.call(), "who made it and how worn it is: %s" % said.call())
	_button(s, "Sell it").pressed.emit()
	_set_amount(s, "Your price in credits", 900)
	_button(s, "Put it up").pressed.emit()
	same(g.asked[-1], {"type": "List", "item": "702", "price": 900}, "gear on a stall")
	s.state.take({"deals": UiDemo.deals().merged({"n": 1})})
	s._pick_group(UiTradeScreen.STALLS)
	s._pick("7")
	s.refresh()
	check("Juno" in said.call() and "Fitted" in said.call(), "a buyer sees the maker and the parts: %s" % said.call())
	_button(s, "Buy it").pressed.emit()
	same(g.asked[-1], {"type": "BuyListed", "id": 7}, "buying it")
	_shut(s)


func test_post_and_sign() -> void:
	var s := UiContractScreen.new()
	var g: FakeGame = await _deal(s)
	_button(s, "Sign").pressed.emit()
	same(g.asked[-1], {"type": "Sign", "id": 9}, "sign")
	s.state.take({"deals": UiDemo.deals().merged({"n": 1})})
	s.group = UiContractScreen.SEND
	s.refresh()
	_set_amount(s, "Crates", 2)
	_set_amount(s, "Pay in credits", 500)
	_button(s, "Post it").pressed.emit()
	var form: Dictionary = g.asked[-1]
	same([form["type"], form["to"], form["crates"], form["flat"], form["from"]], ["Post", "vantry.pad", ["101", "102"], 500, ""], "post")
	_shut(s)


func test_post_and_sign_a_share() -> void:
	var s := UiContractScreen.new()
	var g: FakeGame = await _deal(s)
	s.group = UiContractScreen.SEND
	s.refresh()
	_button(s, "Paid by: Fixed pay").pressed.emit()
	_button(s, "Paid by: Share of the profit")
	_set_amount(s, "Share out of 100", 30)
	_set_amount(s, "Share at least, in credits", 100)
	_set_amount(s, "Your costs, in credits", 40)
	var words := _words(s._detail)
	check("Less 40 credits of costs, 30% is 300 credits. So they get 300 credits." in words, "an example in credits: " + words)
	check("Only sales within 14 days" in words, "and when it counts")
	_button(s, "Post it, and set 100 credits aside").pressed.emit()
	var form: Dictionary = g.asked[-1]
	same([form["flat"], form["share_bp"], form["least_share"], form["costs"]], [0, 3000, 100, 40], "a share alone")
	s.waiting = false
	_button(s, "Paid by: Share of the profit").pressed.emit()
	_button(s, "Post it, and set 300 credits aside").pressed.emit()
	form = g.asked[-1]
	same([form["flat"], form["share_bp"], form["least_share"]], [200, 3000, 100], "both")
	s.link.on_event({"type": "Reply", "seq": 1, "result": {"Err": "NotAllowed"}})
	check("ten jobs" in s.answer, "says why a new player cannot: " + s.answer)
	_button(s, "Paid by: Both").pressed.emit()
	_button(s, "Post it").pressed.emit()
	form = g.asked[-1]
	same([form["flat"], form["share_bp"], form["least_share"], form["costs"]], [200, 0, 0, 0], "fixed pay sends no share")

	var deals := UiDemo.deals()
	var c: Dictionary = deals["contracts"]["open"][0]
	c.merge({"mine": false, "pay": 0, "share": 0.25, "least_share": 500, "costs": 40}, true)
	s.state.take({"deals": deals})
	s.group = UiContractScreen.OPEN
	s.chosen = str(c["id"])
	s.refresh()
	words = _words(s._detail)
	for part in ["No fixed pay", "25%", "500 credits", "40 credits", "at least 500 credits", "That is under the least, so you get 500 credits."]:
		check(part in words, "the signer sees %s: %s" % [part, words])
	s.first_focus()
	await frames(2)
	await _walk(s, "a share")
	_shut(s)


func test_hire_a_bodyguard() -> void:
	var s := UiContractScreen.new()
	var g: FakeGame = await _deal(s)
	s._pick("10")
	s._fill_right()
	_button(s, "Sign").pressed.emit()
	same(g.asked[-1], {"type": "Sign", "id": 10}, "sign")
	s.state.take({"deals": UiDemo.deals().merged({"n": 1})})
	s.group = UiContractScreen.GUARD
	s.refresh()
	_set_amount(s, "Minutes", 90)
	_set_amount(s, "Credits in all", 900)
	_button(s, "Post it").pressed.emit()
	var form: Dictionary = g.asked[-1]
	same([form["kind"], form["count"], form["flat"], form["crates"]], ["contract_guard", 90, 900, []], "post")
	check(form["hours"] * 60 >= form["count"], "there is time to serve it all")
	await frames(1)
	s.first_focus()
	_walk(s, "hiring")
	_shut(s)


func test_hire_an_escort_and_a_gunner() -> void:
	var s := UiContractScreen.new()
	var g: FakeGame = await _deal(s)
	for id: String in ["11", "12"]:
		s._pick(id)
		s._fill_right()
		_button(s, "Sign").pressed.emit()
		same(g.asked[-1], {"type": "Sign", "id": int(id)}, "sign")
		s.state.take({"deals": UiDemo.deals().merged({"n": int(id)})})
	same(s.explain(UiWords.REFUSALS["TooFar"]), "They have already left. An escort has to sign before the trip starts.", "too late")
	s.group = UiContractScreen.ESCORT
	s.refresh()
	check(_button(s, "To: Vantry") != null, "says where to")
	_set_amount(s, "Credits in all", 700)
	_button(s, "Post it").pressed.emit()
	var form: Dictionary = g.asked[-1]
	same([form["kind"], form["to"], form["count"], form["flat"]], ["contract_escort", "vantry.pad", 1, 700], "a trip")
	s.state.take({"deals": UiDemo.deals().merged({"n": 20})})
	s.group = UiContractScreen.GUNNER
	s.refresh()
	_set_amount(s, "Minutes", 90)
	_button(s, "Post it").pressed.emit()
	form = g.asked[-1]
	same([form["kind"], form["to"], form["count"]], ["contract_gunner", "", 90], "by the minute")
	check(form["hours"] * 60 >= 90, "there is time to serve it all")
	same(s.explain(UiWords.REFUSALS["NotAllowed"]), "None of your ships here has a turret.", "no turret")
	await frames(1)
	s.first_focus()
	_walk(s, "hiring")
	_shut(s)


func test_post_a_bounty_and_sign_one() -> void:
	var s := UiContractScreen.new()
	var g: FakeGame = await _deal(s)
	s._pick("13")
	s._fill_right()
	same(s.explain(UiWords.REFUSALS["Gone"]), "The law does not want them any more.", "too late")
	_button(s, "Sign").pressed.emit()
	same(g.asked[-1], {"type": "Sign", "id": 13}, "sign")
	s.state.take({"deals": UiDemo.deals().merged({"n": 13})})
	s.group = UiContractScreen.BOUNTY
	s.refresh()
	_set_amount(s, "Pay in credits", 900)
	_button(s, "Post it").pressed.emit()
	var form: Dictionary = g.asked[-1]
	same([form["kind"], form["about"], form["flat"]], ["contract_bounty", "00ab", 900], "post")
	await frames(1)
	s.first_focus()
	_walk(s, "a bounty")
	s.state.take({"deals": {"open": true, "contracts": {"open": [], "sites": [], "wanted": []}}})
	s.refresh()
	check(s._foot.get_child_count() == 0, "nobody is wanted, so there is nothing to post")
	_shut(s)


func test_swap() -> void:
	var s := UiSwapScreen.new()
	var g: FakeGame = await _deal(s, {"open": true, "swap": UiDemo.swap()})
	s._toggle("102")
	same(g.asked[-1], {"type": "Offer", "credits": 0, "items": ["101", "102"]}, "puts a second crate down")
	s.state.take({"deals": {"open": true, "swap": UiDemo.swap().merged({"rev": 4}, true)}})
	_button(s, "Agree").pressed.emit()
	same(g.asked[-1], {"type": "Agree", "rev": 4}, "agrees to what is shown now")
	s.waiting = false
	_set_amount(s, "Credits you add", 40)
	_button(s, "Agree").pressed.emit()
	same(g.asked[-1], {"type": "Offer", "credits": 40, "items": ["101"]}, "money still changing is sent before anyone agrees")
	check(not s.back(), "back closes it")
	same(g.asked[-1], "EndSwap", "and tells the other")
	_shut(s)


func test_amounts_step_evenly() -> void:
	var a := UiAmount.make("Pay", 0, 100000, 0, true)
	for from: int in [0, 1, 19, 49, 50, 95, 100, 490, 500, 950, 1000, 9500, 10000]:
		a.set_to(from)
		a.step(1)
		check(a.value > from, "%d goes up" % from)
		a.step(-1)
		same(a.value, from, "up and down again from %d" % from)
	a.free()


func test_screens_can_be_walked_and_drawn_large() -> void:
	for big: float in [1.0, 2.0]:
		for made: Array in [[UiTradeScreen, UiDemo.deals()], [UiContractScreen, UiDemo.deals()], [UiSwapScreen, {"open": true, "swap": UiDemo.swap()}], [UiTradeScreen, {}], [UiContractScreen, {}], [UiSwapScreen, {}]]:
			UiSettings.shared().set_value("text_scale", big)
			var s: UiDealScreen = made[0].new()
			await _deal(s, made[1])
			_walk(s, "%s at %s" % [s.get_script().get_global_name(), big])
			if s is UiTradeScreen and not made[1].is_empty():
				s._pick_group(UiTradeScreen.MINE)
				await frames(1)
				s.first_focus()
				_walk(s, "what you have at %s" % big)
			_shut(s)


func test_melt_and_take_out() -> void:
	var s := UiWorksScreen.new()
	var g: FakeGame = await _deal(s, UiDemo.deals().merged({"works": UiDemo.works()}))
	same(s.chosen, "lampstone:slow_leach", "what you have comes before what you have not")
	_set_amount(s, "Crates", 3)
	await frames(1)
	_button(s, "Melt 3 crates for 498").pressed.emit()
	same(g.asked[-1], {"type": "Melt", "method": "slow_leach", "items": ["201", "202", "203"]}, "the first three")
	s.link._on_reply(1, "Busy")
	check("furnace" in s.answer, "says why")
	s._pick_group(UiWorksScreen.INSIDE)
	check(_button(s, "Not ready").disabled, "the first is still melting")
	_button(s, "Add fuel").pressed.emit()
	same(g.asked[-1], {"type": "Tend", "id": 31, "hotter": true}, "it is dull and cold")
	s.link._on_reply(g.asked.size(), "")
	var before := g.asked.size()
	s._process(UiWorksScreen.LOOK_S + 1.0)
	same(g.asked.slice(before), ["Works"], "looks again by itself")
	s._pick("32")
	s._fill_right()
	_button(s, "Deliver to").pressed.emit()
	_button(s, "Take it out").pressed.emit()
	same(g.asked[-1], {"type": "Pour", "id": 32, "aboard": false}, "to the dock")
	_shut(s)


func test_the_shop_leads_to_the_furnace_where_there_is_one() -> void:
	for furnace: bool in [false, true]:
		var d := UiDemo.deals()
		d["shop"]["furnace"] = furnace
		var s := UiTradeScreen.new()
		await _deal(s, d)
		same(s._side.get_children().any(func(c: Node) -> bool: return c.get_meta("key", "") == "group:Furnace"), furnace, "a way there")
		_shut(s)


func test_walk_the_furnace() -> void:
	var s := UiWorksScreen.new()
	await _deal(s, UiDemo.deals().merged({"works": UiDemo.works()}))
	_walk(s, "furnace")
	_shut(s)


## The shop said the same as last time, so no state changed, and the buttons stayed grey for 8 seconds.
func test_a_yes_without_news_ends_the_wait() -> void:
	var s := UiYardScreen.new()
	var g: FakeGame = await _deal(s, UiDemo.deals().merged({"ships": UiDemo.ships()}))
	s._pick_group(UiYardScreen.YOURS)
	s._pick("302")
	s.ask("Ships")
	check(_button(s, "Bring it").disabled, "waits for the answer")
	s.link._on_reply(g.asked.size(), "")
	s._process(0.02)
	s._process(0.02)
	check(not s.waiting and not _button(s, "Bring it").disabled, "and then it can be pressed")
	same(s.answer, "", "with nothing to complain about")
	_shut(s)


func test_buy_keep_fetch_and_sell_rovers() -> void:
	var s := UiYardScreen.new()
	var g: FakeGame = await _deal(s, UiDemo.deals().merged({"ships": UiDemo.ships()}))
	var choose := func(key: String) -> void:
		s.waiting = false
		for r in s._rows.get_children():
			if str(r.get_meta("key", "")) == key:
				r.grab_focus()
		same(s.chosen, key, "chosen")
	var press := func(key: String, words: String, wanted: Dictionary) -> void:
		choose.call(key)
		_button(s, words).pressed.emit()
		same(g.asked[-1], wanted, words)
	g.asked.clear()
	press.call("cob", "Buy for 12,000", {"type": "BuyRover", "model": "cob", "at_most": 12000})
	same(s.explain(UiWords.REFUSALS["NoSpace"]), "You own as many rovers as one person may.", "why not")
	s._pick_group(UiYardScreen.YOURS)
	press.call("401", "Bring it to my ship", {"type": "BringRover", "rover": "401"})
	same(s.explain(UiWords.REFUSALS["NotAllowed"]), "It is brought to your ship. Land her in a hangar here first.", "no ship here")
	press.call("402", "Fetch it into store for 600", {"type": "StoreRover", "rover": "402", "at_most": 600})
	choose.call("401")
	_button(s, "Sell it back for 7,200").pressed.emit()
	_button(s, "Press again to sell it").pressed.emit()
	same(g.asked[-1], {"type": "SellRover", "rover": "401", "at_least": 7200}, "sold at the second press")
	_shut(s)


func test_buy_keep_and_sell_ships() -> void:
	var s := UiYardScreen.new()
	var g: FakeGame = await _deal(s, UiDemo.deals().merged({"ships": UiDemo.ships()}))
	same(s.chosen, "stray", "the cheapest first")
	_button(s, "Buy for 24,000").pressed.emit()
	same(g.asked[-1], {"type": "BuyShip", "model": "stray", "at_most": 24000}, "buy")
	s.link._on_reply(g.asked.size(), "")
	s.waiting = false
	s._pick("wren")
	s._fill_right()
	check(_button(s, "Buy for 46,000").disabled, "not enough money")
	s._pick_group(UiYardScreen.YOURS)
	same(s._foot.get_children().filter(func(c: Node) -> bool: return c is Button).size(), 0, "the one that is out has no buttons")
	s._pick("302")
	s._fill_right()
	_button(s, "Bring it to my hangar").pressed.emit()
	same(g.asked[-1], {"type": "BringShip", "ship": "302"}, "bring")
	s.waiting = false
	var before := g.asked.size()
	_button(s, "Sell it back for 27,600").pressed.emit()
	same(g.asked.size(), before, "asks first")
	await frames(1)
	s.first_focus()
	_walk(s, "your ships")
	_button(s, "Press again to sell it").pressed.emit()
	same(g.asked[-1], {"type": "SellShip", "ship": "302", "at_least": 27600}, "sell")
	_shut(s)


func _words(under: Node) -> String:
	return " | ".join(under.find_children("*", "Label", true, false).map(func(l: Label) -> String: return l.text))


func test_trade_refusals_say_what_happened() -> void:
	var s := UiTradeScreen.new()
	await _deal(s, {"open": true})
	s.link._on_reply(1, "TooFar")
	same(s.explain(UiWords.REFUSALS["TooFar"]), UiTradeScreen.NO_SHOP, "nothing was asked aboard")
	check(UiTradeScreen.NO_SHOP in _words(s._rows) and s._sub.text == "", "says where trade happens: %s" % _words(s._rows))
	s.state.take({"deals": UiDemo.deals()})
	await frames(1)
	_button(s, "Buy").pressed.emit()
	s.link._on_reply(1, "TooFar")
	check("pad" in s.answer, "a crate for the ship needs it on a pad: %s" % s.answer)
	s.state.take({"deals": UiDemo.deals().merged({"n": 1})})
	s._pick_group(UiTradeScreen.MINE)
	_button(s, "Sell 1 crate for ").pressed.emit()
	s.link._on_reply(1, "NotEnoughMoney")
	same(s.answer, "The shop has run out of money.", "not the seller's money")
	_shut(s)


func test_a_button_off_for_want_of_money_says_so() -> void:
	var s := UiTradeScreen.new()
	await _deal(s)
	s.state.take({"money": 10})
	_button(s, "Ask players").pressed.emit()
	check(_button(s, "Ask for").disabled and "enough credits" in _words(s._foot), "the order")
	_shut(s)
	var c := UiContractScreen.new()
	await _deal(c)
	c.state.take({"money": 10})
	for group: String in [UiContractScreen.SEND, UiContractScreen.GUARD]:
		c.group = group
		c.refresh()
		check(_button(c, "Post it").disabled and "enough credits" in _words(c._foot), group)
	_shut(c)


func test_contract_and_swap_words() -> void:
	var c := UiContractScreen.new()
	await _deal(c)
	check("Deposit you leave" in _words(c._detail), "whose money is held: %s" % _words(c._detail))
	_shut(c)
	var s := UiSwapScreen.new()
	await _deal(s, {"open": true, "swap": UiDemo.swap()})
	check("Good condition" in _words(s._rows) and "Take back" in _words(s._side), "condition and what choosing does")
	_shut(s)


## At double text the facts give way, not the button that does the thing.
func test_the_main_button_is_in_view_at_large_text() -> void:
	UiSettings.shared().set_value("text_scale", 2.0)
	for made: Array in [[UiTradeScreen, "Buy "], [UiWorksScreen, "Melt "], [UiContractScreen, "Sign"]]:
		var s: UiDealScreen = made[0].new()
		await _deal(s, UiDemo.deals().merged({"works": UiDemo.works()}))
		await frames(3)
		s.first_focus()
		await frames(2)
		var b := _button(s, made[1])
		# Before anything scrolls to it: what every list above it lets show.
		var shows := b.get_global_rect()
		var p: Node = b.get_parent()
		while p != s:
			if p is ScrollContainer:
				p.scroll_vertical = 0
			p = p.get_parent()
		await frames(2)
		shows = b.get_global_rect()
		p = b.get_parent()
		while p != s:
			if p is ScrollContainer:
				shows = shows.intersection(p.get_global_rect())
			p = p.get_parent()
		check(shows.size.y >= b.size.y - 1.0, "%s in view: %s of %s" % [made[1], shows.size.y, b.size.y])
		_shut(s)
	UiSettings.shared().reset()


func test_the_shelf_says_what_it_can() -> void:
	var s := ShelfScreen.new()
	await _with_menus(func(m: UiTest) -> void: await m._open(s))
	var hinted := func() -> String: return " ".join(s.hints.get_children().map(func(k: UiKeyHint) -> String: return k.shown()))
	s.state.take({"shelf": {"target": 1, "point": "", "rows": [], "stored": []}})
	await frames(2)
	check("Buy" not in hinted.call() and "Move" not in hinted.call(), "nothing to buy or move: %s" % hinted.call())
	var gun := {"name": "Rifle", "loaded": 30, "capacity": 30, "spare": 60, "mode": 0}
	s.state.take({"fight": {"kit": {"guns": [gun], "in_hand": 0, "worn": [{"name": "Vest", "sides": [0.2, 0.9]}], "blade": null,
		"thrown": [], "dressings": 0, "supplies": 0, "weight_kg": 32.0, "limit_kg": 30.0}}})
	await frames(2)
	check("Move" in hinted.call() and "Buy" not in hinted.call(), "only moving: %s" % hinted.call())
	var words := _words(s._side)
	check("Wearing" in words and "20% left" in words, "what the figure is: %s" % words)
	check("slower" in words, "what the orange weight means")
	_shut(s)


## Each place with its price and how old that is, best first. Four at most, this one among them.
func test_four_places_are_compared_with_the_age_of_each_price() -> void:
	var s := UiTradeScreen.new()
	var d := UiDemo.deals()
	d["shop"]["shelves"][0]["places"] = [{"name": "Corrin Ring", "price": 61, "stock": 1, "age": 0, "here": true, "open": true},
		{"name": "Vantry", "price": 88, "stock": 1, "age": 12, "here": false, "open": true}, {"name": "Corrin Yards", "price": 126, "stock": 1, "age": 180, "here": false, "open": true},
		{"name": "Sill camp", "price": 131, "stock": 1, "age": 4320, "here": false, "open": true}, {"name": "Harrow refinery", "price": 50, "stock": 1, "age": 5, "here": false, "open": true}]
	await _deal(s, d)
	var rows := s._detail.get_children().filter(func(c: Node) -> bool: return c is HBoxContainer).map(func(h: Node) -> Array:
		return h.get_children().map(func(l: Label) -> String: return l.text))
	same(rows, [["Sill camp", "131 a tonne"], ["Corrin Yards", "126 a tonne"], ["Corrin Ring", "61 a tonne"], ["Harrow refinery", "50 a tonne"]], "four places, the cheapest among them")
	for about: String in ["Seen 3 days ago", "Seen 3 hours ago", "Now,", "Seen 5 min ago"]:
		check(about in _words(s._detail), "%s: %s" % [about, _words(s._detail)])
	_shut(s)


## It told people to go to places that have no shop to go to.
func test_a_place_without_a_shop_is_no_place_to_go() -> void:
	var s := UiTradeScreen.new()
	await _deal(s)
	check("Freighters also trade it with Sill camp" in _words(s._detail) and not "Also traded at" in _words(s._detail), _words(s._detail))
	var d := UiDemo.deals()
	d["shop"]["shelves"][0]["places"][1]["price"] = null
	s.state.take({"deals": d})
	await frames(1)
	check("Also traded at Vantry. Visit a shop there" in _words(s._detail), _words(s._detail))
	_shut(s)
