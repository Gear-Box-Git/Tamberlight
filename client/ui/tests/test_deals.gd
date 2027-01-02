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
	same(s._foot.get_children().filter(func(c: Node) -> bool: return c is Button).map(func(b: Button) -> String: return b.text), ["Paint it", "Fit it for other work", "Insurance"], "the one that is out is painted and fitted here")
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


func test_a_fit_says_what_it_changes_and_is_paid_for_on_the_second_press() -> void:
	var s := UiYardScreen.new()
	var g: FakeGame = await _deal(s, UiDemo.deals().merged({"ships": UiDemo.ships()}))
	s.state.money = 100000
	s._pick_group(UiYardScreen.YOURS)
	s._pick("302")
	s.refresh()
	check(not s._foot.get_children().any(func(c: Node) -> bool: return c is Button and "Fit" in c.text), "nobody fits out a Wren")
	s._pick("301")
	s.refresh()
	s._start_fitting(s._own())
	s._look_at("tern_escort")
	same(s.stage.model, "tern_escort", "she stands there as she would be")
	var said := _words(s._detail)
	for part: String in ["How it will fly", "1536, now 960", "8, now 24", "28 blocks, now 26", "3, now 2", "turns slowly"]:
		check(part in said, "%s is not in: %s" % [part, said])
	var asked := g.asked.size()
	var press := func() -> void: (s._foot.get_children().filter(func(c: Node) -> bool: return c is Button)[0] as Button).pressed.emit()
	press.call()
	same(g.asked.size(), asked, "the first press pays nothing")
	press.call()
	same(g.asked[-1], {"type": "Refit", "ship": "301", "model": "tern_escort", "at_most": 61500}, "refit")
	s.back()
	check(not s.fitting and s.stage == null, "and back")
	_shut(s)


func test_insurance_says_what_comes_back_what_it_costs_and_how_long_it_takes() -> void:
	var s := UiYardScreen.new()
	var deals := UiDemo.deals().merged({"ships": UiDemo.ships()})
	var g: FakeGame = await _deal(s, deals)
	s._pick_group(UiYardScreen.YOURS)
	s._pick("301")
	s._fill_right()
	check("Insured | Hull" in _words(s._detail) and "3 min 40 s" in _words(s._detail), "on its page: %s" % _words(s._detail))
	_button(s, "Insurance").pressed.emit()
	check("130" in _words(s._rows) and "210" in _words(s._rows) and "Free" in _words(s._rows), "three levels: %s" % _words(s._rows))
	check("Your crates aboard are gone" in _words(s._detail), "what does not come back")
	_button(s, "Insure it for 130").pressed.emit()
	same(g.asked[-1], {"type": "Insure", "ship": "301", "cover": "Parts", "at_most": 130}, "insures")
	s.waiting = false
	s.level = "Hull"
	s.refresh()
	check(not s._foot.get_children().any(func(c: Node) -> bool: return c is Button and "Insure" in c.text), "what it has is not sold again")
	s.level = "Cargo"
	s.state.take({"money": 100})
	s.refresh()
	check(_button(s, "Insure it for 210").disabled, "not enough money")
	s.back()
	check(not s.insuring, "and back")
	deals["ships"]["mine"][0]["lost"] = {"cover": "Hull", "seconds": 9, "fee": 0, "whole": 400, "fit": false, "shells": false, "crates": 1}
	s.state.take({"deals": deals.duplicate(true)})
	s._pick("301")
	s.refresh()
	same(s._foot.get_children().filter(func(c: Node) -> bool: return c is Button).map(func(b: Button) -> String: return b.text), ["Open Your ships"], "a destroyed ship is only settled")
	same(s.explain(UiWords.REFUSALS["Busy"]), UiYardScreen.LOST_FIRST, "why another cannot be brought out")
	_shut(s)


func test_paint_is_tried_on_before_it_is_paid_for() -> void:
	var s := UiYardScreen.new()
	var g: FakeGame = await _deal(s, UiDemo.deals().merged({"ships": UiDemo.ships()}))
	s._pick_group(UiYardScreen.YOURS)
	s._pick("302")
	s._fill_right()
	_button(s, "Paint it").pressed.emit()
	check(s.stage != null and s.stage.model == "wren", "the ship stands there")
	check(_button(s, "Paint it for 600").disabled, "nothing chosen yet")
	check("Next is Signal orange. Yours after 3 jobs." in _words(s._detail), "what can be earned: %s" % _words(s._detail))
	var before := g.asked.size()
	s._try_on(0, {"key": "brick", "rgb": [158, 70, 46]})
	same(s.trying["rgb"][0], [158, 70, 46], "worn at once")
	same(g.asked.size(), before, "and nothing asked or paid")
	_button(s, "Paint it for 600").pressed.emit()
	same(g.asked[-1], {"type": "PaintShip", "ship": "302", "paint": {"colours": ["brick", "", ""], "wear": 0, "number": null}, "at_most": 600}, "paint")
	s.waiting = false
	s.back()
	check(not s.painting and s.stage == null, "and back")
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
