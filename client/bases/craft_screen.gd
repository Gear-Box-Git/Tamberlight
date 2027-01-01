class_name CraftScreen
extends UiScreen
## The workbench: what can be made, what it takes, and what better material does for it.
## With a server it asks for `craft` itself and passes `asked` on. Without one, as in tests, whoever opens it does.
##
## craft: {bench: 1 to 3 or 0, place, money, stock: {good: {kg, quality}}, known: {design: 0 to 100},
##         trust: {maker: 0 to 5}, orders: [{id, name, left, minutes, quality}]}
## asked: {type: "Make" or "BuyPlan", design}, {type: "Refine", process, batches}, {type: "Collect" or "StopOrder", order}

signal asked(request: Dictionary)

const REACH := "Within reach"
const GROUPS: Array[String] = [REACH, "Guns", "Gun parts", "Blades", "Grenades", "Tools", "Suits", "Armour", "Ship parts", "Materials"]
## Where a finished thing goes to be used, by its group.
const USES := {
	"Guns": "It goes in your gun locker.", "Gun parts": "Fit it to a gun at a gun locker or a gunsmith.", "Blades": "Take it from your gun locker.", "Grenades": "Take it from your gun locker.",
	"Suits": "Put it on at your wardrobe.", "Armour": "Put it on at your wardrobe.", "Tools": "Sell it to other players, or take it apart.", "Ship parts": "Sell it to other players, or take it apart.",
}
const NEEDS_LINE := "Better material makes a better thing. It never adds damage."

var craft: Dictionary = {}:
	set(v):
		if craft.is_empty() and not v.is_empty():
			answer = "" # why it could not be seen, which is over
		craft = v
		if is_node_ready():
			refresh()
var group := REACH
var only_known := false
var only_now := false
var chosen := ""
var desk: MakeDesk
var supply: MakeSupply
var answer := ""  ## Why the last request failed.

var _sub: Label
var _money: Label
var _groups: VBoxContainer
var _rows: VBoxContainer
var _detail: VBoxContainer
var _queue: VBoxContainer
var _do: Button
var _orders: ScrollContainer
var _get: Button ## Gets what is missing.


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
	_get = UiKit.button("", func() -> void:
		answer = ""
		supply.fetch(_spec(chosen).takes))
	_get.set_meta("key", "get")
	_get.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	right.add_child(_get)
	# With large text the orders would leave the facts no room, so they scroll in a part of their own.
	_orders = UiKit.scroll(_queue)
	_orders.size_flags_vertical = Control.SIZE_FILL
	right.add_child(_orders)
	var fit := func() -> void: _orders.custom_minimum_size.y = minf(_queue.get_combined_minimum_size().y, right.size.y * 0.3)
	_queue.minimum_size_changed.connect(fit)
	right.resized.connect(fit)
	show_hints([["Enter", "A", "Choose"], ["Esc", "B", "Back"]])
	hints.add_child(UiKit.space())
	hints.add_child(UiKit.label(NEEDS_LINE))
	if link != null:
		desk = MakeDesk.join(self, ["Bench"], func() -> void:
			# Drawn again only for something new, or a key held down just then would do nothing.
			var now := Making.craft(state)
			if now != craft:
				craft = now)
		desk.answered.connect(func(why: String) -> void:
			answer = why
			refresh())
		desk.unseen.connect(func(why: String) -> void:
			if craft.is_empty():
				answer = "Stand at a workbench or your workshop to use it." if why == UiWords.REFUSALS["TooFar"] else why
				refresh())
		asked.connect(func(r: Dictionary) -> void:
			answer = ""
			desk.ask(Making.ask_for(r, 0)))
		supply = MakeSupply.join(self, desk)
		supply.changed.connect(refresh)
		supply.failed.connect(func(why: String) -> void:
			answer = why
			refresh())
	refresh()


func first_ask() -> void:
	desk.look()


## Without fighting in the world nobody could use a gun or a suit, so there are only materials to make.
func groups() -> Array[String]:
	return GROUPS if craft.get("things", true) else [GROUPS[-1]] as Array[String]


## What the list shows: designs in this group, or ways to refine material.
func listed() -> Array[String]:
	var from: Dictionary = BaseBook.all().processes if group == "Materials" else BaseBook.all().designs
	var out: Array[String] = []
	if craft.is_empty():
		return out # nothing is known yet
	for key: String in from:
		if group == REACH:
			if not within_reach(key):
				continue
		elif group != "Materials" and from[key].group != group:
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
		return [from[a].get("price", 0), from[a].name, a] < [from[b].get("price", 0), from[b].name, b])
	return out


## The plans you have, and those you could buy and use with the money you have. Ship parts and tools are left out
## until you have the plan, because a first thing should be one to use.
func within_reach(key: String) -> bool:
	var s := _spec(key)
	return _known(key) >= 100.0 or (_trust(s) >= s.trust and s.plan_price + s.licence <= craft.get("money", 0) and s.group not in ["Ship parts", "Tools"])


func _trust(s: Dictionary) -> int:
	return craft.get("trust", {}).get(s.maker, 0) if s.get("maker") else 5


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
	if group not in groups():
		group = groups()[0]
	var list := listed()
	if chosen not in list:
		chosen = list[0] if not list.is_empty() else ""
	var bench: int = craft.get("bench", 0)
	_sub.text = "%s, %s" % [craft.get("place", "Workbench"), "level %d bench" % bench if bench > 0 else "no power at the bench"]
	_money.text = "You have %s credits" % UiWords.number(float(craft.get("money", 0)))
	if craft.is_empty():
		_sub.text = answer if answer != "" else "Asking..."
		_money.text = ""
	_sub.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	_fill_groups()
	_fill_rows(list)
	_fill_detail()
	_fill_queue()
	# The next thing to press takes the place of one that is done.
	if held == "do" and _do.disabled and _get.visible and not _get.disabled:
		held = "get"
	elif held == "get" and (_get.disabled or not _get.visible) and not _do.disabled:
		held = "do"
	for n: Node in find_children("*", "Button", true, false):
		if held != "" and str(n.get_meta("key", "")) == held:
			(n as Button).grab_focus()
			return
	if held != "":
		# It is gone, such as a thing that was picked up.
		if _do.visible and not _do.disabled:
			_do.grab_focus()
		else:
			first_focus()


func _fill_groups() -> void:
	UiKit.clear(_groups)
	for g in groups():
		var b := UiFillButton.make(UiKit.wrapped(g, "Strong" if g == group else "Body"), func() -> void:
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
	if craft.is_empty():
		return
	if list.is_empty():
		_rows.add_child(UiKit.wrapped("Nothing yet. A job or two will pay for a first plan." if group == REACH else "Nothing here matches. Take things apart to learn how they are made, or buy a plan from a maker who trusts you.", "Quiet"))
	for key in list:
		var s := _spec(key)
		var h := UiKit.hbox(0)
		var words := UiKit.vbox(2)
		words.size_flags_horizontal = Control.SIZE_EXPAND_FILL
		words.add_child(UiKit.wrapped(s.name, "Row"))
		var why := why_not(key)
		var line: String = s.maker if s.get("maker") else ("Fits any maker's gun" if group == "Gun parts" else "%s of %s at a time" % [BaseBook.kilos(s.gives[1]), BaseBook.good(s.gives[0]).to_lower()] if group == "Materials" else "")
		var known := _known(key)
		# The maker's trust is too long for the side, so it takes the place of the maker's name.
		var untrusted: bool = known <= 0.0 and _trust(s) < s.get("trust", 0)
		if untrusted:
			line = "Plan: needs trust %d with %s" % [s.trust, s.maker]
		if line != "":
			words.add_child(UiKit.wrapped(line, "Quiet"))
		h.add_child(words)
		var at := UiKit.label("Ready to make" if why == "" else "" if untrusted else _plan_words(s, known), "Body", "good" if why == "" else "quiet")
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


## Where the player stands with a plan, for the list.
func _plan_words(s: Dictionary, known: float) -> String:
	if known >= 100.0:
		return "Needs goods"
	if known > 0.0:
		return "Plan %d%% learned" % known
	return "Plan, %s credits" % UiWords.number(s.plan_price)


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
	_get.hide()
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
	if s.get("licence", 0) > 0:
		_detail.add_child(UiKit.fact("%s's fee" % s.maker if s.get("maker") else "Fee each time", "%s credits" % UiWords.number(s.licence)))
	if not _is_process(chosen):
		_changes(s, BaseBook.mix(s.takes, stock))
		_detail.add_child(UiKit.wrapped(USES[s.group]))
	_foot(s)


func _my_guns() -> Array:
	return state.fight.get("kit", {}).get("guns", []) if state != null else []


## Bars against the shop's own, which is the white mark. Where quality changes nothing, what it does instead.
func _changes(s: Dictionary, quality: float) -> void:
	if s.group in ["Gun parts", "Blades", "Grenades"]:
		var part := GearBook.part(chosen.trim_prefix("part."))
		if not part.is_empty():
			_detail.add_child(UiKit.wrapped(part["line"], "Strong"))
			var fits := _my_guns().filter(func(g: Dictionary) -> bool: return part["id"] in GearBook.parts_for(g["id"]))
			if not fits.is_empty():
				_detail.add_child(UiKit.wrapped("It fits your %s." % fits[0]["name"]))
			elif not _my_guns().is_empty():
				_detail.add_child(UiKit.wrapped("It does not fit a gun you carry."))
		_detail.add_child(UiKit.wrapped("As good as the shop's, whoever makes it.", "Quiet"))
		return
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
		var trust := _trust(s)
		_do.text = "Buy the plan, %s credits" % UiWords.number(s.plan_price)
		_do.disabled = trust < s.trust or s.plan_price > craft.get("money", 0)
		why = "The plan is yours for good. Taking one apart also teaches you %d%% of it." % s.teaches
		if trust < s.trust:
			why = "%s will sell you the plan at trust %d. You have %d. %s" % [s.maker, s.trust, trust, why]
	else:
		_offer_goods(s)
	if _is_process(chosen):
		_offer_goods(s)
	if answer != "":
		why = answer
	if why != "":
		var l := UiKit.wrapped(why)
		l.add_theme_color_override("font_color", UiStyle.attention())
		_detail.add_child(l)


## A button for the material that is missing: what the player has near, and what the shop here sells.
func _offer_goods(s: Dictionary) -> void:
	if supply == null or craft.get("bench", 0) == 0:
		return
	if supply.busy:
		_get.show()
		_get.disabled = true
		_get.text = "Fetching what is missing"
		return
	var p := supply.plan(s.takes)
	if p.bring.is_empty() and p.buy.is_empty():
		return
	var list := func(what: Array) -> String: return " and ".join([", ".join(what.slice(0, -1)), what[-1]].filter(func(w: String) -> bool: return w != ""))
	_get.show()
	_get.disabled = p.cost > craft.get("money", 0)
	if p.buy.is_empty():
		_get.text = "Empty your crates near here into the store"
	else:
		_get.text = "Buy %s, %s credits" % [list.call(p.buy.map(func(b: Array) -> String: return "%s of %s" % [BaseBook.kilos(b[2]), BaseBook.good(b[0]).to_lower()])), UiWords.number(p.cost)]
	if not p.lacks.is_empty():
		_detail.add_child(UiKit.wrapped("Not sold here: %s." % list.call(p.lacks.map(func(g: String) -> String: return BaseBook.good(g).to_lower()))))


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
