class_name UiPriceLine
extends Control
## What a tonne cost over the last hours, as a line, with the first, last, lowest and highest told in `words`.

const TALL := 84.0

var prices: Array = [] ## oldest first, the last one now


static func make(past: Array, now: int) -> UiPriceLine:
	var l := UiPriceLine.new()
	l.prices = past + [now]
	l.custom_minimum_size = Vector2(0, TALL)
	l.mouse_filter = Control.MOUSE_FILTER_IGNORE
	return l


## The line in words, for whoever cannot make it out.
static func words(past: Array, now: int) -> String:
	var hours := "%d hours" % past.size() if past.size() != 1 else "hour"
	var all := past + [now]
	var low: int = all.min()
	var high: int = all.max()
	if low == high:
		return "%s a tonne for the last %s." % [UiWords.number(now), hours]
	return "Between %s and %s in the last %s. It was %s then." % [UiWords.number(low), UiWords.number(high), hours, UiWords.number(past[0])]


## Where each price lies in a picture of this size.
static func points(all: Array, room: Vector2) -> PackedVector2Array:
	var low: float = all.min()
	var high: float = all.max()
	# A change of a credit or two is not drawn as a mountain.
	var span := maxf(high - low, maxf(high * 0.1, 1.0))
	var middle := (high + low) / 2.0
	var out := PackedVector2Array()
	for i in all.size():
		out.append(Vector2(6.0 + (room.x - 12.0) * i / maxf(1.0, all.size() - 1), room.y * (0.5 - 0.8 * (float(all[i]) - middle) / span)))
	return out


func _draw() -> void:
	if prices.size() < 2:
		return
	var line := points(prices, size)
	draw_line(Vector2(0, size.y - 1), Vector2(size.x, size.y - 1), UiStyle.LINE, 1.0)
	draw_polyline(line, UiStyle.FILL, 2.5, true)
	draw_circle(line[-1], 5.0, UiStyle.FILL, true, -1.0, true)
