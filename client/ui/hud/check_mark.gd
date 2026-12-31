class_name UiCheckMark
extends Control
## The small square before a step. Ticked when done, so it does not rely on colour.

var done := false


static func make(ticked: bool) -> UiCheckMark:
	var c := UiCheckMark.new()
	c.done = ticked
	c.custom_minimum_size = Vector2(9, UiStyle.px(24))
	c.mouse_filter = Control.MOUSE_FILTER_IGNORE
	return c


func _draw() -> void:
	var y := UiStyle.px(11) - 4.0
	draw_rect(Rect2(-1, y - 1, 11, 11), Color(0, 0, 0, 0.35))
	draw_rect(Rect2(0.5, y + 0.5, 8, 8), UiStyle.TITLE, false, 1.0)
	if done:
		draw_polyline(PackedVector2Array([Vector2(1, y + 4), Vector2(4, y + 7), Vector2(11, y - 3)]), UiStyle.good(), 2.0, true)
