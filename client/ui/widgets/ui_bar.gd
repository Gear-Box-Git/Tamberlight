class_name UiBar
extends Control
## The 4 px bar. Turns to the attention and danger colours when low, unless `plain`.

var value := 1.0:
	set(v):
		v = clampf(v, 0, 1)
		if not is_equal_approx(v, value):
			value = v
			queue_redraw()
var plain := false
var mark := -1.0 ## white tick for "before" or "standard"
var changed := Color.TRANSPARENT ## the colour of the stretch between the mark and the value, if it has one


static func make(width := 128.0, always_plain := false) -> UiBar:
	var b := UiBar.new()
	b.custom_minimum_size = Vector2(width, 4)
	b.size_flags_vertical = Control.SIZE_SHRINK_CENTER
	b.mouse_filter = Control.MOUSE_FILTER_IGNORE
	b.plain = always_plain
	return b


func colour() -> Color:
	if plain or value > 0.35: return UiStyle.FILL
	return UiStyle.attention() if value > 0.15 else UiStyle.danger()


func _draw() -> void:
	draw_rect(Rect2(0, 0, size.x, 4), UiStyle.TRACK)
	# An empty bar would only look faint, so it gets a red outline.
	if value <= 0.005 and not plain:
		draw_rect(Rect2(-1, -3, size.x + 2, 10), UiStyle.danger(), false, 2)
	draw_rect(Rect2(0, 0, size.x * value, 4), colour())
	if mark >= 0.0 and changed.a > 0.0:
		var from := minf(value, clampf(mark, 0, 1))
		draw_rect(Rect2(size.x * from, 0, size.x * absf(value - clampf(mark, 0, 1)), 4), changed)
	if mark >= 0.0:
		draw_rect(Rect2(size.x * clampf(mark, 0, 1) - 1, -4, 2, 12), UiStyle.TEXT)
