class_name UiSideGauge
extends Control
## How far left or right of the pad's centre line you are. Full scale is 100 m.

var _side := 0.0


func _init() -> void:
	custom_minimum_size = Vector2(100, 14)
	mouse_filter = Control.MOUSE_FILTER_IGNORE


func put(m: float) -> void:
	if not is_equal_approx(m, _side):
		_side = m
		queue_redraw()


func _draw() -> void:
	var mid := size.x / 2.0
	draw_rect(Rect2(0, 5, size.x, 4), UiStyle.TRACK)
	draw_rect(Rect2(mid - 1, 0, 2, 14), UiStyle.TITLE)
	var x := mid + clampf(_side / 100.0, -1, 1) * (mid - 7)
	UiHudDraw.diamond(self, Vector2(x, 7), 6, UiStyle.good() if absf(_side) < 10.0 else UiStyle.attention(), true)
