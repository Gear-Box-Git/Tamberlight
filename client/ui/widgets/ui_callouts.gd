class_name UiCallouts
extends RefCounted
## Names over and under a picture, each with a hairline to the diamond it belongs to, moved apart until none touch.
## The gun on the workbench has one row of them; a ship has too many things close together for that.

const GAP := 16.0


## `items` are {"at": where it is, "words": ...}. Gives each its "box", in a row above `inside` or in one below it, and
## returns whether there was room. Upper things go up and lower ones down, so that few lines cross.
static func lay(items: Array, inside: Rect2, size := UiStyle.SIZE_SMALL) -> bool:
	var tall := row_height(size)
	var total := 0.0
	for i: Dictionary in items:
		i["wide"] = UiStyle.font(true).get_string_size(i["words"], HORIZONTAL_ALIGNMENT_LEFT, -1, UiStyle.px(size)).x
		total += i["wide"] + GAP
	var order := items.duplicate()
	order.sort_custom(func(a: Dictionary, b: Dictionary) -> bool: return a["at"].y < b["at"].y)
	var up := []
	var down := []
	var used := 0.0
	for i: Dictionary in order:
		if used + i["wide"] / 2.0 <= total / 2.0:
			up.append(i)
			used += i["wide"] + GAP
		else:
			down.append(i)
	return _row(up, inside, inside.position.y) and _row(down, inside, inside.end.y - tall)


static func row_height(size := UiStyle.SIZE_SMALL) -> float:
	return UiStyle.px(size) * 1.3


static func _row(row: Array, inside: Rect2, y: float) -> bool:
	row.sort_custom(func(a: Dictionary, b: Dictionary) -> bool: return a["at"].x < b["at"].x)
	var least := -INF
	var moved := 0.0
	for i: Dictionary in row:
		var want: float = i["at"].x - i["wide"] / 2.0
		i["x"] = maxf(want, least)
		moved += i["x"] - want
		least = i["x"] + i["wide"] + GAP
	if row.is_empty():
		return true
	var back := minf(-moved / row.size(), inside.end.x - (least - GAP))
	back = maxf(back, inside.position.x - row[0]["x"])
	for i: Dictionary in row:
		i["box"] = Rect2(i["x"] + back, y, i["wide"], row_height())
	return row[-1]["box"].end.x <= inside.end.x + 1.0


## Draws what `lay` placed: "colour", and "chosen" for the one the player is at.
static func draw(on: CanvasItem, items: Array, size := UiStyle.SIZE_SMALL) -> void:
	for i: Dictionary in items:
		var box: Rect2 = i["box"]
		var chosen: bool = i.get("chosen", false)
		var above: bool = box.get_center().y < i["at"].y
		var from := Vector2(box.get_center().x, box.end.y + 1.0 if above else box.position.y - 1.0)
		on.draw_line(from, i["at"], Color(UiStyle.FILL, 1.0 if chosen else 0.4), 2.0 if chosen else 1.0, true)
	for i: Dictionary in items:
		var box: Rect2 = i["box"]
		if i.get("chosen", false): # dark on light, so without the dark edge
			var f := UiStyle.font(true)
			var px := UiStyle.px(size)
			on.draw_rect(box.grow_individual(6, 1, 6, 1), UiStyle.FILL)
			on.draw_string(f, Vector2(box.position.x, box.get_center().y + (f.get_ascent(px) - f.get_descent(px)) / 2.0).round(), i["words"], HORIZONTAL_ALIGNMENT_LEFT, -1, px, UiStyle.DARK)
			continue
		UiHudDraw.text(on, box.get_center(), i["words"], size, i.get("colour", UiStyle.TEXT), 0, true)
