class_name UiMapScreen
extends UiScreen
## The system map: where things are, what the trip costs, and "Set course".

signal course_chosen(place: String)

const UNKNOWN := "Not known"

var view: UiMapView
var _card: PanelContainer
var _facts: VBoxContainer
var _titles: VBoxContainer
var _legend_box: VBoxContainer
var _go: Button
var _sub: Label
var _hint_jobs: UiKeyHint
var _hint_crew: UiKeyHint


func _init() -> void:
	cover = 1.0


func build() -> void:
	view = UiMapView.make(state)
	view.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	add_child(view)
	move_child(view, 0)
	view.selected.connect(func(_id: String) -> void: _fill())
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

	hint("", "Set course", "Enter")
	_hint_jobs = UiKeyHint.make("", "Show jobs", null, false, "J")
	_hint_crew = UiKeyHint.make("", "Show crew", null, false, "C")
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
	var where := "You are at %s" % state.place
	if state.place == "": where = "Your position is not known"
	elif state.here == "": where = "You are in open space"
	_sub.text = where + (", %s ship time" % state.clock if state.clock != "" else "")


func _on_device(d: String) -> void:
	(hints.get_child(0) as UiKeyHint).fixed = "Enter" if d == "keys" else ("A" if d == "pad" else "Button 1")
	(hints.get_child(0) as UiKeyHint).refresh()
	_hint_jobs.fixed = "J" if d == "keys" else "X"
	_hint_crew.fixed = "C" if d == "keys" else "Y"
	for h: UiKeyHint in [_hint_jobs, _hint_crew]:
		h.visible = d != "stick"
		h.refresh()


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
		s.custom_minimum_size.y = minf(want, room - (UiStyle.px(UiStyle.SIZE_ROW) + 60.0) - (128.0 if _facts.has_node("picture") else 0.0))


func _fill() -> void:
	var had := _go != null and _go.has_focus()
	UiKit.clear(_facts)
	var id := view.current
	var live: Dictionary = state.places.get(id, {})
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
	v.add_child(UiKit.label(UiMapView.PLACES[id][0], "Heading"))
	v.add_child(UiKit.wrapped(UiMapView.PLACES[id][6]))
	v.add_child(UiKit.line())
	for f in facts(id):
		v.add_child(UiKit.fact(f[0], f[1], f[2]))
	if str(live.get("note", "")) != "":
		var n := UiKit.wrapped(str(live["note"]))
		n.add_theme_color_override("font_color", UiStyle.tone(str(live.get("note_tone", ""))))
		v.add_child(n)
	var s := UiKit.scroll(m)
	s.name = "scroll"
	s.size_flags_vertical = Control.SIZE_FILL
	_facts.add_child(s)
	var foot := MarginContainer.new()
	for side in ["left", "right", "top", "bottom"]:
		foot.add_theme_constant_override("margin_" + side, 20 if side in ["left", "right"] else 14)
	_facts.add_child(foot)
	_go = UiKit.button("Set course", _choose)
	foot.add_child(_go)
	if id == state.here:
		_go.text = "You are here"
		_go.disabled = true
	elif id == state.route:
		_go.text = "Course is set"
		_go.disabled = true
	if had and not _go.disabled:
		_go.grab_focus()
	elif had:
		view.grab_focus()
	# Wrapped lines only know their height once they have a width.
	_fit.call_deferred()
	if is_inside_tree() and not get_tree().process_frame.is_connected(_fit):
		get_tree().process_frame.connect(_fit, CONNECT_ONE_SHOT)


## Only what the server told us. [name, value, tone]
func facts(id: String) -> Array:
	var live: Dictionary = state.places.get(id, {})
	var out := []
	if id != state.here:
		out.append(["Trip from here", UiWords.minutes(float(live["trip_min"])) if live.get("trip_min") != null else UNKNOWN, ""])
		var need: Variant = live.get("fuel")
		var have: Variant = state.ship.get("fuel")
		var short: bool = need != null and have != null and float(need) > float(have)
		out.append(["Fuel needed", UNKNOWN if need == null else UiWords.percent(float(need)) + (", you have %s" % UiWords.percent(float(have)) if short else ""), "danger" if short else ""])
	out.append(["Weather", str(live.get("weather", UNKNOWN)), str(live.get("weather_tone", ""))])
	out.append(["Law", str(live.get("law", UNKNOWN)), ""])
	if live.has("crew"):
		out.append(["Your crew there", ", ".join(PackedStringArray(live["crew"])) if not live["crew"].is_empty() else "Nobody", ""])
	return out


func _choose() -> void:
	if view.current != state.here and view.current != state.route:
		course_chosen.emit(view.current)


func _unhandled_input(e: InputEvent) -> void:
	if not is_visible_in_tree() or not e.is_pressed() or e.is_echo():
		return
	var to := ""
	if e is InputEventKey:
		to = {KEY_J: "jobs", KEY_C: "crew"}.get(e.keycode, "")
	elif e is InputEventJoypadButton:
		to = {JOY_BUTTON_X: "jobs", JOY_BUTTON_Y: "crew"}.get(e.button_index, "")
	if to != "":
		get_viewport().set_input_as_handled()
		go.emit(to)
