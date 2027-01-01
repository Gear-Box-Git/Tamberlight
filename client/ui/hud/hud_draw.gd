class_name UiHudDraw
extends RefCounted
## Drawing helpers for HUD widgets that sit straight on the world.

const SHADE := Color(0, 0, 0, 0.45)


## Text with a soft dark edge. `align` -1 left of x, 0 centred on x, 1 right of x. y is the middle.
static func text(on: CanvasItem, at: Vector2, words: String, size: int, colour: Color, align := 1, strong := false) -> Rect2:
	var f := UiStyle.font(strong)
	var px := UiStyle.px(size)
	var dims := f.get_string_size(words, HORIZONTAL_ALIGNMENT_LEFT, -1, px)
	var x := at.x
	if align == 0: x -= dims.x / 2.0
	elif align < 0: x -= dims.x
	var base := Vector2(roundf(x), roundf(at.y + (f.get_ascent(px) - f.get_descent(px)) / 2.0))
	on.draw_string_outline(f, base, words, HORIZONTAL_ALIGNMENT_LEFT, -1, px, 4, Color(SHADE, SHADE.a * colour.a))
	on.draw_string(f, base, words, HORIZONTAL_ALIGNMENT_LEFT, -1, px, colour)
	return Rect2(x, at.y - dims.y / 2.0, dims.x, dims.y)


static func stroke(on: CanvasItem, points: PackedVector2Array, colour: Color, width := 1.5) -> void:
	on.draw_polyline(points, Color(SHADE, SHADE.a * colour.a), width + 2.0, true)
	on.draw_polyline(points, colour, width, true)


static func diamond(on: CanvasItem, c: Vector2, r: float, colour: Color, filled := false) -> void:
	var p := PackedVector2Array([c + Vector2(0, -r), c + Vector2(r, 0), c + Vector2(0, r), c + Vector2(-r, 0)])
	if filled:
		on.draw_colored_polygon(p, colour)
	p.append(p[0])
	stroke(on, p, colour, 1.5)


## Where to go: brighter and larger than the mark of any other place, on any background.
static func goal(on: CanvasItem, c: Vector2, r: float, colour: Color) -> void:
	diamond(on, c, r * 1.75, Color(0, 0, 0, 0.45), true)
	diamond(on, c, r * 1.6, colour)
	diamond(on, c, r * 0.9, colour, true)


## Height of wrapped text. Asking a hidden label gives a stale answer, so lists that shorten
## themselves measure with this.
## Lets a label be as wide as its words, or `most`, and then as many lines as that takes.
static func fold(l: Label, most: float, size: int, strong := false) -> void:
	var wide := ceilf(UiStyle.font(strong).get_string_size(l.text, HORIZONTAL_ALIGNMENT_LEFT, -1, UiStyle.px(size)).x) + 2.0
	var over := wide > most
	l.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART if over else TextServer.AUTOWRAP_OFF
	l.custom_minimum_size = Vector2(most, wrapped_height(l.text, most, size, strong)) if over else Vector2.ZERO


static func wrapped_height(words: String, width: float, size: int, strong := false) -> float:
	return UiStyle.font(strong).get_multiline_string_size(words, HORIZONTAL_ALIGNMENT_LEFT, maxf(width, 40.0), UiStyle.px(size)).y


## Degrees from a to b, -180..180.
static func turn(a: float, b: float) -> float:
	return wrapf(b - a, -180.0, 180.0)
