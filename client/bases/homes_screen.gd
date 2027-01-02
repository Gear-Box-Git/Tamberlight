class_name HomesScreen
extends UiDealScreen
## Your bases and those of your company, wherever you are, and claiming the ground you stand on.

const MINE := "Your bases"
const GROUND := "The ground here"
const COURSE := "Course is set. Once you are over its moon, landing on open ground takes you down beside it."
## What a first base is made of: a bed, power, and a store with a lock.
const START: Array[String] = ["tent", "wind_tower", "store"]

var group := MINE
var chosen := ""
var name_edit: LineEdit
var for_company := false ## The ground is claimed for the company.
var sure := false ## Giving a base up is asked twice.
var desk: MakeDesk
var supply: MakeSupply
var _asked := "" # what kind of thing was asked for last


func build() -> void:
	super()
	if desk == null:
		desk = MakeDesk.join(self, ["Mine"], refresh)
		desk.answered.connect(func(why: String) -> void:
			waiting = false
			answer = explain(why)
			if why == "":
				desk.look()
				if _asked == "Claim":
					go.emit("base") # on with it: the ground is theirs
					return
				if _asked == "Course":
					answer = COURSE
			refresh())
		supply = MakeSupply.join(self, desk)
		supply.at_bench = false
		supply.changed.connect(refresh)
		supply.failed.connect(func(why: String) -> void:
			answer = why
			refresh())


## Drawn again every few seconds, which must not move the typing place in the name.
func refresh() -> void:
	var old := name_edit if is_instance_valid(name_edit) and name_edit.is_inside_tree() else null
	var caret := old.caret_column if old else 0
	var from := old.get_selection_from_column() if old and old.has_selection() else -1
	var to := old.get_selection_to_column() if from >= 0 else -1
	var typing := old != null and old.is_editing()
	super()
	if old == null or name_edit == old or not name_edit.is_inside_tree() or name_edit.get_meta("for") != old.get_meta("for"):
		return
	if typing:
		name_edit.grab_focus()
		name_edit.edit()
	if from >= 0:
		name_edit.select(from, to)
	name_edit.caret_column = caret


func first_ask() -> void:
	desk.look()
	supply.look()


func _look_down() -> void:
	link.request({"type": "Make", "value": {"type": "Survey", "heading": float(state.heading), "company": for_company}})


func ask(what: Variant) -> void:
	if waiting:
		return
	waiting = true
	answer = ""
	_asked = what["type"] if what is Dictionary else str(what)
	desk.ask(what)
	refresh()


func explain(words: String) -> String:
	if words == UiWords.REFUSALS["TooFar"]:
		return "Stand on the ground of a moon for this." if group == GROUND else "You have to be at that base for this."
	if words == UiWords.REFUSALS["NotAllowed"] and _asked == "Extend" and state.making.get("base", {}).get("card", {}).get("rent_minutes", 1) <= 0:
		return "The rent is owed. Pay it first."
	return words


func mine() -> Array:
	return state.making.get("mine", [])


## True while the player stands at this base, as far as the server last said.
func _here(card: Dictionary) -> bool:
	return state.making.get("base", {}).get("card", {}).get("id") == card["id"]


func fill_lists() -> void:
	_title.text = "Bases"
	_sub.text = "Ground of your own, on a moon"
	group_row(MINE, mine().size() if state.making.has("mine") else -1, group == MINE, _pick_group.bind(MINE))
	group_row(GROUND, -1, group == GROUND, _pick_group.bind(GROUND))
	if group == GROUND:
		_rows.add_child(UiKit.wrapped("A base stands on a plot of 80 by 80 metres with you in the middle. Its front faces the way you look. Drones build it while you are away. Rent is %s credits a day for each plot." % UiWords.number(BaseBook.all().base.rent)))
		return
	if not state.making.has("mine"):
		_rows.add_child(UiKit.wrapped("Asking...", "Quiet"))
	elif mine().is_empty():
		_rows.add_child(UiKit.wrapped("You have none yet. Load your ship at a port, fly to a moon, get out where the ground is fairly flat, and look at the ground here.", "Quiet"))
	var keys := mine().map(func(c: Dictionary) -> String: return str(c["id"]))
	if chosen not in keys:
		chosen = keys[0] if not keys.is_empty() else ""
	for c: Dictionary in mine():
		var key := str(c["id"])
		var last: String = Making.happening(c["last"][1])[0] if c["last"] != null else ""
		list_row(key, c["name"], ("%s. " % c["company"] if c.get("company") != null else "") + last, [["rent paid", UiWords.crates(maxi(0, floori(c["rent_minutes"] / 1440.0)), "day")]], key == chosen, _pick.bind(key))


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
	if state.making.has("mine") and mine().is_empty():
		_first()


## What to bring for a first base, and at a port a way to load it.
func _first() -> void:
	var takes := first_takes()
	var ship := {}
	if supply != null and supply.ready_here():
		for c: Dictionary in supply.plan(takes).bring_kg:
			ship[c["good"]] = ship.get(c["good"], 0.0) + c["kg"]
	_detail.add_child(UiKit.label("What to bring first", "Heading"))
	_detail.add_child(UiKit.wrapped("For %s. The drones build them in under two hours, and you need not wait. To claim the ground, stand on it and choose The ground here." % " and ".join([", ".join(START.slice(0, -1).map(_a)), _a(START[-1])])))
	for t: Array in takes:
		var have: float = ship.get(t[0], 0.0)
		var words := "" if supply == null or not supply.ready_here() else "In your ship" if have >= t[1] else "%s in your ship" % BaseBook.kilos(have) if have > 0 else "Not in your ship"
		_detail.add_child(UiKit.fact("%s, %s" % [BaseBook.good(t[0]), BaseBook.kilos(t[1])], words, "good" if words == "In your ship" else ""))
	_detail.add_child(UiKit.fact("Claiming the ground", "%s credits" % UiWords.number(BaseBook.all().base.claim_fee)))
	_detail.add_child(UiKit.wrapped("Leave with a full tank. With this load aboard, there and back takes nearly all of it. Later a landing pad at level 2 fills up ships from the store.", "Quiet"))
	if supply == null or not supply.ready_here():
		return
	if supply.busy:
		foot_button("Loading your ship", func() -> void: pass, true)
		return
	var p := supply.plan(takes)
	if not p.buy.is_empty():
		var left: float = float(state.money) - p.cost - BaseBook.all().base.claim_fee if state.money != null else 0.0
		if left < 0:
			var l := UiKit.wrapped("With the ground to pay for, you are %s credits short of a base. Work pays for the rest." % UiWords.number(-left))
			l.add_theme_color_override("font_color", UiStyle.attention())
			_detail.add_child(l)
		foot_button("Load it into your ship, %s credits" % UiWords.number(p.cost), func() -> void:
			answer = ""
			supply.fetch(takes), state.money == null or state.money < p.cost)


static func _a(key: String) -> String:
	return "a " + Making.module(key)


## [good, kg] for all of START.
static func first_takes() -> Array:
	var kg := {}
	for key in START:
		for c: Array in BaseBook.all().modules[key].levels[0].cost:
			kg[c[0]] = kg.get(c[0], 0) + c[1]
	return kg.keys().map(func(g: String) -> Array: return [g, kg[g]])


## What a week costs, which is only known at the base as it goes by the number of plots, and why no more can be paid.
func _rent(c: Dictionary) -> void:
	if _here(c):
		_detail.add_child(UiKit.fact("Rent for 7 days", UiWords.credits(7 * int(BaseBook.all().base.rent) * state.making["base"]["plots"].size())))
	var most: int = BaseBook.all().base.days_ahead
	if floori(c["rent_minutes"] / 1440.0) + 7 > most:
		_detail.add_child(UiKit.wrapped("Rent can be paid %d days ahead at most." % most, "Quiet"))


func _base(c: Dictionary) -> void:
	_detail.add_child(UiKit.wrapped(c["name"], "Heading"))
	_detail.add_child(UiKit.wrapped(Making.where(c)))
	if c.get("company") != null:
		_detail.add_child(UiKit.fact("Belongs to", c["company"]))
	_rent(c)
	var days := floori(c["rent_minutes"] / 1440.0)
	_detail.add_child(UiKit.fact("Rent is paid for", UiWords.crates(maxi(0, days), "day"), "attention" if days < 4 else ""))
	foot_button("Pay 7 more days", ask.bind({"type": "PayRent", "base": c["id"], "days": 7}), days + 7 > BaseBook.all().base.days_ahead)
	if state.context == "pilot" and not (_here(c) and state.landing.get("state", "") == "down"):
		foot_button("Fly there", ask.bind({"type": "Course", "base": c["id"]}))
	if not _here(c):
		return
	foot_button("Plan and power", func() -> void: go.emit("base"))
	var b: Dictionary = state.making["base"]
	if not b["may"]["own"]:
		return
	_name(c["name"])
	foot_button("Rename", func() -> void: ask({"type": "Rename", "name": name_edit.text.strip_edges()}))
	var plots: Array = b["plots"]
	for way: Array in [["in front", 0, -1], ["behind", 0, 1], ["on the right", 1, 0], ["on the left", -1, 0]]:
		# Beside the first plot is enough for most; the server says whether it is too steep.
		if not plots.any(func(p: Array) -> bool: return p[0] == way[1] and p[1] == way[2]):
			foot_button("Add the plot %s" % way[0], ask.bind({"type": "Extend", "x": way[1], "z": way[2]}))
	foot_button("Really give it up? What is in it goes to a port" if sure else "Give up this base", func() -> void:
		if sure:
			ask("Abandon")
		sure = not sure
		refresh())


func _ground() -> void:
	if for_company and state.social.get("company") == null: # left it since
		for_company = false
		_look_down()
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
	var firm: Variant = state.social.get("company")
	if firm != null:
		_detail.add_child(UiKit.fact("It will belong to", firm["name"] if for_company else "you"))
		if for_company:
			_detail.add_child(UiKit.wrapped("You pay for the ground. Everyone in the company can go in, and any of them can pay the rent.", "Quiet"))
		foot_button("Claim it for yourself instead" if for_company else "Claim it for %s instead" % firm["name"], func() -> void:
			for_company = not for_company
			_look_down())
	if s["fit"]:
		_name("%s's base" % firm["name"] if for_company else "%s's base" % state.player_name if state.player_name != "" else "New base")
		foot_button("Claim it for %s credits" % UiWords.number(s["fee"]), func() -> void: ask({"type": "Claim", "name": name_edit.text.strip_edges(), "heading": float(state.heading), "company": for_company}), state.money != null and state.money < s["fee"])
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
