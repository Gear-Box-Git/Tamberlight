class_name UiFillButton
extends Button
## A list row that is one button but holds several labels.

var content: Control


static func make(inside: Control, pressed_call: Callable, key := "") -> UiFillButton:
	var b := UiFillButton.new()
	b.theme_type_variation = "RowButton"
	b.content = inside
	b.set_meta("key", key)
	b.pressed.connect(pressed_call)
	return b


func _ready() -> void:
	content.mouse_filter = Control.MOUSE_FILTER_IGNORE
	content.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	content.offset_left = 10
	content.offset_right = -10
	content.offset_top = 8
	content.offset_bottom = -8
	add_child(content)
	content.minimum_size_changed.connect(_fit)
	_fit()


func _fit() -> void:
	custom_minimum_size.y = content.get_combined_minimum_size().y + 17
