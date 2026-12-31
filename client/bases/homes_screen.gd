class_name HomesScreen
extends UiDealScreen
## Your bases, wherever you are, and claiming the ground you stand on.

const MINE := "Your bases"
const GROUND := "The ground here"

var group := MINE
var chosen := ""
var name_edit: LineEdit
var sure := false ## Giving a base up is asked twice.
var desk: MakeDesk


func build() -> void:
	super()
	if desk == null:
		desk = MakeDesk.join(self, ["Mine"], refresh)
		desk.answered.connect(func(why: String) -> void:
			waiting = false
			answer = explain(why)
			if why == "":
				desk.look()
			refresh())


func first_ask() -> void:
	desk.look()
	_look_down()


func _look_down() -> void:
	link.request({"type": "Make", "value": {"type": "Survey", "heading": float(state.heading)}})


func ask(what: Variant) -> void:
	if waiting:
		return
	waiting = true
	answer = ""
	desk.ask(what)
	refresh()


func explain(words: String) -> String:
	if words == UiWords.REFUSALS["TooFar"]:
		return "Stand on the ground of a moon for this." if group == GROUND else "You have to be at that base for this."
	return words


func mine() -> Array:
	return state.making.get("mine", [])


## True while the player stands at this base, as far as the server last said.
func _here(card: Dictionary) -> bool:
	return state.making.get("base", {}).get("card", {}).get("id") == card["id"]


func fill_lists() -> void:
	_title.text = "Bases"
	_sub.text = "Ground of your own, on a moon"
	group_row(MINE, mine().size(), group == MINE, _pick_group.bind(MINE))
	group_row(GROUND, -1, group == GROUND, _pick_group.bind(GROUND))
	if group == GROUND:
		_rows.add_child(UiKit.wrapped("A base stands on a plot of 80 by 80 metres with you in the middle. Its front faces the way you look. Drones build it while you are away. Rent is %s credits a day for each plot." % UiWords.number(BaseBook.all().base.rent)))
		return
	if mine().is_empty():
		_rows.add_child(UiKit.wrapped("You have none yet. Fly to a moon, get out where the ground is fairly flat, and look at the ground here.", "Quiet"))
	var keys := mine().map(func(c: Dictionary) -> String: return str(c["id"]))
	if chosen not in keys:
		chosen = keys[0] if not keys.is_empty() else ""
	for c: Dictionary in mine():
		var key := str(c["id"])
		var last: String = Making.happening(c["last"][1])[0] if c["last"] != null else ""
		list_row(key, c["name"], last, [["rent paid", UiWords.crates(maxi(0, floori(c["rent_minutes"] / 1440.0)), "day")]], key == chosen, _pick.bind(key))


func _pick_group(g: String) -> void:
	group = g
	answer = ""
	sure = false
	if g == GROUND:
		_look_down()
	refresh()


func _pick(key: String) -> void:
	chosen = key
	sure = false


func fill_detail() -> void:
	if group == GROUND:
		_ground()
		return
	for c: Dictionary in mine():
		if str(c["id"]) == chosen:
			_base(c)


func _base(c: Dictionary) -> void:
	_detail.add_child(UiKit.wrapped(c["name"], "Heading"))
	_detail.add_child(UiKit.wrapped(Making.where(c)))
	var days := floori(c["rent_minutes"] / 1440.0)
	_detail.add_child(UiKit.fact("Rent is paid for", UiWords.crates(maxi(0, days), "day"), "attention" if days < 4 else ""))
	foot_button("Pay 7 more days", ask.bind({"type": "PayRent", "base": c["id"], "days": 7}), days + 7 > BaseBook.all().base.days_ahead)
	if not _here(c):
		return
	foot_button("Plan and power", func() -> void: go.emit("base"))
	var b: Dictionary = state.making["base"]
	if not b["may"]["own"]:
		return
	_name(c["name"])
	foot_button("Give it this name", func() -> void: ask({"type": "Rename", "name": name_edit.text.strip_edges()}))
	var plots: Array = b["plots"]
	for way: Array in [["front", 0, -1], ["back", 0, 1], ["right", 1, 0], ["left", -1, 0]]:
		# Beside the first plot is enough for most; the server says whether it is too steep.
		if not plots.any(func(p: Array) -> bool: return p[0] == way[1] and p[1] == way[2]):
			foot_button("Join on the plot at its %s" % way[0], ask.bind({"type": "Extend", "x": way[1], "z": way[2]}))
	foot_button("Really give it up? What is in it goes to a port" if sure else "Give this base up", func() -> void:
		if sure:
			ask("Abandon")
		sure = not sure
		refresh())


func _ground() -> void:
	var s: Dictionary = state.making.get("survey", {})
	if s.is_empty():
		_detail.add_child(UiKit.wrapped("Stand on the ground of a moon to see what is under it."))
		foot_button("Look again", _look_down)
		return
	_detail.add_child(UiKit.label("Under your feet", "Heading"))
	_detail.add_child(UiKit.fact("Water", "%d%% of a full flow" % s["water"]))
	_detail.add_child(UiKit.fact("Ore", "%d%% of a full rate" % s["ore"]))
	_detail.add_child(UiKit.fact("Quality of the ore", BaseBook.quality_word(s["quality"])))
	_detail.add_child(UiKit.fact("Raiders", "about once in %s" % UiWords.crates(roundi(1000.0 / maxf(s["danger"], 1.0)), "day")))
	_detail.add_child(UiKit.fact("The ground costs", "%s credits" % UiWords.number(s["fee"])))
	if s["fit"]:
		_name("%s's base" % state.player_name if state.player_name != "" else "New base")
		foot_button("Claim it for %s credits" % UiWords.number(s["fee"]), func() -> void: ask({"type": "Claim", "name": name_edit.text.strip_edges(), "heading": float(state.heading)}), state.money != null and state.money < s["fee"])
	else:
		_detail.add_child(UiKit.wrapped(Making.NO_CLAIM.get(s["why_not"], Making.NO_CLAIM["BadGround"])))
	foot_button("Look again", _look_down)


func _name(now: String) -> void:
	var was := name_edit.text if is_instance_valid(name_edit) and name_edit.has_meta("for") and name_edit.get_meta("for") == now else now
	name_edit = LineEdit.new()
	name_edit.max_length = 32
	name_edit.text = was
	name_edit.set_meta("for", now)
	name_edit.set_meta("key", "name")
	_foot.add_child(name_edit)
