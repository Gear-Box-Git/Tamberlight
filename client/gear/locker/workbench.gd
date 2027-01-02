## The workbench: the gun across the top with a line to every place a part can go, the places and their choices
## bottom left, and what the build does and costs bottom right. Any gun the player owns or the counter sells can be
## put together here with any parts, and tried at the range. Nothing is asked of the server until it is paid for,
## all at once, and only for what the player has not got.
class_name WorkbenchScreen
extends GearScreen

const PLACES := {"gun": "Which gun", "sight": "Sight", "muzzle": "Muzzle", "barrel": "Barrel", "shroud": "Front end", "frontgrip": "Front grip",
	"light": "Light or laser", "stock": "Stock", "magazine": "Magazine", "handle": "Handle"}
## Dirt at which a gun sounds rough, as the rules have it.
const ROUGH := 0.6
## The marker on the gun for each place.
const MARKS := {"frontgrip": "mount_front_grip"}

## The unfinished build, as {from, id, parts}. It outlives the screen, so it is still here after the range.
static var kept := {}

var from := {} ## the gun being worked on, in the words of BuildFrom
var parts := [] ## what it is to have on it. Without a type, because requests take no typed lists
var _guns: Array = [] ## {id, name, parts, seed, condition, made} as carried
var _stored: Array = [] ## {index, id} and the rest of what the server lists, parts and guns
var _for_sale: Array = [] ## {id, name, price, left}
var _labels: GunLabels
var _heading: Label
var _range: Button
var _buy: Button
var _reset: Button
var _clean: Button
var _repair: Button
var _bill: Label
var _paid := -1 ## how many guns like this one the player had when they paid, or -1
var _said := "" ## what came of paying


## What the next bench to open has on it: a gun in the words of BuildFrom, or {} for the first one carried.
static func start_with(gun: Dictionary) -> void:
	kept = {"from": gun} if gun else {}


func arrange(v: VBoxContainer) -> void:
	home = "Workbench"
	nothing = {"fit": "", "take_off": "", "gun": {}}
	stage.size_flags_stretch_ratio = 0.8
	v.add_child(stage)
	_labels = GunLabels.new()
	_labels.stage = stage
	stage.add_child(_labels)
	var below := UiKit.hbox(48)
	below.size_flags_vertical = Control.SIZE_EXPAND_FILL
	v.add_child(below)
	below.add_child(UiKit.scroll(list))
	var right := UiKit.vbox(8)
	right.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	below.add_child(right)
	_heading = UiKit.label("What it does", "Heading")
	right.add_child(_heading)
	var both := UiKit.vbox(8)
	both.add_child(lines)
	both.add_child(note)
	var clear := MarginContainer.new()
	clear.add_theme_constant_override("margin_right", 16)
	clear.add_child(both)
	right.add_child(UiKit.scroll(clear))
	_bill = UiKit.wrapped("")
	right.add_child(_bill)
	var does := HFlowContainer.new()
	does.add_theme_constant_override("h_separation", 12)
	right.add_child(does)
	_buy = _button(does, "pay", _pay)
	_range = _button(does, "range", _try_it)
	_range.text = "Try it at the range"
	_reset = _button(does, "reset", func() -> void:
		_put(_owned_parts(from))
		open_slot(""))
	_reset.text = "Undo changes"
	_clean = _button(does, "clean", func() -> void: _care({"type": "Clean"}))
	_clean.text = "Clean it"
	_repair = _button(does, "repair", func() -> void: _care({"type": "Repair", "at_most": int(_thing(from)["repair"])}))


func _button(to: Container, key: String, pressed: Callable) -> Button:
	var b := UiKit.button("", pressed)
	b.set_meta("key", key)
	# These are about the build itself, not the part that was looked at last.
	b.focus_entered.connect(_look_at_build)
	b.mouse_entered.connect(_look_at_build)
	to.add_child(b)
	return b


func _look_at_build() -> void:
	if trying != nothing:
		trying = nothing
		preview()


## `guns` as carried, `stored` `{index, id}` with the rest of each, and `for_sale` the counter's own list.
func show_guns(guns: Array, stored: Array, for_sale: Array, purse: Variant = null) -> void:
	_guns = guns
	_stored = stored
	_for_sale = for_sale
	money = purse
	if from.is_empty() and kept.has("from"):
		from = kept["from"]
		if kept.has("parts"):
			parts = kept["parts"].duplicate()
		else:
			_put(_owned_parts(from))
	if _paid >= 0:
		_see_what_was_bought()
	if _thing(from).is_empty() or kept.get("id", _thing(from)["id"]) != _thing(from)["id"]:
		# Nothing chosen yet, or it is no longer where it was.
		var all := _choosable()
		_choose(all[0] if all else {})
		slot = ""
	trying = nothing
	refresh()


func read_state() -> void:
	show_guns(state.fight["kit"]["guns"], spares(), state.shelf.get("rows", []), state.money)


func slot_name(which: String) -> String:
	return PLACES.get(which, "")


func refresh() -> void:
	if _buy == null:
		return
	# Buying or trying does not take the player back to the list.
	var held := get_viewport().gui_get_focus_owner() as Button if is_inside_tree() else null
	super()
	if held in [_buy, _range, _reset, _clean, _repair] and held.is_visible_in_tree() and not held.disabled:
		held.grab_focus.call_deferred()


func fill_slots() -> void:
	if from.is_empty():
		list.add_child(UiKit.wrapped("You have no gun, and there are none for sale here.", "Quiet"))
		# Something must have focus, or a controller cannot move.
		list.add_child(UiKit.button("Leave the bench", close))
		return
	var b := _bench(nothing)
	list.add_child(row(b["name"], _where(from) + ". Choose another", _gun_price(from), "slot:gun", true, nothing, open_slot.bind("gun")))
	for s: Dictionary in b["slots"]:
		var part: Dictionary = GearBook.part(s["part"]) if s["part"] != null else {}
		var small: String = PLACES[s["slot"]] + (". " + part["line"] if part else ". %d kinds fit" % _fitting(s["slot"]).size())
		list.add_child(row(part.get("name", "As made"), small, _price_words(s["part"]) if part else "", "slot:" + s["slot"], true, nothing, open_slot.bind(s["slot"])))


func fill_choices() -> void:
	if slot == "gun":
		_fill_guns()
		return
	var fits := _fitting(slot)
	var on := parts.filter(func(p: String) -> bool: return p in fits)
	if on:
		list.add_child(row("As made", "Leave this place without a part", "", "off", true, {"fit": "", "take_off": slot, "gun": {}}, func() -> void:
			_put(_bench({"fit": "", "take_off": slot, "gun": {}})["parts"])
			open_slot("")))
	var mine: Array = _owned_parts(from) + _spare_parts()
	var yours := fits.filter(func(id: String) -> bool: return id in mine)
	var others := fits.filter(func(id: String) -> bool: return not id in mine and not _goods(id).is_empty())
	if yours:
		list.add_child(UiKit.label("Yours", "Heading"))
	for id: String in yours:
		_choice(id, "", id in on)
	if others:
		list.add_child(UiKit.label("For sale", "Heading"))
	for id: String in others:
		_choice(id, "Sold out" if _sold_out(id) else how_many(_goods(id)).strip_edges().trim_prefix("(").trim_suffix(")"), id in on)
	if yours.is_empty() and others.is_empty():
		list.add_child(UiKit.wrapped("Nothing here goes in this place.", "Quiet"))
		if on.is_empty():
			list.add_child(UiKit.button("Back", func() -> void: open_slot("")))


func _fill_guns() -> void:
	var said := ""
	for gun: Dictionary in _choosable():
		var head: String = {"Carried": "With you", "Stored": "Stored here", "New": "For sale"}[gun["type"]]
		if head != said:
			list.add_child(UiKit.label(head, "Heading"))
			said = head
		var t := _thing(gun)
		var small := ""
		if gun["type"] == "New":
			small = str(t.get("line", "")).replace(" · ", ", ") + (". Sold out" if _sold_out(t["id"]) else how_many(t))
		else:
			var on: Array = _owned_parts(gun).map(func(p: String) -> String: return GearBook.part(p)["name"])
			small = ", ".join(on) if on else "No parts on it"
		list.add_child(row(_gun_name(t["id"]), small, _gun_price(gun), "gun:%s:%s" % [gun["type"], gun["value"]], true, {"fit": "", "take_off": "", "gun": gun}, func() -> void:
			_choose(gun)
			open_slot("")))
	# These are kept by their item and not by their place in the list.
	for s: Dictionary in _stored:
		if s.get("made") != null and not _is_part(s["id"]) and _gun_name(s["id"]) != "":
			list.add_child(UiKit.wrapped("%s. %s. Take it with you at the counter to work on it." % [_gun_name(s["id"]), made_by(s)], "Quiet"))


func preview() -> void:
	for b: Button in [_range, _buy, _reset, _clean, _repair]:
		b.visible = not from.is_empty()
	_bill.visible = not from.is_empty()
	if from.is_empty():
		lines.fill([])
		_heading.text = ""
		say([] as Array[String])
		return
	var other: bool = trying["gun"] != {} and trying["gun"] != from
	var gun: Dictionary = trying["gun"] if other else from
	# A part in focus is compared with the build as it stands, and the build with the gun as it was.
	var a := _bench(trying)
	if other:
		a = _sheet(gun, _owned_parts(gun), _owned_parts(gun))
	elif trying == nothing:
		a = _sheet(from, _owned_parts(from), parts)
	_heading.text = "What it changes" if a["lines"].any(func(l: Dictionary) -> bool: return l["better"] != null) else "What it does"
	lines.fill(a["lines"])
	var shown: Array[String] = []
	shown.assign(a["parts"])
	var t := _thing(gun)
	stage.show_gun(t["id"], shown, [] as Array[Color], GearStage.wear_shown(t.get("condition", 1.0)))
	_labels.places = a["slots"].map(func(s: Dictionary) -> Array:
		return [MARKS.get(s["slot"], "mount_" + s["slot"]), PLACES[s["slot"]], s["slot"] == slot])
	var said: Array[String] = ["%s armour. %d rounds, %.0f cm long." % [a["stops_at"], a["capacity"], a["length_mm"] / 10.0]]
	if gun["type"] == "New" and a.get("one_of_a_kind"):
		said.append("No two of these are alike, so yours will differ a little.")
	if made_by(t) != "":
		said.push_front(made_by(t) + ".")
	if a["why"] != "":
		said.push_front(a["why"])
	say(said)
	_show_bill()
	_show_care()


## How worn and dirty an owned gun is, in words.
static func state_of(t: Dictionary) -> String:
	var worn := roundi((1.0 - float(t.get("condition", 1.0))) * 100.0)
	var dirt := float(t.get("dirt", 0.0))
	var out := "Wear %d%%. Dirt %d%%." % [worn, roundi(dirt * 100.0)]
	return out + (" It sounds rough and may jam. Clean it." if dirt >= ROUGH else "")


## Cleaning is free. Taking the wear off costs what the server says.
func _show_care() -> void:
	var t := _thing(from)
	var owned: bool = from["type"] != "New"
	var price := int(t.get("repair", 0))
	_clean.visible = owned and float(t.get("dirt", 0.0)) >= 0.005
	_repair.visible = owned and price > 0
	if _repair.visible:
		_repair.text = "Repair for %s" % UiWords.number(price)
		_repair.disabled = money != null and float(money) < price


func _care(ask: Dictionary) -> void:
	asked.emit(ask.merged({"gun": {"type": from["type"], "value": from["value"]}}))


## What this build takes: `buy` is the counter's goods, `total` their price, `own` parts from the locker, `off` parts
## that come off and are kept, and `no` why it cannot be had now, or empty.
func bill() -> Dictionary:
	var out := {"buy": [], "own": [], "off": [], "total": 0, "no": ""}
	var had := _owned_parts(from)
	var spare := _spare_parts()
	var want := [_thing(from)["id"]] if from["type"] == "New" else []
	for p: String in parts:
		if p in spare and not p in had:
			out["own"].append(p)
		elif not p in had:
			want.append(p)
	out["off"] = had.filter(func(p: String) -> bool: return not p in parts)
	for id: String in want:
		var g := _goods(id)
		if g.is_empty():
			out["no"] = "This counter has no %s." % _name_of(id)
			continue
		out["buy"].append(g)
		out["total"] += int(g["price"])
		if _sold_out(id):
			out["no"] = "%s is sold out." % _name_of(id)
	if out["no"] == "" and money != null and float(money) < out["total"]:
		out["no"] = "You need %s more credits." % UiWords.number(out["total"] - float(money))
	return out


func _show_bill() -> void:
	var b := bill()
	var changed: bool = b["buy"] or b["own"] or b["off"]
	var said: Array[String] = []
	if b["buy"]:
		said.append("You pay for: %s." % ", ".join(b["buy"].map(func(g: Dictionary) -> String: return "%s %s" % [_name_of(g["id"]), UiWords.number(g["price"])])))
	if b["own"]:
		said.append("You have: %s." % ", ".join(b["own"].map(_name_of)))
	if b["off"]:
		said.append("Comes off and is kept: %s." % ", ".join(b["off"].map(_name_of)))
	if b["no"]:
		said.append(b["no"])
	if not changed:
		said.append(_said if _said else "Choose a place to change what is on it." if slot == "" else "Nothing is paid for until you say so.")
	# An owned gun says how it is, where it can be read without turning the page.
	if from["type"] != "New":
		said.push_front(state_of(_thing(from)))
	_bill.text = " ".join(said)
	_buy.text = "Put it together" if b["total"] == 0 else "%s for %s" % ["Buy it" if from["type"] == "New" else "Buy and fit", UiWords.number(b["total"])]
	_buy.visible = changed
	_buy.disabled = b["no"] != ""
	_reset.visible = parts.size() != _owned_parts(from).size() or b["off"].size() > 0


func _pay() -> void:
	var b := bill()
	if b["no"] or not (b["buy"] or b["own"] or b["off"]):
		return
	_paid = _like_this().size()
	_said = ""
	asked.emit({"type": "Build", "from": {"type": from["type"], "value": from["value"]}, "parts": parts.duplicate(), "at_most": b["total"]})


## Every gun of the player's that is just like the build.
func _like_this() -> Array:
	var id := str(kept.get("id", ""))
	return _choosable().filter(func(g: Dictionary) -> bool:
		var on := _owned_parts(g)
		return g["type"] != "New" and _thing(g)["id"] == id and on.size() == parts.size() and on.all(func(p: String) -> bool: return p in parts))


## Once a new gun is the player's, it is that one on the bench and not another from the counter.
func _see_what_was_bought() -> void:
	var now := _like_this()
	if now.size() <= _paid:
		return
	_paid = -1
	if from["type"] == "Carried":
		_said = "Done."
		return
	if from["type"] == "Stored": # the parts that went on it moved everything after them
		_choose(now.filter(func(g: Dictionary) -> bool: return g["type"] == "Stored")[-1])
		_said = "Done."
		return
	var carried := now.filter(func(g: Dictionary) -> bool: return g["type"] == "Carried")
	_choose(carried[-1] if carried else now[-1])
	var t := _thing(from)
	_said = "It is yours, and with you." if carried else "It is yours. You cannot carry another like it, so it is stored here."
	if carried and int(t.get("loaded", 0)) + int(t.get("spare", 0)) == 0:
		_said += " It has no rounds yet. The counter sells them."


func _try_it() -> void:
	var t := _thing(from)
	RangeScreen.trying = {"id": t["id"], "parts": parts.duplicate(), "seed": int(t.get("seed", 0)), "quality": quality_of(t)}
	go.emit("range")


func _choose(gun: Dictionary) -> void:
	from = gun
	kept = {}
	_put(_owned_parts(gun))


func _put(on: Array) -> void:
	parts = []
	parts.append_array(on)
	_paid = -1
	_said = ""
	kept = {"from": from, "id": _thing(from).get("id", ""), "parts": parts.duplicate()}


## Every gun that can go on the bench, the player's own first.
func _choosable() -> Array:
	var out := []
	for i in _guns.size():
		out.append({"type": "Carried", "value": i})
	for s: Dictionary in _stored:
		if s.get("made") == null and not _is_part(s["id"]) and _gun_name(s["id"]) != "":
			out.append({"type": "Stored", "value": s["index"]})
	for r: Dictionary in _for_sale:
		if r.get("kind") == "gun":
			out.append({"type": "New", "value": r["id"]})
	return out


## What the server says of a gun in the words of BuildFrom. {} when it is not there.
func _thing(gun: Dictionary) -> Dictionary:
	match gun.get("type"):
		"Carried":
			return _guns[gun["value"]] if gun["value"] < _guns.size() else {}
		"Stored":
			for s: Dictionary in _stored:
				if s["index"] == gun["value"]:
					return s
		"New":
			return _goods(gun["value"])
	return {}


func _owned_parts(gun: Dictionary) -> Array:
	return _thing(gun).get("parts", [])


## Loose parts in the locker.
func _spare_parts() -> Array:
	return _stored.filter(func(s: Dictionary) -> bool: return _is_part(s["id"])).map(func(s: Dictionary) -> String: return s["id"])


func _goods(id: String) -> Dictionary:
	for r: Dictionary in _for_sale:
		if r["id"] == id:
			return r
	return {}


func _sold_out(id: String) -> bool:
	var g := _goods(id)
	return g.get("left") != null and int(g["left"]) <= 0


func _is_part(id: String) -> bool:
	return not GearBook.part(id).is_empty()


func _gun_name(id: String) -> String:
	return GearBook.bench(id, [], 0, 500, "", "").get("name", "")


func _name_of(id: String) -> String:
	return GearBook.part(id)["name"] if _is_part(id) else _gun_name(id)


func _where(gun: Dictionary) -> String:
	return {"Carried": "The one with you", "Stored": "Yours, stored here", "New": "New from the counter"}[gun["type"]]


func _gun_price(gun: Dictionary) -> String:
	return UiWords.number(_thing(gun)["price"]) if gun["type"] == "New" else "Yours"


func _price_words(part: String) -> String:
	if part in _owned_parts(from) or part in _spare_parts():
		return "Yours"
	var g := _goods(part)
	return UiWords.number(g["price"]) if g else "Not sold here"


## The build with one more change.
func _bench(would: Dictionary) -> Dictionary:
	var t := _thing(from)
	return GearBook.bench(t["id"], PackedStringArray(parts), int(t.get("seed", 0)), quality_of(t), would["fit"], would["take_off"])


func _sheet(gun: Dictionary, had: Array, now: Array) -> Dictionary:
	var t := _thing(gun)
	return {"why": ""}.merged(GearBook.build(t["id"], PackedStringArray(had), PackedStringArray(now), int(t.get("seed", 0)), quality_of(t)), true)


func _fitting(where: String) -> Array:
	return Array(GearBook.parts_for(_thing(from)["id"])).filter(func(id: String) -> bool: return GearBook.part(id)["slot"] == where)


func _choice(id: String, more: String, on: bool) -> void:
	var p := GearBook.part(id)
	var small: String = p["line"] + (". On it now" if on else "") + (". " + more if more else "")
	var would := {"fit": id, "take_off": "", "gun": {}}
	list.add_child(row(p["name"], small, _price_words(id), "fit:" + id, true, nothing if on else would, func() -> void:
		var a := _bench(would)
		if a["why"] == "":
			_put(a["parts"])
			open_slot("")))
