class_name UiChatBox
extends PanelContainer
## One line to type in. Enter sends, Esc closes, up and down choose who hears it.

signal opened(on: bool)

const CHANNELS: Array[String] = ["Nearby", "Party"]

var link: UiGameLink
var channel := 0
var edit: LineEdit
var _to: Label


static func make(l: UiGameLink) -> UiChatBox:
	var b := UiChatBox.new()
	b.link = l
	b.visible = false
	b.theme_type_variation = "Plate"
	var h := UiKit.hbox(10)
	b._to = UiKit.label("", "Strong")
	h.add_child(b._to)
	b.edit = LineEdit.new()
	b.edit.max_length = 240
	b.edit.placeholder_text = "Type, then Enter. Lost? /stuck. Ship stuck? /tow"
	b.edit.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	b.edit.keep_editing_on_text_submit = false
	h.add_child(b.edit)
	b.add_child(h)
	b.edit.text_submitted.connect(b._send)
	b.edit.gui_input.connect(b._key)
	b._label()
	return b


func open() -> void:
	if visible:
		return
	if link.state.crew.is_empty():
		channel = 0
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
	link.say(text, CHANNELS[channel])
	close()


func _key(e: InputEvent) -> void:
	if e.is_action_pressed("ui_cancel"):
		edit.accept_event()
		close()
	elif e.is_action_pressed("ui_up") or e.is_action_pressed("ui_down"):
		edit.accept_event()
		channel = 0 if link.state.crew.is_empty() else posmod(channel + 1, CHANNELS.size())
		_label()


func _label() -> void:
	_to.text = "To " + CHANNELS[channel].to_lower()
