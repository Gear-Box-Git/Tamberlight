class_name UiBeginScreen
extends UiScreen
## A new player's first job, and the small ship that comes with it. The server says what there is to
## choose from in `state.begin`, and empties it once one is taken, which closes this.

const WAIT_S := 8.0

var chosen := "" ## key of the entry
var waiting := false
var answer := "" ## why the last request failed

var _rows: VBoxContainer
var _detail: VBoxContainer
var _foot: VBoxContainer
var _start: Button
var _waited := 0.0
var _mouse_press := false


func build() -> void:
	var v := UiKit.vbox(26)
	body.add_child(v)
	var titles := UiKit.vbox(0)
	titles.add_child(UiKit.wrapped("Choose your first job", "Title"))
	titles.add_child(UiKit.wrapped("It comes with a small ship of your own. You can take any other work later."))
	v.add_child(titles)
	var columns := UiKit.hbox(42)
	columns.size_flags_vertical = Control.SIZE_EXPAND_FILL
	v.add_child(columns)
	_rows = UiKit.vbox(0)
	var list := UiKit.scroll(_rows)
	list.size_flags_stretch_ratio = 430.0
	columns.add_child(list)
	var right := UiKit.vbox(12)
	right.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	right.size_flags_stretch_ratio = 650.0
	columns.add_child(right)
	_detail = UiKit.vbox(8)
	right.add_child(UiKit.scroll(_detail))
	_foot = UiKit.vbox(8)
	right.add_child(_foot)

	hint("", "Choose", "Enter")
	hint("menu", "Back")
	if controls != null:
		controls.device_changed.connect(_on_device)
		_on_device(controls.device)
	if not state.changed.is_connected(_on_changed):
		state.changed.connect(_on_changed)
		if link != null: # a screen can be drawn with no game behind it
			link.answered.connect(_on_answered)
		UiSettings.shared().changed.connect(_on_setting)
	refresh()


func _exit_tree() -> void:
	if controls != null and controls.device_changed.is_connected(_on_device):
		controls.device_changed.disconnect(_on_device)


func first_focus() -> void:
	if not is_inside_tree():
		return
	for r in _rows.get_children():
		if r is UiFillButton and str(r.get_meta("key")) == chosen:
			r.grab_focus()
			return
	super()


func refresh() -> void:
	var f := get_viewport().gui_get_focus_owner() if is_inside_tree() else null
	var held := str(f.get_meta("key", "")) if f != null and is_ancestor_of(f) else ""
	if _entry(chosen).is_empty():
		chosen = str(state.begin[0].get("key", "")) if not state.begin.is_empty() else ""
		answer = ""
	UiKit.clear(_rows)
	for e: Dictionary in state.begin:
		_rows.add_child(_row(e))
	_fill_detail()
	if held == "start" and not _start.disabled:
		_start.grab_focus()
	elif held != "":
		first_focus.call_deferred()


func _entry(key: String) -> Dictionary:
	for e: Dictionary in state.begin:
		if str(e.get("key", "")) == key:
			return e
	return {}


func _row(e: Dictionary) -> Control:
	var words := UiKit.vbox(2)
	words.add_child(UiKit.wrapped(str(e.get("title", "")), "Row"))
	words.add_child(UiKit.wrapped(str(e.get("ship", ""))))
	var key := str(e.get("key", ""))
	var b := UiFillButton.make(words, func() -> void:
		_choose(key)
		if not _mouse_press and not _start.disabled:
			_start.grab_focus(), key)
	b.gui_input.connect(func(i: InputEvent) -> void: _mouse_press = i is InputEventMouse)
	b.focus_entered.connect(func() -> void: _choose(key))
	b.toggle_mode = true
	b.button_pressed = key == chosen
	return b


func _choose(key: String) -> void:
	if key != chosen:
		chosen = key
		answer = ""
		_fill_detail()
	for r in _rows.get_children():
		if r is UiFillButton:
			r.set_pressed_no_signal(str(r.get_meta("key")) == key)


## Only what the server told us: a missing fact is left out.
func _fill_detail() -> void:
	UiKit.clear(_detail)
	var e := _entry(chosen)
	if e.is_empty():
		_detail.add_child(UiKit.wrapped("There is nothing to choose.", "Quiet"))
		_show_foot()
		return
	_words(str(e.get("title", "")), "Heading")
	_words(str(e.get("about", "")))
	_detail.add_child(UiKit.line())
	if e.has("ship"):
		var maker := str(e.get("maker", ""))
		_words("Your ship: %s%s" % [e["ship"], ", made by " + maker if maker != "" else ""], "Strong")
	_words(str(e.get("ship_about", "")))
	if e.has("length"):
		_detail.add_child(UiKit.fact("Length", "%s m" % UiWords.number(float(e["length"]))))
	if e.has("places"):
		_detail.add_child(UiKit.fact("Crate places", str(int(e["places"]))))
	if e.has("seats"):
		_detail.add_child(UiKit.fact("Seats", str(int(e["seats"]))))
	if str(e.get("job", "")) != "":
		var gap := Control.new()
		gap.custom_minimum_size.y = 8
		_detail.add_child(gap)
		_words("First job: %s" % e["job"], "Strong")
		_words(str(e.get("job_about", "")))
		if e.has("pay"):
			_detail.add_child(UiKit.fact("Pays", UiWords.credits(int(e["pay"]))))
	_show_foot()


func _words(text: String, style := "Body") -> void:
	if text != "":
		_detail.add_child(UiKit.wrapped(text, style))


## "Start as a courier"
func _verb() -> String:
	var title := str(_entry(chosen).get("title", "")).to_lower()
	return "Start as %s %s" % ["an" if title.left(1) in ["a", "e", "i", "o", "u"] else "a", title]


func _show_foot() -> void:
	var had := _start != null and is_instance_valid(_start) and _start.has_focus()
	UiKit.clear(_foot)
	if answer != "":
		var l := UiKit.wrapped(answer)
		l.add_theme_color_override("font_color", UiStyle.attention())
		_foot.add_child(l)
	if _entry(chosen).is_empty():
		_start = UiKit.button("Back", close)
	else:
		_start = UiKit.button("Asking to start" if waiting else _verb(), start)
	_start.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	_start.set_meta("key", "start")
	_foot.add_child(_start)
	# Godot does not look for a button from a row far up or down the list, so say it outright.
	for r in _rows.get_children():
		if r is UiFillButton:
			r.focus_neighbor_right = r.get_path_to(_start)
	if had:
		_start.grab_focus()


func start() -> void:
	if waiting or _entry(chosen).is_empty():
		return
	if not state.retrying: # else nothing is sent, and `request` says why
		waiting = true
		_waited = 0.0
		answer = ""
	link.request({"type": "Begin", "start": chosen})
	_show_foot()


func _on_changed(part: String) -> void:
	if part != "begin" or not is_inside_tree():
		return
	waiting = false
	if state.begin.is_empty():
		close()
	else:
		refresh()


func _on_answered(refusal: String) -> void:
	if waiting and refusal != "":
		waiting = false
		answer = UiWords.refusal(refusal)
		_show_foot()


func _process(dt: float) -> void:
	if waiting:
		_waited += dt
		if _waited > WAIT_S:
			waiting = false
			answer = "No answer yet. You can try again."
			_show_foot()


## Back from the button returns to the list first.
func back() -> bool:
	if _start != null and _start.has_focus() and not state.begin.is_empty():
		first_focus()
		return true
	return false


func _on_device(d: String) -> void:
	var h := hints.get_child(0) as UiKeyHint
	h.fixed = "Enter" if d == "keys" else ("A" if d == "pad" else "Button 1")
	h.refresh()


func _on_setting(key: String) -> void:
	if key in ["text_scale", "colours"]:
		_exit_tree()
		UiKit.clear(body)
		UiKit.clear(hints)
		build()
		first_focus.call_deferred()
