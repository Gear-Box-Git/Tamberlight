class_name UiMapScreen
extends UiScreen
## The system map: where things are, what the trip costs, and "Set course".

signal course_chosen(place: String)
signal crossing_chosen(place: String) ## with the Wick drive; empty gives it up

var view: UiMapView
var look_at_first := "" ## the place that is chosen when the map opens, if anybody asked for one
var town := {} ## one of `UiState.sites` chosen from the list on the card, or {} for the place itself
var _card: PanelContainer
var _facts: VBoxContainer
var _foot: MarginContainer ## the buttons and what stands in their way, always in view
var _titles: VBoxContainer
var _legend_box: VBoxContainer
var _go: Button
var _cross: Button
var _along: Array[Button] = [] ## to fly along with a friend near by, or not after all
var _shell := {} ## what those were made for
var _plotted := "" # how the course is set: "burn", "wick" or ""
var _lost := false ## where we are was not known when the card was filled
var _sub: Label
var _hint_jobs: UiKeyHint
var _hint_crew: UiKeyHint
var _hint_cross: UiKeyHint


func _init() -> void:
	cover = 1.0


func build() -> void:
	view = UiMapView.make(state)
	if look_at_first != "":
		view.current = look_at_first
	view.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	add_child(view)
	move_child(view, 0)
	view.selected.connect(func(_id: String) -> void:
		town = {}
		_fill())
	view.accepted.connect(func(_id: String) -> void: _choose())

	var over := UiKit.hbox(24)
	over.mouse_filter = Control.MOUSE_FILTER_IGNORE
	body.add_child(over)
	var left := UiKit.vbox(0)
	left.mouse_filter = Control.MOUSE_FILTER_IGNORE
	left.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	over.add_child(left)
	_titles = UiKit.vbox(0)
	_titles.size_flags_horizontal = Control.SIZE_SHRINK_BEGIN
	left.add_child(_titles)
	_titles.add_child(UiKit.label("Tamber system", "HudTitle"))
	_sub = UiKit.label("", "HudBody")
	_titles.add_child(_sub)
	var gap := UiKit.space()
	gap.size_flags_vertical = Control.SIZE_EXPAND_FILL
	left.add_child(gap)
	var legend := UiKit.vbox(4)
	legend.mouse_filter = Control.MOUSE_FILTER_IGNORE
	legend.size_flags_horizontal = Control.SIZE_SHRINK_BEGIN
	_legend_box = legend
	left.add_child(legend)
	if not state.job_to.is_empty():
		legend.add_child(_legend("Your job goes here", 3))
	legend.add_child(_legend("Your route", 0))
	legend.add_child(_legend("Trade lane", 1))
	if not state.raiders.is_empty():
		legend.add_child(_legend("Raiders seen today", 2))

	_card = PanelContainer.new()
	_card.add_theme_stylebox_override("panel", UiStyle.box(Color(0.04, 0.065, 0.07, 0.94), Color.TRANSPARENT, 0, 0))
	_card.size_flags_vertical = Control.SIZE_SHRINK_BEGIN
	over.add_child(_card)
	_facts = UiKit.vbox(0)
	_card.add_child(_facts)

	show_hints([["Enter", "A", "Set course"], ["Esc", "B", "Back"]])
	_hint_jobs = UiKeyHint.menu("J", "X", "Show jobs", controls)
	_hint_crew = UiKeyHint.menu("C", "Y", "Show crew", controls)
	_hint_cross = UiKeyHint.menu("X", "RB", "Cross with the Wick", controls)
	hints.add_child(_hint_cross)
	hints.add_child(_hint_jobs)
	hints.add_child(_hint_crew)
	hints.add_child(UiKit.space())
	hints.add_child(UiKit.label("Distances are not to scale", "Body"))
	if controls != null:
		controls.device_changed.connect(_on_device)
		_on_device(controls.device)
	state.changed.connect(_on_changed)
	UiSettings.shared().changed.connect(_on_setting)
	resized.connect(_fit)
	_fill()


func _exit_tree() -> void:
	if controls != null and controls.device_changed.is_connected(_on_device):
		controls.device_changed.disconnect(_on_device)


func first_focus() -> void:
	view.grab_focus()


func _process(_dt: float) -> void:
	link.look_up_trips()
	if state.shell != _shell or _how() != _plotted or _lost != (state.place == ""):
		_fill()
	var where := "You are at %s" % state.place
	if state.place == "": where = "Your position is not known"
	elif state.here == "": where = "You are in open space"
	_sub.text = where + (", %s ship time" % state.clock if state.clock != "" else "")


func _on_device(d: String) -> void:
	_hint_cross.visible = d != "stick" and _can_cross()


func _on_changed(part: String) -> void:
	if part == "places":
		_fill()


func _on_setting(_k: String) -> void:
	_fill()


func _legend(words: String, kind: int) -> Control:
	var h := UiKit.hbox(12)
	h.mouse_filter = Control.MOUSE_FILTER_IGNORE
	var c := Control.new()
	c.custom_minimum_size = Vector2(32, 10)
	c.mouse_filter = Control.MOUSE_FILTER_IGNORE
	c.draw.connect(_draw_legend.bind(c, kind))
	h.add_child(c)
	h.add_child(UiKit.label(words, "HudBody"))
	return h


static func _draw_legend(c: Control, kind: int) -> void:
	var y := c.size.y * 0.5
	var pts := PackedVector2Array([Vector2(0, y), Vector2(32, y)])
	match kind:
		0: c.draw_line(pts[0], pts[1], UiStyle.TEXT, 3)
		1: UiMapView.dashes(c, pts, 7, 5, Color("8fb0b0"), 1.5)
		2: UiMapView.dashes(c, pts, 2, 5, UiStyle.danger(), 2.5)
		3: UiHudDraw.goal(c, Vector2(16, y), 7.0, UiStyle.good())


func _fit() -> void:
	var scale_by := float(UiSettings.shared().get_value("text_scale"))
	var w := 303.0 * clampf(scale_by, 1.0, 1.6)
	_card.custom_minimum_size.x = w
	view.keep = 0.0 if scale_by < 1.25 else size.x - w - UiStyle.MARGIN - 20.0
	var taken: Array[Rect2] = [_titles.get_global_rect(), _legend_box.get_global_rect(), _card.get_global_rect()]
	if scale_by < 1.25:
		taken.clear()
	view.avoid = taken
	var room := maxf(120.0, body.size.y)
	var s := _facts.get_node_or_null("scroll") as ScrollContainer
	if s != null:
		var want: float = s.get_child(0).get_combined_minimum_size().y
		s.custom_minimum_size.y = minf(want, maxf(60.0, room - _foot.get_combined_minimum_size().y - (128.0 if _facts.has_node("picture") else 0.0)))


func _fill() -> void:
	var had := _go != null and _go.has_focus()
	var had_along := _along.any(func(b: Button) -> bool: return is_instance_valid(b) and b.has_focus())
	var had_cross := _cross != null and _cross.has_focus()
	UiKit.clear(_facts)
	var id := view.current
	var live := UiMapView.live(state, id)
	var pic := "res://assets/ui/places/%s.jpg" % id
	if ResourceLoader.exists(pic):
		var t := TextureRect.new()
		t.name = "picture"
		t.texture = load(pic)
		t.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
		t.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_COVERED
		t.custom_minimum_size.y = 128
		_facts.add_child(t)
	var m := MarginContainer.new()
	for side in ["left", "right", "top"]:
		m.add_theme_constant_override("margin_" + side, 20 if side != "top" else 14)
	var v := UiKit.vbox(8)
	m.add_child(v)
	v.add_child(UiKit.wrapped(_name(), "Heading"))
	v.add_child(UiKit.wrapped(UiMapView.PLACES[id][6] if town.is_empty() else "An outpost on %s." % UiMapView.PLACES[id][0] if id not in ["ondra", "grindstone"] else "A station in open space."))
	var job := UiMapView.job_elsewhere(state, id, int(town.get("body", -1)))
	if job != "":
		v.add_child(UiKit.wrapped("Your job goes to %s, not here." % job))
		(v.get_child(-1) as Label).add_theme_color_override("font_color", UiStyle.attention())
	elif not state.job_to.is_empty():
		v.add_child(UiKit.wrapped("Your job goes here."))
		(v.get_child(-1) as Label).add_theme_color_override("font_color", UiStyle.good())
	v.add_child(UiKit.line())
	for f in facts(id):
		v.add_child(UiKit.fact(f[0], f[1], f[2]))
	_towns(v, id)
	if str(live.get("note", "")) != "" and str(live["note"]) != _no_course(id):
		var n := UiKit.wrapped(str(live["note"]))
		n.add_theme_color_override("font_color", UiStyle.tone(str(live.get("note_tone", ""))))
		v.add_child(n)
	var s := UiKit.scroll(m)
	s.name = "scroll"
	s.size_flags_vertical = Control.SIZE_FILL
	_facts.add_child(s)
	_foot = MarginContainer.new()
	for side in ["left", "right", "top", "bottom"]:
		_foot.add_theme_constant_override("margin_" + side, 20 if side in ["left", "right"] else 14)
	_facts.add_child(_foot)
	var buttons := UiKit.vbox(8)
	_foot.add_child(buttons)
	_reason(buttons, _no_course(id))
	_go = UiKit.button("Set course", _choose)
	buttons.add_child(_go)
	_plotted = _how()
	_lost = state.place == ""
	_cross = null
	if live.has("wick") and town.is_empty() and id != state.here:
		_cross = UiKit.button("Cross with the Wick", _choose_crossing)
		if _plotted == "wick" and id == state.route:
			_cross.text = "Give up the crossing"
		else:
			_cross.disabled = str(live["wick"].get("trouble", "")) != ""
			_reason(buttons, _no_crossing(str(live["wick"].get("trouble", ""))))
		buttons.add_child(_cross)
	_fly_along(buttons)
	if _hint_cross != null:
		_hint_cross.visible = _can_cross() and (controls == null or controls.device != "stick")
	if town.is_empty() and UiMapView.is_here(state, id):
		_go.text = "You are here"
		_go.disabled = true
	elif _is_set() and _plotted != "wick":
		_go.text = "Course is set"
		_go.disabled = true
	elif state.place == "" or (town.is_empty() and not UiMapView.is_open(state, id)):
		_go.disabled = true
	if had and not _go.disabled:
		_go.grab_focus()
	elif had_cross and _cross != null and not _cross.disabled:
		_cross.grab_focus()
	elif had or had_cross or had_along:
		view.grab_focus()
	# Wrapped lines only know their height once they have a width.
	_fit.call_deferred()
	if is_inside_tree() and not get_tree().process_frame.is_connected(_fit):
		get_tree().process_frame.connect(_fit, CONNECT_ONE_SHOT)


## A friend's ship near by is about to burn and ours could go along, or waits to.
func _fly_along(buttons: Control) -> void:
	_along.clear()
	_shell = state.shell.duplicate(true)
	if state.context != "pilot":
		return
	for o: Dictionary in _shell.get("offers", []):
		_along.append(UiKit.button("Fly along with %s to %s" % [o["name"], o["to"]], func() -> void:
			link.request({"type": "FlyAlong", "with": o["ship"]}, UiWords.FLY_ALONG)))
	if state.burn.get("waits", false) and state.burn.get("state", "") != "burning" and not _shell.get("with", []).is_empty():
		_along.append(UiKit.button("Do not fly along with %s" % _shell["with"][0], func() -> void: link.set_course("", "set_course")))
	for b in _along:
		b.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART # names can be long
		buttons.add_child(b)


static func _reason(to: Control, words: String) -> void:
	var l := UiKit.wrapped(words)
	l.add_theme_color_override("font_color", UiStyle.attention())
	l.visible = words != ""
	to.add_child(l)


## Why a burn there would not come off now, or "". The place can be marked all the same, unless we do not
## know where we are.
func _no_course(id: String) -> String:
	if state.place == "":
		return "No course can be set until your position is known."
	if town.is_empty() and not UiMapView.is_open(state, id):
		return "Nobody can go there yet. It comes in a later version."
	if (town.is_empty() and UiMapView.is_here(state, id)) or _is_set():
		return ""
	var live := UiMapView.live(state, id)
	if _short_of_fuel(id):
		return "Not enough fuel to get there. Fill the tank first."
	return "" if live.has("trip_min") or id == state.here else str(live.get("note", ""))


static func _no_crossing(trouble: String) -> String:
	return {"": "", "no_glass": "Not enough lampglass to cross there."}.get(trouble, "Something is in the way of a crossing. Fly round it first.")


func _short_of_fuel(id: String) -> bool:
	var need: Variant = UiMapView.live(state, id).get("fuel")
	var have: Variant = state.ship.get("fuel")
	return id != state.here and need != null and have != null and float(need) > float(have)


## Only what is known. [name, value, tone]
func facts(id: String) -> Array:
	var live := UiMapView.live(state, id)
	if not town.is_empty(): # what is known of the outpost itself comes first
		live = state.places.get(str(town["body"]), {}).merged(live if id not in ["ondra", "grindstone"] else {})
	var out := []
	if id != state.here:
		if live.get("trip_min") != null:
			out.append(["Trip from here", UiWords.minutes(float(live["trip_min"])) + (", in two burns" if live.get("round", false) else ""), ""])
		var need: Variant = live.get("fuel")
		var have: Variant = state.ship.get("fuel")
		var short := _short_of_fuel(id)
		if need != null:
			out.append(["Fuel needed", UiWords.percent(float(need)) + (", you have %s" % UiWords.percent(float(have)) if short else ""), "danger" if short else ""])
	if live.has("wick") and id != state.here:
		var w: Dictionary = live["wick"]
		if w.get("cost") != null:
			var lacking: bool = w.get("trouble", "") == "no_glass"
			var warm: Variant = state.wick.get("warm_s")
			if warm != null:
				out.append(["Wick crossing", UiWords.minutes(float(warm) / 60.0), ""])
			out.append(["Lampglass needed", UiWords.glass(w["cost"]) + (", you have %s" % UiWords.glass(state.wick.get("glass", 0.0)) if lacking else ""), "danger" if lacking else ""])
		else:
			out.append(["Wick crossing", "Something is in the way", "attention"])
	if live.has("weather"):
		out.append(["Weather", str(live["weather"]), str(live.get("weather_tone", ""))])
	var area: Dictionary = state.fight.get("area", {})
	if live.has("law"):
		out.append(["Law", str(live["law"]), ""])
	elif live.has("threat"):
		out.append(["Law", "None here" if live["threat"] == null else FightWords.THREAT.get(live["threat"], ""), "attention" if live["threat"] in ["Crackdown", "Lockdown"] else ""])
	elif UiMapView.is_here(state, id) and not area.is_empty():
		out.append(["Law", "None here" if area.get("threat") == null else FightWords.THREAT.get(area["threat"], ""), ""])
	if live.has("crew"):
		out.append(["Your crew there", ", ".join(PackedStringArray(live["crew"])) if not live["crew"].is_empty() else "Nobody", ""])
	if not live.get("friends", []).is_empty():
		out.append(["Friends there", ", ".join(PackedStringArray(live["friends"])), ""])
	if live.get("people", 0) > 0:
		out.append(["Players there", "%d or more" % live["people"], ""])
	return out


func _how() -> String:
	return "wick" if state.wick.get("to", "") != "" else ("burn" if state.burn.get("to", "") != "" else "")


func _can_cross() -> bool:
	return _cross != null and not _cross.disabled


func _choose_crossing() -> void:
	if _can_cross():
		crossing_chosen.emit("" if _plotted == "wick" and view.current == state.route else view.current)


func _choose() -> void:
	if state.place != "" and (not town.is_empty() or UiMapView.is_open(state, view.current)) and (not town.is_empty() or not UiMapView.is_here(state, view.current)) and (not _is_set() or _how() == "wick"):
		course_chosen.emit(str(town["body"]) if not town.is_empty() else view.current)


func _focus_go() -> void:
	if is_instance_valid(_go) and _go.is_inside_tree() and not _go.disabled:
		_go.grab_focus()


func _name() -> String:
	return str(town.get("name", UiMapView.PLACES[view.current][0]))


## Whether the course set goes to what the card shows. Several places can share a mark.
func _is_set() -> bool:
	if not town.is_empty():
		return state.route != "" and state.destination.get("body") == town["body"]
	var to := str(state.destination.get("name", ""))
	return UiMapView.is_course(state, view.current) and (to == "" or to in [_name(), "Vantry"] or (view.current == "grindstone" and state.destination.get("at") == "grindstone"))


## The outposts of a moon, and on Ondra's card the stations with no mark of their own. Each can be chosen.
func _towns(v: Control, id: String) -> void:
	var there := UiMapView.unmarked(state) if id == "ondra" else state.sites.filter(func(s: Dictionary) -> bool:
		return UiMapView.id_of(str(s["name"])) == "" and s["at"] == id)
	if there.is_empty():
		return
	v.add_child(UiKit.label("Stations nearby" if id == "ondra" else "Places in the belt" if id == "grindstone" else "Places on %s" % UiMapView.PLACES[id][0], "Row"))
	for s: Dictionary in there:
		var chosen: bool = town.get("body") == s["body"]
		var b := UiFillButton.make(UiKit.label(str(s["name"]), "Strong" if chosen else "Body"), func() -> void:
			town = {} if chosen else s
			_fill()
			_focus_go.call_deferred(), "town:%s" % s["body"])
		b.toggle_mode = true
		b.button_pressed = chosen
		v.add_child(b)


func _unhandled_input(e: InputEvent) -> void:
	if not is_visible_in_tree() or not e.is_pressed() or e.is_echo():
		return
	if (e is InputEventKey and e.keycode == KEY_X) or (e is InputEventJoypadButton and e.button_index == JOY_BUTTON_RIGHT_SHOULDER):
		if _can_cross():
			get_viewport().set_input_as_handled()
			_choose_crossing()
		return
	var to := ""
	if e is InputEventKey:
		to = {KEY_J: "jobs", KEY_C: "crew"}.get(e.keycode, "")
	elif e is InputEventJoypadButton:
		to = {JOY_BUTTON_X: "jobs", JOY_BUTTON_Y: "crew"}.get(e.button_index, "")
	if to != "":
		get_viewport().set_input_as_handled()
		go.emit(to)
