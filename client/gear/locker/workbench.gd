## The workbench: the gun across the top with a line to every place a part can go, the parts bottom left, and
## what the one in focus changes bottom right. The numbers are the ones the gun will have.
class_name WorkbenchScreen
extends GearScreen

const PLACES := {"sight": "Sight", "muzzle": "Muzzle", "barrel": "Barrel", "shroud": "Front end", "frontgrip": "Front grip", "light": "Light or laser",
	"stock": "Stock", "magazine": "Magazine", "handle": "Handle"}
## The marker on the gun for each place.
const MARKS := {"frontgrip": "mount_front_grip"}

var chosen := 0 ## which of the guns is on the bench
var _guns: Array = [] ## {id, name, parts, seed, condition, paint}
var _stored: Array = [] ## {index, id}
var _for_sale: Array = [] ## {id, name, price}
var _tabs: HBoxContainer
var _labels: GunLabels
var _heading: Label
var _range: Button


func arrange(v: VBoxContainer) -> void:
	home = "Workbench"
	nothing = {"fit": "", "take_off": ""}
	_tabs = UiKit.hbox(12)
	v.add_child(_tabs)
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
	var top := UiKit.hbox()
	top.add_child(_heading)
	top.add_child(UiKit.space())
	_range = UiKit.button("Try it at the range", func() -> void:
		# As it would be with the part in focus, bought or not.
		RangeScreen.trying = {"id": _gun()["id"], "parts": _bench(trying)["parts"], "seed": _gun().get("seed", 0), "quality": quality_of(_gun())}
		go.emit("range"))
	_range.set_meta("key", "range")
	top.add_child(_range)
	right.add_child(top)
	var both := UiKit.vbox(8)
	both.add_child(lines)
	both.add_child(note)
	var clear := MarginContainer.new()
	clear.add_theme_constant_override("margin_right", 16)
	clear.add_child(both)
	right.add_child(UiKit.scroll(clear))


## `guns` lists `{id, parts, seed, condition}` as carried, `stored` `{index, id}` and `for_sale` `{id, name, price}`.
func show_guns(guns: Array, stored: Array, for_sale: Array, purse: Variant = null) -> void:
	var was: String = _gun()["id"] if chosen < _guns.size() else ""
	_guns = guns
	_stored = stored.filter(func(s: Dictionary) -> bool: return not GearBook.part(s["id"]).is_empty())
	_for_sale = for_sale.filter(func(r: Dictionary) -> bool: return not GearBook.part(r["id"]).is_empty())
	money = purse
	chosen = clampi(chosen, 0, maxi(0, guns.size() - 1))
	trying = nothing
	if guns.is_empty() or not guns[chosen]["id"] == was:
		slot = ""
	refresh()


func read_state() -> void:
	show_guns(state.fight["kit"]["guns"], spares(), state.shelf.get("rows", []), state.money)


func slot_name(which: String) -> String:
	return PLACES.get(which, "")


func refresh() -> void:
	if _tabs == null:
		return
	UiKit.clear(_tabs)
	if _guns.size() > 1:
		for i in _guns.size():
			var b := UiKit.button(GearBook.bench(_guns[i]["id"], [], 0, 500, "", "").get("name", ""), func() -> void:
				chosen = i
				open_slot(""), "RowButton")
			b.toggle_mode = true
			b.button_pressed = i == chosen
			_tabs.add_child(b)
	super()


func fill_slots() -> void:
	if _guns.is_empty():
		list.add_child(UiKit.wrapped("You are not carrying a gun. Take one from the rack first.", "Quiet"))
		# Something must have focus, or a controller cannot move.
		list.add_child(UiKit.button("Leave the bench", close))
		return
	for s: Dictionary in _bench(nothing)["slots"]:
		var part: Dictionary = GearBook.part(s["part"]) if s["part"] != null else {}
		var small: String = PLACES[s["slot"]] + (". " + part["line"] if part else ". %d kinds fit" % _fitting(s["slot"]).size())
		list.add_child(row(part.get("name", "As made"), small, "", "slot:" + s["slot"], true, nothing, func() -> void: open_slot(s["slot"])))


func fill_choices() -> void:
	var fits := _fitting(slot)
	var fitted: Variant = null
	for s: Dictionary in _bench(nothing)["slots"]:
		if s["slot"] == slot:
			fitted = s["part"]
	if fitted != null:
		list.add_child(UiKit.label("Fitted", "Heading"))
		_choice(fitted, "Take it off", "", "off", true, {"fit": "", "take_off": slot}, {"type": "RemovePart", "gun": chosen, "part": fitted})
	list.add_child(UiKit.label("In the locker", "Heading"))
	var seen := {}
	for s: Dictionary in _stored:
		if s["id"] in fits:
			seen[s["id"]] = seen.get(s["id"], 0) + 1
	for id: String in seen:
		_choice(id, "Fit it" + (" (you have %d)" % seen[id] if seen[id] > 1 else ""), "", "fit:" + id, true, {"fit": id, "take_off": ""}, {"type": "FitPart", "gun": chosen, "part": id})
	if seen.is_empty():
		list.add_child(UiKit.wrapped("No part of yours goes here.", "Quiet"))
	var here := _for_sale.filter(func(r: Dictionary) -> bool: return r["id"] in fits)
	if here.is_empty():
		return
	list.add_child(UiKit.label("For sale", "Heading"))
	for r: Dictionary in here:
		var no := cannot_buy(r)
		_choice(r["id"], (no if no else "Buy it") + how_many(r), UiWords.number(r["price"]), "buy:" + r["id"], no == "", {"fit": r["id"], "take_off": ""}, {"type": "Buy", "id": r["id"], "count": 1})


func preview() -> void:
	_range.visible = not _guns.is_empty()
	if _guns.is_empty():
		lines.fill([])
		_heading.text = ""
		say([] as Array[String])
		return
	var a := _bench(trying)
	_heading.text = "What it does" if trying == nothing else "What it changes"
	lines.fill(a["lines"])
	var parts: Array[String] = []
	parts.assign(a["parts"])
	stage.show_gun(_gun()["id"], parts, [] as Array[Color], GearStage.wear_shown(_gun().get("condition", 1.0)))
	_labels.places = a["slots"].map(func(s: Dictionary) -> Array:
		return [MARKS.get(s["slot"], "mount_" + s["slot"]), PLACES[s["slot"]], s["slot"] == slot])
	var said: Array[String] = ["%s armour. %d rounds, %.0f cm long." % [a["stops_at"], a["capacity"], a["length_mm"] / 10.0]]
	if made_by(_gun()) != "":
		said.push_front(made_by(_gun()) + ".")
	if a["why"] != "":
		said.push_front(a["why"])
	say(said)


func _gun() -> Dictionary:
	return _guns[chosen]


func _bench(would: Dictionary) -> Dictionary:
	return GearBook.bench(_gun()["id"], PackedStringArray(_gun()["parts"]), int(_gun().get("seed", 0)), quality_of(_gun()), would["fit"], would["take_off"])


func _fitting(where: String) -> Array:
	return Array(GearBook.parts_for(_gun()["id"])).filter(func(id: String) -> bool: return GearBook.part(id)["slot"] == where)


func _choice(id: String, does: String, price: String, key: String, can: bool, would: Dictionary, action: Dictionary) -> void:
	var p := GearBook.part(id)
	list.add_child(row(p["name"], "%s. %s" % [p["line"], does], price, key, can, would, func() -> void:
		if can and _bench(would)["why"] == "":
			asked.emit(action)))
