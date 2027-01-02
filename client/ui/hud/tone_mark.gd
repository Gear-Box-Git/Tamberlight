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
	paint(self, Vector2(7, 7), 7.0, tone)


## The shape for a tone on anything that draws, `r` from the middle to the edge. The cockpit screens use it too.
static func paint(on: CanvasItem, at: Vector2, r: float, t: String) -> void:
	var c := UiStyle.tone(t)
	var k := r / 7.0
	var o := at - Vector2(7, 7) * k
	var line := func(points: Array, width: float) -> void:
		on.draw_polyline(PackedVector2Array(points.map(func(p: Vector2) -> Vector2: return o + p * k)), c, width * k, true)
	match t:
		"danger":
			on.draw_colored_polygon(PackedVector2Array([o + Vector2(7, 0) * k, o + Vector2(14, 13) * k, o + Vector2(0, 13) * k]), c)
			on.draw_line(o + Vector2(7, 4.5) * k, o + Vector2(7, 9) * k, UiStyle.DARK, 1.6 * k)
			on.draw_rect(Rect2(o + Vector2(6.2, 10.2) * k, Vector2(1.6, 1.6) * k), UiStyle.DARK)
		"attention":
			line.call([Vector2(7, 1), Vector2(13, 7), Vector2(7, 13), Vector2(1, 7), Vector2(7, 1)], 1.6)
		"good":
			line.call([Vector2(1, 7), Vector2(5, 12), Vector2(13, 2)], 2.0)
		"best": # the HUD's mark for where to go
			line.call([Vector2(7, -1), Vector2(15, 7), Vector2(7, 15), Vector2(-1, 7), Vector2(7, -1)], 1.6)
			on.draw_colored_polygon(PackedVector2Array([o + Vector2(7, 3) * k, o + Vector2(11, 7) * k, o + Vector2(7, 11) * k, o + Vector2(3, 7) * k]), c)
		_:
			on.draw_circle(at, 2.5 * k if r <= 7.0 else r * 0.45, c, true, -1, true)
