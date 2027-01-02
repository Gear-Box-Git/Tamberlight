class_name UiRadioBox
extends PanelContainer
## Three lines to set the radio with: who the radio key talks to, the open channel, and silence. Up and down
## choose a line, left and right change it, digits type a number, Enter or Esc closes.

signal opened(on: bool)

const LINES: Array[String] = ["radio_channel", "radio_number", "radio_mute"]
const LEAP := 50 ## numbers that Page Up and the shoulder buttons go by

var state: UiState
var line := 0
var _rows: VBoxContainer
var _typing := false ## the digits so far belong to one number
var _controls: UiControls


static func make(s: UiState, c: UiControls = null) -> UiRadioBox:
	var b := UiRadioBox.new()
	b.state = s
	b._controls = c
	b.visible = false
	b.theme_type_variation = "Plate"
	b.focus_mode = Control.FOCUS_ALL
	b._rows = UiKit.vbox(4)
	b.add_child(b._rows)
	b.focus_exited.connect(b.close)
	return b


func open() -> void:
	if visible:
		return
	_typing = false
	visible = true
	_fill()
	grab_focus()
	opened.emit(true)


func close() -> void:
	if not visible:
		return
	visible = false
	UiSettings.shared().save_file()
	opened.emit(false)


## What each line says: [what, how it is set].
func lines() -> Array:
	var set_to := UiSettings.shared()
	var n := UiRadio.number()
	var to: String = UiSettings.SPEC["radio_channel"][4][set_to.get_value("radio_channel")]
	return [["Talk to", to if UiRadio.chosen(state) != null else "%s. %s" % [to, UiRadio.why_not()]],
		["Open channel", str(n) if n > 0 else "Off"], ["Silence the radio", "On" if set_to.get_value("radio_mute") else "Off"]]


func _fill() -> void:
	UiKit.clear(_rows)
	var all := lines()
	for i in all.size():
		var h := UiKit.hbox(10)
		h.add_child(UiKit.label(("> " if i == line else "   ") + all[i][0], "Strong" if i == line else "Body"))
		h.add_child(UiKit.label(all[i][1], "Strong" if i == line else "Body"))
		_rows.add_child(h)
	var pad: bool = _controls != null and _controls.device != "keys"
	_rows.add_child(UiKit.label("Left and right change it. %s closes" % ("B" if pad else "Enter"), "Quiet"))


func _change(by: int) -> void:
	var s := UiSettings.shared()
	match LINES[line]:
		"radio_channel":
			var ways: Array = UiSettings.SPEC["radio_channel"][4].keys()
			s.set_value("radio_channel", ways[posmod(ways.find(s.get_value("radio_channel")) + by, ways.size())])
		"radio_number": s.set_value("radio_number", posmod(UiRadio.number() + by, UiRadio.MOST + 1))
		"radio_mute": s.set_value("radio_mute", not s.get_value("radio_mute"))


func _gui_input(e: InputEvent) -> void:
	if not e.is_pressed():
		return
	var key := e as InputEventKey
	var digit := key.unicode - 48 if key else -1
	if digit >= 0 and digit <= 9:
		line = 1
		UiSettings.shared().set_value("radio_number", (UiRadio.number() * 10 + digit) % (UiRadio.MOST + 1) if _typing else digit)
		_typing = true
	elif e.is_action_pressed("ui_cancel") or e.is_action_pressed("ui_accept"):
		accept_event()
		close()
		return
	else:
		var by := 0
		if e.is_action_pressed("ui_left", true): by = -1
		elif e.is_action_pressed("ui_right", true): by = 1
		elif e.is_action_pressed("ui_page_down", true) and line == 1: by = -LEAP
		elif e.is_action_pressed("ui_page_up", true) and line == 1: by = LEAP
		elif e.is_action_pressed("ui_up", true): line = posmod(line - 1, LINES.size())
		elif e.is_action_pressed("ui_down", true): line = posmod(line + 1, LINES.size())
		else: return
		_typing = false
		if by != 0:
			_change(by)
	accept_event()
	_fill()
