class_name UiChatBox
extends PanelContainer
## One line to type in. Enter sends, Esc or B closes, up and down choose who hears it.

signal opened(on: bool)

const HINTS: Array[String] = ["Type, then Enter. Lost? /back. Ship stuck? /tow", "Type, then Enter. Lost? /back", "Type, then Enter", "Type here"]
## For a controller or flight stick, whose accept press brings up `UiKeyboard`.
const AWAY := {"pad": ["A brings up the keys, B closes", "B closes"], "stick": ["Button 1 brings up the keys, Button 2 closes", "Button 2 closes"]}

var link: UiGameLink
var controls: UiControls
var _width := 0.0
var channel: Variant = "Nearby" ## as UiRadio has them
var edit: LineEdit
var _to: Label


static func make(l: UiGameLink, c: UiControls = null) -> UiChatBox:
	var b := UiChatBox.new()
	b.link = l
	b.controls = c
	if c != null:
		c.device_changed.connect(b._on_device)
	b.visible = false
	b.theme_type_variation = "Plate"
	var h := UiKit.hbox(10)
	b._to = UiKit.label("", "Strong")
	h.add_child(b._to)
	b.edit = LineEdit.new()
	b.edit.placeholder_text = HINTS[0]
	b.edit.max_length = 240
	b.edit.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	b.edit.keep_editing_on_text_submit = false
	# On the keys on the screen up and down walk the keys, so who hears it has a key of its own.
	b.edit.set_meta("keyboard_title", func() -> String: return b._to.text)
	b.edit.set_meta("keyboard_extra", [func() -> String: return "" if b.link.state.crew.is_empty() else "Who hears", b._next.bind(1)])
	b.edit.set_meta("keyboard_cancel", b.close)
	h.add_child(b.edit)
	b.add_child(h)
	b.edit.text_submitted.connect(b._send)
	b.edit.gui_input.connect(b._key)
	b._label()
	return b


## The longest hint that there is room for.
func fit(width: float) -> void:
	_width = width
	var room := width - _to.get_combined_minimum_size().x - 60.0
	for words: String in AWAY.get(controls.device if controls else "keys", HINTS):
		edit.placeholder_text = words
		if UiStyle.font().get_string_size(words, HORIZONTAL_ALIGNMENT_LEFT, -1, edit.get_theme_font_size("font_size")).x <= room:
			return


func _on_device(_d: String) -> void:
	fit(_width)


func open() -> void:
	if visible:
		return
	if not channel in UiRadio.channels(link.state):
		channel = "Nearby"
	_label()
	visible = true
	edit.clear()
	edit.grab_focus()
	edit.edit()
	opened.emit(true)


func close() -> void:
	if not visible:
		return
	edit.release_focus()
	visible = false
	opened.emit(false)


func _send(text: String) -> void:
	link.say(text, channel)
	close()


func _key(e: InputEvent) -> void:
	if e.is_action_pressed("ui_cancel"):
		edit.accept_event()
		close()
	elif e.is_action_pressed("ui_up") or e.is_action_pressed("ui_down"):
		edit.accept_event()
		_next(1 if e.is_action_pressed("ui_down") else -1)


func _next(by: int) -> void:
	var all := UiRadio.channels(link.state)
	channel = all[posmod(all.find(channel) + by, all.size())]
	_label()


func _label() -> void:
	_to.text = "To " + UiRadio.words(channel)
