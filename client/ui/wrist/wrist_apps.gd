class_name UiWristApps
extends Control
## What the wrist device shows, designed at 960 x 600. Runs in the slate's own viewport or flat.

signal course_chosen(place: String)
signal app_changed(name: String)
signal go(screen: String) ## ask for a full screen

const SIZE := Vector2(960, 600)
const APPS: Array[String] = ["Jobs", "Map", "Money", "Crew", "Health", "Ship", "Friends", "News", "Law", "Gear"]
## Text is read at arm's length, so it is larger than on a full screen.
const TEXT_BOOST := 1.75
const LIMBS := [["head", "Head"], ["chest", "Chest"], ["left_arm", "Left arm"], ["right_arm", "Right arm"], ["left_leg", "Left leg"], ["right_leg", "Right leg"]]
const LATER := {
	"Friends": "Friends lists are not switched on here. Your crew is under Crew.",
	"News": "The news service is not switched on here.",
	"Gear": "Guns and armour are not switched on here.",
}

var state: UiState
var link: UiGameLink
var app := ""
var asking: Variant = null ## job id waiting for "Drop it?"

var _page: MarginContainer
var _tabs := {}
var _strip: ScrollContainer
var _less: Label ## beside the tabs while there are more that way
var _more: Label
var _live: Array = [] # [Callable], run a few times a second
var _shape := 0
var _since := 0.0


static func make(s: UiState, l: UiGameLink) -> UiWristApps:
	var a := UiWristApps.new()
	a.state = s
	a.link = l
	return a


func _ready() -> void:
	custom_minimum_size = SIZE
	clip_contents = true
	theme = _big_theme()
	var bg := ColorRect.new()
	bg.color = UiStyle.SLATE
	bg.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	bg.mouse_filter = Control.MOUSE_FILTER_IGNORE
	add_child(bg)
	var m := MarginContainer.new()
	m.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	for side in ["left", "right"]:
		m.add_theme_constant_override("margin_" + side, 40)
	m.add_theme_constant_override("margin_top", 24)
	m.add_theme_constant_override("margin_bottom", 14)
	add_child(m)
	var v := UiKit.vbox(8)
	m.add_child(v)
	_page = MarginContainer.new()
	_page.size_flags_vertical = Control.SIZE_EXPAND_FILL
	_page.clip_contents = true
	v.add_child(_page)
	v.add_child(UiKit.line())
	_strip = ScrollContainer.new()
	_strip.vertical_scroll_mode = ScrollContainer.SCROLL_MODE_DISABLED
	_strip.horizontal_scroll_mode = ScrollContainer.SCROLL_MODE_SHOW_NEVER
	_strip.follow_focus = true
	_strip.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	var tabs := UiKit.hbox(6)
	v.add_child(tabs)
	_less = UiKit.label("‹", "Heading")
	_more = UiKit.label("›", "Heading")
	for mark: Control in [_less, _strip, _more]:
		tabs.add_child(mark)
	_less.hide()
	_more.hide()
	var slide := _strip.get_h_scroll_bar()
	slide.changed.connect(_mark_tabs)
	slide.value_changed.connect(func(_v: float) -> void: _mark_tabs.call_deferred(false))
	var row := UiKit.hbox(6)
	_strip.add_child(row)
	var none := UiStyle.box(Color.TRANSPARENT, Color.TRANSPARENT, 0, 8)
	var under := UiStyle.box(Color.TRANSPARENT, UiStyle.danger(), 0, 8)
	under.border_width_bottom = 3
	for a in APPS:
		var b := UiKit.button(a, open_app.bind(a))
		b.toggle_mode = true
		for s in ["normal", "disabled"]:
			b.add_theme_stylebox_override(s, none)
		b.add_theme_stylebox_override("hover", UiStyle.box(Color(1, 1, 1, 0.07), Color.TRANSPARENT, 0, 8))
		for s in ["pressed", "hover_pressed"]:
			b.add_theme_stylebox_override(s, under)
		var ring := UiStyle.box(Color(1, 1, 1, 0.08), UiStyle.FILL, 2, 8)
		ring.border_width_bottom = 0 # the underline of the open page stays visible
		b.add_theme_stylebox_override("focus", ring)
		b.add_theme_color_override("font_color", UiStyle.TITLE)
		for s in ["font_pressed_color", "font_hover_pressed_color"]:
			b.add_theme_color_override(s, UiStyle.TEXT)
		b.add_theme_font_override("font", UiStyle.font())
		_tabs[a] = b
		row.add_child(b)
	UiNav.add_to(self)
	UiSettings.shared().changed.connect(_on_setting)
	open_app(app if app in pages() else "Jobs")


## Half a tab at an end could be the whole strip, so an arrow says there is more that way.
func _mark_tabs(keep := true) -> void:
	var whole: float = _strip.get_child(0).get_combined_minimum_size().x
	var over := whole > (_strip.get_parent() as Control).size.x + 1.0
	_less.visible = over
	_more.visible = over
	var slide := _strip.get_h_scroll_bar()
	_less.modulate.a = 1.0 if slide.value > 1.0 else 0.0
	_more.modulate.a = 1.0 if slide.value + slide.page < slide.max_value - 1.0 else 0.0
	# The strip changed its width or its tabs: the open one stays wholly in view.
	if keep:
		_keep_tab.call_deferred()


func _keep_tab() -> void:
	if is_inside_tree() and app != "":
		_strip.ensure_control_visible(_tabs[app])


func _on_setting(key: String) -> void:
	if key in ["text_scale", "colours"]:
		theme = _big_theme()
		_build()


static func _big_theme() -> Theme:
	var t: Theme = UiStyle.theme().duplicate()
	for type in t.get_font_size_type_list():
		for n in t.get_font_size_list(type):
			t.set_font_size(n, type, roundi(t.get_font_size(n, type) * TEXT_BOOST))
	t.default_font_size = roundi(t.default_font_size * TEXT_BOOST)
	return t


func open_app(name: String) -> void:
	if name not in APPS:
		return
	var moved := name != app
	app = name
	asking = null
	for a in _tabs:
		_tabs[a].set_pressed_no_signal(a == name)
	if not is_inside_tree():
		return
	_show_tabs()
	_build()
	_tabs[name].grab_focus()
	if moved:
		app_changed.emit(name)


func step(by: int) -> void:
	var on := pages()
	open_app(on[posmod(on.find(app) + by, on.size())])


## The pages that have something behind them here. One that only says it is not switched on is no use to anyone.
func pages() -> Array[String]:
	var off := {"Friends": not state.social.get("open", false), "News": not state.news.get("open", false), "Law": state.fight.is_empty() and state.law == "", "Gear": state.fight.is_empty()}
	return APPS.filter(func(a: String) -> bool: return not off.get(a, false))


func _input(e: InputEvent) -> void:
	if not is_visible_in_tree() or not e.is_pressed() or e.is_echo():
		return
	if _read_past(e):
		get_viewport().set_input_as_handled()
		return
	var by := 0
	if e is InputEventJoypadButton:
		by = {JOY_BUTTON_LEFT_SHOULDER: -1, JOY_BUTTON_RIGHT_SHOULDER: 1}.get(e.button_index, 0)
	elif e is InputEventKey:
		var k: Key = e.physical_keycode if e.physical_keycode != KEY_NONE else e.keycode
		by = {KEY_Q: -1, KEY_E: 1}.get(k, 0)
		if k >= KEY_1 and k <= KEY_9:
			if k - KEY_1 < pages().size():
				open_app(pages()[k - KEY_1])
			get_viewport().set_input_as_handled()
			return
	if by != 0:
		step(by)
		get_viewport().set_input_as_handled()


## With columns under each other there are words past the last button, and past the first on the way back.
## Up and down move the page there, where they would otherwise leave for the tabs.
func _read_past(e: InputEvent) -> bool:
	var f := get_viewport().gui_get_focus_owner()
	var list: ScrollContainer = _page.get_child(0) as ScrollContainer if _page.get_child_count() > 0 else null
	if not _stacked() or list == null or f == null or not list.is_ancestor_of(f):
		return false
	for d: Array in [["ui_down", 1.0], ["ui_up", -1.0]]:
		if e.is_action_pressed(d[0]):
			for b: Button in list.find_children("*", "Button", true, false):
				if not b.disabled and (b.global_position.y - f.global_position.y) * d[1] > 1.0:
					return false
			var before := list.scroll_vertical
			list.scroll_vertical += int(d[1]) * 120
			return list.scroll_vertical != before
	return false


## Leaves the "Drop this job?" question first. True when it used the press.
func back() -> bool:
	if asking != null:
		asking = null
		_build()
		return true
	return false


func _process(dt: float) -> void:
	_since += dt
	if _since < 0.25 or not is_visible_in_tree():
		return
	_since = 0.0
	refresh()


## Rebuilds when the list itself changed, otherwise only updates the numbers.
func refresh() -> void:
	_show_tabs()
	if _shape_now() != _shape:
		_build()
	for f: Callable in _live:
		f.call()


func _show_tabs() -> void:
	var on := pages()
	for a: String in _tabs:
		_tabs[a].visible = a in on or a == app


func _shape_now() -> int:
	match app:
		"Jobs": return hash([state.jobs, state.job_to, state.destination, state.ship.is_empty(), state.mine.get("where"), _board().is_empty()])
		"Law", "Gear": return FightPages.shape(app, state.fight)
		"Money": return hash([state.money_log, state.deals.get("open", false)])
		"Crew": return hash([state.crew, state.social.get("open", false), state.playing, state.muted])
		"Friends": return hash(state.social)
		"News": return hash(state.news)
		"Ship":
			var parts := []
			for p in state.ship.get("parts", []):
				parts.append([p.get("name"), roundi(float(p.get("state", 1.0)) * 100), p.get("note")])
			return hash([parts, state.ship.is_empty(), state.mine.get("where"), state.ship.get("docked"), state.ship.get("cargo"), state.ship.get("fuel") == null, state.fleet])
		"Health":
			var l := []
			for k in state.person.get("limbs", {}).values():
				l.append(roundi(float(k) * 100))
			return hash([l, state.person.is_empty(), state.person.get("suit_leak"), state.needs.get("on"), state.needs.get("cell") == null])
	return 0


func _build() -> void:
	var f := get_viewport().gui_get_focus_owner()
	var key := str(f.get_meta("key", "")) if f != null and _page.is_ancestor_of(f) else ""
	var inside := f != null and _page.is_ancestor_of(f)
	_live.clear()
	UiKit.clear(_page)
	_shape = _shape_now()
	match app:
		"Jobs": _jobs()
		"Map": _map()
		"Money": _money()
		"Crew": _crew()
		"Friends" when state.social.get("open", false): _friends()
		"News" when state.news.get("open", false): _news()
		"Health": _health()
		"Ship": _ship()
		"Law" when not state.fight.is_empty(): FightPages.law(self)
		"Gear" when not state.fight.is_empty(): FightPages.gear(self)
		"Law": _plain("Law", "Your law record: %s. Wanted lists and fines are not switched on here." % state.law if state.law != "" else "The law service is not switched on here.")
		_: _plain(app, LATER[app])
	for l: Callable in _live:
		l.call()
	if inside:
		_refocus(key)


func _refocus(key: String) -> void:
	for b in _page.find_children("*", "Button", true, false):
		if str(b.get_meta("key", "")) == key and not b.disabled:
			b.grab_focus()
			return
	_tabs[app].grab_focus()


func _heading(words: String) -> VBoxContainer:
	var v := UiKit.vbox(4)
	v.add_child(UiKit.label(words, "Heading"))
	var bar := ColorRect.new()
	bar.color = UiStyle.danger()
	bar.custom_minimum_size.y = 2
	v.add_child(bar)
	return v


## A fact whose value is read again a few times a second. `read` returns text or [text, tone]. With no text there
## is nothing to tell, and the line is left out.
func _fact(words: String, read: Callable) -> Control:
	var v := UiKit.vbox(4)
	var h := UiKit.hbox(12)
	h.add_child(UiKit.label(words))
	h.add_child(UiKit.space())
	var l := UiKit.label("", "Strong")
	h.add_child(l)
	v.add_child(h)
	v.add_child(UiKit.line())
	_live.append(func() -> void:
		var got: Variant = read.call()
		l.text = got[0] if got is Array else got
		v.visible = l.text != ""
		l.add_theme_color_override("font_color", UiStyle.tone(got[1] if got is Array else "")))
	return v


static func _share(from: Dictionary, key: String) -> String:
	return UiWords.percent(float(from[key])) if from.get(key) != null else ""


func _bar_fact(words: String, from: Callable, key: String, plain := false) -> Control:
	var v := UiKit.vbox(2)
	v.add_child(_fact(words, func() -> String: return _share(from.call(), key)))
	var b := UiBar.make(100.0, plain)
	b.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	v.add_child(b)
	_live.append(func() -> void:
		var got: Variant = from.call().get(key)
		v.visible = got != null
		if got != null:
			b.value = float(got)
		b.queue_redraw())
	return v


func _plain(title: String, sentence: String) -> void:
	var v := UiKit.vbox(16)
	v.add_child(_heading(title))
	v.add_child(UiKit.wrapped(sentence))
	_page.add_child(UiKit.scroll(v))


## At large text two columns have no room side by side: names break into letters and values are cut.
static func _stacked() -> bool:
	return float(UiSettings.shared().get_value("text_scale")) >= 1.35


func _two(left: Control, right: Control, ratio: float) -> void:
	if _stacked():
		var both := UiKit.vbox(28)
		both.add_child(left)
		both.add_child(right)
		_page.add_child(UiKit.scroll(both))
		return
	var h := UiKit.hbox(28)
	_page.add_child(h)
	var a := UiKit.scroll(left)
	a.size_flags_stretch_ratio = ratio
	h.add_child(a)
	h.add_child(UiKit.scroll(right))


func _jobs() -> void:
	var left := UiKit.vbox(6)
	left.add_child(_heading("Your jobs"))
	if state.jobs.is_empty():
		_no_jobs(left)
	for j in state.jobs:
		left.add_child(_job(j))
	if state.story.get("open", false):
		left.add_child(_small("Stories", func() -> void: go.emit("stories"), "stories"))
	var right := UiKit.vbox(8)
	var clock := UiKit.label("", "Heading")
	_live.append(func() -> void: clock.text = state.clock)
	right.add_child(clock)
	right.add_child(UiKit.line())
	right.add_child(_fact("Money", func() -> String: return "%s credits" % UiWords.number(float(state.money)) if state.money != null else ""))
	right.add_child(_fact("Health", func() -> String: return _share(state.person, "health")))
	right.add_child(_fact("Suit air", func() -> String: return _share(state.person, "air")))
	right.add_child(_fact("Crew", func() -> String: return "%d online" % state.crew.filter(func(c: Dictionary) -> bool: return c.get("online", false)).size() if not state.crew.is_empty() else ""))
	right.add_child(_fact("Playing now", func() -> String: return str(state.playing.size()) if state.crew.is_empty() and state.playing.size() > 1 else ""))
	if state.ship.is_empty() and not state.mine.is_empty():
		right.add_child(UiKit.label("Your ship, %s" % state.mine["name"]))
		right.add_child(UiKit.wrapped(_ship_place(), "Strong"))
	else:
		right.add_child(_fact(str(state.ship.get("name", "Ship")), func() -> String: return _ship_place()))
	_two(left, right, 1.9)


## The nearest job board, where one is marked: see `client/boot/guide.gd`.
func _board() -> Dictionary:
	var found := state.markers.filter(func(m: Dictionary) -> bool: return m.get("idle", false))
	return found[0] if not found.is_empty() else {}


## What to do next, for someone with nothing on.
func _no_jobs(to: Control) -> void:
	to.add_child(UiKit.wrapped("You have no job yet.", "Row"))
	if not _board().is_empty():
		to.add_child(_fact("Nearest job board", func() -> String: return UiWords.distance(_board().get("distance", 0.0))))
		to.add_child(UiKit.wrapped("Shut this and follow the marker to it."))
	else:
		to.add_child(UiKit.wrapped("Corrin Ring and Vantry both have job boards."))
		to.add_child(_small("Open the map", func() -> void: open_app("Map"), "map"))
	if state.story.get("open", false):
		to.add_child(UiKit.wrapped("Or meet someone who needs help. They are under Stories."))


func _ship_place() -> String:
	if state.ship.is_empty():
		return str(state.mine.get("where", ""))
	for at in [str(state.ship.get("docked", "")), state.place, UiWords.MODES.get(state.ship.get("mode", ""), "")]:
		if at != "": return at
	return ""


func _job(j: Dictionary) -> Control:
	var v := UiKit.vbox(8)
	var h := UiKit.hbox(12)
	h.add_child(UiKit.wrapped(str(j.get("title", "")), "Row"))
	h.add_child(UiKit.label(UiWords.number(float(j.get("pay", 0))), "Row"))
	v.add_child(h)
	v.add_child(UiKit.wrapped(str(j.get("line", ""))))
	if str(j.get("stage", "")) != "":
		v.add_child(UiKit.wrapped("Next: %s" % j.get("now", j["stage"]), "Strong"))
	if str(j.get("hint", "")) != "":
		v.add_child(UiKit.wrapped(str(j["hint"]), "Quiet"))
	# What you have found out so far, in an investigation.
	for note: String in j.get("notes", []):
		v.add_child(UiKit.wrapped(note))
	if j.get("progress") != null:
		var b := UiBar.make(100.0, true)
		b.size_flags_horizontal = Control.SIZE_EXPAND_FILL
		b.value = float(j["progress"])
		v.add_child(b)
	var id: Variant = j.get("id")
	var row := _flow()
	v.add_child(row)
	if asking != null and asking == id:
		row.add_child(UiKit.wrapped("Drop this job? You will not be paid." + (" You also lose the %s credits held for it." % UiWords.number(float(j["deposit"])) if int(j.get("deposit", 0)) > 0 else "")))
		row.add_child(_small("Keep it", func() -> void:
			asking = null
			_build(), "keep"))
		row.add_child(_small("Drop it", func() -> void:
			asking = null
			link.request({"type": "AbandonJob", "job": id})
			_build(), "drop"))
	else:
		if j == state.jobs[0] and not state.job_to.is_empty() and state.job_to != state.destination:
			row.add_child(_small("Set course for %s" % state.job_to["name"], func() -> void: course_chosen.emit(str(state.job_to["body"])), "course"))
		row.add_child(_small("Drop job", func() -> void:
			asking = id
			_build()
			_refocus("keep"), "ask:%s" % id))
	v.add_child(UiKit.line())
	return v


static func _flow() -> HFlowContainer:
	var f := HFlowContainer.new()
	f.add_theme_constant_override("h_separation", 12)
	return f


func _small(words: String, call: Callable, key: String) -> Button:
	var b := UiKit.button(words, call)
	b.set_meta("key", key)
	b.add_theme_font_size_override("font_size", roundi(UiStyle.px(UiStyle.SIZE_SMALL) * TEXT_BOOST))
	for s in ["normal", "hover", "pressed", "focus", "disabled"]:
		var box: StyleBoxFlat = theme.get_stylebox(s, "Button").duplicate()
		box.content_margin_top = 2
		box.content_margin_bottom = 2
		b.add_theme_stylebox_override(s, box)
	return b


func _map() -> void:
	var v := UiKit.vbox(6)
	_page.add_child(v)
	var view := UiMapView.make(state, true)
	view.size_flags_vertical = Control.SIZE_EXPAND_FILL
	view.set_meta("key", "map")
	v.add_child(view)
	var h := UiKit.hbox(16)
	v.add_child(h)
	var name_label := UiKit.label("", "Row")
	var trip := UiKit.wrapped("")
	trip.autowrap_mode = TextServer.AUTOWRAP_OFF
	trip.text_overrun_behavior = TextServer.OVERRUN_TRIM_ELLIPSIS
	h.add_child(name_label)
	h.add_child(trip)
	var choose := func() -> void:
		if UiMapView.is_open(state, view.current) and not UiMapView.is_here(state, view.current) and not UiMapView.is_course(state, view.current):
			course_chosen.emit(view.current)
	var full := _small("Full map", func() -> void: go.emit("map"), "full")
	h.add_child(full)
	# Up from the tab comes to it, and not to the chart, where the arrows go from place to place.
	_tabs["Map"].focus_neighbor_top = _tabs["Map"].get_path_to(full)
	full.tree_exiting.connect(func() -> void: _tabs["Map"].focus_neighbor_top = NodePath())
	var b := _small("Set course", choose, "course")
	h.add_child(b)
	view.accepted.connect(func(_id: String) -> void: choose.call())
	var show := func() -> void:
		var live := UiMapView.live(state, view.current)
		var here := UiMapView.is_here(state, view.current)
		var set := UiMapView.is_course(state, view.current)
		var job := UiMapView.job_elsewhere(state, view.current)
		name_label.text = UiMapView.PLACES[view.current][0]
		var closed := not UiMapView.is_open(state, view.current)
		b.disabled = here or set or closed
		b.text = "You are here" if here else ("Course is set" if set else "Set course")
		trip.theme_type_variation = ""
		if closed:
			trip.text = "Not open yet"
		elif job != "" and not here:
			trip.text = "Your job goes to %s" % job
		elif live.get("trip_min") == null or here:
			trip.text = "" if here else str(live.get("note", ""))
		else:
			trip.text = UiWords.minutes(float(live["trip_min"])) + (", %s fuel" % UiWords.percent(float(live["fuel"])) if live.get("fuel") != null else "")
	view.selected.connect(func(_id: String) -> void: show.call())
	_live.append(func() -> void:
		if link != null: link.look_up_trips()
		show.call())


func _money() -> void:
	var v := UiKit.vbox(8)
	v.add_child(_heading("Money"))
	v.add_child(_fact("You have", func() -> String: return "%s credits" % UiWords.number(float(state.money)) if state.money != null else ""))
	if state.deals.get("open", false):
		var ways := _flow()
		for to: Array in [["Player contracts", "contract"], ["Buy and sell", "trade"]]:
			ways.add_child(_small(to[0], func() -> void: go.emit(to[1]), to[1]))
		v.add_child(ways)
		# Only the two ports have shops, so "Buy and sell" answers no anywhere else.
		v.add_child(UiKit.wrapped("Buy and sell at Corrin Ring or Vantry.", "Quiet"))
	if state.money_log.is_empty():
		v.add_child(UiKit.wrapped("Nothing paid or spent yet.", "Quiet"))
	for m in state.money_log:
		var h := UiKit.hbox(16)
		h.add_child(UiKit.label(str(m.get("when", "")), "Quiet"))
		h.add_child(UiKit.wrapped(str(m.get("text", ""))))
		var n := float(m.get("amount", 0))
		h.add_child(UiKit.label(("+" if n > 0 else "") + UiWords.number(n), "Strong", "good" if n > 0 else ""))
		v.add_child(h)
		v.add_child(UiKit.line())
	_page.add_child(_focus_scroll(v))


## A page with few buttons still scrolls with keys and the controller.
func _focus_scroll(v: Control) -> ScrollContainer:
	var s := UiKit.scroll(v)
	s.focus_mode = Control.FOCUS_ALL
	s.set_meta("key", "scroll")
	s.gui_input.connect(func(e: InputEvent) -> void:
		for d in [["ui_down", 1], ["ui_up", -1]]:
			if e.is_action_pressed(d[0], true):
				var before := s.scroll_vertical
				s.scroll_vertical += 70 * int(d[1])
				if s.scroll_vertical != before:
					s.accept_event())
	return s


func _crew() -> void:
	var v := UiKit.vbox(8)
	v.add_child(_heading("Crew"))
	var others := state.playing.filter(func(p: Dictionary) -> bool: return p["name"] != state.player_name)
	if state.crew.is_empty():
		v.add_child(UiKit.wrapped("You are flying alone." if others.is_empty() else "Nobody is flying with you. Playing now:"))
		for p: Dictionary in others:
			v.add_child(UiKit.fact(p["name"], "" if p.get("hangar") == null else "Hangar %d at Corrin Ring" % (int(p["hangar"]) + 1)))
	for c in state.crew:
		var on: bool = c.get("online", false)
		var h := UiKit.hbox(16)
		var words := UiKit.vbox(0)
		words.size_flags_horizontal = Control.SIZE_EXPAND_FILL
		var extra := PackedStringArray()
		if c.get("you", false): extra.append("you")
		if c.get("leader", false): extra.append("leader")
		words.add_child(UiKit.wrapped(str(c.get("name", "")) + (" (%s)" % ", ".join(extra) if not extra.is_empty() else ""), "Row"))
		var where := PackedStringArray()
		for k in ["where", "doing"]:
			if str(c.get(k, "")) != "": where.append(str(c[k]))
		words.add_child(UiKit.wrapped(". ".join(where), "Quiet"))
		h.add_child(words)
		var word := "Muted" if c.get("name") in state.muted else "Talking" if c.get("talking", false) else "Online" if on else "Offline"
		h.add_child(UiKit.label(word, "Body", "good" if on else "quiet"))
		v.add_child(h)
		v.add_child(UiKit.line())
	# Muting and money are for anyone near, with friends switched on or not.
	v.add_child(_small("People near you", func() -> void: go.emit("nearby"), "nearby"))
	if state.social.get("open", false):
		v.add_child(_small("Friends and party", func() -> void: go.emit("people"), "people"))
	_page.add_child(UiKit.scroll(v))


func _friends() -> void:
	var v := UiKit.vbox(8)
	v.add_child(_heading("Friends"))
	var waiting := UiPeopleScreen.waiting_for(state).size()
	if waiting > 0:
		v.add_child(UiKit.wrapped("%s for you." % UiWords.crates(waiting, "question")))
	v.add_child(_small("Friends and party", func() -> void: go.emit("people"), "people"))
	var friends: Array = state.social["friends"].duplicate()
	friends.sort_custom(func(a: Dictionary, b: Dictionary) -> bool: return a["online"] and not b["online"])
	for f: Dictionary in friends:
		var h := UiKit.hbox(16)
		h.add_child(UiKit.wrapped(f["name"], "Row"))
		h.add_child(UiKit.label("Online" if f["online"] else "Offline", "Body", "good" if f["online"] else "quiet"))
		v.add_child(h)
		v.add_child(UiKit.line())
	_page.add_child(UiKit.scroll(v))


## Events that everyone has a part in, and how the last ones ended.
func _news() -> void:
	var v := UiKit.vbox(10)
	v.add_child(_heading("News"))
	var all: Array = state.news["events"]
	if all.is_empty():
		v.add_child(UiKit.wrapped("Nothing out of the ordinary. If a port needs a hand, you will read it here."))
	for e: Dictionary in all:
		var h := UiKit.hbox(16)
		h.add_child(UiKit.wrapped(e["title"], "Row"))
		var left := UiKit.label("", "Row")
		h.add_child(left)
		v.add_child(h)
		if e["over"]:
			_live.append(func() -> void: left.text = UiWords.ago((state.time - float(e["until"])) / 60.0))
			v.add_child(UiKit.label("It ended well: %s" % e["so_far"] if e["well"] else "It ended badly: only %s" % e["so_far"], "Body", "good" if e["well"] else "danger"))
		else:
			_live.append(func() -> void: left.text = "%s left" % UiWords.minutes(maxf(0.0, float(e["until"]) - state.time) / 60.0))
			v.add_child(UiKit.wrapped(e["about"]))
			v.add_child(UiKit.wrapped(e["helps"], "Strong"))
			var b := UiBar.make(100.0, true)
			b.size_flags_horizontal = Control.SIZE_EXPAND_FILL
			b.value = float(e["share"])
			v.add_child(b)
			v.add_child(UiKit.label(e["so_far"], "Quiet"))
		v.add_child(UiKit.line())
	_page.add_child(_focus_scroll(v))


static func hurt(v: float) -> Array:
	if v >= 0.95: return ["Fine", ""]
	if v >= 0.6: return ["Hurt", "attention"]
	if v >= 0.25: return ["Badly hurt", "danger"]
	return ["Useless", "danger"]


func _health() -> void:
	if state.person.is_empty():
		_plain("Health", "Your suit is not sending any readings.")
		return
	var get_person := func() -> Dictionary: return state.person
	var left := UiKit.vbox(8)
	left.add_child(_heading("Health"))
	left.add_child(_bar_fact("Health", get_person, "health"))
	left.add_child(_bar_fact("Suit air", get_person, "air"))
	left.add_child(_fact("Air around you", func() -> Variant:
		var w: Variant = UiWords.OUTSIDE.get(state.person.get("outside", ""))
		return "" if w == null else [str(w[0]).trim_prefix("Air here is ").capitalize(), w[1]]))
	if state.needs.get("on", false):
		left.add_child(_fact("Temperature", func() -> Variant:
			var n := state.needs
			if n.get("felt") == null: return "No air to feel"
			return ["%d°C" % n["felt"], "" if n["felt"] >= n["coldest"] and n["felt"] <= n["hottest"] else "attention"]))
		left.add_child(_fact("Your suit stands", func() -> String: return "%d to %d°C" % [state.needs["coldest"], state.needs["hottest"]]))
		left.add_child(_fact("Radiation dose", func() -> Variant: return ["%d%%" % state.needs["dose"], "attention" if state.needs["dose"] >= 50 else ""]))
	left.add_child(_fact("Helmet", func() -> String: return "" if state.person.get("helmet") == null else ("On" if state.person["helmet"] else "Off")))
	if state.person.get("suit_leak", false):
		left.add_child(UiKit.label("Your suit is leaking. Patch it.", "Strong", "danger"))
	var right := UiKit.hbox(14)
	var limbs: Dictionary = state.person.get("limbs", {})
	var figure := Control.new()
	figure.custom_minimum_size = Vector2(110, 250)
	figure.mouse_filter = Control.MOUSE_FILTER_IGNORE
	figure.draw.connect(_draw_figure.bind(figure, limbs))
	right.add_child(figure)
	var list := UiKit.vbox(6)
	list.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	for l in LIMBS:
		if limbs.has(l[0]):
			var w := hurt(float(limbs[l[0]]))
			list.add_child(UiKit.fact(l[1], w[0], w[1]))
	if state.needs.get("on", false):
		for k: String in ["food", "water"]:
			list.add_child(_fact(k.capitalize(), func() -> Variant: return ["%d%%" % state.needs[k], "attention" if state.needs[k] <= 10 else ""]))
		list.add_child(_fact("Last hot meal", func() -> String: return "Helps for %d more min" % state.needs["fed"] if state.needs["fed"] > 0 else ""))
	if state.needs.get("cell") != null:
		list.add_child(_fact("Suit charge", func() -> String: return "%d%%" % state.needs["cell"] if state.needs.get("cell") != null else ""))
	right.add_child(list)
	_two(left, right, 0.9)


static func _draw_figure(c: Control, limbs: Dictionary) -> void:
	# Seen from the front, so the left arm is on the right of the picture.
	var shapes := {
		"head": [Vector2(55, 22), Vector2(26, 32)], "chest": [Vector2(55, 86), Vector2(42, 84)],
		"left_arm": [Vector2(91, 92), Vector2(15, 92)], "right_arm": [Vector2(19, 92), Vector2(15, 92)],
		"left_leg": [Vector2(67, 188), Vector2(18, 108)], "right_leg": [Vector2(43, 188), Vector2(18, 108)],
	}
	for k in shapes:
		var v := float(limbs.get(k, 1.0))
		var w := hurt(v)
		var col := UiStyle.FILL if w[1] == "" else UiStyle.tone(w[1])
		var s := StyleBoxFlat.new()
		s.bg_color = Color(col, 0.1 if w[1] == "" else 0.55)
		s.border_color = col
		s.set_border_width_all(2)
		s.set_corner_radius_all(12 if k == "head" else 7)
		c.draw_style_box(s, Rect2(shapes[k][0] - shapes[k][1] * 0.5, shapes[k][1]))


func _ship() -> void:
	var all := UiKit.button("Your ships", func() -> void: go.emit("ships"))
	all.set_meta("key", "ships")
	if state.ship.is_empty():
		var v := UiKit.vbox(12)
		if state.mine.is_empty():
			v.add_child(_heading("Ship"))
			v.add_child(UiKit.wrapped("You have no ship nearby. You can see where yours are, and have one brought to the port you are at."))
		else:
			v.add_child(_heading(str(state.mine["name"])))
			v.add_child(_fact("Where", func() -> String: return _ship_place()))
			v.add_child(_fact("From you", func() -> String: return UiWords.distance(float(state.mine.get("distance", 0.0)))))
			v.add_child(UiKit.wrapped("The marker called Your ship leads back to her.", "Quiet"))
		for s: Dictionary in state.fleet.get("ships", []):
			v.add_child(UiKit.fact(UiShipsScreen.title_of(s["model"]), UiShipsScreen.line_of(s, state.fleet.get("port"))))
		v.add_child(all)
		_page.add_child(UiKit.scroll(v))
		return
	var get_ship := func() -> Dictionary: return state.ship
	var left := UiKit.vbox(8)
	left.add_child(_heading(str(state.ship.get("name", "Ship"))))
	left.add_child(_fact("Where", func() -> String: return _ship_place()))
	for b in [["Hull", "hull"], ["Shield", "shield"], ["Fuel", "fuel"]]:
		left.add_child(_bar_fact(b[0], get_ship, b[1]))
	left.add_child(_fact("Heat", func() -> Variant:
		var h: Variant = state.ship.get("heat")
		return "" if h == null else [UiWords.percent(float(h)), "danger" if float(h) > 0.9 else ("attention" if float(h) > 0.85 else "")]))
	left.add_child(_fact("Landing reserve", func() -> String: return "%s kg" % UiWords.number(float(state.ship["reserve_kg"])) if state.ship.get("reserve_kg") != null else ""))
	var cargo: Dictionary = state.ship.get("cargo", {})
	if cargo.has("crates"):
		left.add_child(UiKit.fact("Crates", "%d of %d" % [cargo["crates"], cargo["room"]] if cargo.has("room") else str(cargo["crates"])))
	var parts: Array = state.ship.get("parts", [])
	if parts.is_empty(): # she answers to whoever sits at her levers
		if state.ship.get("fuel") == null:
			left.add_child(UiKit.wrapped("Her fuel, hull and parts show from the pilot's seat.", "Quiet"))
		left.add_child(all)
		_page.add_child(UiKit.scroll(left))
		return
	var right := UiKit.vbox(6)
	right.add_child(UiKit.label("Parts", "Heading"))
	for p in parts:
		var v := float(p.get("state", 1.0))
		var note := str(p.get("note", ""))
		var words := (note + ", " if note != "" else "") + UiWords.percent(v)
		if p.get("plain", false) and (note != "" or v >= 1.0): # whole or gone, with nothing in between
			words = note if note != "" else "Good"
		right.add_child(UiKit.fact(str(p.get("name", "")), words, "danger" if v < 0.3 else ("attention" if v < 0.7 else "")))
	right.add_child(all)
	_two(left, right, 1.1)
