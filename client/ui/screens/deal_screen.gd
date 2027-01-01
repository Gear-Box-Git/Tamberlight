class_name UiDealScreen
extends UiScreen
## What the shop, contract, trade and people screens share: three columns, and asking the server for one
## thing at a time. The server owns every price and every crate; these only show and ask.

const WAIT_S := 8.0

## The request this screen sends, and the part of `UiState` that answers.
var verb := "Deal"
var part_shown := "deals"

var waiting := false
var _agreed := 0 # frames until a yes counts, so that its news is on screen first
var answer := "" ## why the last request failed

var _title: Label
var _sub: Label
var _money: Label
var _side: VBoxContainer
var _rows: VBoxContainer
var _detail: VBoxContainer
var _detail_scroll: ScrollContainer
var _foot: VBoxContainer
var _foot_scroll: ScrollContainer
var _waited := 0.0
var _mouse_press := false
var _picked := "" ## key of the chosen row
var _focus_foot := false # go on to the buttons once they are drawn


func build() -> void:
	var v := UiKit.vbox(26)
	body.add_child(v)
	var top := UiKit.hbox()
	v.add_child(top)
	var titles := UiKit.vbox(0)
	titles.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	_title = UiKit.wrapped("", "Title")
	_sub = UiKit.wrapped("")
	titles.add_child(_title)
	titles.add_child(_sub)
	top.add_child(titles)
	_money = UiKit.label("")
	_money.size_flags_vertical = Control.SIZE_SHRINK_END
	top.add_child(_money)
	var columns := UiKit.hbox(42)
	columns.size_flags_vertical = Control.SIZE_EXPAND_FILL
	v.add_child(columns)
	_side = UiKit.vbox(0)
	_rows = UiKit.vbox(0)
	var middle: ScrollContainer
	if not _large():
		var side := UiKit.scroll(_side)
		side.size_flags_stretch_ratio = 230.0
		columns.add_child(side)
		middle = UiKit.scroll(_rows)
	else:
		# Large text: the groups move above the list and scroll with it.
		var stack := UiKit.vbox(18)
		stack.add_child(_side)
		stack.add_child(_rows)
		middle = UiKit.scroll(stack)
	middle.size_flags_stretch_ratio = 600.0
	columns.add_child(middle)
	# In a plain holder, so that the heights `_fit` sets cannot push the screen out of the window.
	var holder := Control.new()
	holder.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	holder.size_flags_stretch_ratio = 430.0
	holder.mouse_filter = Control.MOUSE_FILTER_IGNORE
	columns.add_child(holder)
	var right := UiKit.vbox(12)
	holder.add_child(right)
	right.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	_detail = UiKit.vbox(8)
	_detail_scroll = UiKit.scroll(_detail)
	_detail_scroll.size_flags_vertical = Control.SIZE_FILL
	_foot = UiKit.vbox(6)
	# The buttons have their own place under the words, and scroll only when large text leaves too little room.
	_foot_scroll = UiKit.scroll(_foot)
	_foot_scroll.size_flags_vertical = Control.SIZE_FILL
	var words := UiKit.vbox(12) # the words, and the buttons too where they have to scroll together
	words.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	_detail_scroll.remove_child(_detail)
	words.add_child(_detail)
	_detail_scroll.add_child(words)
	right.add_child(_detail_scroll)
	right.add_child(_foot_scroll)
	holder.resized.connect(_fit)
	_detail.minimum_size_changed.connect(_fit)
	_foot.minimum_size_changed.connect(_fit)

	show_hints([["Enter", "A", "Choose"], ["Esc", "B", "Back"]])
	if not state.changed.is_connected(_on_changed):
		state.changed.connect(_on_changed)
		state.notice.connect(_on_notice)
		if link != null: # a screen can be drawn with no game behind it
			link.answered.connect(_on_answered)
		UiSettings.shared().changed.connect(_on_setting)
	refresh()


func _large() -> bool:
	return float(UiSettings.shared().get_value("text_scale")) >= 1.35


## Draws everything again from `state`, keeping the focus where it was.
func refresh() -> void:
	var held := _focus_key()
	_money.text = "You have %s credits" % UiWords.number(float(state.money)) if state.money != null else ""
	UiKit.clear(_side)
	UiKit.clear(_rows)
	fill_lists()
	_fill_right()
	if _focus_foot:
		_focus_foot = false
		_enter_foot()
	else:
		_restore_focus(held)


## Subclasses ask for what they show here. Called when the screen opens and when the connection is back.
func first_ask() -> void:
	pass


## Subclasses fill the left column and the list here.
func fill_lists() -> void:
	pass


## Subclasses fill `_detail` and `_foot` for the chosen row here.
func fill_detail() -> void:
	pass


func _fill_right() -> void:
	UiKit.clear(_detail)
	UiKit.clear(_foot)
	fill_detail()
	if answer != "": # the last refusal goes above the buttons
		var l := UiKit.wrapped(answer)
		l.add_theme_color_override("font_color", UiStyle.attention())
		_foot.add_child(l)
		_foot.move_child(l, 0)
	_place_foot()
	# Said outright, because Godot does not look for buttons that are scrolled out of sight.
	var first := _first_in_foot()
	for r in _rows.get_children():
		if r is UiFillButton:
			r.focus_neighbor_right = r.get_path_to(first) if first != null else NodePath()
	_fit.call_deferred()


## Sends a `DealAsk`, such as `{"type": "Sign", "id": 3}`, and waits for the answer.
func ask(what: Variant) -> void:
	if waiting:
		return
	waiting = true
	_agreed = 0
	_waited = 0.0
	answer = ""
	link.request({"type": verb, "value": what})
	refresh()


## What a refusal means on this screen. `words` is the usual sentence for it.
func explain(words: String) -> String:
	if words == UiWords.REFUSALS["NotAllowed"]:
		return words + " New players finish their first job before they hire, pay or buy from others."
	return "That was a lot in one minute. Wait a moment, then try again." if words == UiWords.REFUSALS["Busy"] else words


func _on_changed(part: String) -> void:
	if part == part_shown:
		waiting = false
		refresh()
	elif part == "money":
		refresh()


## The server agreed. If its news is the same as before, nothing changes and nothing else tells us.
func _on_answered(refusal: String) -> void:
	if waiting and refusal == "":
		_agreed = 2


func _on_notice(text: String, _tone: String) -> void:
	# The server's "no" reaches us in words. While we wait for one answer, it is ours.
	if waiting and UiWords.is_refusal(text):
		waiting = false
		answer = explain(text)
		refresh()


func _process(dt: float) -> void:
	if waiting and _agreed > 0:
		_agreed -= 1
		if _agreed == 0:
			waiting = false
			refresh()
	if waiting:
		_waited += dt
		if _waited > WAIT_S:
			waiting = false
			answer = "No answer yet. You can try again."
			refresh()


func _on_setting(key: String) -> void:
	if key in ["text_scale", "colours"]:
		_exit_tree()
		UiKit.clear(body)
		UiKit.clear(hints)
		build()
		first_focus.call_deferred()


## A line in the left column, with how many there are behind it.
func group_row(words: String, count: int, on: bool, pick: Callable) -> void:
	var h := UiKit.hbox()
	var style := "Strong" if on else "Body"
	h.add_child(UiKit.wrapped(words, style))
	if count >= 0:
		h.add_child(UiKit.label(str(count), style))
	var b := UiFillButton.make(h, pick, "group:" + words)
	b.toggle_mode = true
	b.button_pressed = on
	_side.add_child(b)


## A line in the list: a title, a quieter line below, and facts on the right.
func list_row(key: String, title: String, line: String, facts: Array, on: bool, pick: Callable) -> void:
	var h := UiKit.hbox(12)
	var words := UiKit.vbox(2)
	words.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	words.add_child(UiKit.wrapped(title, "Row"))
	if line != "":
		words.add_child(UiKit.wrapped(line))
	h.add_child(words)
	for f: Array in facts: # [small words, value]
		var c := UiKit.vbox(2)
		c.custom_minimum_size.x = 92.0 * maxf(1.0, float(UiSettings.shared().get_value("text_scale")))
		for l: Label in [UiKit.label(str(f[1]), "Row"), UiKit.label(str(f[0]), "Quiet")]:
			l.horizontal_alignment = HORIZONTAL_ALIGNMENT_RIGHT
			c.add_child(l)
		h.add_child(c)
	var b := UiFillButton.make(h, func() -> void: pass, key)
	var choose := func() -> void:
		for r in _rows.get_children():
			if r is UiFillButton:
				r.set_pressed_no_signal(r == b)
		if key != _picked:
			_picked = key
			answer = ""
			pick.call()
			_fill_right()
	b.focus_entered.connect(choose)
	b.pressed.connect(func() -> void:
		choose.call()
		if not _mouse_press:
			_enter_foot())
	b.gui_input.connect(func(e: InputEvent) -> void: _mouse_press = e is InputEventMouse)
	b.toggle_mode = true
	b.button_pressed = on
	if on:
		_picked = key
	_rows.add_child(b)


func foot_button(text: String, pressed: Callable, off := false) -> Button:
	var b := UiKit.button(text, pressed)
	b.set_meta("key", "do:" + str(_foot.get_child_count()))
	b.disabled = off or waiting
	b.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	_foot.add_child(b)
	return b


## For the lines with a number: the buttons name totals, so they change with it, and the focus stays put.
func _redraw() -> void:
	var held := _focus_key()
	answer = ""
	_fill_right()
	_restore_focus(held)


## At large text a page with buttons among its words scrolls as one, or a controller could not get back up to
## those that are out of sight.
func _place_foot() -> void:
	var together := _large() and not _detail.find_children("*", "Button", true, false).is_empty()
	var home: Node = _detail.get_parent() if together else _foot_scroll
	if _foot.get_parent() != home:
		_foot.reparent(home, false)
	_foot_scroll.visible = not together
	_detail_scroll.size_flags_vertical = Control.SIZE_EXPAND_FILL if together else Control.SIZE_FILL


## The buttons sit right under the words, but never leave the screen. When both cannot fit, the words keep
## about a third and each part scrolls.
func _fit() -> void:
	var right := _detail_scroll.get_parent() as Control
	var holder := right.get_parent() as Control
	holder.custom_minimum_size.x = right.get_combined_minimum_size().x
	if not _foot_scroll.visible:
		_detail_scroll.custom_minimum_size.y = 0.0
		return
	var room := holder.size.y - 12.0
	var words := _detail.get_combined_minimum_size().y
	var keep := maxf(60.0, minf(words, room * 0.35))
	var buttons := maxf(0.0, minf(_foot.get_combined_minimum_size().y, room - keep))
	_foot_scroll.custom_minimum_size.y = buttons
	_detail_scroll.custom_minimum_size.y = maxf(60.0, minf(words, room - buttons))


## Back from the buttons returns to the list first.
func back() -> bool:
	var f := get_viewport().gui_get_focus_owner()
	if f != null and _foot.is_ancestor_of(f):
		first_focus()
		return true
	return false


func first_focus() -> void:
	if not is_inside_tree():
		return
	for box: Control in [_rows, _side]:
		for on: bool in [true, false]:
			for c in box.get_children():
				if c is Button and not c.disabled and (c.button_pressed or not on):
					c.grab_focus()
					return
	super()


func _enter_foot() -> void:
	var c := _first_in_foot()
	if c != null:
		c.grab_focus()
	else:
		first_focus()


func _first_in_foot() -> Control:
	for c in _foot.get_children():
		if c is Control and c.focus_mode == Control.FOCUS_ALL and not (c is Button and c.disabled):
			return c
	return null


func _focus_key() -> String:
	var f := get_viewport().gui_get_focus_owner() if is_inside_tree() else null
	return str(f.get_meta("key", "")) if f != null and is_ancestor_of(f) else ""


func _restore_focus(key: String) -> void:
	if key == "":
		return
	for box: Control in [_side, _rows, _foot]:
		for c in box.get_children():
			if str(c.get_meta("key", "")) == key and not (c is Button and c.disabled):
				c.grab_focus()
				return
	first_focus.call_deferred()
