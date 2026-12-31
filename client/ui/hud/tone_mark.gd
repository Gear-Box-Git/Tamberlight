class_name UiToneMark
extends Control
## A shape for each tone, so colour is never the only cue: triangle, diamond, tick or dot.

var tone := ""


static func make(t: String) -> UiToneMark:
	var m := UiToneMark.new()
	m.tone = t
	m.custom_minimum_size = Vector2(14, 14)
	m.size_flags_vertical = Control.SIZE_SHRINK_CENTER
	m.mouse_filter = Control.MOUSE_FILTER_IGNORE
	return m


func _draw() -> void:
	var c := UiStyle.tone(tone)
	match tone:
		"danger":
			draw_colored_polygon(PackedVector2Array([Vector2(7, 0), Vector2(14, 13), Vector2(0, 13)]), c)
			draw_line(Vector2(7, 4.5), Vector2(7, 9), UiStyle.DARK, 1.6)
			draw_rect(Rect2(6.2, 10.2, 1.6, 1.6), UiStyle.DARK)
		"attention":
			draw_polyline(PackedVector2Array([Vector2(7, 1), Vector2(13, 7), Vector2(7, 13), Vector2(1, 7), Vector2(7, 1)]), c, 1.6, true)
		"good":
			draw_polyline(PackedVector2Array([Vector2(1, 7), Vector2(5, 12), Vector2(13, 2)]), c, 2.0, true)
		_:
			draw_circle(Vector2(7, 7), 2.5, c, true, -1, true)
