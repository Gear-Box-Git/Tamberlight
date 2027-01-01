class_name UiYardScreen
extends UiDealScreen
## Ships for sale at Corrin, and your own: one stands in your hangar and the others are in store.

const SALE := "For sale"
const YOURS := "Your ships"

var group := SALE
var chosen := ""
var sure := false ## the next press sells


func first_ask() -> void:
	ask("Ships")


func ships() -> Dictionary:
	return state.deals.get("ships", {})


func explain(words: String) -> String:
	match words:
		UiWords.REFUSALS["TooFar"]: return "Ships are sold at Corrin Ring only."
		UiWords.REFUSALS["NoSpace"]: return "You own as many ships as one person may." if group == SALE else "Someone is standing where it goes. Step back from the pad and try again."
		UiWords.REFUSALS["NotAllowed"]: return "Your other ship is away. Land it in a hangar here first."
		UiWords.REFUSALS["Busy"] when group == YOURS: return "The ship in your hangar has someone or something aboard. Empty it first."
	return super(words)


func _pick_group(name: String) -> void:
	group = name
	answer = ""
	_pick("")
	refresh()


func _pick(key: String) -> void:
	chosen = key
	sure = false


func listed(name: String) -> Array:
	if name == SALE:
		return ships().get("for_sale", []).map(func(s: Dictionary) -> Array: return [s["model"], s])
	return ships().get("mine", []).map(func(s: Dictionary) -> Array: return [s["ship"], s])


func fill_lists() -> void:
	_title.text = "Ships"
	_sub.text = "Corrin Ring"
	group_row(SALE, listed(SALE).size(), group == SALE, _pick_group.bind(SALE))
	group_row(YOURS, listed(YOURS).size(), group == YOURS, _pick_group.bind(YOURS))
	var gap := Control.new()
	gap.custom_minimum_size.y = 20
	_side.add_child(gap)
	group_row("Buy and sell", -1, false, func() -> void: go.emit("trade"))
	group_row("Job board", -1, false, func() -> void: go.emit("jobs"))
	var rows := listed(group)
	if rows.is_empty():
		_rows.add_child(UiKit.wrapped("Asking the seller." if waiting else (answer if answer != "" else "Nothing here."), "Quiet"))
	if not rows.any(func(r: Array) -> bool: return r[0] == chosen):
		_pick(rows[0][0] if not rows.is_empty() else "")
	for r: Array in rows:
		var s: Dictionary = r[1]
		if group == SALE:
			list_row(r[0], s["name"], _room(s), [["price", UiWords.number(s["price"])]], r[0] == chosen, _pick.bind(r[0]))
		else:
			list_row(r[0], s["name"], "In store" if s["in_store"] else "Out in the world", [], r[0] == chosen, _pick.bind(r[0]))


func _room(s: Dictionary) -> String:
	return "%s, %s" % [UiWords.crates(s["crates"]) if s["crates"] > 0 else "No crates", UiWords.crates(s["seats"], "seat")]


func fill_detail() -> void:
	for r: Array in listed(group):
		if r[0] == chosen:
			_one(r[1])


func _one(s: Dictionary) -> void:
	_detail.add_child(UiKit.wrapped(s["name"], "Heading"))
	if s["about"] != "":
		_detail.add_child(UiKit.wrapped(s["about"]))
	for f: Array in [["Made by", s["maker"]], ["Length", "%d m" % roundi(s["length"])], ["Crates strapped down", str(s["crates"])], ["Pull with full tanks", "%.1f g" % s["pull"]], ["Seats", str(s["seats"])]]:
		_detail.add_child(UiKit.fact(f[0], f[1]))
	if group == SALE:
		var out: Array = ships().get("mine", []).filter(func(o: Dictionary) -> bool: return not o["in_store"] and o["crates"] > s["crates"])
		if not out.is_empty():
			_detail.add_child(UiKit.wrapped("Your %s carries more: %s." % [out[0]["name"], UiWords.crates(out[0]["crates"])], "Quiet"))
		var short: bool = state.money != null and s["price"] > state.money
		foot_button("Buy for %s" % UiWords.credits(s["price"]), func() -> void:
			ask({"type": "BuyShip", "model": s["model"], "at_most": s["price"]}), short)
		_foot.add_child(UiKit.wrapped("You need %s more credits." % UiWords.number(s["price"] - state.money) if short else "It waits in store. Bring it to your hangar from Your ships.", "Quiet"))
		return
	if not s["in_store"]:
		_detail.add_child(UiKit.wrapped("Only one of your ships is out at a time. Bring another out here and this one goes into store.", "Quiet"))
		return
	foot_button("Bring it to my hangar", func() -> void: ask({"type": "BringShip", "ship": s["ship"]}))
	if s["back"] != null:
		foot_button("Press again to sell it for %s" % UiWords.credits(s["back"]) if sure else "Sell it back for %s" % UiWords.credits(s["back"]), func() -> void:
			if sure:
				ask({"type": "SellShip", "ship": s["ship"], "at_least": s["back"]})
			sure = not sure
			_redraw())
