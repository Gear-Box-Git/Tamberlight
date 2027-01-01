class_name UiSwapScreen
extends UiDealScreen
## Trading with someone who stands in front of you. Nothing moves until both agree to the same table,
## and any change takes both agreements back.

const SETTLE_S := 0.4 ## the money is sent once it has stopped changing

var credits := 0
var _unsent := -1.0


func swap() -> Dictionary:
	return state.deals.get("swap", {})


func _name() -> String:
	return str(link.names.get(int(swap().get("with", -1)), "They"))


func explain(words: String) -> String:
	if words == UiWords.REFUSALS["TooFar"]:
		return "Something was carried off, or stands too far away. Look at the table again."
	return words


func fill_lists() -> void:
	var s := swap()
	_title.text = "Trade with %s" % _name() if not s.is_empty() else "Trade"
	_sub.text = "Nothing changes hands until you both agree"
	if s.is_empty():
		_rows.add_child(UiKit.wrapped("The trade is over.", "Quiet"))
		return
	if _unsent < 0.0:
		credits = s["mine"]["credits"]
	_side.add_child(UiKit.label("Crates you have near", "Row"))
	if s["can_offer"].is_empty():
		_side.add_child(UiKit.wrapped("None. Stand by your crates to put them on the table.", "Quiet"))
	var given := _items()
	for c: Dictionary in s["can_offer"]:
		var on: bool = c["item"] in given
		var h := UiKit.vbox(0)
		h.add_child(UiKit.wrapped(c["name"], "Strong" if on else "Body"))
		h.add_child(UiKit.label("Take back" if on else "Put on the table", "Quiet"))
		var b := UiFillButton.make(h, _toggle.bind(c["item"]), "crate:" + str(c["item"]))
		b.toggle_mode = true
		b.button_pressed = on
		_side.add_child(b)
	_table("You give", s["mine"])
	_table("%s gives" % _name(), s["theirs"])


func _table(words: String, side: Dictionary) -> void:
	var h := UiKit.hbox()
	h.add_child(UiKit.wrapped(words, "Row"))
	h.add_child(UiKit.label("Agreed" if side["agreed"] else "Not agreed yet", "Strong", "good" if side["agreed"] else ""))
	_rows.add_child(h)
	_rows.add_child(UiKit.line())
	if side["credits"] > 0:
		_rows.add_child(UiKit.fact("Money", "%s credits" % UiWords.number(side["credits"])))
	for c: Dictionary in side["crates"]:
		_rows.add_child(UiKit.fact(c["name"], "Good condition" if c["condition"] >= 0.995 else "%s left" % UiWords.percent(c["condition"]), "" if c["condition"] >= 0.995 else "attention"))
	if side["credits"] == 0 and side["crates"].is_empty():
		_rows.add_child(UiKit.wrapped("Nothing yet.", "Quiet"))
	var gap := Control.new()
	gap.custom_minimum_size.y = 24
	_rows.add_child(gap)


func fill_detail() -> void:
	var s := swap()
	if s.is_empty():
		foot_button("Close", func() -> void: closed.emit())
		return
	_detail.add_child(UiKit.wrapped("Check both sides, then agree. Walking away ends it, and everyone keeps what they had."))
	var most := int(state.money) if state.money != null else 0
	var a := UiAmount.make("Credits you add", 0, most, credits, true)
	a.changed.connect(func(n: int) -> void:
		credits = n
		_unsent = SETTLE_S)
	_foot.add_child(a)
	var empty: bool = [s["mine"], s["theirs"]].all(func(x: Dictionary) -> bool: return x["credits"] == 0 and x["crates"].is_empty())
	if s["mine"]["agreed"]:
		_foot.add_child(UiKit.wrapped("You agreed. Waiting for %s." % _name(), "Quiet"))
	else:
		foot_button("Agree to this", func() -> void:
			if _unsent >= 0.0:
				_send(_items()) # the table is not what you see yet
			else:
				ask({"type": "Agree", "rev": s["rev"]}), empty)
	foot_button("Stop trading", stop)


func stop() -> void:
	link.request({"type": "Deal", "value": "EndSwap"})
	closed.emit()


func back() -> bool:
	if not swap().is_empty():
		link.request({"type": "Deal", "value": "EndSwap"})
	return false


func _items() -> Array:
	return swap()["mine"]["crates"].map(func(c: Dictionary) -> String: return c["item"])


func _toggle(item: String) -> void:
	var items := _items()
	if item in items:
		items.erase(item)
	else:
		items.append(item)
	_send(items)


func _send(items: Array) -> void:
	_unsent = -1.0
	waiting = false
	ask({"type": "Offer", "credits": credits, "items": items})


func _process(dt: float) -> void:
	super(dt)
	if _unsent >= 0.0 and not swap().is_empty():
		_unsent -= dt
		if _unsent < 0.0:
			_send(_items())
