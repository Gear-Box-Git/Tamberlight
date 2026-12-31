class_name UiTalkMark
extends Control
## Sound waves when talking, a small ring when quiet.

var on := false


static func make(talking: bool) -> UiTalkMark:
	var m := UiTalkMark.new()
	m.on = talking
	m.custom_minimum_size = Vector2(16, 16)
	m.size_flags_vertical = Control.SIZE_SHRINK_CENTER
	m.mouse_filter = Control.MOUSE_FILTER_IGNORE
	return m


func _draw() -> void:
	if on:
		draw_circle(Vector2(3, 8), 2.5, UiStyle.good(), true, -1, true)
		for r in [6.0, 10.0]:
			draw_arc(Vector2(3, 8), r, -0.8, 0.8, 12, UiStyle.good(), 1.6, true)
	else:
		draw_arc(Vector2(5, 8), 3, 0, TAU, 16, UiStyle.SECONDARY, 1.2, true)
