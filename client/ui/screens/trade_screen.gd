class_name UiTradeScreen
extends UiDealScreen
## The shop at this port, and what players sell and look for here. Prices elsewhere are the ones you
## saw when you were last there, with their age.

signal planned(place: String) ## show this place on the map

## Where each market lies on the map.
const ON_MAP := {"vantry": "vantry", "corrin_ring": "corrin", "corrin_yards": "hale", "sill_camp": "sill", "harrow_refinery": "harrow", "grindstone_station": "grindstone"}
const ALL := "On sale here"
const MINE := "What you have"
const GEAR := "Gear in your locker"
const CARGO := "Job cargo"
const STALLS := "Sold by players"
const WANTED := "Wanted by players"
const KEPT := "Kept for you"
const HOURS := 24
const NO_SHOP := "Walk up to a shop in Corrin Ring or Vantry first."

var group := ALL
var chosen := "" ## key of the row
var count := 1
var aboard := true
var form := "" ## "stall" or "order" while one is being filled in
var price := 0
var _did := "" # the kind of the last request, as a refusal means something else for each


func first_ask() -> void:
	ask("Shop")
	link.request({"type": "Deal", "value": "Stalls"})


func shop() -> Dictionary:
	return state.deals.get("shop", {})


func ask(what: Variant) -> void:
	if not waiting:
		_did = str(what["type"]) if what is Dictionary else str(what)
	super(what)


func explain(words: String) -> String:
	if words == UiWords.REFUSALS["TooFar"]:
		if _did == "Shift" or (_did == "Buy" and aboard):
			return "Your ship has to stand on a pad here for that."
		return NO_SHOP
	if words == UiWords.REFUSALS["NotEnoughMoney"] and _did == "Sell":
		return "The shop has run out of money."
	if words == UiWords.REFUSALS["NoSpace"]:
		return "There is no room for that many."
	if words == UiWords.REFUSALS["NotAllowed"] and group == GEAR:
		return "You are new here, so you cannot sell things for far less than they are worth."
	if words == UiWords.REFUSALS["PriceMoved"]:
		link.request({"type": "Deal", "value": "Shop"})
	return super(words)


func back() -> bool:
	if form != "":
		_open_form("")
		return true
	return super()


func _open_form(name: String) -> void:
	form = name
	answer = ""
	_focus_foot = true
	refresh()


func _pick_group(name: String) -> void:
	group = name
	chosen = ""
	form = ""
	answer = ""
	refresh()


func _pick(key: String) -> void:
	chosen = key
	form = ""
	count = 1


## [key, record] for the rows of a group.
func listed(name: String) -> Array:
	var from: Array = []
	var stalls: Dictionary = state.deals.get("stalls", {})
	match name:
		ALL:
			from = shop().get("shelves", [])
			return from.map(func(s: Dictionary) -> Array: return [str(s["good"]), s])
		MINE:
			from = shop().get("shelves", []).filter(func(s: Dictionary) -> bool: return not owned(s["good"]).is_empty())
			return from.map(func(s: Dictionary) -> Array: return [str(s["good"]), s])
		CARGO: from = shop().get("cargo", [])
		GEAR: from = stalls.get("gear", [])
		KEPT: from = stalls.get("stored", [])
		STALLS: from = stalls.get("listings", [])
		WANTED: from = stalls.get("orders", [])
	return from.map(func(r: Dictionary) -> Array: return [str(r.get("id", r.get("item", ""))), r])


func owned(good: String) -> Array:
	return shop().get("crates", []).filter(func(c: Dictionary) -> bool: return c["good"] == good)


func fill_lists() -> void:
	_title.text = "Buy and sell"
	var s := shop()
	_sub.text = "%s, %s of each sale goes to the port" % [s["place"] if s.get("outpost") == null else "%s, with goods from %s" % [s["outpost"], s["place"]], UiWords.percent(s["tax"])] if not s.is_empty() else ""
	for g: String in [ALL, MINE, GEAR, CARGO, STALLS, WANTED, KEPT]:
		var n := listed(g).size()
		if n > 0 or not g in [GEAR, CARGO, KEPT]:
			group_row(g, n, g == group, _pick_group.bind(g))
	var gap := Control.new()
	gap.custom_minimum_size.y = 20
	_side.add_child(gap)
	if s.get("furnace", false):
		group_row("Furnace", -1, false, func() -> void: go.emit("works"))
	if s.get("ships", false):
		group_row("Ships", -1, false, func() -> void: go.emit("yard"))
	group_row("Player contracts", -1, false, func() -> void: go.emit("contract"))
	group_row("Job board", -1, false, func() -> void: go.emit("jobs"))

	var rows := listed(group)
	if rows.is_empty():
		_rows.add_child(UiKit.wrapped(_nothing(), "Quiet"))
	if not rows.any(func(r: Array) -> bool: return r[0] == chosen):
		_pick(rows[0][0] if not rows.is_empty() else "")
	for r: Array in rows:
		_row(r[0], r[1])


func _nothing() -> String:
	if waiting:
		return "Asking the shop."
	if shop().is_empty():
		return answer if answer != "" else NO_SHOP
	match group:
		MINE: return "You have no crates here or in your ship. Buy some, and look at what other places pay."
		STALLS: return "Nobody has put crates up for sale here yet. Choose one of yours under \"%s\" to be the first." % MINE
		WANTED: return "Nobody is asking for crates here. Choose a good under \"%s\" to ask for some." % ALL
	return "There is nothing here right now."


func _row(key: String, r: Dictionary) -> void:
	var on := key == chosen
	var pick := _pick.bind(key)
	match group:
		ALL, MINE:
			var have := owned(key).size()
			var line := "%s in stock" % UiWords.weight(r["stock"]) if r["stock"] >= 1 else "Sold out"
			if have > 0:
				line += ", you have %s" % UiWords.crates(have)
			var facts := [["to buy", _money_or(r["buy"][0] if not r["buy"].is_empty() else null, "None")], ["they pay", _money_or(r["sell"], "Full")]]
			list_row(key, r["name"], line, facts, on, pick)
		CARGO, KEPT:
			list_row(key, r["name"], _state_of(r), [], on, pick)
		GEAR:
			list_row(key, Making.thing(r["design"]), _work(r), [["worth about", UiWords.number(r["worth"])]], on, pick)
		STALLS:
			var gear := _is_gear(r)
			var line := _work(r["gear"]) if r.get("gear") != null else _state_of(r)
			list_row(key, _name(r), "%s. Sold by %s" % [line, "you" if r["mine"] else r["seller"]] if gear else "%s, sold by %s" % [line, "you" if r["mine"] else r["seller"]],
				[["price" if gear else "a crate", UiWords.number(r["price"])]], on, pick)
		WANTED:
			list_row(key, r["name"], "%s wanted by %s" % [UiWords.crates(r["left"]), "you" if r["mine"] else r["buyer"]], [["a crate", UiWords.number(r["price"])]], on, pick)


## What a stall sells by the piece rather than by the crate: something a player made.
func _is_gear(r: Dictionary) -> bool:
	return BaseBook.all().designs.has(r.get("good", ""))


func _name(r: Dictionary) -> String:
	return Making.thing(r["good"]) if _is_gear(r) else r["name"]


## "Made by Ann, excellent, 80% left"
func _work(g: Dictionary) -> String:
	var words := "Made by %s, %s" % [g["maker"], BaseBook.quality_word(g["quality"]).to_lower()]
	return words + (", %s left" % UiWords.percent(g["condition"]) if g["condition"] < 0.995 else "")


func _gear_facts(g: Dictionary) -> void:
	_detail.add_child(UiKit.fact("Made by", g["maker"]))
	_detail.add_child(UiKit.fact("Quality", BaseBook.quality_word(g["quality"])))
	if g["condition"] < 0.995:
		_detail.add_child(UiKit.fact("Left of it", UiWords.percent(g["condition"])))
	if not g["parts"].is_empty():
		_detail.add_child(UiKit.fact("Fitted, and sold with it", UiWords.list(g["parts"].map(func(p: String) -> String: return GearBook.part(p).get("name", p)))))


func _money_or(v: Variant, otherwise: String) -> String:
	return UiWords.number(float(v)) if v != null else otherwise


func _state_of(c: Dictionary) -> String:
	var words := "Good condition" if c["condition"] >= 0.995 else "%s left after knocks" % UiWords.percent(c["condition"])
	return words + (", in your ship" if c.get("aboard", false) else "")


func fill_detail() -> void:
	var found := listed(group).filter(func(r: Array) -> bool: return r[0] == chosen)
	if found.is_empty():
		return
	var r: Dictionary = found[0][1]
	_detail.add_child(UiKit.wrapped(Making.thing(r["design"]) if group == GEAR else _name(r), "Heading"))
	match group:
		GEAR:
			_gear_facts(r)
			_detail.add_child(UiKit.wrapped("Whoever buys it finds it in their own locker, with the maker's name still on it.", "Quiet"))
			if form == "stall":
				_price("Your price in credits", r["worth"])
				foot_button("Put it up for %s" % UiWords.credits(price), func() -> void:
					form = ""
					ask({"type": "List", "item": r["item"], "price": price}))
				foot_button("Never mind", _open_form.bind(""))
			else:
				foot_button("Sell it to players", func() -> void:
					price = 0
					_open_form("stall"))
		ALL, MINE:
			_good(r)
		CARGO:
			_detail.add_child(UiKit.wrapped("This belongs to a job you hold. %s" % ("The dock crew carries it for you, free of charge." if r["by_hand"] else "It weighs too much to carry, so the dock hands shift it.")))
			# All together first: twenty tonnes one by one is more than the server listens to in a minute.
			var all := listed(CARGO).map(func(c: Array) -> Dictionary: return c[1])
			if all.size() > 1:
				_shift_buttons(all, "Load %s into my ship", "Unload %s and hand them over")
			_shift_buttons([r], "Load only this one" if all.size() > 1 else "Load it into my ship", "Unload only this one" if all.size() > 1 else "Unload it and hand it over")
		KEPT:
			_detail.add_child(UiKit.wrapped("This is yours. It waits behind the counter until you want it."))
			foot_button("Bring it out", ask.bind({"type": "Fetch", "item": r["item"]}))
		STALLS:
			if r.get("gear") != null:
				_gear_facts(r["gear"])
			else:
				_detail.add_child(UiKit.wrapped(_state_of(r)))
			_detail.add_child(UiKit.fact("Price", "%s credits" % UiWords.number(r["price"])))
			if r["mine"]:
				foot_button("Take it down", ask.bind({"type": "Unlist", "id": r["id"]}))
			else:
				foot_button("Buy it", ask.bind({"type": "BuyListed", "id": r["id"]}))
		WANTED:
			_detail.add_child(UiKit.fact("Pays for each", "%s credits" % UiWords.number(r["price"])))
			_detail.add_child(UiKit.fact("Still wanted", UiWords.crates(r["left"])))
			if r["mine"]:
				foot_button("Stop asking, and get the rest of the money back", ask.bind({"type": "CancelOrder", "id": r["id"]}))
				return
			var mine: Array = shop().get("crates", []).filter(func(c: Dictionary) -> bool: return c["kind"] == r["good"] and not c["aboard"])
			if mine.is_empty():
				_foot.add_child(UiKit.wrapped("You have none of these standing here.", "Quiet"))
			else:
				foot_button("Hand one over for %s" % UiWords.credits(r["price"]), ask.bind({"type": "Fill", "id": r["id"], "item": mine[0]["item"]}))


func _good(r: Dictionary) -> void:
	_detail.add_child(UiKit.wrapped("Sold in crates of %s." % UiWords.weight(r["crate_kg"])))
	if group == ALL and form == "":
		_trip(r)
	_compare(r)
	_history(r)
	var mine := owned(r["good"])
	if form == "stall":
		_stall_form(r, mine)
	elif form == "order":
		_order_form(r)
	elif group == ALL:
		_buy_buttons(r)
	else:
		_sell_buttons(r, mine)


## What a tonne costs here and in the places you have seen, dearest first. Four at most.
func _compare(r: Dictionary) -> void:
	var known: Array = r["places"].filter(func(p: Dictionary) -> bool: return p["price"] != null)
	known.sort_custom(func(a: Dictionary, b: Dictionary) -> bool: return a["price"] > b["price"])
	var others := known.filter(func(p: Dictionary) -> bool: return not p["here"])
	# The two that pay most, and the cheapest: one to sell at and one to buy at.
	var shown := others if others.size() <= 3 else others.slice(0, 2) + [others[-1]]
	for p: Dictionary in known:
		if not p["here"] and not p in shown:
			continue
		var h := UiKit.hbox(16)
		h.add_child(UiKit.wrapped(p["name"], "Strong" if p["here"] else "Body"))
		h.add_child(UiKit.label("%s a tonne" % UiWords.number(p["price"]), "Strong", "best" if others.size() > 0 and p == known[0] else ""))
		_detail.add_child(h)
		var about := ["Now" if p["here"] else "Seen %s" % UiWords.ago(p["age"]).to_lower()]
		if p["stock"] != null:
			about.append("%s in stock" % UiWords.weight(p["stock"]) if p["stock"] >= 1 else "sold out")
		if known[0]["price"] != known[-1]["price"] and p in [known[0], known[-1]]:
			about.append("pays the most" if p == known[0] else "costs the least")
		_detail.add_child(UiKit.wrapped(", ".join(about), "Quiet"))
		_detail.add_child(UiKit.line())
	var unseen: Array = r["places"].filter(func(p: Dictionary) -> bool: return p["price"] == null)
	var named := func(open: bool) -> Array: return unseen.filter(func(p: Dictionary) -> bool: return p.get("open", false) == open).map(func(p: Dictionary) -> String: return p["name"])
	if not named.call(true).is_empty():
		_detail.add_child(UiKit.wrapped("Also traded at %s. Visit a shop there, or at an outpost it supplies, to learn the price." % UiWords.list(named.call(true)), "Quiet"))
	if not named.call(false).is_empty():
		_detail.add_child(UiKit.wrapped("Freighters also trade it with %s, where no shop is open to you yet." % UiWords.list(named.call(false)), "Quiet"))


## How the price here went over the last hours. One hour alone is no line.
func _history(r: Dictionary) -> void:
	var past: Array = r.get("past", [])
	if past.size() < 2:
		return
	_detail.add_child(UiKit.label("Price here", "Strong"))
	_detail.add_child(UiPriceLine.make(past, r["price"]))
	_detail.add_child(UiKit.wrapped(UiPriceLine.words(past, r["price"]), "Quiet"))


## The trip that makes the most with this good, by the prices you have seen: how many crates, for how much, and
## what is left. No more crates than your ship still has room for and your money buys. {} if there is none.
func best_trip(r: Dictionary) -> Dictionary:
	if r.get("trip") == null:
		return {}
	var t: Dictionary = r["trip"]
	var room := 1000
	var cargo: Dictionary = state.ship.get("cargo", {})
	if cargo.has("room"):
		room = int(cargo["room"]) - int(cargo.get("crates", 0))
	var best := {}
	for i in t["costs"].size():
		var cost := int(t["costs"][i])
		if i >= room or (state.money != null and cost > state.money):
			break
		var gain := int(t["takes"][i]) - cost
		if gain > best.get("gain", 0):
			best = {"crates": i + 1, "cost": cost, "take": int(t["takes"][i]), "gain": gain}
	if best.is_empty():
		return {}
	return best.merged({"buy": shop()["place"] if t["out"] else t["name"], "sell": t["name"] if t["out"] else shop()["place"], "age": t["age"], "map": ON_MAP.get(t["key"], "")})


func _trip(r: Dictionary) -> void:
	var t := best_trip(r)
	if t.is_empty():
		return
	_detail.add_child(UiKit.fact("Buy %s at %s" % [UiWords.crates(t["crates"]), t["buy"]], UiWords.number(t["cost"])))
	_detail.add_child(UiKit.fact("Sell at %s" % t["sell"], "about %s" % UiWords.number(t["take"])))
	_detail.add_child(UiKit.fact("You would make", "about %s" % UiWords.number(t["gain"]), "best"))
	var live := UiMapView.live(state, t["map"]) if t["map"] != "" else {}
	var words := "By the prices you saw %s, after the port's share and before fuel." % UiWords.ago(t["age"]).to_lower()
	if live.get("trip_min") != null and live.get("fuel") != null:
		words += " %s is %s away and takes %s of a full tank." % [r["trip"]["name"], UiWords.minutes(float(live["trip_min"])), UiWords.percent(float(live["fuel"]))]
	_detail.add_child(UiKit.wrapped(words, "Quiet"))


func _plan_button(r: Dictionary) -> void:
	var t := best_trip(r)
	if not t.is_empty() and t["map"] != "":
		foot_button("Plan this trip", func() -> void: planned.emit(t["map"]))


func _count(most: int) -> void:
	count = clampi(count, 1, maxi(1, most))
	var a := UiAmount.make("Crates", 1, most, count)
	a.changed.connect(func(n: int) -> void:
		count = n
		_redraw())
	_foot.add_child(a)


func _buy_buttons(r: Dictionary) -> void:
	var costs: Array = r["buy"]
	if costs.is_empty():
		_foot.add_child(UiKit.wrapped("Sold out. More comes by freighter over time.", "Quiet"))
	else:
		_count(costs.size())
		var cost: int = costs[count - 1]
		var short: bool = state.money != null and cost > state.money
		foot_button("Buy %s for %s" % [UiWords.crates(count), UiWords.credits(cost)],
			func() -> void: ask({"type": "Buy", "good": r["good"], "crates": count, "at_most": cost, "aboard": aboard}), short)
		if short:
			_foot.add_child(UiKit.wrapped("You do not have enough credits for that many.", "Quiet"))
		foot_button("Deliver to: my ship" if aboard else "Deliver to: the dock here", func() -> void:
			aboard = not aboard
			_redraw())
	_plan_button(r)
	foot_button("Ask players for some", _open_form.bind("order"))


func _sell_buttons(r: Dictionary, mine: Array) -> void:
	var totals: Array = r["bring"]
	if totals.is_empty():
		_foot.add_child(UiKit.wrapped("The shop is not buying these right now. It is full, or out of money.", "Quiet"))
	else:
		_count(totals.size())
		var total: int = totals[count - 1]
		var items := mine.slice(0, count).map(func(c: Dictionary) -> String: return c["item"])
		foot_button("Sell %s for %s" % [UiWords.crates(count), UiWords.credits(total)],
			func() -> void: ask({"type": "Sell", "items": items, "at_least": total}))
	_shift_buttons(mine, "Load %s into my ship", "Put %s on the dock")
	if mine.any(func(c: Dictionary) -> bool: return not c["aboard"]):
		foot_button("Sell one to players", func() -> void:
			price = 0
			_open_form("stall"))


## Dock hands shift what is too heavy to carry, and the dock crew walks with the rest. `%s` stands for how many.
func _shift_buttons(crates: Array, into: String, out_of: String) -> void:
	for on_board: bool in [false, true]:
		var some := crates.filter(func(c: Dictionary) -> bool: return c["aboard"] == on_board).slice(0, 24)
		if some.is_empty():
			continue
		var words := out_of if on_board else into
		foot_button(words % UiWords.crates(some.size()) if "%s" in words else words, func() -> void:
			aboard = true # so that a refusal speaks of the ship
			ask({"type": "Shift", "items": some.map(func(c: Dictionary) -> String: return c["item"]), "aboard": not on_board}))


func _price(words: String, usual: int) -> void:
	if price <= 0:
		price = maxi(1, usual)
	var a := UiAmount.make(words, 1, 1_000_000, price, true)
	a.changed.connect(func(n: int) -> void:
		price = n
		_redraw())
	_foot.add_child(a)


func _stall_form(r: Dictionary, mine: Array) -> void:
	var here := mine.filter(func(c: Dictionary) -> bool: return not c["aboard"])
	if here.is_empty():
		_foot.add_child(UiKit.wrapped("Put the crate on the dock first.", "Quiet"))
		return
	_price("Your price in credits", int(here[0]["worth"]) if here[0]["worth"] != null else r["price"])
	foot_button("Put one up for %s" % UiWords.credits(price), func() -> void:
		form = ""
		ask({"type": "List", "item": here[0]["item"], "price": price}))
	foot_button("Never mind", _open_form.bind(""))


func _order_form(r: Dictionary) -> void:
	_count(24)
	_price("Credits for each", r["buy"][0] if not r["buy"].is_empty() else r["price"])
	_foot.add_child(UiKit.wrapped("The money is set aside now. What nobody fills in %d hours comes back to you." % HOURS, "Quiet"))
	var total := price * count
	var short: bool = state.money != null and total > state.money
	foot_button("Ask for %s, %s in all" % [UiWords.crates(count), UiWords.credits(total)], func() -> void:
		form = ""
		ask({"type": "Order", "good": r["kind"], "price": price, "crates": count, "hours": HOURS}), short)
	if short:
		_foot.add_child(UiKit.wrapped("You do not have enough credits for that many.", "Quiet"))
	foot_button("Never mind", _open_form.bind(""))
