class_name UiYardScreen
extends UiDealScreen
## Ships for sale at Corrin, and your own: one stands in your hangar and the others are in store.

const SALE := "For sale"
const YOURS := "Your ships"

var group := SALE
var chosen := ""
var sure := false ## the next press sells
var painting := false ## choosing paint for `chosen`
var trying := {} ## the scheme being tried on
var stage: UiShipStage
const PLACES: Array[String] = ["Main colour", "Second colour", "Trim"]


func first_ask() -> void:
	ask("Ships")


func ships() -> Dictionary:
	return state.deals.get("ships", {})


## The stand keeps its ship while everything round it is drawn again.
func refresh() -> void:
	if stage != null and stage.get_parent() != null:
		stage.get_parent().remove_child(stage)
	super()
	if stage != null and stage.get_parent() == null:
		stage.queue_free()
		stage = null


func explain(words: String) -> String:
	match words:
		UiWords.REFUSALS["NotAllowed"] when painting: return "It can only be painted in a hangar here or in store."
		UiWords.REFUSALS["Invalid"] when painting: return "It is painted like that already."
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
	if painting and not _own().is_empty():
		_show_stage(_own()["model"], trying)
		return
	painting = false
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


func _own() -> Dictionary:
	for s: Dictionary in ships().get("mine", []):
		if s["ship"] == chosen:
			return s
	return {}


func _show_stage(model: String, paint: Dictionary) -> void:
	if stage == null:
		stage = UiShipStage.new()
		stage.custom_minimum_size.y = 430
	_rows.add_child(stage)
	stage.show_ship(model, paint)
	_rows.add_child(UiKit.wrapped("Drag to walk round it. Roll the wheel to come closer.", "Quiet"))


func _room(s: Dictionary) -> String:
	return "%s, %s" % [UiWords.crates(s["crates"]) if s["crates"] > 0 else "No crates", UiWords.crates(s["seats"], "seat")]


func fill_detail() -> void:
	if painting:
		_paint_page(_own())
		return
	for r: Array in listed(group):
		if r[0] == chosen:
			_one(r[1])


# ---------------------------------------------------------------- paint

func _start_painting(s: Dictionary) -> void:
	painting = true
	trying = s["paint"].duplicate(true)
	answer = ""
	refresh()


func _stop_painting() -> void:
	painting = false
	answer = ""
	refresh()


func back() -> bool:
	if painting:
		_stop_painting()
		return true
	return super()


## Shows it on the ship at once. Nothing is paid until the button is pressed.
func _try_on(place: int, colour: Dictionary) -> void:
	trying["colours"][place] = colour.get("key", "")
	trying["rgb"][place] = colour.get("rgb")
	stage.show_ship(stage.model, trying)
	_redraw()


func _changed(s: Dictionary) -> bool:
	return ["colours", "wear", "number"].any(func(k: String) -> bool: return s["paint"][k] != trying[k])


func _paint_page(s: Dictionary) -> void:
	_detail.add_child(UiKit.wrapped("Paint your %s" % s["name"], "Heading"))
	var all: Array = ships().get("colours", [])
	for i in PLACES.size():
		var named: Array = all.filter(func(c: Dictionary) -> bool: return c["key"] == trying["colours"][i])
		_detail.add_child(UiKit.wrapped("%s: %s" % [PLACES[i], named[0]["name"] if not named.is_empty() else "as %s made it" % s["maker"]]))
		var row := HFlowContainer.new()
		row.add_theme_constant_override("h_separation", 4)
		row.add_theme_constant_override("v_separation", 4)
		_detail.add_child(row)
		for c: Dictionary in [{"key": "", "name": "As %s made it" % s["maker"]}] + all.filter(func(c: Dictionary) -> bool: return c["open"] or c["key"] == s["paint"]["colours"][i]):
			var b := PaintSwatch.make(c["name"], c.get("rgb"), c["key"] == trying["colours"][i])
			b.set_meta("key", "paint:%d:%s" % [i, c["key"]])
			b.pressed.connect(_try_on.bind(i, c))
			row.add_child(b)
	var wear := UiAmount.make("Wear", 0, 10, roundi(trying["wear"] / 10.0))
	wear.changed.connect(func(n: int) -> void:
		trying["wear"] = n * 10
		stage.show_ship(stage.model, trying)
		_fill_buttons(s))
	_detail.add_child(wear)
	_detail.add_child(_number_line(s))
	var shut := all.filter(func(c: Dictionary) -> bool: return not c["open"])
	if not shut.is_empty():
		_detail.add_child(UiKit.wrapped("%s more can be earned. Next is %s. %s" % [UiWords.number(shut.size()), shut[0]["name"], shut[0]["how"]], "Quiet"))
	_fill_buttons(s)


func _number_line(s: Dictionary) -> Control:
	var h := UiKit.hbox(10)
	h.add_child(UiKit.wrapped("Number on both sides"))
	var edit := LineEdit.new()
	edit.max_length = 3
	edit.placeholder_text = "None"
	edit.custom_minimum_size.x = UiStyle.px(90)
	edit.text = "" if trying["number"] == null else str(int(trying["number"]))
	edit.set_meta("key", "number")
	edit.text_changed.connect(func(typed: String) -> void:
		var figures := ""
		for c in typed:
			if c in "0123456789":
				figures += c
		if figures != typed:
			edit.text = figures
			edit.caret_column = figures.length()
		trying["number"] = int(figures) if figures != "" else null
		stage.show_ship(stage.model, trying)
		_fill_buttons(s))
	h.add_child(edit)
	return h


## Apart from the rest, so that whoever is typing a number is not interrupted.
func _fill_buttons(s: Dictionary) -> void:
	for c in _foot.get_children():
		_foot.remove_child(c)
		c.queue_free()
	var price: int = s["paint_price"]
	var short: bool = state.money != null and price > state.money
	foot_button("Paint it for %s" % UiWords.credits(price), func() -> void:
		ask({"type": "PaintShip", "ship": s["ship"], "paint": {"colours": trying["colours"], "wear": trying["wear"], "number": trying["number"]}, "at_most": price}), short or not _changed(s))
	foot_button("Leave it as it is" if _changed(s) else "Back to your ships", _stop_painting)
	_foot.add_child(UiKit.wrapped("You need %s more credits." % UiWords.number(price - state.money) if short else "Paint is for the eye only. Scanners and guns find it just as well.", "Quiet"))
	_fit.call_deferred()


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
	foot_button("Paint it", _start_painting.bind(s))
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
