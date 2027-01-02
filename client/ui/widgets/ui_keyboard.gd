class_name UiKeyboard
extends Control
## Keys on the screen, for a player with only a controller or a flight stick.
##
## `UiRoot` adds one, above everything. It comes up by itself when a text field is accepted with a controller or stick,
## writes into that field as typing would, and goes when Done or cancel is pressed, or a real keyboard is typed on.
## The field keeps the focus. The keys have a mark of their own, so a screen that builds its fields anew under us
## loses nothing: the new field with the same "key" meta is taken on.
##
## A field may carry these metas: "keyboard_title" (a Callable giving words above the text), "keyboard_extra"
## ([Callable giving the words of one more key or "", Callable it presses]) and "keyboard_cancel" (a Callable).

const ROWS := ["1234567890-", "qwertyuiop_", "asdfghjkl':", "zxcvbnm,.?!", "[]()/@#+=;\""]
const WAIT := 0.4 ## seconds a direction or delete is held before it repeats
const AGAIN := 0.09
const TILT := 0.6 ## how far a stick must lean to count as a direction
const WAYS := {JOY_BUTTON_DPAD_LEFT: Vector2i.LEFT, JOY_BUTTON_DPAD_RIGHT: Vector2i.RIGHT, JOY_BUTTON_DPAD_UP: Vector2i.UP, JOY_BUTTON_DPAD_DOWN: Vector2i.DOWN}
const LOST_FRAMES := 5 ## how long a field that was built anew has to turn up

var controls: UiControls
var sound: UiSound
var field: LineEdit
var rows: Array = [] ## of Arrays of Button, as they stand on the screen
var at := Vector2i.ZERO ## the marked key: x along its row, y the row
var shift := 0 ## 0 off, 1 for the next letter, 2 until pressed again

var _key := "" # the field's "key" meta
var _closed_frame := -10
var _preview: Label
var _grid: VBoxContainer
var _title: Label
var _shift_button: Button
var _extra: Button
var _across := 0.0 # the place along the rows that up and down keep to
var _held := Vector2i.ZERO # the direction held
var _deleting := -1 # the button that is holding delete down
var _wait := 0.0
var _lean := Vector2.ZERO
var _lost := 0


static func make(c: UiControls, s: UiSound = null) -> UiKeyboard:
	var k := UiKeyboard.new()
	k.controls = c
	k.sound = s
	k.visible = false
	k.mouse_filter = Control.MOUSE_FILTER_STOP # the screen below is not to be clicked meanwhile
	return k


func _ready() -> void:
	theme = UiStyle.theme()
	set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)


func is_open() -> bool:
	return visible


## Whether a press on this frame was for the keys, and so for nobody else.
func took_the_press() -> bool:
	return visible or _closed_frame == Engine.get_process_frames()


func open(e: LineEdit) -> void:
	if visible and field == e:
		return
	shift = 0
	_held = Vector2i.ZERO
	_deleting = -1
	_lean = Vector2.ZERO
	_lost = 0
	_take(e)
	_build()
	visible = true
	at = Vector2i(0, 1)
	_across = 0.0
	_show()


## `refocus` gives the field the focus back, if the screen moved it meanwhile.
func close(refocus := false) -> void:
	if not visible:
		return
	visible = false
	_closed_frame = Engine.get_process_frames()
	if _usable(field):
		field.unedit() # so that the directions lead on from it
		if refocus and not field.has_focus():
			field.grab_focus()
	field = null


func _take(e: LineEdit) -> void:
	field = e
	_key = str(e.get_meta("key", ""))
	e.deselect()
	e.caret_column = e.text.length()


func _usable(e: Variant) -> bool:
	return is_instance_valid(e) and e.is_inside_tree() and e.is_visible_in_tree() and e.editable and not e.is_queued_for_deletion()


## The field, or the one built in its place. Null while there is none.
func _field_now() -> LineEdit:
	if _usable(field):
		return field
	var f := get_viewport().gui_get_focus_owner()
	if f is LineEdit and _usable(f) and str(f.get_meta("key", "")) == _key:
		_take(f)
		return field
	return null


func _input(e: InputEvent) -> void:
	if not visible:
		_maybe_open(e)
		return
	if e is InputEventKey:
		if e.pressed and not e.echo:
			if e.is_action("ui_cancel"):
				get_viewport().set_input_as_handled()
				_cancel()
			else:
				_hand_back()
		return
	if not (e is InputEventJoypadButton or e is InputEventJoypadMotion):
		return
	# The controls still hear of it, so that nothing stays held, but nothing below does.
	controls.feed(e)
	get_viewport().set_input_as_handled()
	if e is InputEventJoypadMotion:
		_tilt(e)
	elif WAYS.has(e.button_index):
		if e.pressed:
			_hold(WAYS[e.button_index])
		elif _held == WAYS[e.button_index]:
			_held = Vector2i.ZERO
	elif not e.pressed:
		if e.button_index == _deleting:
			_deleting = -1
	elif e.is_action("ui_cancel"):
		_cancel()
	elif e.is_action("ui_accept"):
		var b: Button = rows[at.y][at.x]
		if b.get_meta("does") == "delete":
			_deleting = e.button_index
			_wait = WAIT
		b.pressed.emit()
	elif controls.device == "pad": # short cuts; all of these are keys too, for a stick with two buttons
		match e.button_index:
			JOY_BUTTON_X:
				_deleting = e.button_index
				_wait = WAIT
				delete()
			JOY_BUTTON_Y: type(" ")
			JOY_BUTTON_LEFT_SHOULDER: _shift()
			JOY_BUTTON_START: done()


## Accepting a text field with a controller or stick brings the keys up.
func _maybe_open(e: InputEvent) -> void:
	if not (e is InputEventJoypadButton and e.pressed and e.is_action("ui_accept")):
		return
	var f := get_viewport().gui_get_focus_owner()
	if not (f is LineEdit and _usable(f)):
		return
	controls.feed(e)
	if controls.device != "keys":
		get_viewport().set_input_as_handled()
		open(f)


func _tilt(e: InputEventJoypadMotion) -> void:
	if e.axis == JOY_AXIS_LEFT_X:
		_lean.x = e.axis_value
	elif e.axis == JOY_AXIS_LEFT_Y:
		_lean.y = e.axis_value
	else:
		return
	var way := Vector2i.ZERO
	if maxf(absf(_lean.x), absf(_lean.y)) >= TILT:
		way = Vector2i(int(signf(_lean.x)), 0) if absf(_lean.x) > absf(_lean.y) else Vector2i(0, int(signf(_lean.y)))
	if way == Vector2i.ZERO:
		_held = way
	elif way != _held:
		_hold(way)


func _hold(way: Vector2i) -> void:
	_held = way
	_wait = WAIT
	move(way)


func _process(dt: float) -> void:
	if not visible:
		return
	if _field_now() == null:
		_lost += 1
		if _lost > LOST_FRAMES:
			close()
		return
	_lost = 0
	if _held != Vector2i.ZERO or _deleting >= 0:
		_wait -= dt
		if _wait <= 0.0:
			_wait = AGAIN
			if _deleting >= 0: delete()
			else: move(_held)
	_show()


## One step across the keys, round the ends.
func move(way: Vector2i) -> void:
	if way.x != 0:
		at.x = posmod(at.x + way.x, rows[at.y].size())
		_across = _middle(rows[at.y][at.x])
	else:
		at.y = posmod(at.y + way.y, rows.size())
		var least := INF
		for i in rows[at.y].size():
			var off := absf(_middle(rows[at.y][i]) - _across)
			if off < least - 0.5:
				least = off
				at.x = i
	if sound != null:
		sound.play("move")
	_show()


func _middle(b: Button) -> float:
	return b.get_global_rect().get_center().x


func type(ch: String) -> void:
	var e := _field_now()
	if e == null:
		return
	var before := e.text
	if e.has_selection():
		var from := e.get_selection_from_column()
		e.delete_text(from, e.get_selection_to_column())
		e.deselect()
		e.caret_column = from
	e.insert_text_at_caret(ch) # keeps to max_length
	_changed(e, before)


func delete() -> void:
	var e := _field_now()
	if e == null:
		return
	var before := e.text
	var from := e.get_selection_from_column() if e.has_selection() else e.caret_column - 1
	var to := e.get_selection_to_column() if e.has_selection() else e.caret_column
	if from < 0:
		return
	e.deselect()
	e.delete_text(from, to)
	e.caret_column = from
	_changed(e, before)


## Code that writes into a field says nothing of it, so we do, as typing would. Who hears it may build the field anew.
func _changed(e: LineEdit, before: String) -> void:
	if e.text != before:
		e.text_changed.emit(e.text)


func done() -> void:
	var e := _field_now()
	close(true)
	if sound != null:
		sound.play("ok")
	if e != null:
		e.text_submitted.emit(e.text)


func _cancel() -> void:
	var e := _field_now()
	var then: Callable = e.get_meta("keyboard_cancel", Callable()) if e != null else Callable()
	close(true)
	if sound != null:
		sound.play("back")
	if then.is_valid():
		then.call()


## A real keyboard is being typed on: this press goes to the field.
func _hand_back() -> void:
	var e := _field_now()
	close(true)
	if e != null:
		e.edit()
		e.deselect() # a field that selects all on focus would lose what was typed here
		e.caret_column = e.text.length()


func _shift() -> void:
	shift = (shift + 1) % 3
	_show()


func _press_character(b: Button) -> void:
	type(b.text)
	if shift == 1:
		shift = 0
	if visible:
		_show()


func _build() -> void:
	UiKit.clear(self)
	rows = []
	var shade := ColorRect.new()
	shade.color = Color(0, 0, 0, 0.35)
	shade.mouse_filter = Control.MOUSE_FILTER_IGNORE
	shade.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	add_child(shade)
	var stack := UiKit.vbox(0)
	stack.alignment = BoxContainer.ALIGNMENT_END
	stack.mouse_filter = Control.MOUSE_FILTER_IGNORE
	stack.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	stack.offset_bottom = -8
	add_child(stack)
	var panel := PanelContainer.new()
	panel.add_theme_stylebox_override("panel", UiStyle.box(UiStyle.DARK, UiStyle.LINE, 1, 10))
	panel.size_flags_horizontal = Control.SIZE_SHRINK_CENTER
	stack.add_child(panel)
	var v := UiKit.vbox(6)
	panel.add_child(v)
	_title = UiKit.wrapped("", "Quiet")
	v.add_child(_title)
	_preview = UiKit.wrapped("", "Row")
	v.add_child(_preview)
	v.add_child(UiKit.line())
	for chars: String in ROWS:
		var row: Array = []
		for ch in chars:
			var b := _button(ch, "character")
			b.pressed.connect(_press_character.bind(b))
			row.append(b)
		rows.append(row)
	_shift_button = _button("Shift", "shift")
	_shift_button.pressed.connect(_shift)
	var space := _button("Space", "space")
	space.pressed.connect(type.bind(" "))
	space.size_flags_stretch_ratio = 3.0
	var rub := _button("Delete", "delete")
	rub.pressed.connect(delete)
	var ok := _button("Done", "done")
	ok.pressed.connect(done)
	rows.append([_shift_button, space, rub, ok])
	_extra = null
	var more: Array = field.get_meta("keyboard_extra", [])
	if not more.is_empty() and more[0].call() != "":
		_extra = _button(more[0].call(), "extra")
		_extra.pressed.connect(func() -> void:
			more[1].call()
			_show())
		rows[-1].insert(3, _extra)
	_grid = UiKit.vbox(6)
	v.add_child(_grid)
	for row: Array in rows:
		var h := UiKit.hbox(6)
		for b: Button in row:
			h.add_child(b)
		_grid.add_child(h)
	var hints := HFlowContainer.new()
	hints.add_theme_constant_override("h_separation", 24)
	v.add_child(hints)
	# [keyboard, controller, flight stick, verb]. A stick has no short cuts.
	for r: Array in [["Enter", "A", "Button 1", "Press"], ["Esc", "B", "Button 2", "Close"], ["Backspace", "X", "", "Delete"],
			["Space", "Y", "", "Space"], ["Shift", "LB", "", "Shift"], ["Enter", "Menu", "", "Done"]]:
		hints.add_child(UiKeyHint.menu(r[0], r[1], r[3], controls, r[2]))


func _button(words: String, does: String) -> Button:
	var b := Button.new()
	b.text = words
	b.focus_mode = Control.FOCUS_NONE
	b.toggle_mode = true # the marked key is the one held down
	b.custom_minimum_size = Vector2(UiStyle.px(40) + 20, 0)
	# Six rows and the words above them have to stand on one screen at the largest text, so the keys are low.
	for style: String in ["normal", "hover", "pressed", "hover_pressed"]:
		var box: StyleBoxFlat = theme.get_stylebox(style, "Button").duplicate()
		box.content_margin_top = 3
		box.content_margin_bottom = 3
		b.add_theme_stylebox_override(style, box)
	b.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	b.set_meta("does", does)
	return b


## Makes the mark, the capitals and the words above agree with how things are.
func _show() -> void:
	var e := _field_now()
	for y in rows.size():
		for x in rows[y].size():
			var b: Button = rows[y][x]
			b.set_pressed_no_signal(at == Vector2i(x, y))
			if b.get_meta("does") == "character":
				b.text = b.text.to_upper() if shift > 0 else b.text.to_lower()
	_shift_button.text = ["Shift", "Shift on", "Caps on"][shift]
	if e == null:
		return
	var title: Callable = e.get_meta("keyboard_title", Callable())
	_title.text = title.call() if title.is_valid() else e.placeholder_text
	_title.visible = _title.text != ""
	# The end of a long message is what is being typed, so the start goes first.
	var words := e.text.left(e.caret_column) + "|" + e.text.substr(e.caret_column)
	var room := _grid.get_combined_minimum_size().x * 1.8 # two lines, less what wrapping leaves over
	var font := _preview.get_theme_font("font")
	var big := _preview.get_theme_font_size("font_size")
	while words.length() > 8 and font.get_string_size(words, HORIZONTAL_ALIGNMENT_LEFT, -1, big).x > room:
		words = "…" + words.substr(6)
	_preview.text = words
