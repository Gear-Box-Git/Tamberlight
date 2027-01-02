class_name UiYardScreen
extends UiDealScreen
## Ships for sale at Corrin, and your own: one stands in your hangar and the others are in store.

const SALE := "For sale"
const YOURS := "Your ships"
const LOST_FIRST := "One of your ships was destroyed with crates aboard. Settle that first, under Your ships in the menu."

var group := SALE
var chosen := ""
var sure := false ## the next press sells
var painting := false ## choosing paint for `chosen`
var trying := {} ## the scheme being tried on
var fitting := false ## looking at what else `chosen` could be
var wanted := "" ## the model looked at
var insuring := false ## looking at the insurance of `chosen`
var level := "" ## the one looked at
var stage: UiShipStage
## For each level: its name, what comes back after a wait, and what does not.
const COVER := {
	"Hull": ["Hull", "The ship comes back as its maker builds it, and painted as it was.", "What the yard fitted, the shells and missiles in it, and your crates aboard are gone."],
	"Parts": ["Hull and parts", "The ship comes back with what the yard fitted, and with the shells, missiles and decoys that were in it.", "Your crates aboard are gone."],
	"Cargo": ["Hull, parts and cargo", "The ship comes back with everything that was in it: what the yard fitted, its shells and missiles, and your crates.", ""],
}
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
		UiWords.REFUSALS["NotAllowed"] when fitting: return "It has to stand in a hangar here. Land it here, or bring it out of store."
		UiWords.REFUSALS["Busy"] when fitting: return "It has someone or something aboard. Empty it first."
		UiWords.REFUSALS["Invalid"] when fitting: return "It is damaged, or short of shells. Have the dock put that right first."
		UiWords.REFUSALS["NotAllowed"] when insuring: return "It can only be insured in a hangar here or in store."
		UiWords.REFUSALS["NotAllowed"] when painting: return "It can only be painted in a hangar here or in store."
		UiWords.REFUSALS["Invalid"] when painting: return "It is painted like that already."
		UiWords.REFUSALS["TooFar"]: return "Ships are sold at Corrin Ring only."
		UiWords.REFUSALS["NoSpace"]: return "You own as many ships as one person may." if group == SALE else "Someone is standing where it goes. Step back from the pad and try again."
		UiWords.REFUSALS["NotAllowed"]: return "Your other ship is away. Land it in a hangar here first."
		UiWords.REFUSALS["Busy"] when group == YOURS and _one_lost(): return LOST_FIRST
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
	if fitting and not _own().get("fits", []).is_empty():
		_fit_lists()
		return
	fitting = false
	if insuring and not _own().is_empty() and _own().get("lost") == null:
		_cover_list()
		return
	insuring = false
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
			list_row(r[0], s["name"], "Destroyed" if s.get("lost") != null else "In store" if s["in_store"] else "Out in the world", [], r[0] == chosen, _pick.bind(r[0]))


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
	if fitting:
		_fit_page(_own())
		return
	if insuring:
		_cover_page(_own())
		return
	for r: Array in listed(group):
		if r[0] == chosen:
			_one(r[1])


# ---------------------------------------------------------------- fits

func _start_fitting(s: Dictionary) -> void:
	fitting = true
	wanted = s["fits"][0]["model"]
	sure = false
	answer = ""
	refresh()


func _stop_fitting() -> void:
	fitting = false
	sure = false
	answer = ""
	refresh()


func _look_at(model: String) -> void:
	wanted = model
	sure = false
	answer = ""
	refresh()


func _fit_lists() -> void:
	var s := _own()
	_show_stage(wanted, s["paint"])
	list_row(s["model"], s["name"], "As it is now", [], wanted == s["model"], _look_at.bind(s["model"]))
	for f: Dictionary in s["fits"]:
		var price: int = f["price"]
		list_row(f["model"], f["name"], _room(f), [["price" if price >= 0 else "back", UiWords.number(absi(price))]], wanted == f["model"], _look_at.bind(f["model"]))


## How it will fly, against how it flies now. Nothing is paid until the button is pressed twice.
func _fit_page(s: Dictionary) -> void:
	var those: Array = s["fits"].filter(func(f: Dictionary) -> bool: return f["model"] == wanted)
	var f: Dictionary = s if those.is_empty() else those[0]
	_detail.add_child(UiKit.wrapped(f["name"], "Heading"))
	_detail.add_child(UiKit.wrapped(f["fit"]))
	_detail.add_child(UiKit.wrapped("How it will fly" if f != s else "How it flies", "Quiet"))
	var now: Dictionary = s["flies"].merged({"crates": s["crates"]})
	var then: Dictionary = f["flies"].merged({"crates": f["crates"]})
	for row: Array in [["Weight, empty", "empty", "%.1f t"], ["Weight, full", "full", "%.0f t"], ["Power it wants", "power", "%d blocks"], ["Turns in a second", "turn", "%.0f°"],
			["Armour", "armour", "%d"], ["Drag in air", "drag", "%.1f"], ["Crates", "crates", "%d"], ["Guns", "guns", "%d"], ["Missiles", "missiles", "%d"]]:
		var a: String = row[2] % now[row[1]]
		var b: String = row[2] % then[row[1]]
		_detail.add_child(UiKit.fact(row[0], b if a == b else "%s, now %s" % [b, a]))
	_detail.add_child(UiKit.wrapped("The reactor gives %d blocks. What goes short runs slower." % then["blocks"], "Quiet"))
	if f != s:
		var price: int = f["price"]
		var short: bool = state.money != null and price > state.money
		var words := "Fit it for %s" % UiWords.credits(price) if price >= 0 else "Fit it, and get %s back" % UiWords.credits(-price)
		foot_button("Press again: " + words.to_lower() if sure else words, func() -> void:
			if sure:
				ask({"type": "Refit", "ship": s["ship"], "model": f["model"], "at_most": price})
			sure = not sure
			_redraw(), short)
		_foot.add_child(UiKit.wrapped("You need %s more credits." % UiWords.number(price - state.money) if short else "You get 60 percent of a fit's price back when you change it again.", "Quiet"))
	foot_button("Back to your ships", _stop_fitting)


# ---------------------------------------------------------------- insurance

func _one_lost() -> bool:
	return ships().get("mine", []).any(func(s: Dictionary) -> bool: return s.get("lost") != null)


func _start_insuring(s: Dictionary) -> void:
	insuring = true
	var better: Array = s["covers"]
	level = better[0]["cover"] if not better.is_empty() else s["cover"]
	answer = ""
	refresh()


func _stop_insuring() -> void:
	insuring = false
	answer = ""
	refresh()


## What a level costs this ship now, or -1 when it has it already or cannot have it.
func _cover_price(s: Dictionary, name: String) -> int:
	for c: Dictionary in s["covers"]:
		if c["cover"] == name:
			return int(c["price"])
	return -1


func _cover_list() -> void:
	var s := _own()
	var has := COVER.keys().find(s["cover"])
	for name: String in COVER:
		var price := _cover_price(s, name)
		var line := "As it is now" if name == s["cover"] else "You have this and more" if COVER.keys().find(name) < has else "" if price >= 0 else "It has no room for crates"
		list_row("cover:" + name, COVER[name][0], line, [["price", UiWords.number(price)]] if price >= 0 else [["price", "Free"]] if name == "Hull" and has == 0 else [], name == level, func() -> void: level = name)


func _cover_page(s: Dictionary) -> void:
	_detail.add_child(UiKit.wrapped("Insure your %s" % s["name"], "Heading"))
	_detail.add_child(UiKit.wrapped(COVER[level][0], "Strong"))
	_detail.add_child(UiKit.wrapped("If it is destroyed: " + COVER[level][1][0].to_lower() + COVER[level][1].substr(1)))
	if COVER[level][2] != "":
		_detail.add_child(UiKit.wrapped(COVER[level][2]))
	_detail.add_child(UiKit.fact("You wait", UiWords.wait(s["wait"])))
	_detail.add_child(UiKit.wrapped("The wait goes on while you are away. Or pay up to 400 credits then, and have everything back at once, whatever the insurance.", "Quiet"))
	var price := _cover_price(s, level)
	if price >= 0:
		var short: bool = state.money != null and price > state.money
		foot_button("Insure it for %s" % UiWords.credits(price), func() -> void:
			ask({"type": "Insure", "ship": s["ship"], "cover": level, "at_most": price}), short)
		_foot.add_child(UiKit.wrapped("You need %s more credits." % UiWords.number(price - state.money) if short else "You pay once. It lasts until you claim on it.", "Quiet"))
	foot_button("Back to your ships", _stop_insuring)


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
	if fitting:
		_stop_fitting()
		return true
	if insuring:
		_stop_insuring()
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
	if s.get("lost") != null:
		_detail.add_child(UiKit.wrapped("It was destroyed. Say how you want it back under Your ships.", "Body"))
		foot_button("Open Your ships", func() -> void: go.emit("ships"))
		return
	_detail.add_child(UiKit.fact("Insured", COVER[s["cover"]][0]))
	_detail.add_child(UiKit.fact("Wait if destroyed", UiWords.wait(s["wait"])))
	foot_button("Paint it", _start_painting.bind(s))
	if not s.get("fits", []).is_empty():
		foot_button("Fit it for other work", _start_fitting.bind(s))
	foot_button("Insurance", _start_insuring.bind(s))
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
