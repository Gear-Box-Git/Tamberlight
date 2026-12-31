class_name UiAmount
extends PanelContainer
## A number on one line. The whole line takes focus; left and right change it, and so do the arrows.

signal changed(value: int)

var value := 0
var least := 0
var most := 99
## Money moves in steps that grow with it: 1 up to 20, then 5, 10, 50 and so on.
var money := false
var _shown: Label


static func make(words: String, from: int, to: int, now: int, is_money := false) -> UiAmount:
	var a := UiAmount.new()
	a.least = from
	a.most = maxi(from, to)
	a.money = is_money
	a.value = clampi(now, a.least, a.most)
	a.set_meta("key", "amount:" + words)
	a.focus_mode = Control.FOCUS_ALL
	a.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	var h := UiKit.hbox(10)
	h.mouse_filter = Control.MOUSE_FILTER_IGNORE
	a.add_child(h)
	h.add_child(UiKit.wrapped(words))
	h.add_child(a._arrow("‹", -1))
	a._shown = UiKit.label("", "Strong")
	a._shown.custom_minimum_size.x = UiStyle.px(48)
	a._shown.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	h.add_child(a._shown)
	h.add_child(a._arrow("›", 1))
	a.focus_entered.connect(a._style)
	a.focus_exited.connect(a._style)
	a._show()
	a._style()
	return a


func step(by: int) -> void:
	var size := 1
	if money and value > 0:
		var from := value if by > 0 else value - 1 # so that going up and down again ends where it began
		for s: int in [5, 10, 50, 100, 500, 1000, 5000, 10000]:
			if from >= s * 10:
				size = s
	var to := (value / size + 1) * size if by > 0 else (ceili(float(value) / size) - 1) * size
	set_to(to)


func set_to(n: int) -> void:
	n = clampi(n, least, most)
	if n != value:
		value = n
		_show()
		changed.emit(value)


func _show() -> void:
	_shown.text = UiWords.number(value)


func _arrow(text: String, by: int) -> Label:
	var l := UiKit.label(text, "Row")
	l.custom_minimum_size.x = 28
	l.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	l.mouse_filter = Control.MOUSE_FILTER_STOP
	l.gui_input.connect(func(e: InputEvent) -> void:
		if e is InputEventMouseButton and e.pressed and e.button_index == MOUSE_BUTTON_LEFT:
			l.accept_event()
			grab_focus()
			step(by))
	return l


func _style() -> void:
	add_theme_stylebox_override("panel", UiStyle._row(UiStyle.TINT if has_focus() else Color.TRANSPARENT, has_focus()))


func _gui_input(e: InputEvent) -> void:
	for side: Array in [["ui_left", -1], ["ui_right", 1]]:
		if e.is_action_pressed(side[0], true):
			accept_event()
			step(side[1])
