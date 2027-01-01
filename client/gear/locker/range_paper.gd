class_name RangePaper
extends RefCounted
## The paper target of the firing range: rings 10 cm apart.

const RINGS := 5
const WIDE := 1.2 ## metres across


## Points for one hit: 10 in the middle ring down to 2 in the last, and none outside it.
static func points(hole: Vector2) -> int:
	var ring := int(hole.length() / 0.1)
	return 10 - ring * 2 if ring < RINGS else 0


static func paint(on: CanvasItem, box: Rect2) -> void:
	on.draw_rect(box, Color("d8d2c2"))
	var middle := box.get_center()
	var scale := box.size.x / WIDE
	on.draw_circle(middle, 0.3 * scale, Color("23282a"))
	for i in range(1, RINGS + 1):
		on.draw_arc(middle, 0.1 * i * scale, 0, TAU, 64, Color("8e8a7e") if i <= 3 else Color("4b4e4e"), maxf(1.0, scale * 0.004), true)
	on.draw_circle(middle, 0.012 * scale, Color("d8d2c2"))
