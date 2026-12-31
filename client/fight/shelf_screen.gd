class_name ShelfScreen
extends UiScreen
## A gun locker, a wardrobe or a counter: what it sells, what is stored, and what the player has on.
## The server holds the prices and the stock; this lists them and asks.

const KINDS := [["", "Everything"], ["gun", "Guns"], ["part", "Gun parts"], ["ammo", "Rounds"], ["thrown", "Thrown things"], ["blade", "Blades"],
	["armour", "Armour"], ["care", "Medical"]]
const PIECES := {"helmet": "Helmets", "chest": "Chest", "arms": "Arms", "legs": "Legs", "boots": "Boots", "pack": "Packs", "pressure": "Pressure suits", "skin": "Skin suits"}

var kind := ""
var _money: Label
var _tabs: HFlowContainer
var _rows: VBoxContainer
var _side: VBoxContainer


func build() -> void:
	var v := UiKit.vbox(20)
	body.add_child(v)
	var top := UiKit.hbox()
	v.add_child(top)
	top.add_child(UiKit.label(FightWords.SHELVES.get(state.shelf.get("point", ""), ["", "Locker"])[1], "Title"))
	top.add_child(UiKit.space())
	_money = UiKit.label("")
	top.add_child(_money)
	var columns := UiKit.hbox(42)
	columns.size_flags_vertical = Control.SIZE_EXPAND_FILL
	v.add_child(columns)
	var left := UiKit.vbox(12)
	left.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	left.size_flags_stretch_ratio = 1.6
	columns.add_child(left)
	_tabs = HFlowContainer.new()
	left.add_child(_tabs)
	_rows = UiKit.vbox(0)
	left.add_child(UiKit.scroll(_rows))
	_side = UiKit.vbox(8)
	columns.add_child(UiKit.scroll(_side))
	hint("", "Buy or move", "Enter")
	hint("menu", "Back")
	state.changed.connect(_on_changed)
	refresh()


func _on_changed(part: String) -> void:
	if part in ["shelf", "fight", "money"]:
		refresh()


func refresh() -> void:
	var focus := get_viewport().gui_get_focus_owner() if is_inside_tree() else null
	var key := str(focus.get_meta("key", "")) if focus != null and is_ancestor_of(focus) else ""
	_money.text = "You have %s credits" % UiWords.number(float(state.money)) if state.money != null else ""
	var rows: Array = state.shelf.get("rows", [])
	_fill_tabs(rows)
	UiKit.clear(_rows)
	for r: Dictionary in rows:
		if kind == "" or _group(r) == kind:
			_rows.add_child(_row(r))
	if rows.is_empty():
		_rows.add_child(UiKit.wrapped("There is nothing for sale here.", "Quiet"))
		_rows.add_child(UiKit.button("Back", func() -> void: closed.emit()))
	_fill_side()
	if key != "":
		for b: Button in find_children("*", "Button", true, false):
			if str(b.get_meta("key", "")) == key and not b.disabled:
				b.grab_focus()
				return
		first_focus.call_deferred()


## Armour has its own shelf by the part of the body, because there is a lot of it.
func _group(r: Dictionary) -> String:
	return "armour:" + r["id"].get_slice("_", 2) if r["kind"] == "armour" else r["kind"]


func _fill_tabs(rows: Array) -> void:
	UiKit.clear(_tabs)
	var here := {}
	for r: Dictionary in rows:
		here[_group(r)] = true
	var all := []
	for k: Array in KINDS:
		if k[0] == "" or here.has(k[0]):
			all.append(k)
	for p: String in PIECES:
		if here.has("armour:" + p):
			all.append(["armour:" + p, PIECES[p]])
	if all.size() < 3:
		return
	for k: Array in all:
		var b := UiKit.button(k[1], func() -> void:
			kind = k[0]
			refresh(), "RowButton")
		b.set_meta("key", "tab:" + k[0])
		b.toggle_mode = true
		b.button_pressed = k[0] == kind
		_tabs.add_child(b)


func _row(r: Dictionary) -> Control:
	var h := UiKit.hbox(12)
	var words := UiKit.vbox(2)
	words.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	words.add_child(UiKit.label(r["name"], "Row"))
	words.add_child(UiKit.wrapped(str(r["line"]).replace(" · ", ", ")))
	h.add_child(words)
	var short: bool = state.money != null and float(state.money) < r["price"]
	h.add_child(UiKit.label(UiWords.number(r["price"]), "Row", "attention" if short else ""))
	return UiFillButton.make(h, func() -> void:
		_ask({"type": "Buy", "id": r["id"], "count": 1}), "buy:" + r["id"])


func _fill_side() -> void:
	UiKit.clear(_side)
	var kit: Dictionary = state.fight.get("kit", {})
	if kit.is_empty():
		return
	_side.add_child(UiKit.label("On you", "Heading"))
	_side.add_child(UiKit.fact("Weight", "%.1f of %.0f kg" % [kit["weight_kg"], kit["limit_kg"]], "attention" if kit["weight_kg"] > kit["limit_kg"] else ""))
	for i in kit["guns"].size():
		var g: Dictionary = kit["guns"][i]
		_side.add_child(_mine(g["name"], "%d of %d rounds, %d more. Put away" % [g["loaded"], g["capacity"], g["spare"]], "store:%d" % i,
			func() -> void: _ask({"type": "Store", "gun": i})))
	for p: Dictionary in kit["worn"]:
		var worst: float = p["sides"].min()
		_side.add_child(UiKit.fact(p["name"], UiWords.percent(worst), "danger" if worst < 0.35 else ""))
	if kit["blade"] != null:
		_side.add_child(UiKit.fact("Blade", FightWords.thing(kit["blade"])))
	for t: Array in kit["thrown"]:
		_side.add_child(UiKit.fact(FightWords.thing(t[0]), str(t[1])))
	_side.add_child(UiKit.fact("Dressings", str(kit["dressings"])))
	if kit["supplies"] > 0:
		_side.add_child(UiKit.fact("Medical supplies", str(kit["supplies"])))
	_side.add_child(UiKit.label("Stored here", "Heading"))
	var stored: Array = state.shelf.get("stored", [])
	if stored.is_empty():
		_side.add_child(UiKit.wrapped("Nothing yet. What you cannot carry or wear is kept here.", "Quiet"))
	for i in stored.size():
		var id: String = stored[i]
		var part := _part_for(id)
		if part >= 0:
			_side.add_child(_mine(FightWords.thing(id), "Fit to %s" % kit["guns"][part]["name"], "fit:%d" % i,
				func() -> void: _ask({"type": "FitPart", "gun": part, "part": id})))
		else:
			_side.add_child(_mine(FightWords.thing(id), "Take it", "take:%d" % i, func() -> void: _ask({"type": "Take", "stored": i})))


## The gun a stored part would go on: the one in hand, or else the first. -1 if it is no part.
func _part_for(id: String) -> int:
	if not id.get_slice("_", 0) in GunModel.PLACES:
		return -1
	var kit: Dictionary = state.fight["kit"]
	if kit["guns"].is_empty():
		return -1
	return kit["in_hand"] if kit["in_hand"] != null else 0


func _mine(name: String, line: String, key: String, pressed: Callable) -> Control:
	var words := UiKit.vbox(2)
	words.add_child(UiKit.label(name, "Row"))
	words.add_child(UiKit.label(line))
	return UiFillButton.make(words, pressed, key)


func _ask(action: Dictionary) -> void:
	var where := {"target": state.shelf["target"], "point": state.shelf["point"]}
	if action["type"] == "Buy":
		action.merge(where)
	link.request({"type": "Fight", "value": action})
	# The answer to this carries the new lists.
	link.request({"type": "Fight", "value": {"type": "Browse"}.merged(where)})
