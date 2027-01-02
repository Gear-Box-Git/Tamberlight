class_name UiJobsScreen
extends UiScreen
## The job board. The server owns the offers; this only filters, sorts and asks.

const GROUPS: Array[String] = ["Carry things", "Cut and fix", "Look after people", "Scan and hide", "Ship guns", "Fight on foot", "Fly and land"]
const DANGER := {"Low": 0, "Medium": 1, "High": 2}
const WAIT_S := 8.0
## Where there are shops and workshops: PORTS in crates/tl-server/src/deals.rs, by the name of the place.
const PORTS: Array[String] = ["Corrin Ring", "Vantry"]

var group := ""
var only_mine := false
var by_players := true
var off_record := false
var sort_by := "pay" ## "title", "pay" or "danger"
var sort_down := true
var chosen: Variant = null ## offer id
var waiting: Variant = null
var answer := "" ## why the last request failed

var _sub: Label
var _money: Label
var _law: Label
var _groups: VBoxContainer
var _head: HBoxContainer
var _rows: VBoxContainer
var _detail: VBoxContainer
var _detail_scroll: ScrollContainer
var _foot: VBoxContainer
var _take: Button
var _waited := 0.0
var _asking := false ## while the request is being handed over
var _mouse_press := false


func build() -> void:
	var v := UiKit.vbox(26)
	body.add_child(v)
	var top := UiKit.hbox()
	v.add_child(top)
	var titles := UiKit.vbox(0)
	titles.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	titles.add_child(UiKit.label("Find work", "Title"))
	_sub = UiKit.label("")
	titles.add_child(_sub)
	top.add_child(titles)
	var facts := UiKit.vbox(2)
	facts.size_flags_vertical = Control.SIZE_SHRINK_END
	_money = UiKit.label("")
	_law = UiKit.label("")
	for l: Label in [_money, _law]:
		l.horizontal_alignment = HORIZONTAL_ALIGNMENT_RIGHT
		facts.add_child(l)
	top.add_child(facts)

	var columns := UiKit.hbox(42)
	columns.size_flags_vertical = Control.SIZE_EXPAND_FILL
	v.add_child(columns)
	_groups = UiKit.vbox(0)
	var middle := UiKit.vbox(0)
	middle.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	middle.size_flags_stretch_ratio = 675.0
	_rows = UiKit.vbox(0)
	_head = UiKit.hbox(0)
	if float(UiSettings.shared().get_value("text_scale")) < 1.35:
		var side := UiKit.scroll(_groups)
		side.size_flags_stretch_ratio = 202.0
		columns.add_child(side)
		middle.add_child(_head)
		middle.add_child(UiKit.line())
		middle.add_child(UiKit.scroll(_rows))
	else:
		# Large text: groups move above the list and scroll with it.
		var stack := UiKit.vbox(18)
		stack.add_child(_groups)
		stack.add_child(_head)
		stack.add_child(_rows)
		middle.add_child(UiKit.scroll(stack))
	columns.add_child(middle)
	var right := UiKit.vbox(12)
	right.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	right.size_flags_stretch_ratio = 383.0
	columns.add_child(right)
	_detail = UiKit.vbox(8)
	_detail_scroll = UiKit.scroll(_detail)
	_detail_scroll.size_flags_vertical = Control.SIZE_FILL
	right.add_child(_detail_scroll)
	right.resized.connect(_fit)
	_detail.minimum_size_changed.connect(_fit)
	_foot = UiKit.vbox(8)
	right.add_child(_foot)

	show_hints([["Enter", "A", "Choose"], ["Esc", "B", "Back"]])
	hints.add_child(UiKit.space())
	hints.add_child(UiKit.label("New jobs arrive as places run short"))
	if not state.changed.is_connected(_on_changed):
		state.changed.connect(_on_changed)
		state.notice.connect(_on_notice)
		UiSettings.shared().changed.connect(_on_setting)
	refresh()


func first_focus() -> void:
	if not is_inside_tree():
		return
	for r in _rows.get_children():
		if r is UiFillButton and str(r.get_meta("key")) == str(chosen):
			r.grab_focus()
			return
	super()


func _on_setting(key: String) -> void:
	if key in ["text_scale", "colours"]:
		UiKit.clear(body)
		UiKit.clear(hints)
		build()
		first_focus.call_deferred()


func _on_changed(part: String) -> void:
	if part == "jobs":
		if waiting != null and (_held(waiting) or _offer(waiting).is_empty()):
			waiting = null
			answer = ""
		refresh()
	elif part == "deals" or part == "making":
		refresh()
	elif part == "money":
		_header()


func _on_notice(text: String, _tone: String) -> void:
	# The server's "no" reaches us in words, and so does a request that could not be sent at all.
	# Anything else said meanwhile, such as a knock to the hull, is no answer.
	if waiting != null and (_asking or UiWords.is_refusal(text)):
		waiting = null
		answer = text
		_show_foot()


func _process(dt: float) -> void:
	if waiting != null:
		_waited += dt
		if _waited > WAIT_S:
			waiting = null
			answer = "No answer yet. You can try again."
			_show_foot()


func _offer(id: Variant) -> Dictionary:
	for o in state.offers:
		if o.get("id") == id:
			return o
	return {}


func _held(id: Variant) -> bool:
	return state.jobs.any(func(j: Dictionary) -> bool: return j.get("offer", j.get("id")) == id)


## Offers after the "Show me" switches, before the group is applied.
func shown() -> Array:
	return state.offers.filter(func(o: Dictionary) -> bool:
		return (not only_mine or o.get("can_take", true)) \
			and (by_players or not o.get("by_player", false)) \
			and (off_record or not o.get("off_record", false)))


func listed() -> Array:
	var out := shown().filter(func(o: Dictionary) -> bool: return group == "" or o.get("group", "") == group)
	out.sort_custom(func(a: Dictionary, b: Dictionary) -> bool:
		# A new player's guided first job leads, however much others pay.
		if a.get("guide", false) != b.get("guide", false):
			return a.get("guide", false)
		var x: Variant = _sort_value(a)
		var y: Variant = _sort_value(b)
		if x == y:
			return int(a.get("id", 0)) < int(b.get("id", 0))
		return x > y if sort_down else x < y)
	return out


func _sort_value(o: Dictionary) -> Variant:
	match sort_by:
		"title": return str(o.get("title", "")).to_lower()
		"danger": return DANGER.get(o.get("danger", ""), 0)
	return float(o.get("pay", 0))


func refresh() -> void:
	var held := _focus_key()
	var list := listed()
	if not list.any(func(o: Dictionary) -> bool: return o.get("id") == chosen):
		chosen = list[0].get("id") if not list.is_empty() else null
		answer = ""
	_header()
	_fill_groups()
	_fill_rows(list)
	_fill_detail()
	_restore_focus(held)


func _header() -> void:
	var n := state.offers.size()
	_sub.text = "%s, %s" % [state.place + " job board" if state.place != "" else "Job board", {0: "no jobs open", 1: "1 job open"}.get(n, "%s jobs open" % UiWords.number(n))]
	_money.text = "You have %s credits" % UiWords.number(float(state.money)) if state.money != null else ""
	_law.text = "Law record: %s" % state.law if state.law != "" else ""


func _fill_groups() -> void:
	UiKit.clear(_groups)
	var all := shown()
	var names: Array[String] = GROUPS.duplicate()
	for o in all:
		var g := str(o.get("group", ""))
		if g != "" and g not in names:
			names.append(g)
	_groups.add_child(_group_row("All work", "", all.size()))
	for g in names:
		_groups.add_child(_group_row(g, g, all.filter(func(o: Dictionary) -> bool: return o.get("group", "") == g).size()))
	var gap := Control.new()
	gap.custom_minimum_size.y = 20
	_groups.add_child(gap)
	_groups.add_child(UiKit.label("Show me", "Row"))
	_groups.add_child(_switch("Only jobs I can take", only_mine, func() -> void: only_mine = not only_mine))
	_groups.add_child(_switch("Posted by players", by_players, func() -> void: by_players = not by_players))
	_groups.add_child(_switch("Against the law", off_record, func() -> void: off_record = not off_record))


	var port := state.place in PORTS
	if state.deals.get("open", false):
		for to: Array in [["Buy and sell", "trade"], ["Player contracts", "contract"]]:
			if to[1] == "trade" and not port:
				continue
			_groups.add_child(UiFillButton.make(UiKit.label(to[0]), func() -> void: go.emit(to[1]), "go:" + to[1]))
	if state.making.get("open", false) and port:
		_groups.add_child(UiFillButton.make(UiKit.label("Workshop"), func() -> void: go.emit("bench"), "go:bench"))
	elif state.making.get("open", false):
		_groups.add_child(UiKit.wrapped("There are workshops at %s." % " and ".join(PORTS), "Quiet"))


func _group_row(words: String, value: String, count: int) -> Control:
	var h := UiKit.hbox()
	h.add_child(UiKit.label(words, "Strong" if value == group else "Body"))
	h.add_child(UiKit.space())
	h.add_child(UiKit.label(str(count), "Strong" if value == group else "Body"))
	var b := UiFillButton.make(h, func() -> void:
		group = value
		refresh(), "group:" + value)
	b.toggle_mode = true
	b.button_pressed = value == group
	return b


func _switch(words: String, on: bool, flip: Callable) -> Control:
	var h := UiKit.hbox(9)
	var box := Control.new()
	box.custom_minimum_size = Vector2(14, 14)
	box.size_flags_vertical = Control.SIZE_SHRINK_CENTER
	box.mouse_filter = Control.MOUSE_FILTER_IGNORE
	box.draw.connect(func() -> void:
		box.draw_rect(Rect2(0.5, 0.5, 13, 13), UiStyle.FILL, on, -1.0 if on else 1.0))
	h.add_child(box)
	h.add_child(UiKit.label(words))
	var b := UiFillButton.make(h, func() -> void:
		flip.call()
		refresh(), "switch:" + words)
	b.add_theme_stylebox_override("normal", StyleBoxEmpty.new())
	return b


func _fill_rows(list: Array) -> void:
	UiKit.clear(_head)
	for c in [["Job", "title", 0.0], ["Pay, credits", "pay", 126.0], ["Danger", "danger", 98.0]]:
		var b := UiKit.button(c[0] + ((" ↓" if sort_down else " ↑") if sort_by == c[1] else ""), func() -> void:
			sort_down = not sort_down if sort_by == c[1] else c[1] != "title"
			sort_by = c[1]
			refresh(), "RowButton")
		b.set_meta("key", "sort:" + c[1])
		b.add_theme_stylebox_override("normal", UiStyle.box(Color.TRANSPARENT, Color.TRANSPARENT, 0, 8))
		b.add_theme_font_override("font", UiStyle.font())
		b.add_theme_font_size_override("font_size", UiStyle.px(UiStyle.SIZE_BODY))
		b.add_theme_color_override("font_color", UiStyle.TITLE)
		if c[2] == 0.0:
			b.size_flags_horizontal = Control.SIZE_EXPAND_FILL
		else:
			b.custom_minimum_size.x = _wide(c[2])
			b.alignment = HORIZONTAL_ALIGNMENT_RIGHT
		_head.add_child(b)
	UiKit.clear(_rows)
	if list.is_empty():
		var why := "There are no jobs here right now. New ones come when a place runs short of something. Look again later, or try the board at another port."
		if not state.offers.is_empty():
			why = "No jobs match. Choose another kind of work or change what is shown."
		elif not state.connected:
			why = "You are not connected to a game."
		_rows.add_child(UiKit.wrapped(why, "Quiet"))
	for o in list:
		_rows.add_child(_job_row(o))


func _wide(w: float) -> float:
	return w * maxf(1.0, float(UiSettings.shared().get_value("text_scale")))


func _job_row(o: Dictionary) -> Control:
	var h := UiKit.hbox(0)
	var words := UiKit.vbox(2)
	words.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	words.add_child(UiKit.wrapped(str(o.get("title", "")), "Row"))
	words.add_child(UiKit.wrapped(str(o.get("line", ""))))
	h.add_child(words)
	var pay := UiKit.label(UiWords.number(float(o.get("pay", 0))), "Row")
	var danger := str(o.get("danger", ""))
	var risk := UiKit.label(danger, "Body", {"Low": "good", "High": "danger"}.get(danger, ""))
	for c in [[pay, 118.0], [risk, 98.0]]:
		c[0].custom_minimum_size.x = _wide(c[1])
		c[0].horizontal_alignment = HORIZONTAL_ALIGNMENT_RIGHT
		c[0].size_flags_vertical = Control.SIZE_SHRINK_BEGIN
		h.add_child(c[0])
	var id: Variant = o.get("id")
	var b := UiFillButton.make(h, func() -> void:
		_choose(id)
		if not _mouse_press and not _take.disabled:
			_take.grab_focus(), str(id))
	b.gui_input.connect(func(e: InputEvent) -> void: _mouse_press = e is InputEventMouse)
	b.focus_entered.connect(func() -> void: _choose(id))
	b.toggle_mode = true
	b.button_pressed = id == chosen
	if not o.get("can_take", true):
		words.modulate.a = 0.7
	return b


func _choose(id: Variant) -> void:
	if id != chosen:
		chosen = id
		answer = ""
		_fill_detail()
	for r in _rows.get_children():
		if r is UiFillButton:
			r.set_pressed_no_signal(str(r.get_meta("key")) == str(id))


## The button sits right under the terms, but never leaves the screen.
func _fit() -> void:
	var room := (_detail_scroll.get_parent() as Control).size.y - _foot.get_combined_minimum_size().y - 12.0
	_detail_scroll.custom_minimum_size.y = maxf(80.0, minf(_detail.get_combined_minimum_size().y, room))


func _fill_detail() -> void:
	UiKit.clear(_detail)
	var o := _offer(chosen)
	if not o.is_empty():
		_detail.add_child(UiKit.wrapped(str(o.get("title", "")), "Heading"))
		_detail.add_child(UiKit.wrapped(str(o["about"]) if str(o.get("about", "")) != "" else str(o.get("line", ""))))
		var route: Array = o.get("route", [])
		if route.size() > 1:
			_detail.add_child(UiRouteLine.make(route))
		_detail.add_child(UiKit.line())
		var terms: Array = o.get("terms", [])
		if terms.is_empty():
			terms = [["Pays", "%s credits" % UiWords.number(float(o.get("pay", 0)))], ["Danger", str(o.get("danger", "Not known"))]]
		for t in terms:
			_detail.add_child(UiKit.fact(str(t[0]), str(t[1])))
		for warning: String in o.get("warnings", []):
			_detail.add_child(UiKit.wrapped(warning, "Strong"))
	_show_foot()


func _show_foot() -> void:
	var had := _take != null and is_instance_valid(_take) and _take.has_focus()
	UiKit.clear(_foot)
	_take = UiKit.button("Take this job", take)
	_take.set_meta("key", "take")
	_foot.add_child(_take)
	var o := _offer(chosen)
	_foot.visible = not o.is_empty()
	if o.is_empty():
		_take.disabled = true
		return
	var why := answer
	if _held(chosen):
		_take.text = "You have this job"
		_take.disabled = true
	elif waiting != null:
		_take.text = "Asking for the job"
	elif not o.get("can_take", true):
		_take.disabled = true
		why = str(o.get("why_not", ""))
		if why == "":
			why = "You cannot take this job yet."
	if why != "":
		var l := UiKit.wrapped(why)
		l.add_theme_color_override("font_color", UiStyle.attention())
		_foot.add_child(l)
		_foot.move_child(l, 0)
	_fit.call_deferred()
	if had:
		if _take.disabled:
			first_focus.call_deferred()
		else:
			_take.grab_focus()


func take() -> void:
	var o := _offer(chosen)
	if waiting != null or o.is_empty() or not o.get("can_take", true) or _held(chosen):
		return
	waiting = chosen
	_waited = 0.0
	answer = ""
	_asking = true
	link.request({"type": "AcceptJob", "offer": chosen}, UiWords.JOB if state.jobs.size() >= UiWords.MOST_JOBS else {})
	_asking = false
	_show_foot()


## Back from the "Take" button returns to the list first.
func back() -> bool:
	if _take != null and _take.has_focus():
		first_focus()
		return true
	return false


func _focus_key() -> String:
	var f := get_viewport().gui_get_focus_owner() if is_inside_tree() else null
	return str(f.get_meta("key", "")) if f != null and is_ancestor_of(f) else ""


func _restore_focus(key: String) -> void:
	if key == "":
		return
	for box in [_groups, _head, _rows, _foot]:
		for c in box.get_children():
			if str(c.get_meta("key", "")) == key and c is Button and not c.disabled:
				c.grab_focus()
				return
	first_focus.call_deferred()


## Stops joined by a dashed line, as on the contract.
class UiRouteLine:
	extends VBoxContainer

	static func make(stops: Array) -> UiRouteLine:
		var v := UiRouteLine.new()
		v.add_theme_constant_override("separation", 0)
		v.mouse_filter = Control.MOUSE_FILTER_IGNORE
		var c := Control.new()
		c.custom_minimum_size.y = 30
		c.mouse_filter = Control.MOUSE_FILTER_IGNORE
		c.resized.connect(c.queue_redraw)
		c.draw.connect(func() -> void:
			var n := stops.size()
			for i in n:
				var x := 17.0 + (c.size.x - 34.0) * i / (n - 1)
				if i > 0:
					var before := 17.0 + (c.size.x - 34.0) * (i - 1) / (n - 1)
					UiMapView.dashes(c, PackedVector2Array([Vector2(before + 11, 18), Vector2(x - 11, 18)]), 6, 4, UiStyle.TEXT, 2)
				var tone := str(stops[i].get("tone", ""))
				c.draw_circle(Vector2(x, 18), 7, UiStyle.DARK)
				c.draw_arc(Vector2(x, 18), 7.5, 0, TAU, 32, UiStyle.tone(tone), 2, true))
		v.add_child(c)
		var h := UiKit.hbox(6)
		v.add_child(h)
		for i in stops.size():
			var s := UiKit.vbox(0)
			s.size_flags_horizontal = Control.SIZE_EXPAND_FILL
			for t in [str(stops[i].get("name", "")), str(stops[i].get("note", ""))]:
				var l := UiKit.wrapped(t)
				l.horizontal_alignment = HORIZONTAL_ALIGNMENT_LEFT if i == 0 else (HORIZONTAL_ALIGNMENT_RIGHT if i == stops.size() - 1 else HORIZONTAL_ALIGNMENT_CENTER)
				if str(stops[i].get("tone", "")) != "":
					l.add_theme_color_override("font_color", UiStyle.tone(stops[i]["tone"]))
				s.add_child(l)
			h.add_child(s)
		return v
