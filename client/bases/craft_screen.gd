class_name CraftScreen
extends UiScreen
## The workbench: what can be made, what it takes, and what better material does for it.
## With a server it asks for `craft` itself and passes `asked` on. Without one, as in tests, whoever opens it does.
##
## craft: {bench: 1 to 3 or 0, place, money, stock: {good: {kg, quality}}, known: {design: 0 to 100},
##         trust: {maker: 0 to 5}, orders: [{id, name, left, minutes, quality}]}
## asked: {type: "Make" or "BuyPlan", design}, {type: "Refine", process, batches}, {type: "Collect" or "StopOrder", order}

signal asked(request: Dictionary)

const GROUPS: Array[String] = ["Guns", "Gun parts", "Blades", "Grenades", "Tools", "Suits", "Armour", "Ship parts", "Materials"]
const NEEDS_LINE := "Better material makes a better thing. It never adds damage."

var craft: Dictionary = {}:
	set(v):
		craft = v
		if is_node_ready():
			refresh()
var group := "Guns"
var only_known := false
var only_now := false
var chosen := ""
var desk: MakeDesk
var answer := ""  ## Why the last request failed.

var _sub: Label
var _money: Label
var _groups: VBoxContainer
var _rows: VBoxContainer
var _detail: VBoxContainer
var _queue: VBoxContainer
var _do: Button


func build() -> void:
	var v := UiKit.vbox(22)
	body.add_child(v)
	var top := UiKit.hbox()
	v.add_child(top)
	var titles := UiKit.vbox(0)
	titles.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	titles.add_child(UiKit.label("Make things", "Title"))
	_sub = UiKit.label("")
	titles.add_child(_sub)
	top.add_child(titles)
	_money = UiKit.label("")
	_money.size_flags_vertical = Control.SIZE_SHRINK_END
	top.add_child(_money)
	var columns := UiKit.hbox(42)
	columns.size_flags_vertical = Control.SIZE_EXPAND_FILL
	v.add_child(columns)
	_groups = UiKit.vbox(0)
	_rows = UiKit.vbox(0)
	_detail = UiKit.vbox(8)
	_queue = UiKit.vbox(6)
	for c: Array in [[_groups, 200.0], [_rows, 560.0]]:
		var s := UiKit.scroll(c[0])
		s.size_flags_stretch_ratio = c[1]
		columns.add_child(s)
	var right := UiKit.vbox(12)
	right.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	right.size_flags_stretch_ratio = 500.0
	columns.add_child(right)
	right.add_child(UiKit.scroll(_detail))
	_do = UiKit.button("", _press)
	_do.set_meta("key", "do")
	right.add_child(_do)
	right.add_child(_queue)
	hint("", "Choose", "Enter")
	hint("menu", "Back")
	hints.add_child(UiKit.space())
	hints.add_child(UiKit.label(NEEDS_LINE))
	if link != null:
		desk = MakeDesk.join(self, ["Bench"], func() -> void: craft = Making.craft(state))
		desk.answered.connect(func(why: String) -> void:
			answer = why
			refresh())
		asked.connect(func(r: Dictionary) -> void:
			answer = ""
			desk.ask(Making.ask_for(r, 0)))
	refresh()


func first_ask() -> void:
	desk.look()


## What the list shows: designs in this group, or ways to refine material.
func listed() -> Array[String]:
	var from: Dictionary = BaseBook.all().processes if group == "Materials" else BaseBook.all().designs
	var out: Array[String] = []
	for key: String in from:
		if group != "Materials" and from[key].group != group:
			continue
		if only_known and _known(key) < 100.0:
			continue
		if only_now and why_not(key) != "":
			continue
		out.append(key)
	out.sort_custom(func(a: String, b: String) -> bool:
		var x: bool = _known(a) >= 100.0
		if x != (_known(b) >= 100.0):
			return x
		return [from[a].get("maker") if from[a].get("maker") else "", from[a].name, a] < [from[b].get("maker") if from[b].get("maker") else "", from[b].name, b])
	return out


func _spec(key: String) -> Dictionary:
	var book := BaseBook.all()
	return book.processes.get(key, book.designs.get(key, {}))


func _is_process(key: String) -> bool:
	return BaseBook.all().processes.has(key)


func _known(key: String) -> float:
	return 100.0 if _is_process(key) else float(craft.get("known", {}).get(key, 0))


## Why it cannot be made now, in words, or "".
func why_not(key: String) -> String:
	var s := _spec(key)
	if _known(key) < 100.0:
		return "You don't have the plan yet."
	if craft.get("bench", 0) == 0:
		return "This bench has no power."
	if s.bench > craft.get("bench", 0):
		return "It needs a level %d bench." % s.bench
	for t: Array in s.takes:
		var short: float = t[1] - craft.get("stock", {}).get(t[0], {}).get("kg", 0)
		if short > 0:
			return "You are %s of %s short." % [BaseBook.kilos(short), BaseBook.good(t[0]).to_lower()]
	if s.get("licence", 0) > craft.get("money", 0):
		return "You can't pay the maker's fee."
	return ""


func refresh() -> void:
	var focus := get_viewport().gui_get_focus_owner() if is_inside_tree() else null
	var held := str(focus.get_meta("key", "")) if focus and is_ancestor_of(focus) else ""
	var list := listed()
	if chosen not in list:
		chosen = list[0] if not list.is_empty() else ""
	var bench: int = craft.get("bench", 0)
	_sub.text = "%s, %s" % [craft.get("place", "Workbench"), "level %d bench" % bench if bench > 0 else "no power at the bench"]
	_money.text = "You have %s credits" % UiWords.number(float(craft.get("money", 0)))
	_fill_groups()
	_fill_rows(list)
	_fill_detail()
	_fill_queue()
	for n: Node in find_children("*", "Button", true, false):
		if held != "" and str(n.get_meta("key", "")) == held:
			(n as Button).grab_focus()
			break


func _fill_groups() -> void:
	UiKit.clear(_groups)
	for g in GROUPS:
		var b := UiFillButton.make(UiKit.label(g, "Strong" if g == group else "Body"), func() -> void:
			group = g
			refresh(), "group:" + g)
		b.toggle_mode = true
		b.button_pressed = g == group
		_groups.add_child(b)
	var gap := Control.new()
	gap.custom_minimum_size.y = 20
	_groups.add_child(gap)
	if desk != null:
		var to := "stores" if str(state.making.get("bench", {}).get("bench", "")).begins_with("works.") else "base_stores"
		_groups.add_child(UiFillButton.make(UiKit.label("Stores"), func() -> void: go.emit(to), "go:stores"))
	_groups.add_child(UiKit.label("Show me", "Row"))
	for s: Array in [["Only plans I have", only_known, func() -> void: only_known = not only_known], ["Only what I can make now", only_now, func() -> void: only_now = not only_now]]:
		var words := UiKit.wrapped(("On:  " if s[1] else "Off:  ") + s[0], "Strong" if s[1] else "Body")
		_groups.add_child(UiFillButton.make(words, func() -> void:
			s[2].call()
			refresh(), "switch:" + s[0]))


func _fill_rows(list: Array[String]) -> void:
	UiKit.clear(_rows)
	if list.is_empty():
		_rows.add_child(UiKit.wrapped("Nothing here matches. Take things apart to learn how they are made, or buy a plan from a maker who trusts you.", "Quiet"))
	for key in list:
		var s := _spec(key)
		var h := UiKit.hbox(0)
		var words := UiKit.vbox(2)
		words.size_flags_horizontal = Control.SIZE_EXPAND_FILL
		words.add_child(UiKit.wrapped(s.name, "Row"))
		var why := why_not(key)
		var line: String = s.maker if s.get("maker") else ("Fits any maker's gun" if group == "Gun parts" else "%s of %s at a time" % [BaseBook.kilos(s.gives[1]), BaseBook.good(s.gives[0]).to_lower()] if group == "Materials" else "")
		if line != "":
			words.add_child(UiKit.wrapped(line, "Quiet"))
		h.add_child(words)
		var known := _known(key)
		var at := UiKit.label("Ready to make" if why == "" else ("Plan %d%% learned" % known if known > 0.0 and known < 100.0 else "No plan" if known <= 0.0 else "Not yet"), "Body", "good" if why == "" else "quiet")
		at.size_flags_vertical = Control.SIZE_SHRINK_BEGIN
		h.add_child(at)
		var b := UiFillButton.make(h, func() -> void:
			_choose(key)
			if not _do.disabled:
				_do.grab_focus(), key)
		b.focus_entered.connect(func() -> void: _choose(key))
		b.toggle_mode = true
		b.button_pressed = key == chosen
		if known < 100.0:
			words.modulate.a = 0.7
		_rows.add_child(b)


func _choose(key: String) -> void:
	if key != chosen:
		chosen = key
		answer = ""
		_fill_detail()
	for r in _rows.get_children():
		if r is UiFillButton:
			r.set_pressed_no_signal(r.get_meta("key") == key)


func _fill_detail() -> void:
	UiKit.clear(_detail)
	_do.visible = chosen != ""
	if chosen == "":
		return
	var s := _spec(chosen)
	var stock: Dictionary = craft.get("stock", {})
	var bench := maxi(craft.get("bench", 0), int(s.bench))
	var time: float = s.minutes[bench - 1] if s.minutes is Array else s.minutes
	_detail.add_child(UiKit.wrapped(s.name, "Heading"))
	var facts := "Takes %s. " % BaseBook.minutes(time)
	if s.has("weight_g"):
		facts += "Weighs %s. A shop asks %s credits." % [("%s kg" % String.num(s.weight_g / 1000.0, 1)) if s.weight_g >= 1000 else "%d g" % s.weight_g, UiWords.number(s.price)]
	_detail.add_child(UiKit.wrapped(facts))
	var head := UiKit.hbox(0)
	head.add_child(UiKit.label("What it takes", "Heading"))
	head.add_child(UiKit.space())
	head.add_child(UiKit.label("You have", "Quiet"))
	_detail.add_child(head)
	for t: Array in s.takes:
		var have: Dictionary = stock.get(t[0], {})
		var kg: float = have.get("kg", 0)
		var words := "%s, %s" % [BaseBook.kilos(kg), BaseBook.quality_word(have.quality).to_lower()] if kg > 0 else "None"
		_detail.add_child(UiKit.fact("%s, %s" % [BaseBook.good(t[0]), BaseBook.kilos(t[1])], words, "" if kg >= t[1] else "attention"))
	if s.get("licence", 0) > 0 and _known(chosen) >= 100.0:
		_detail.add_child(UiKit.fact("%s's fee" % s.maker if s.get("maker") else "Maker's fee", "%s credits" % UiWords.number(s.licence)))
	if not _is_process(chosen):
		_changes(s, BaseBook.mix(s.takes, stock))
	_foot(s)


## Bars against the shop's own, which is the white mark.
func _changes(s: Dictionary, quality: float) -> void:
	var h := UiKit.hbox(10)
	h.add_child(UiKit.label("What it changes", "Heading"))
	var q := UiKit.label("White mark is the shop's", "Quiet")
	q.size_flags_vertical = Control.SIZE_SHRINK_END
	h.add_child(q)
	_detail.add_child(h)
	if s.group == "Ship parts":
		_detail.add_child(UiKit.fact("Grade", BaseBook.grade(quality), "good" if quality >= 500.0 else ""))
		return
	var p := BaseBook.performance(quality)
	var rows: Array = {"Guns": ["Accuracy", "Reach", "Stays cool", "Stays clean"], "Armour": ["Wears for"], "Suits": ["Wears for"], "Tools": ["Works at"]}.get(s.group, [])
	if rows.is_empty():
		_detail.add_child(UiKit.wrapped("Nothing. It works the same whoever makes it.", "Quiet"))
	for r: String in rows:
		var line := UiKit.hbox(16)
		var name := UiKit.label(r)
		name.custom_minimum_size.x = 110 * float(UiSettings.shared().get_value("text_scale"))
		line.add_child(name)
		var bar := UiBar.make(160.0, true)
		bar.size_flags_horizontal = Control.SIZE_EXPAND_FILL
		bar.value = clampf(0.5 + (p - 1.0) * 4.0, 0.0, 1.0)
		bar.mark = 0.5
		line.add_child(bar)
		var by := roundi((p - 1.0) * 100.0)
		var word := UiKit.label("Same" if by == 0 else ("Up %d%%" if by > 0 else "Down %d%%") % absi(by), "Strong", "" if by == 0 else ("good" if by > 0 else "danger"))
		word.custom_minimum_size.x = 80
		word.horizontal_alignment = HORIZONTAL_ALIGNMENT_RIGHT
		line.add_child(word)
		_detail.add_child(line)


func _foot(s: Dictionary) -> void:
	var why := why_not(chosen)
	_do.disabled = why != ""
	_do.text = "Make it"
	if _is_process(chosen):
		_do.text = "Refine one batch"
	elif _known(chosen) < 100.0:
		var trust: int = craft.get("trust", {}).get(s.maker, 0) if s.get("maker") else 5
		_do.text = "Buy the plan, %s credits" % UiWords.number(s.plan_price)
		_do.disabled = trust < s.trust or s.plan_price > craft.get("money", 0)
		why = "Taking one apart teaches you %d%%." % s.teaches
		if trust < s.trust:
			why = "%s will sell you the plan at trust %d. You have %d. %s" % [s.maker, s.trust, trust, why]
	if answer != "":
		why = answer
	if why != "":
		var l := UiKit.wrapped(why)
		l.add_theme_color_override("font_color", UiStyle.attention())
		_detail.add_child(l)


func _press() -> void:
	if chosen == "" or _do.disabled:
		return
	if _is_process(chosen):
		asked.emit({"type": "Refine", "process": chosen, "batches": 1})
	else:
		asked.emit({"type": "Make" if _known(chosen) >= 100.0 else "BuyPlan", "design": chosen})


func _fill_queue() -> void:
	UiKit.clear(_queue)
	var orders: Array = craft.get("orders", [])
	if orders.is_empty():
		return
	_queue.add_child(UiKit.label("On the bench", "Heading"))
	for o: Dictionary in orders:
		var h := UiKit.hbox(14)
		h.add_child(UiKit.label(o.name, "Strong"))
		var bar := UiBar.make(80.0, true)
		bar.size_flags_horizontal = Control.SIZE_EXPAND_FILL
		bar.value = 1.0 - float(o.left) / maxf(o.minutes, 1.0)
		h.add_child(bar)
		var done: bool = o.left <= 0
		if not done:
			h.add_child(UiKit.label("%s left" % BaseBook.minutes(o.left)))
		var b := UiKit.button("Pick it up" if done else "Stop", func() -> void: asked.emit({"type": "Collect" if done else "StopOrder", "order": o.id}))
		b.set_meta("key", "order:%s" % o.id)
		h.add_child(b)
		_queue.add_child(h)


func back() -> bool:
	if _do.has_focus():
		for r in _rows.get_children():
			if r.get_meta("key", "") == chosen:
				(r as Control).grab_focus()
				return true
	return false
