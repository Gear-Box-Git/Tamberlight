class_name BaseScreen
extends UiScreen
## Your base: how it is running, what stands where, and placing something new.
## With a server it asks for `base` itself and passes `asked` on. Without one, as in tests, whoever opens it does.
##
## base: {name, place, plots: [Vector2i], modules: [{id, key, cell, turn, level, running, on, health, building}],
##        power: {made, used, wanted, charge, battery} in watts and watt hours, stock: {good: {kg, quality}}, aboard: the same for
##        what you carry, held, room, things, racks, rent_days, queue: [{id, left, minutes}], news: [sentence], may_build,
##        depths: {Vector2i: metres down to the ground}}
## asked: {type: "Place", module, cell, turn}, {type: "Upgrade" or "TakeDown" or "CancelBuild", id}, {type: "Switch", id, on}, {type: "PayRent", days}

signal asked(request: Dictionary)

const ORDER: Array[String] = ["tent", "living", "wind_tower", "sun_field", "generator", "water_works", "greenhouse", "drill", "store", "workshop", "rover_bay", "landing_pad", "watch_mast", "gun_post", "shield"]

const IN_THE_WAY := "Something is in the way there. Move your ship or the crates first."
const MOST_CRATES := 32 ## the server takes no more at once
const FULL := "What is stored here would not all fit without it. Take some out first."

var base: Dictionary = {}:
	set(v):
		base = v
		if is_node_ready():
			refresh()
var page := "running"  ## "running", "build" or "module"
var plan: BasePlan
var picked := ""  ## The kind of module being looked at on the build page.
var desk: MakeDesk
var _plots_asked := 0
var _last := ""  # what was asked for last
var sure := false  ## Taking a module down is asked twice.

var _title: Label
var _sub: Label
var _tabs: HBoxContainer
var _side: VBoxContainer
var _foot: VBoxContainer
var _say: Label


func build() -> void:
	var v := UiKit.vbox(18)
	body.add_child(v)
	var top := UiKit.hbox()
	v.add_child(top)
	var titles := UiKit.vbox(0)
	titles.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	_title = UiKit.label("", "Title")
	_sub = UiKit.label("")
	titles.add_child(_title)
	titles.add_child(_sub)
	top.add_child(titles)
	_tabs = UiKit.hbox(12)
	_tabs.size_flags_vertical = Control.SIZE_SHRINK_END
	top.add_child(_tabs)
	var columns := UiKit.hbox(42)
	columns.size_flags_vertical = Control.SIZE_EXPAND_FILL
	v.add_child(columns)
	plan = BasePlan.new()
	plan.size_flags_stretch_ratio = 640.0
	plan.moved.connect(func(_c: Vector2i) -> void: _judge())
	plan.pressed.connect(_on_plan)
	plan.focus_entered.connect(plan.queue_redraw)
	plan.focus_exited.connect(plan.queue_redraw)
	columns.add_child(plan)
	var right := UiKit.vbox(12)
	right.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	right.size_flags_stretch_ratio = 600.0
	columns.add_child(right)
	_side = UiKit.vbox(8)
	right.add_child(UiKit.scroll(_side))
	_say = UiKit.wrapped("")
	right.add_child(_say)
	_foot = UiKit.vbox(8)
	# With large text the costs are longer than the side is tall, so they scroll too and leave the list half of it.
	var foot := UiKit.scroll(_foot)
	foot.size_flags_vertical = Control.SIZE_FILL
	right.add_child(foot)
	var fit := func() -> void: foot.custom_minimum_size.y = minf(_foot.get_combined_minimum_size().y, right.size.y * 0.5)
	_foot.minimum_size_changed.connect(fit)
	right.resized.connect(fit)
	show_hints([["Enter", "A", "Choose or place"], ["R", "Y", "Turn it"], ["Esc", "B", "Back"]])
	hints.add_child(UiKit.space())
	hints.add_child(UiKit.label("Drones build while you are away"))
	if controls != null:
		controls.device_changed.connect(_on_device)
	if link != null:
		desk = MakeDesk.join(self, ["Base"], _take)
		desk.answered.connect(func(why: String) -> void:
			if why == "" and _last == "Place":
				open("running") # where the drones' work shows
				for b: Node in _tabs.get_children(): # and one press from the next
					if b.get_meta("key") == "tab:build":
						b.grab_focus()
			elif why != "":
				if why == UiWords.REFUSALS["NotAllowed"] and base.get("owed", false):
					why = "The rent is owed. Pay it first."
				_tell(why if why != UiWords.REFUSALS["NoSpace"] else FULL if _last == "TakeDown" else IN_THE_WAY, "attention"))
		asked.connect(func(r: Dictionary) -> void:
			_last = r.type
			desk.ask(Making.ask_for(r, base.id)))
	refresh()


func first_ask() -> void:
	desk.look()


func _take() -> void:
	base = Making.base(state)
	if base.get("plots", []).size() != _plots_asked:
		if _plots_asked == 0:
			first_focus.call_deferred() # the first time there is anything to see
		_plots_asked = base.plots.size()
		link.request({"type": "Make", "value": "Ground"})


func first_focus() -> void:
	# On bare ground there is nothing on the plan to choose, only something to do.
	if not base.is_empty() and base.modules.is_empty() and plan.placing == "":
		for c: Node in _foot.get_children():
			if c is Button and not c.disabled:
				c.grab_focus()
				return
	plan.grab_focus()


func _unhandled_input(e: InputEvent) -> void:
	if plan.placing != "" and ((e is InputEventKey and e.pressed and not e.echo and e.physical_keycode == KEY_R) or (e is InputEventJoypadButton and e.pressed and e.button_index == JOY_BUTTON_Y)):
		turn()
		get_viewport().set_input_as_handled()


func turn() -> void:
	plan.turn = (plan.turn + 1) % 4
	_judge()


## Back leaves placing first, then the module, then the screen.
func back() -> bool:
	if plan.placing != "":
		plan.placing = ""
	elif page != "running":
		page = "running"
		plan.chosen = -1
	else:
		return false
	refresh()
	return true


func open(what: String) -> void:
	page = what
	plan.placing = ""
	plan.chosen = -1
	sure = false
	refresh()


func refresh() -> void:
	if base.is_empty():
		return
	var focus := get_viewport().gui_get_focus_owner() if is_inside_tree() else null
	var held := str(focus.get_meta("key", "")) if focus and is_ancestor_of(focus) else ""
	var lost := focus != null and is_ancestor_of(focus) and focus != plan
	_title.text = base.name
	_sub.text = base.get("place", "")
	plan.show_base(base)
	UiKit.clear(_tabs)
	for t: Array in [["running", "How it runs"], ["build", "Build"]]:
		var b := UiKit.button(t[1], func() -> void: open(t[0]))
		b.toggle_mode = true
		b.button_pressed = page == t[0]
		b.disabled = t[0] == "build" and not base.get("may_build", false)
		b.set_meta("key", "tab:" + t[0])
		_tabs.add_child(b)
	UiKit.clear(_side)
	UiKit.clear(_foot)
	_say.text = ""
	if page == "module" and _module(plan.chosen).is_empty():
		page = "running"
	match page:
		"running": _running()
		"build": _build_page()
		"module": _module_page(_module(plan.chosen))
	_judge()
	if lost:
		for n: Node in find_children("*", "Button", true, false):
			if held != "" and str(n.get_meta("key", "")) == held and not (n as Button).disabled:
				(n as Button).grab_focus()
				return
		first_focus()


func _module(id: int) -> Dictionary:
	for m: Dictionary in base.get("modules", []):
		if m.id == id:
			return m
	return {}


func _on_plan(cell: Vector2i) -> void:
	if plan.placing != "":
		if plan.why == "":
			asked.emit({"type": "Place", "module": plan.placing, "cell": cell, "turn": plan.turn})
		return
	var m := plan.module_at(cell)
	plan.chosen = m.get("id", -1)
	page = "running" if m.is_empty() else "module"
	sure = false
	refresh()


## The line about placing names a key.
func _on_device(_d: String) -> void:
	_judge()


## Says whether the module in hand would stand here.
func _judge() -> void:
	if plan.placing == "":
		return
	plan.why = BaseBook.why_not(base, plan.placing, plan.at, plan.turn)
	if plan.why == "" and plan.placing == "wind_tower" and not base.get("air", true):
		plan.why = "There is no air here to turn it."
	if plan.why == "":
		plan.why = _short(BaseBook.all().modules[plan.placing].levels[0].cost)
	_tell("It fits here. Press %s to send the drones." % {"keys": "Enter", "pad": "A", "stick": "Button 1"}[controls.device if controls else "keys"] if plan.why == "" else plan.why, "good" if plan.why == "" else "attention")
	plan.queue_redraw()


func _tell(text: String, tone: String) -> void:
	_say.text = text
	_say.add_theme_color_override("font_color", UiStyle.tone(tone))


## Goods you carry and goods in the base both count.
func _have(good: String) -> float:
	return base.get("stock", {}).get(good, {}).get("kg", 0) + base.get("aboard", {}).get(good, {}).get("kg", 0)


func _short(cost: Array) -> String:
	for c: Array in cost:
		if _have(c[0]) < c[1]:
			return "You are %s of %s short." % [BaseBook.kilos(c[1] - _have(c[0])), BaseBook.good(c[0]).to_lower()]
	return ""


static func _watts(w: float) -> String:
	return "%s kW" % String.num(w / 1000.0, 1)


## Crates of the player's near here can go to the drones at once, without a trip to the stores.
func _unload() -> void:
	var room: float = base.get("yard_room", 0)
	var items: Array = []
	var kg := 0.0
	for c: Dictionary in base.get("crates", []):
		if kg + c["kg"] <= room and items.size() < MOST_CRATES:
			items.append(c["item"])
			kg += c["kg"]
	if items.is_empty():
		return
	_button("Have the drones unload %s, %s" % [UiWords.crates(items.size()), BaseBook.kilos(kg)], {"type": "Bring", "items": items})


## Bare ground says what to do with it.
func _bare() -> void:
	_side.add_child(UiKit.label("Nothing stands here yet", "Heading"))
	var tent: Dictionary = BaseBook.all().modules["tent"].levels[0]
	_side.add_child(UiKit.wrapped("Start with a tent. It takes the drones %s, and gives you a bed and a dry place for goods." % BaseBook.minutes(tent.minutes)))
	_costs(_side, tent.cost)
	_side.add_child(UiKit.wrapped("After that, power: a wind tower where there is air, or a sun field."))
	var short := _short(tent.cost)
	if short != "":
		_tell(short if base.get("crates", []).is_empty() else "Unload your crates first.", "attention")
	if base.get("may_build", false):
		var b := UiKit.button("Put up a tent", func() -> void: pick("tent"))
		b.set_meta("key", "tent")
		b.disabled = short != ""
		_foot.add_child(b)


func _running() -> void:
	_running_parts()
	if not base.get("may_build", false):
		_tell("Only builders can build here.", "quiet")


func _running_parts() -> void:
	for n: String in base.get("news", []):
		var l := UiKit.wrapped(n, "Strong")
		l.add_theme_color_override("font_color", UiStyle.attention())
		_side.add_child(l)
	_unload()
	if base.modules.is_empty():
		_bare()
		_links()
		return
	var p: Dictionary = base.power
	_side.add_child(UiKit.label("Power", "Heading"))
	var spare: float = p.made - p.used
	_side.add_child(UiKit.fact("Made now", _watts(p.made)))
	_side.add_child(UiKit.fact("Used now", _watts(p.used)))
	if p.wanted > p.used:
		_side.add_child(UiKit.fact("With everything working", _watts(p.wanted), "attention" if p.wanted > p.made else ""))
	if p.battery > 0:
		_side.add_child(_level("Battery", p.charge / float(p.battery), "%d%%, %s" % [roundi(100.0 * p.charge / p.battery), "filling" if spare > 0 and p.charge < p.battery else "draining" if spare < 0 else "steady"]))
	_side.add_child(UiKit.label("Stores", "Heading"))
	_side.add_child(_level("Loose goods", base.held / maxf(base.room, 1.0), "%s of %s" % [BaseBook.kilos(base.held), BaseBook.kilos(base.room)]))
	var outside: float = 0.0
	for g: String in base.get("aboard", {}):
		outside += base.aboard[g].kg
	if outside > 0:
		_side.add_child(UiKit.fact("Waiting outside for the drones", BaseBook.kilos(outside)))
	_side.add_child(_level("Crates and gear", base.things / maxf(base.racks, 1.0), "%d of %d" % [base.things, base.racks]))
	var goods: Array = base.stock.keys()
	goods.sort_custom(func(a: String, b: String) -> bool: return base.stock[a].kg > base.stock[b].kg)
	for g: String in goods.slice(0, 5):
		_side.add_child(UiKit.fact(BaseBook.good(g), "%s, %s" % [BaseBook.kilos(base.stock[g].kg), BaseBook.quality_word(base.stock[g].quality).to_lower()]))
	var queue: Array = base.get("queue", [])
	if not queue.is_empty():
		_side.add_child(UiKit.label("Drones at work", "Heading"))
		for q: Dictionary in queue:
			var m := _module(q.id)
			if not m.is_empty():
				_side.add_child(_level(BaseBook.all().modules[m.key].name, 1.0 - q.left / maxf(q.minutes, 1.0), "%s left" % BaseBook.minutes(q.left)))
	var days: int = base.rent_days
	_foot.add_child(UiKit.fact("Rent is paid for", "1 day" if days == 1 else "%d days" % days, "attention" if days < 4 else ""))
	var cost: int = 7 * int(BaseBook.all().base.rent) * base.plots.size()
	var pay := UiKit.button("Pay 7 more days, %s credits" % UiWords.number(cost), func() -> void: asked.emit({"type": "PayRent", "days": 7}))
	pay.disabled = days + 7 > BaseBook.all().base.days_ahead
	pay.set_meta("key", "rent")
	_foot.add_child(pay)
	if pay.disabled:
		_foot.add_child(UiKit.wrapped("Rent can be paid %d days ahead at most." % BaseBook.all().base.days_ahead, "Quiet"))
	_links()


func _links() -> void:
	if desk != null:
		var row := UiKit.hbox(8)
		_foot.add_child(row)
		for to: Array in [["Stores", "base_stores"], ["Make things", "bench"], ["Your bases", "bases"]]:
			var b := UiKit.button(to[0], func() -> void: go.emit(to[1]))
			b.set_meta("key", "go:" + to[1])
			b.size_flags_horizontal = Control.SIZE_EXPAND_FILL
			row.add_child(b)


func _level(name: String, share: float, words: String) -> Control:
	var v := UiKit.vbox(6)
	var h := UiKit.hbox(16)
	h.add_child(UiKit.label(name))
	h.add_child(UiKit.space())
	h.add_child(UiKit.label(words, "Strong"))
	v.add_child(h)
	var b := UiBar.make(100.0, true)
	b.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	b.value = share
	v.add_child(b)
	return v


func _build_page() -> void:
	if picked == "":
		picked = ORDER[0]
	for key in ORDER:
		var s: Dictionary = BaseBook.all().modules[key]
		if s.get("later", false):
			continue # of no use in the game yet
		var h := UiKit.hbox(12)
		var words := UiKit.vbox(2)
		words.size_flags_horizontal = Control.SIZE_EXPAND_FILL
		words.add_child(UiKit.label(s.name, "Row"))
		words.add_child(UiKit.wrapped(s.line, "Quiet"))
		h.add_child(words)
		var short := _short(s.levels[0].cost)
		var ready := UiKit.label(BaseBook.minutes(s.levels[0].minutes) if short == "" else "Need goods", "Body", "good" if short == "" else "quiet")
		h.add_child(ready)
		var b := UiFillButton.make(h, func() -> void: pick(key), "kind:" + key)
		b.toggle_mode = true
		b.button_pressed = key == plan.placing
		b.focus_entered.connect(func() -> void:
			if picked != key:
				picked = key
				_cost_of(key))
		_side.add_child(b)
	_cost_of(picked)


## Takes a kind of module in hand, ready to place.
func pick(key: String) -> void:
	page = "build"
	picked = key
	plan.placing = key
	plan.chosen = -1
	refresh()
	plan.grab_focus()


func _cost_of(key: String) -> void:
	UiKit.clear(_foot)
	var s: Dictionary = BaseBook.all().modules[key]
	_unload()
	_foot.add_child(UiKit.label(s.name, "Heading"))
	_does(_foot, s.levels[0].does, [])
	_costs(_foot, s.levels[0].cost)


func _costs(to: Container, cost: Array) -> void:
	for c: Array in cost:
		var have := _have(c[0])
		to.add_child(UiKit.fact("%s, %s" % [BaseBook.good(c[0]), BaseBook.kilos(c[1])], "You have %s" % BaseBook.kilos(have) if have > 0 else "You have none", "" if have >= c[1] else "attention"))


## What a level does, with the level before it in each row when that changes.
func _does(to: Container, rows: Array, before: Array) -> void:
	for r: Array in rows:
		var old := ""
		for o: Array in before:
			if o[0] == r[0] and o[1] != r[1]:
				old = "%s, now " % o[1]
		if before.is_empty() or old != "" or not before.any(func(o: Array) -> bool: return o[0] == r[0]):
			var words: String = r[1] if old == "" else "%s to %s" % [old.trim_suffix(", now "), r[1]]
			to.add_child(UiKit.fact(r[0], words))


func _module_page(m: Dictionary) -> void:
	var s: Dictionary = BaseBook.all().modules[m.key]
	var levels: Array = s.levels
	_side.add_child(UiKit.label("%s, level %d of %d" % [s.name, m.level, levels.size()] if m.level > 0 else "%s, being built" % s.name, "Heading"))
	_side.add_child(UiKit.wrapped(s.line))
	var state_word := "Working" if m.running else ("Switched off" if not m.get("on", true) else "Not working")
	if m.level > 0:
		_side.add_child(UiKit.fact("Now", state_word, "good" if m.running else "attention"))
		_side.add_child(_level("Condition", m.health, "%d%%" % roundi(m.health * 100.0)))
		_does(_side, levels[m.level - 1].does, [])
	var may: bool = base.get("may_build", false)
	if not may:
		_tell("You can look, but only builders can change things here.", "quiet")
		return
	if m.get("building", false):
		_button("Stop building it", {"type": "CancelBuild", "id": m.id})
		return
	if m.level > 0 and m.level < levels.size():
		var next: Dictionary = levels[m.level]
		_side.add_child(UiKit.label("Level %d would give" % (m.level + 1), "Heading"))
		_does(_side, next.does, levels[m.level - 1].does)
		_costs(_side, next.cost)
		var short := _short(next.cost)
		_button("Upgrade it, %s" % BaseBook.minutes(next.minutes), {"type": "Upgrade", "id": m.id}).disabled = short != ""
		if short != "":
			_tell(short, "attention")
	if m.level > 0:
		var on: bool = m.get("on", true)
		_button("Switch it off" if on else "Switch it on", {"type": "Switch", "id": m.id, "on": not on})
		var down := UiKit.button("Really take it down? You get %d%% back" % BaseBook.all().base.returns if sure else "Take it down", func() -> void:
			if sure:
				asked.emit({"type": "TakeDown", "id": m.id})
			sure = not sure
			refresh())
		down.set_meta("key", "down")
		var keep := BaseBook.why_keep(base, m.id)
		down.disabled = keep != ""
		if keep != "":
			_side.add_child(UiKit.wrapped(keep, "Quiet"))
		_foot.add_child(down)


func _button(words: String, request: Dictionary) -> Button:
	var b := UiKit.button(words, func() -> void: asked.emit(request))
	b.set_meta("key", request.type)
	_foot.add_child(b)
	return b
