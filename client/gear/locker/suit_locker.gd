## The suit locker: what you have on down the left, you in the middle, and what it all adds up to on the right.
## Looking at a piece shows it on the figure and in the numbers. Nothing changes until you press it.
class_name SuitLockerScreen
extends GearScreen

const SLOTS := [["helmet", "Helmet"], ["chest", "Chest"], ["arms", "Arms"], ["legs", "Legs"], ["boots", "Boots and gloves"], ["pack", "Pack"],
	["pressure", "Pressure suit"], ["skin", "Skin suit"]]

const PLACES := ["Main colour", "Second colour", "Trim"]
## Paint that yards, farms and rescue crews really use. The first is the maker's own.
const COLOURS := [["As made", null], ["White", [224, 222, 214]], ["Pale grey", [150, 154, 154]], ["Slate", [74, 82, 86]], ["Black", [26, 27, 28]],
	["Sand", [186, 160, 116]], ["Brown", [92, 62, 42]], ["Rust", [150, 70, 36]], ["Orange", [206, 98, 30]], ["Yellow", [214, 164, 38]], ["Olive", [86, 90, 58]],
	["Green", [38, 88, 62]], ["Teal", [44, 112, 116]], ["Blue", [44, 74, 124]], ["Plum", [92, 46, 78]], ["Red", [150, 34, 28]]]

## Which of the four people is wearing it.
var person := "body_m"
var paint := {"colours": [null, null, null], "number": null} ## main, second and trim, and the number, as the server sends them
var _worn: Array = [] ## {id, sides, name}
var _stored: Array = [] ## {index, id, sides}
var _for_sale: Array = [] ## {id, name, price}
var _carried := 0.0
var _told := false ## the kit has been said, so an empty list means there is none
var _paints: VBoxContainer
var _number: LineEdit


func arrange(v: VBoxContainer) -> void:
	home = "Suit and armour"
	nothing = {"put_on": null, "take_off": ""}
	# The title and the purse head the two columns of words, so that the figure has the whole height.
	v.remove_child(top)
	top.queue_free()
	_title.get_parent().remove_child(_title)
	_purse.get_parent().remove_child(_purse)
	var columns := UiKit.hbox(24)
	columns.size_flags_vertical = Control.SIZE_EXPAND_FILL
	v.add_child(columns)
	var left := UiKit.vbox(10)
	left.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	left.size_flags_stretch_ratio = 1.15
	columns.add_child(left)
	_title.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	left.add_child(_title)
	left.add_child(UiKit.scroll(list))
	stage.room = "lockers"
	stage.size_flags_stretch_ratio = 1.35
	columns.add_child(stage)
	var right := UiKit.vbox(12)
	right.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	columns.add_child(right)
	_purse.horizontal_alignment = HORIZONTAL_ALIGNMENT_RIGHT
	_purse.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	right.add_child(_purse)
	if controls != null:
		controls.device_changed.connect(_on_device)
	right.add_child(UiKit.label("All together", "Heading"))
	var all := UiKit.vbox(12)
	all.add_child(lines)
	all.add_child(note)
	_paints = UiKit.vbox(6)
	all.add_child(_paints)
	var clear := MarginContainer.new()
	clear.add_theme_constant_override("margin_right", 16)
	clear.add_child(all)
	right.add_child(UiKit.scroll(clear))
	_fill_paints()


## A controller's accept brings up keys on the screen, so only a keyboard is told to press Enter.
func _number_words() -> String:
	if controls != null and controls.device != "keys":
		return "None. Up to 3 figures"
	return "None. Type up to 3 figures, then Enter"


func _on_device(_d: String) -> void:
	if is_instance_valid(_number):
		_number.placeholder_text = _number_words()


func fill_slots() -> void:
	if _told and _worn.is_empty() and _stored.is_empty() and _for_sale.is_empty():
		list.add_child(UiKit.wrapped("You have no armour. The wardrobe in the lodgings over Corrin's hall sells some."))
	for s: Array in SLOTS:
		list.add_child(_slot_row(s[0], s[1]))


## `worn` lists `{id, sides, name}`, `stored` `{index, id, sides}`, `for_sale` `{id, name, price}`.
## `carried_kg` is everything carried but the armour.
func show_kit(worn: Array, stored: Array, for_sale: Array, carried_kg: float, purse: Variant = null) -> void:
	_worn = worn
	_stored = stored.filter(func(s: Dictionary) -> bool: return not GearBook.piece(s["id"], s.get("sides")).is_empty())
	_for_sale = for_sale
	_carried = carried_kg
	_told = true
	money = purse
	trying = nothing
	refresh()


func read_state() -> void:
	var kit: Dictionary = state.fight["kit"]
	person = state.fight.get("person", person)
	if paint != kit["paint"]:
		paint = kit["paint"].duplicate(true)
		_fill_paints()
	var plates := 0.0
	for p: Dictionary in kit["worn"]:
		plates += GearBook.piece(p["id"], p["sides"])["weight_kg"]
	var sale: Array = state.shelf.get("rows", []).filter(func(r: Dictionary) -> bool: return r["kind"] == "armour")
	show_kit(kit["worn"], spares(), sale, maxf(0.0, kit["weight_kg"] - plates), state.money)


## Three rows of colours. Looking at one shows it on the figure, as with a piece.
func _fill_paints() -> void:
	var focus := get_viewport().gui_get_focus_owner() if is_inside_tree() else null
	var key := str(focus.get_meta("key", "")) if focus != null and _paints.is_ancestor_of(focus) else ""
	UiKit.clear(_paints)
	_paints.add_child(UiKit.label("Paint", "Heading"))
	for i in PLACES.size():
		_paints.add_child(UiKit.label(PLACES[i]))
		var row := HFlowContainer.new()
		row.add_theme_constant_override("h_separation", 6)
		row.add_theme_constant_override("v_separation", 6)
		_paints.add_child(row)
		for c: Array in COLOURS:
			var would := paint.duplicate(true)
			would["colours"][i] = c[1]
			var s := PaintSwatch.make(c[0], c[1], paint["colours"][i] == c[1])
			s.set_meta("key", "paint:%d:%s" % [i, c[0]])
			s.focus_entered.connect(func() -> void:
				trying = {"put_on": null, "take_off": "", "paint": would}
				preview())
			s.mouse_entered.connect(s.grab_focus)
			s.pressed.connect(func() -> void: asked.emit({"type": "Paint", "paint": would}))
			row.add_child(s)
			if key == s.get_meta("key"):
				s.grab_focus.call_deferred()
	_paints.add_child(UiKit.label("Number"))
	var edit := LineEdit.new()
	edit.max_length = 3
	_number = edit
	edit.placeholder_text = _number_words()
	edit.text = "" if paint["number"] == null else str(paint["number"])
	edit.set_meta("key", "number")
	var with := func() -> Dictionary: return {"colours": paint["colours"], "number": int(edit.text) if edit.text != "" else null}
	edit.text_changed.connect(func(typed: String) -> void:
		var figures := ""
		for c in typed:
			if c in "0123456789":
				figures += c
		if figures != typed:
			edit.text = figures
			edit.caret_column = figures.length()
		trying = {"put_on": null, "take_off": "", "paint": with.call()}
		preview())
	edit.text_submitted.connect(func(_t: String) -> void: asked.emit({"type": "Paint", "paint": with.call()}))
	_paints.add_child(edit)
	if key == "number":
		edit.grab_focus.call_deferred()


func slot_name(which: String) -> String:
	for s: Array in SLOTS:
		if s[0] == which:
			return s[1]
	return ""


func _wearing(which: String) -> Dictionary:
	for p: Dictionary in _worn:
		if p["id"].get_slice("_", 2) == which:
			return p
	return {}


func _slot_row(which: String, name: String) -> Control:
	var p := _wearing(which)
	var about: Dictionary = GearBook.piece(p["id"], p.get("sides")) if p else {}
	var small := name
	if about:
		small = "%s, %s" % [name, _made(p, about)]
		if p.get("sides") != null and GearStage.condition(p) < 0.995:
			small += ", %s left" % UiWords.percent(GearStage.condition(p))
	return row(about.get("name", "Nothing"), small, "", "slot:" + which, true, nothing, func() -> void: open_slot(which))


func fill_choices() -> void:
	var p := _wearing(slot)
	list.add_child(UiKit.label("On you", "Heading"))
	if p:
		_choice(p, "Take it off", "", "off", true, {"put_on": null, "take_off": slot}, {"type": "TakeOff", "slot": slot})
	else:
		list.add_child(UiKit.wrapped("Nothing", "Quiet"))
	list.add_child(UiKit.label("In the locker", "Heading"))
	var any := false
	for s: Dictionary in _stored:
		if s["id"].get_slice("_", 2) == slot:
			any = true
			_choice(s, "Put it on", "", "take:%d" % s["index"], true, {"put_on": s, "take_off": ""}, take(s, s["index"]))
	if not any:
		list.add_child(UiKit.wrapped("No spare. What you take off is kept here.", "Quiet"))
	var here := _for_sale.filter(func(r: Dictionary) -> bool: return r["id"].get_slice("_", 2) == slot)
	if here.is_empty():
		return
	list.add_child(UiKit.label("For sale", "Heading"))
	for r: Dictionary in here:
		var no := cannot_buy(r)
		_choice(r, (no if no else "Buy it and put it on") + how_many(r), UiWords.number(r["price"]), "buy:" + r["id"], no == "", {"put_on": {"id": r["id"]}, "take_off": ""}, {"type": "Buy", "id": r["id"], "count": 1})


func _choice(p: Dictionary, does: String, price: String, key: String, can: bool, would: Dictionary, action: Dictionary) -> void:
	var about := GearBook.piece(p["id"], p.get("sides"))
	if about.is_empty():
		return
	var small := _made(p, about)
	small = small[0].to_upper() + small.substr(1)
	if about["gun"] > 0:
		small += ", stops %s of a bullet and %s of a rock" % [UiWords.percent(about["gun"]), UiWords.percent(about["rock"])]
	if absf(about["turn"]) >= 0.005:
		small += ", turning %s" % GearLines.words("g", about["turn"], true)
	if p.get("sides") != null and GearStage.condition(p) < 0.995:
		small += ", %s left" % UiWords.percent(GearStage.condition(p))
	# A choice that would be refused can still be looked at, and says why.
	list.add_child(row(about["name"], small + ". " + does, price, key, can, would, func() -> void:
		if can and _answer(would)["why"] == "":
			asked.emit(action)))


func _answer(would: Dictionary) -> Dictionary:
	return GearBook.suit(_worn, would["put_on"], would["take_off"], _carried)


func preview() -> void:
	var a := _answer(trying)
	lines.fill(a["lines"], {"Weight": a["limit_kg"]})
	var p: Dictionary = trying.get("paint", paint)
	stage.show_person(person, a["worn"], GearLook.paint_from(p), GearLook.number_from(p))
	var said: Array[String] = []
	if a["why"] != "":
		said.append(a["why"])
	elif a["off"].size() > 1 or (trying["put_on"] != null and a["off"].any(func(id: String) -> bool: return id.get_slice("_", 2) != slot)):
		var names: Array = a["off"].filter(func(id: String) -> bool: return id.get_slice("_", 2) != slot).map(func(id: String) -> String: return GearBook.piece(id, null)["name"])
		said.append("%s will come off with it." % UiWords.list(names))
	if not a["can_walk"]:
		said.append("A powered suit barely moves until every piece is on.")
	say(said)


## "medium, by Ostrell Heavy, 7.2 kg". The two soft suits come in one weight only.
func _made(p: Dictionary, about: Dictionary) -> String:
	var by := "by %s, %.1f kg" % [about["maker"], about["weight_kg"]]
	if made_by(p) != "":
		by += ", " + made_by(p).to_lower().replace(p["made"]["by"].to_lower(), p["made"]["by"])
	return by if about["slot"] in ["pressure", "skin"] else "%s, %s" % [p["id"].get_slice("_", 1), by]
