## The paper target seen through the range's own spotting glass: rings, and a hole for every hit.
class_name RangePaper
extends Control

const RINGS := 5
const WIDE := 1.2                                  # metres across the paper; the rings are 10 cm apart

var holes := PackedVector2Array(): ## metres right and up of the middle
	set(v):
		holes = v
		queue_redraw()


func _init() -> void:
	mouse_filter = Control.MOUSE_FILTER_IGNORE
	custom_minimum_size = Vector2(220, 220)
	clip_contents = true


## Points for one hit: 10 in the middle ring down to 2 in the last, and none outside it.
static func points(hole: Vector2) -> int:
	var ring := int(hole.length() / 0.1)
	return 10 - ring * 2 if ring < RINGS else 0


func _draw() -> void:
	var side := minf(size.x, size.y)
	paint(self, Rect2(Vector2((size.x - side) / 2.0, 0), Vector2(side, side)))
	for h in holes:
		if maxf(absf(h.x), absf(h.y)) > WIDE / 2.0:
			continue
		var at := Vector2(size.x / 2.0, side / 2.0) + Vector2(h.x, -h.y) * side / WIDE
		draw_circle(at, 3.5, UiStyle.FILL)
		draw_circle(at, 2.5, Color("b3261a"))


static func paint(on: CanvasItem, box: Rect2) -> void:
	on.draw_rect(box, Color("d8d2c2"))
	var middle := box.get_center()
	var scale := box.size.x / WIDE
	on.draw_circle(middle, 0.3 * scale, Color("23282a"))
	for i in range(1, RINGS + 1):
		on.draw_arc(middle, 0.1 * i * scale, 0, TAU, 64, Color("8e8a7e") if i <= 3 else Color("4b4e4e"), maxf(1.0, scale * 0.004), true)
	on.draw_circle(middle, 0.012 * scale, Color("d8d2c2"))
