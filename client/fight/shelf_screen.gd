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
var _bench: Button
var _verb := "" # what Enter does here, for the hint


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
	var right := UiKit.vbox(12)
	right.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	columns.add_child(right)
	_bench = UiKit.button("Build or change a gun", func() -> void:
		WorkbenchScreen.start_with({})
		go.emit("workbench"))
	_bench.set_meta("key", "workbench")
	right.add_child(_bench)
	if UiLookScreen.WORKS.has(state.shelf.get("point", "")):
		var change := UiKit.button("Change your face or body, %s" % UiWords.credits(int(UiLookScreen.prices().get(state.shelf["point"], 0))), func() -> void:
			state.take({"counter": {"target": state.shelf["target"], "point": state.shelf["point"]}})
			go.emit("restyle"))
		change.set_meta("key", "restyle")
		right.add_child(change)
	right.add_child(UiKit.scroll(_side))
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
		var gap := Control.new()
		gap.custom_minimum_size.y = 16
		_rows.add_child(gap)
		_rows.add_child(UiKit.button("Back", func() -> void: closed.emit()))
	_fill_side()
	_show_verb(not rows.is_empty())
	if key != "":
		for b: Button in find_children("*", "Button", true, false):
			if str(b.get_meta("key", "")) == key and not b.disabled:
				b.grab_focus()
				return
		first_focus.call_deferred()


## Enter buys from the list and moves things at the side, so the hint says only what there is to do.
func _show_verb(buys: bool) -> void:
	var moves := not _side.find_children("*", "Button", true, false).is_empty()
	var verb := "Buy or move" if buys and moves else "Buy" if buys else "Move" if moves else "Choose"
	if verb == _verb:
		return
	_verb = verb
	UiKit.clear(hints)
	show_hints([["Enter", "A", verb], ["Esc", "B", "Back"]])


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
	words.add_child(UiKit.wrapped(r["name"], "Row"))
	words.add_child(UiKit.wrapped(str(r["line"]).replace(" · ", ", ")))
	h.add_child(words)
	var short: bool = state.money != null and float(state.money) < r["price"]
	if r["left"] != null:
		words.add_child(UiKit.label("Sold out" if r["left"] == 0 else "%d left" % r["left"], "Quiet", "attention" if r["left"] == 0 else ""))
	h.add_child(UiKit.label(UiWords.number(r["price"]), "Row", "attention" if short else ""))
	var buy := UiFillButton.make(h, func() -> void:
		_ask({"type": "Buy", "id": r["id"], "count": 1}), "buy:" + r["id"])
	if r["kind"] != "gun":
		return buy
	buy.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	var both := UiKit.hbox(8)
	both.add_child(buy)
	var fit := UiKit.button("Customise", func() -> void:
		WorkbenchScreen.start_with({"type": "New", "value": r["id"]})
		go.emit("workbench"), "RowButton")
	fit.set_meta("key", "customise:" + r["id"])
	both.add_child(fit)
	var test := UiKit.button("Try it", func() -> void:
		RangeScreen.trying = {"id": r["id"], "parts": [], "seed": 0}
		go.emit("range"), "RowButton")
	test.set_meta("key", "try:" + r["id"])
	both.add_child(test)
	return both


func _fill_side() -> void:
	UiKit.clear(_side)
	var kit: Dictionary = state.fight.get("kit", {})
	# Medicine counters have no bench.
	var sells_guns: bool = state.shelf.get("rows", []).any(func(r: Dictionary) -> bool: return r["kind"] == "gun")
	_bench.visible = not kit.is_empty() and (kit["guns"].size() > 0 or sells_guns) and state.shelf.get("point") != "term_clinic"
	if kit.is_empty():
		return
	_side.add_child(UiKit.label("On you", "Heading"))
	_side.add_child(UiKit.fact("Weight", "%.1f of %.0f kg" % [kit["weight_kg"], kit["limit_kg"]], "attention" if kit["weight_kg"] > kit["limit_kg"] else ""))
	if kit["weight_kg"] > kit["limit_kg"]:
		_side.add_child(UiKit.wrapped("Over the limit. The more you carry, the slower you run.", "Quiet"))
	for i in kit["guns"].size():
		var g: Dictionary = kit["guns"][i]
		_side.add_child(_mine(g["name"], "%d of %d rounds, %d more. Put away" % [g["loaded"], g["capacity"], g["spare"]], "store:%d" % i,
			func() -> void: _ask({"type": "Store", "gun": i})))
	if not kit["worn"].is_empty():
		_side.add_child(UiKit.label("Wearing", "Heading"))
	for p: Dictionary in kit["worn"]:
		var worst: float = p["sides"].min()
		_side.add_child(UiKit.fact(p["name"], "%s left" % UiWords.percent(worst), "danger" if worst < 0.35 else ""))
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
		var id: String = stored[i]["id"]
		# Parts go on at the bench, and suits have a locker of their own, but nothing stored is hidden here.
		if not GearBook.part(id).is_empty():
			_side.add_child(UiKit.fact(GearBook.part(id)["name"], "Gun part"))
		elif stored[i]["sides"] != null:
			_side.add_child(UiKit.fact(FightWords.thing(id), UiWords.percent(GearStage.condition(stored[i]))))
		else:
			var by := GearScreen.made_by(stored[i])
			_side.add_child(_mine(FightWords.thing(id), by + ". Take it" if by else "Take it", "take:%d" % i, func() -> void: _ask(GearScreen.take(stored[i], i))))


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
