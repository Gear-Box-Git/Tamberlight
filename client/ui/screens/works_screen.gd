class_name UiWorksScreen
extends UiDealScreen
## The furnace at this port: ore or stone goes in, and metal or glass comes out some minutes later.

const PUT_IN := "Put something in"
const INSIDE := "In the furnace"
const LOOK_S := 30.0 ## how often to ask again while something is melting

var group := PUT_IN
var chosen := "" ## key of the row
var count := 1
var aboard := true

var _since := 0.0


func first_ask() -> void:
	ask("Works")


func works() -> Dictionary:
	return state.deals.get("works", {})


func batches() -> Array:
	return works().get("batches", [])


func explain(words: String) -> String:
	if words == UiWords.REFUSALS["TooFar"]:
		return "Your ship has to stand on a pad here for that." if aboard and group == INSIDE else "Walk up to a shop at Corrin Ring or Vantry first. Those at outposts are not open yet."
	if words == UiWords.REFUSALS["NoSpace"]:
		return "There is no room for that in your ship."
	if words == UiWords.REFUSALS["Invalid"] and group == INSIDE:
		return "It does not need that any more."
	if words == UiWords.REFUSALS["Busy"]:
		return "You already have as much in the furnace as one person may." if group == PUT_IN else "It is not ready yet."
	return words


func _process(dt: float) -> void:
	super(dt)
	_since += dt
	if _since > LOOK_S:
		_since = 0.0
		if not waiting and batches().any(func(b: Dictionary) -> bool: return b["left"] > 0):
			link.request({"type": "Deal", "value": "Works"})


func _pick_group(name: String) -> void:
	group = name
	chosen = ""
	answer = ""
	refresh()


func _pick(key: String) -> void:
	chosen = key


func owned(good: String) -> Array:
	return works().get("crates", []).filter(func(c: Dictionary) -> bool: return c["good"] == good)


func fill_lists() -> void:
	_title.text = "Furnace"
	_sub.text = works().get("place", "Melt ore and stone")
	group_row(PUT_IN, -1, group == PUT_IN, _pick_group.bind(PUT_IN))
	group_row(INSIDE, batches().size(), group == INSIDE, _pick_group.bind(INSIDE))
	var gap := Control.new()
	gap.custom_minimum_size.y = 20
	_side.add_child(gap)
	group_row("Buy and sell", -1, false, func() -> void: go.emit("trade"))

	var rows: Array = []
	if group == INSIDE:
		rows = batches().map(func(b: Dictionary) -> Array: return [str(b["id"]), b])
	else:
		rows = works().get("melts", []).map(func(m: Dictionary) -> Array: return [m["key"], m])
		# What you have with you comes first.
		var with_you := rows.filter(func(r: Array) -> bool: return not r[1]["fee"].is_empty())
		rows = with_you + rows.filter(func(r: Array) -> bool: return r[1]["fee"].is_empty())
	if rows.is_empty():
		_rows.add_child(UiKit.wrapped(_nothing(), "Quiet"))
	if not rows.any(func(r: Array) -> bool: return r[0] == chosen):
		chosen = rows[0][0] if not rows.is_empty() else ""
	for r: Array in rows:
		var d: Dictionary = r[1]
		if group == INSIDE:
			list_row(r[0], d["gives"], d["method"], [["to come out", UiWords.weight(d["kg"])], ["left" if d["left"] > 0 else "to take out", _left(d)]], r[0] == chosen, _pick.bind(r[0]))
		else:
			list_row(r[0], "%s: %s" % [d["from"], d["name"].to_lower()], "You have %s" % UiWords.crates(owned(d["good"]).size()),
				[["a tonne", UiWords.number(d["per_tonne"])], ["comes out", UiWords.percent(d["recovery"])]], r[0] == chosen, _pick.bind(r[0]))


func _left(b: Dictionary) -> String:
	return UiWords.minutes(b["left"]) if b["left"] > 0 else "Ready"


func _nothing() -> String:
	if waiting:
		return "Asking at the furnace."
	if works().is_empty():
		return answer if answer != "" else "Walk up to a shop at Corrin Ring or Vantry first. Those at outposts are not open yet."
	if group == INSIDE:
		return "You have nothing in the furnace here."
	return "There is no furnace at this port."


func fill_detail() -> void:
	if group == INSIDE:
		for b: Dictionary in batches():
			if str(b["id"]) == chosen:
				_batch(b)
	else:
		for m: Dictionary in works().get("melts", []):
			if m["key"] == chosen:
				_melt(m)


func _melt(m: Dictionary) -> void:
	_detail.add_child(UiKit.wrapped(m["name"], "Heading"))
	_detail.add_child(UiKit.wrapped("Turns %s into %s. %s of what is in it comes out." % [m["from"].to_lower(), m["gives"].to_lower(), UiWords.percent(m["recovery"])]))
	var most: int = m["fee"].size()
	if most == 0:
		_foot.add_child(UiKit.wrapped("You have none here. Buy some, or bring some to this port.", "Quiet"))
		return
	count = clampi(count, 1, most)
	var kg: int = m["kg"][count - 1]
	var out: int = m["minutes"][count - 1]
	var all: int = kg + int(m["kept"])
	_detail.add_child(UiKit.fact("Comes out", UiWords.weight(kg)))
	_detail.add_child(UiKit.fact("Takes", UiWords.minutes(out)))
	if m["kept"] > 0:
		_detail.add_child(UiKit.fact("Kept for you from before", UiWords.weight(m["kept"])))
	var full := int(all / float(m["crate_kg"]))
	_detail.add_child(UiKit.wrapped("That fills %s of %s. What is left over is kept here for next time." % [UiWords.crates(full), UiWords.weight(m["crate_kg"])], "Quiet"))
	var a := UiAmount.make("Crates", 1, most, count)
	a.changed.connect(func(n: int) -> void:
		count = n
		_redraw())
	_foot.add_child(a)
	var fee: int = m["fee"][count - 1]
	var short: bool = state.money != null and fee > state.money
	var items := owned(m["good"]).slice(0, count).map(func(c: Dictionary) -> String: return c["item"])
	foot_button("Melt %s for %s" % [UiWords.crates(count), UiWords.credits(fee)],
		func() -> void: ask({"type": "Melt", "method": m["method"], "items": items}), short or kg == 0)
	if kg == 0:
		_foot.add_child(UiKit.wrapped("That is too little to light the furnace for.", "Quiet"))
	elif short:
		_foot.add_child(UiKit.wrapped("You do not have enough credits for that many.", "Quiet"))


func _batch(b: Dictionary) -> void:
	_detail.add_child(UiKit.wrapped(b["gives"], "Heading"))
	_detail.add_child(UiKit.fact("Comes out", UiWords.weight(b["kg"])))
	_detail.add_child(UiKit.fact("Left", _left(b)))
	var ready: bool = b["left"] <= 0
	if not ready:
		if b["more_kg"] > 0:
			_detail.add_child(UiKit.fact("Care can still add", UiWords.weight(b["more_kg"])))
		if b["wants"] == null:
			_detail.add_child(UiKit.wrapped("It burns evenly. It goes on without you, so there is time for a trip.", "Quiet"))
		else:
			_detail.add_child(UiKit.wrapped("The melt is dull and thick. It is too cold." if b["wants"] else "The melt is white and spitting. It is too hot."))
			foot_button("Add fuel", ask.bind({"type": "Tend", "id": b["id"], "hotter": true}))
			foot_button("Let air in", ask.bind({"type": "Tend", "id": b["id"], "hotter": false}))
	foot_button("Take it out" if ready else "Not ready yet", func() -> void: ask({"type": "Pour", "id": b["id"], "aboard": aboard}), not ready)
	if ready:
		foot_button("Deliver to: my ship" if aboard else "Deliver to: the dock here", func() -> void:
			aboard = not aboard
			_redraw())
