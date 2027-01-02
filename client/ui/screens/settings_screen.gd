class_name UiSettingsScreen
extends UiScreen
## Settings, built from UiSettings.SPEC, and the page where every action can be rebound.

const KEYS_PAGE := "Keys and buttons"
const DEVICE_WORDS := {"keys": "Keyboard and mouse", "pad": "Controller", "stick": "Flight stick"}
const LISTEN_SECONDS := 8.0

var page := ""
var device := "keys"
var confirm: UiPauseScreen.Confirm
var rows := {} ## setting key or action id -> Row on the open page

var _pages := {}
var _list: VBoxContainer
var _right: VBoxContainer
var _about: Label
var _preview: VBoxContainer
var _note: Label
var _missing: Label
var _to_missing: Button ## goes to the first action with nothing set
var _reset: Button
var _device_buttons := {}
var _first_stick: Button
var _dirty := false
var _save_in := 0.0

var _listening := ""
var _listen_left := 0.0
var _ended_frame := -10
var _first := "" # a controller or stick button held down, waiting for its partner
var _rest := {} # "device/axis" -> where it was when we began


func build() -> void:
	var v := UiKit.vbox(18)
	body.add_child(v)
	v.add_child(UiKit.label("Settings", "Title"))
	var cols := UiKit.hbox(40)
	cols.size_flags_vertical = Control.SIZE_EXPAND_FILL
	v.add_child(cols)

	var names := UiKit.vbox(0)
	var side := UiKit.scroll(names)
	side.size_flags_stretch_ratio = 0.42
	cols.add_child(side)
	var group := ButtonGroup.new()
	for p in page_names():
		var b := UiKit.button(p, open_page.bind(p), "RowButton")
		b.toggle_mode = true
		b.button_group = group
		b.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
		b.focus_entered.connect(open_page.bind(p))
		names.add_child(b)
		_pages[p] = b

	_list = UiKit.vbox(0)
	cols.add_child(UiKit.scroll(_list))

	_right = UiKit.vbox(16)
	var aside := UiKit.scroll(_right)
	aside.size_flags_stretch_ratio = 0.5
	cols.add_child(aside)
	_about = UiKit.wrapped("")
	_right.add_child(_about)
	_note = UiKit.wrapped("")
	_right.add_child(_note)
	_missing = UiKit.wrapped("")
	_right.add_child(_missing)
	_to_missing = UiKit.button("", func() -> void: rows[UiBindings.shared().unbound(device)[0]].grab_focus())
	_to_missing.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	_right.add_child(_to_missing)
	_preview = UiKit.vbox(10)
	_right.add_child(_preview)

	show_hints([["Enter", "A", "Change"], ["Left / Right", "D-pad", "Adjust"],
		["Page Up / Down", "LB / RB", "Other pages"], ["Esc", "B", "Back"]])
	UiSettings.shared().changed.connect(_on_changed)
	UiBindings.shared().changed.connect(_on_bindings)
	Input.joy_connection_changed.connect(_on_plugged)
	if controls != null and controls.device in DEVICE_WORDS:
		device = controls.device
	open_page(page_names()[0])
	if controls != null:
		controls.device_changed.connect(_on_held)


static func page_names() -> Array[String]:
	var out := UiSettings.pages()
	out.insert(out.find("Controls") + 1, KEYS_PAGE)
	return out


func first_focus() -> void:
	if is_inside_tree() and not is_instance_valid(confirm):
		_pages[page].grab_focus()


func _exit_tree() -> void:
	_save()


func _process(dt: float) -> void:
	if _dirty:
		_save_in -= dt
		if _save_in <= 0.0:
			_save()
	if _listening != "":
		_listen_left -= dt
		if _listen_left <= 0.0:
			if _first != "":
				_finish(_first)
			else:
				_stop_listening("Nothing was pressed, so nothing changed.")
		else:
			_show_listening()


## Also accepts "keys" and "bindings", for the pause menu's Controls entry.
func open_page(p: String) -> void:
	if p in ["keys", "bindings"]:
		p = KEYS_PAGE
	if p == page or not _pages.has(p):
		return
	if _listening != "":
		_stop_listening("")
	page = p
	_pages[p].button_pressed = true
	_fill()


## True when "back" closed a question or a listen, and the screen should stay.
func back() -> bool:
	if _listening != "":
		_stop_listening("Cancelled. Nothing changed.")
		return true
	# The same Esc press can also arrive as the menu action a frame later.
	if Engine.get_process_frames() - _ended_frame <= 2:
		return true
	return UiPauseScreen.Confirm.dismiss(confirm)


## While true, the root must not act on any key: the player is choosing one.
func is_listening() -> bool:
	return _listening != "" or Engine.get_process_frames() - _ended_frame <= 2


func _fill() -> void:
	rows.clear()
	_device_buttons.clear()
	UiKit.clear(_list)
	_note.text = ""
	_about.text = ""
	if page == KEYS_PAGE:
		_fill_keys()
	else:
		for k in UiSettings.SPEC:
			if UiSettings.SPEC[k][0] == page:
				var r := Row.setting(k)
				r.adjust.connect(_adjust.bind(k))
				r.focus_entered.connect(_explain.bind(k))
				r.mouse_entered.connect(_explain.bind(k))
				_list.add_child(r)
				rows[k] = r
	var gap := Control.new()
	gap.custom_minimum_size.y = 16
	_list.add_child(gap)
	_reset = UiKit.button("Put this page back to standard", _ask_reset)
	_reset.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	_list.add_child(_reset)
	_fill_preview()
	_show_missing()
	(_list.get_parent() as ScrollContainer).scroll_vertical = 0
	# Up from the first row, and right from the page list, go where you expect.
	var first: Control = _device_buttons[device] if page == KEYS_PAGE else rows.values()[0]
	if page != KEYS_PAGE:
		first.focus_neighbor_top = first.get_path_to(_pages[page])
	for p in _pages:
		_pages[p].focus_neighbor_right = _pages[p].get_path_to(first)


func _explain(key: String) -> void:
	var s: Array = UiSettings.SPEC[key]
	_about.text = s[5] if s[5] != "" else s[1] + "."


func _adjust(by: int, exact: float, key: String) -> void:
	var s: Array = UiSettings.SPEC[key]
	var now: Variant = UiSettings.shared().get_value(key)
	var next: Variant = now
	match s[3]:
		"switch": next = not now
		"range": next = lerpf(s[4][0], s[4][1], exact) if exact >= 0.0 else clampf(now + by * s[4][2], s[4][0], s[4][1])
		"choice":
			var all: Array = s[4].keys()
			next = all[posmod(all.find(now) + (by if by != 0 else 1), all.size())]
	if key == "layout":
		_ask_layout(next)
	else:
		UiSettings.shared().set_value(key, next)


func _ask_layout(next: String) -> void:
	var words: String = UiSettings.SPEC["layout"][4][next]
	confirm = UiPauseScreen.Confirm.ask(self, "Use the layout \"%s\"?" % words,
		"This replaces every key and mouse button, including ones you chose yourself. Your controller and flight stick stay as they are.",
		"Replace my keys", func() -> void:
			UiSettings.shared().set_value("layout", next)
			UiBindings.shared().reset("keys", next))


func _ask_reset() -> void:
	if page == KEYS_PAGE:
		confirm = UiPauseScreen.Confirm.ask(self, "Put %s back to standard?" % DEVICE_WORDS[device].to_lower(),
			"Your own choices for this device are lost. Other devices stay as they are.", "Put back", func() -> void:
				UiBindings.shared().reset(device, UiSettings.shared().get_value("layout")))
		return
	var text := "Every setting on the page \"%s\" goes back to how it came." % page
	var was: String = UiSettings.shared().get_value("layout")
	if page == "Controls" and was != "standard":
		text += " That includes the two-handed keyboard layout, which replaces your keys."
	confirm = UiPauseScreen.Confirm.ask(self, "Put this page back to standard?", text, "Put back", func() -> void:
		UiSettings.shared().reset(page)
		if page == "Controls" and was != "standard":
			UiBindings.shared().reset("keys"))


func _on_changed(key: String) -> void:
	_mark()
	if rows.has(key):
		rows[key].refresh()
	if key in ["text_scale", "colours"]:
		for r: Row in rows.values():
			r.refresh()
	if key in ["colours", "subtitles", "subtitle_plate", "text_scale"]:
		_fill_preview()


func _on_bindings() -> void:
	_mark()
	if page == KEYS_PAGE:
		for r: Row in rows.values():
			r.refresh()
	_show_missing()


func _mark() -> void:
	_dirty = true
	_save_in = 0.5


func _save() -> void:
	if not _dirty: return
	_dirty = false
	if UiSettings.shared().save_file() != OK or UiBindings.shared().save_file() != OK:
		if is_inside_tree():
			_say("Your settings could not be saved to disk.", "danger")


func _fill_preview() -> void:
	UiKit.clear(_preview)
	if page != "Reading": return
	_preview.add_child(UiKit.line())
	_preview.add_child(UiKit.label("Preview", "Small"))
	var opts := UiSettings.shared()
	if opts.get_value("subtitles"):
		var said := UiKit.wrapped("Ari: I will watch the ramp.", "HudBody")
		if opts.get_value("subtitle_plate"):
			var plate := PanelContainer.new()
			plate.theme_type_variation = "Plate"
			plate.add_child(said)
			_preview.add_child(plate)
		else:
			_preview.add_child(said)
	else:
		_preview.add_child(UiKit.wrapped("Subtitles are off", "Quiet"))
	for w in [["Good", "good"], ["Attention", "attention"], ["Danger", "danger"], ["Best price", "best"]]:
		_preview.add_child(UiKit.label(w[0], "Strong", w[1]))


# --- Keys and buttons ---

func _fill_keys() -> void:
	var tabs := HFlowContainer.new()
	tabs.add_theme_constant_override("h_separation", 10)
	tabs.add_theme_constant_override("v_separation", 10)
	var group := ButtonGroup.new()
	for d in UiBindings.DEVICES:
		var b := UiKit.button(DEVICE_WORDS[d], _pick_device.bind(d))
		b.toggle_mode = true
		b.button_group = group
		b.button_pressed = d == device
		tabs.add_child(b)
		_device_buttons[d] = b
	_list.add_child(tabs)
	if device == "stick":
		_list_sticks()
	for c in UiActions.CONTEXT_WORDS:
		var head := UiKit.label(UiActions.CONTEXT_WORDS[c], "Heading")
		head.custom_minimum_size.y = UiStyle.px(UiStyle.SIZE_HEADING) * 2.0
		head.vertical_alignment = VERTICAL_ALIGNMENT_BOTTOM
		_list.add_child(head)
		for id in UiActions.ALL:
			if UiActions.ALL[id][0] == c and id not in UiActions.NOT_YET:
				var r := Row.action(id, device)
				r.adjust.connect(func(by: int, _exact: float) -> void:
					if by == 0: listen(id))
				r.wipe.connect(_wipe.bind(id))
				_list.add_child(r)
				rows[id] = r
	_bind_words()


## What is plugged in, and which of several the usual buttons are for.
func _list_sticks() -> void:
	var here := UiSticks.here()
	for s: Array in here:
		_list.add_child(UiKit.fact("Device %d" % s[0] if here.size() > 1 else "Connected", s[1]))
	if here.is_empty():
		_list.add_child(UiKit.wrapped("No flight stick is connected.", "Quiet"))
	if here.size() < 2:
		return
	_list.add_child(UiKit.wrapped("The usual buttons are for device 1, which should be your stick. Set the others yourself: choose Engines up and push your lever forward, or Turn left and press a pedal.", "Quiet"))
	_first_stick = UiKit.button("Make %s device 1" % here[1][1], func() -> void:
		UiSticks.next_first()
		_mark()
		_fill()
		_first_stick.grab_focus())
	_first_stick.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	_list.add_child(_first_stick)


func _on_plugged(_device: int, _on: bool) -> void:
	if page == KEYS_PAGE and device == "stick" and _listening == "":
		_fill.call_deferred()


func _on_held(_d: String) -> void:
	if page == KEYS_PAGE:
		_bind_words()


## How to clear a row depends on what is in hand, how to pair buttons on what is being set.
func _bind_words() -> void:
	var held := controls.device if controls != null else "keys"
	_about.text = "Choose an action, then press what you want for it. %s clears it." % {"keys": "Delete", "pad": "X", "stick": "Button 3"}[held]
	if device != "keys":
		_about.text += " To use two buttons together, hold the first and press the second."


func _pick_device(d: String) -> void:
	if d == device: return
	device = d
	_fill()
	_device_buttons[d].grab_focus()


func _wipe(id: String) -> void:
	if id == "menu" and device == "keys":
		_say("The menu always needs a key.", "attention")
		return
	UiBindings.shared().bind(id, device, "")
	_say("%s is now empty." % UiActions.words(id))


func listen(id: String) -> void:
	_listening = id
	_listen_left = LISTEN_SECONDS
	_first = ""
	_rest.clear()
	for joy in Input.get_connected_joypads():
		for a in JOY_AXIS_MAX:
			_rest["%d/%d" % [joy, a]] = Input.get_joy_axis(joy, a)
	_show_listening()


func _show_listening() -> void:
	var r: Row = rows.get(_listening)
	if r == null: return
	r.show_value(("%s + ..." % UiBindings.describe(_first)) if _first != "" else "Press now, %d" % ceili(_listen_left))
	var cancel := "Esc cancels, or wait." if controls == null or controls.device == "keys" else "Wait, and nothing changes."
	_say("%s: waiting for your %s. %s" % [UiActions.words(_listening), DEVICE_WORDS[device].to_lower(), cancel])


func _stop_listening(note: String) -> void:
	var id := _listening
	_listening = ""
	_first = ""
	_ended_frame = Engine.get_process_frames()
	if rows.has(id):
		rows[id].refresh()
	_say(note)


func _finish(binding: String) -> void:
	var id := _listening
	var hit := UiBindings.shared().bind(id, device, binding)
	_stop_listening("")
	var word := UiBindings.describe(binding)
	if UiBindings.shared().get_binding(id, device) != binding:
		_say("%s always opens the menu. Choose another." % word, "attention")
	elif hit.is_empty():
		_say("%s is now %s." % [UiActions.words(id), word], "good")
	else:
		_say("%s is now %s. That took it from: %s." % [UiActions.words(id), word, ", ".join(hit.map(UiActions.words))], "attention")


func _input(event: InputEvent) -> void:
	if _listening == "":
		if confirm != null and is_instance_valid(confirm): return
		var step := 0
		if event.is_action_pressed("ui_page_down"): step = 1
		elif event.is_action_pressed("ui_page_up"): step = -1
		elif event is InputEventJoypadButton and event.pressed and UiSticks.is_pad(event):
			step = {JOY_BUTTON_RIGHT_SHOULDER: 1, JOY_BUTTON_LEFT_SHOULDER: -1}.get(event.button_index, 0)
		if step != 0:
			var all := page_names()
			open_page(all[posmod(all.find(page) + step, all.size())])
			_pages[page].grab_focus()
			get_viewport().set_input_as_handled()
		return
	if event is InputEventMouseMotion:
		return
	get_viewport().set_input_as_handled()
	hear(event)


## One raw event while listening.
func hear(event: InputEvent) -> void:
	if event is InputEventKey and event.pressed and not event.echo \
			and KEY_ESCAPE in [event.physical_keycode, event.keycode] and not (_listening == "menu" and device == "keys"):
		_stop_listening("Cancelled. Nothing changed.")
		return
	var r := UiBindings.read(event)
	if r.is_empty(): return
	var kind: String = r["device"]
	if ("keys" if kind in ["key", "mouse"] else kind) != device: return
	if r.has("axis"):
		# A real push: far out, and far from where the lever was resting.
		var v: float = r["strength"]
		if absf(v) < 0.6 or absf(v - _rest.get("%d/%d" % [event.device, event.axis], 0.0)) < 0.5: return
		_finish(_pair(kind, "%s%s" % [r["input"], "+" if v > 0.0 else "-"]))
		return
	var b := "%s:%s" % [kind, r["input"]]
	if r["strength"] > 0.0:
		if kind in ["key", "mouse"]:
			if not UiBindings.parse(b).is_empty():
				_finish(b)
			else:
				_say("That key cannot be used. Try another.", "attention")
		elif _first != "":
			_finish(_pair(kind, r["input"]))
		else:
			_first = b
			_show_listening()
	elif b == _first:
		_finish(b)


func _pair(kind: String, input: String) -> String:
	return "%s:%s" % [kind, input] if _first == "" or _first == "%s:%s" % [kind, input] else "%s+%s" % [_first, input]


func _say(text: String, tone := "") -> void:
	_note.text = text
	_note.add_theme_color_override("font_color", UiStyle.tone(tone))


func _show_missing() -> void:
	var none := UiBindings.shared().unbound(device) if page == KEYS_PAGE else ([] as Array[String])
	_missing.visible = not none.is_empty()
	_to_missing.visible = not none.is_empty()
	if none.is_empty(): return
	_missing.text = "Nothing set for: %s." % ", ".join(none.map(UiActions.words))
	_missing.add_theme_color_override("font_color", UiStyle.attention())
	_to_missing.text = "Go to %s" % UiActions.words(none[0])


## One line of a page: words on the left, value on the right. Takes focus as a whole, so
## left and right change it and the row can be found with any device.
class Row:
	extends PanelContainer

	signal adjust(by: int, exact: float) ## by is -1, 0 (accept) or 1; exact is 0..1, or -1
	signal wipe

	var key := ""
	var kind := ""
	var device := ""
	var _value: Label
	var _bar: UiBar
	var _slide: Control
	var _hover := false

	static func setting(k: String) -> Row:
		var r := Row.new()
		r.key = k
		r.kind = UiSettings.SPEC[k][3]
		r._make(UiSettings.SPEC[k][1])
		return r

	static func action(id: String, d: String) -> Row:
		var r := Row.new()
		r.key = id
		r.kind = "bind"
		r.device = d
		r._make(UiActions.words(id))
		return r

	func _make(words: String) -> void:
		focus_mode = Control.FOCUS_ALL
		size_flags_horizontal = Control.SIZE_EXPAND_FILL
		var h := UiKit.hbox(14)
		h.mouse_filter = Control.MOUSE_FILTER_IGNORE
		add_child(h)
		h.add_child(UiKit.wrapped(words, "Body"))
		if kind == "range":
			_slide = Control.new()
			_slide.custom_minimum_size = Vector2(130, 20)
			_slide.size_flags_vertical = Control.SIZE_SHRINK_CENTER
			_bar = UiBar.make(130, true)
			_bar.position.y = 8
			_bar.size = Vector2(130, 4)
			_slide.add_child(_bar)
			_slide.gui_input.connect(_drag)
			h.add_child(_slide)
		elif kind == "choice":
			h.add_child(_arrow("‹", -1))
		_value = UiKit.label("", "Strong")
		_value.horizontal_alignment = HORIZONTAL_ALIGNMENT_RIGHT
		h.add_child(_value)
		if kind == "choice":
			h.add_child(_arrow("›", 1))
		focus_entered.connect(_style)
		focus_exited.connect(_style)
		mouse_entered.connect(func() -> void:
			_hover = true
			_style())
		mouse_exited.connect(func() -> void:
			_hover = false
			_style())
		refresh()
		_style()

	func _arrow(text: String, by: int) -> Label:
		var l := UiKit.label(text, "Row")
		l.custom_minimum_size.x = 24
		l.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
		l.mouse_filter = Control.MOUSE_FILTER_STOP
		l.gui_input.connect(func(e: InputEvent) -> void:
			if e is InputEventMouseButton and e.pressed and e.button_index == MOUSE_BUTTON_LEFT:
				l.accept_event()
				grab_focus()
				adjust.emit(by, -1.0))
		return l

	func refresh() -> void:
		if kind == "bind":
			show_value(UiBindings.shared().glyph(key, device))
			_value.add_theme_color_override("font_color", UiStyle.attention() if UiBindings.shared().get_binding(key, device) == "" else UiStyle.TEXT)
			return
		var v: Variant = UiSettings.shared().get_value(key)
		var extra: Variant = UiSettings.SPEC[key][4]
		match kind:
			"switch": show_value("On" if v else "Off")
			"choice":
				show_value(extra[v])
				if key == "graphics" and v == "auto":
					show_value("Chosen for you: %s" % extra[Quality.shared().preset()])
			"range":
				_value.custom_minimum_size.x = UiStyle.px(62)
				_bar.value = inverse_lerp(extra[0], extra[1], v)
				if extra[3] == "%": show_value(UiWords.percent(v))
				elif key == "fps_cap" and v == 0.0: show_value("No limit")
				elif key == "radio_number": show_value(str(roundi(v)) if v > 0.0 else "Off")
				else: show_value("%d%s%s" % [roundi(v), "" if extra[3] == "°" else " ", extra[3]])

	func show_value(text: String) -> void:
		_value.text = text

	func value_text() -> String:
		return _value.text

	func _style() -> void:
		add_theme_stylebox_override("panel", UiStyle._row(
			UiStyle.TINT if has_focus() else Color(1, 1, 1, 0.07 if _hover else 0.0), has_focus()))

	func _drag(e: InputEvent) -> void:
		if (e is InputEventMouseButton and e.pressed and e.button_index == MOUSE_BUTTON_LEFT) \
				or (e is InputEventMouseMotion and e.button_mask & MOUSE_BUTTON_MASK_LEFT):
			_slide.accept_event()
			grab_focus()
			adjust.emit(0, clampf(e.position.x / _slide.size.x, 0, 1))

	func _gui_input(e: InputEvent) -> void:
		if e is InputEventMouseButton:
			if e.pressed and e.button_index == MOUSE_BUTTON_LEFT:
				accept_event()
				if kind != "range": adjust.emit(0, -1.0)
			return
		var by := 0
		if e.is_action_pressed("ui_accept"):
			accept_event()
			if kind != "range": adjust.emit(0, -1.0)
		elif kind == "bind":
			if (e is InputEventKey and e.pressed and e.keycode == KEY_DELETE) \
					or (e is InputEventJoypadButton and e.pressed and e.button_index == JOY_BUTTON_X):
				accept_event()
				wipe.emit()
			return
		elif e.is_action_pressed("ui_left", true): by = -1
		elif e.is_action_pressed("ui_right", true): by = 1
		if by != 0:
			accept_event()
			adjust.emit(by, -1.0)
