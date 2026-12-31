## One colour to paint with. Its name shows on hover, and the one in use has a mark on it as well as a border.
class_name PaintSwatch
extends Button

const SIDE := 34.0

var colour: Variant ## [r, g, b], or null for the maker's own
var used := false


static func make(name: String, rgb: Variant, in_use: bool) -> PaintSwatch:
	var s := PaintSwatch.new()
	s.colour = rgb
	s.used = in_use
	s.tooltip_text = name
	s.accessibility_name = name
	s.custom_minimum_size = Vector2(SIDE, SIDE)
	return s


func _draw() -> void:
	var box := Rect2(Vector2(4, 4), size - Vector2(8, 8))
	if colour == null:
		# No paint: a bare square with a line through it.
		draw_rect(box, UiStyle.SECONDARY, false, 1)
		draw_line(box.position, box.end, UiStyle.SECONDARY, 1, true)
	else:
		draw_rect(box, Color8(colour[0], colour[1], colour[2]))
	if used:
		draw_circle(box.get_center(), 5, UiStyle.DARK)
		draw_circle(box.get_center(), 3.5, UiStyle.TEXT)
