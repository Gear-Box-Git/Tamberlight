class_name UiFlameGauge
extends Control
## The flame of a warming Wick, seen down the glass: the ring it must stay in, where the draught will
## push it next, and what a damper does to it. `paint` also draws it on the cockpit's course screen.
## Shapes say all of it: a broken ring is a flame outside, and the wedge points at the ship that damps.

const SIDE := 196.0

var _wick := {}
var _at := Vector2.ZERO


func _init() -> void:
	custom_minimum_size = Vector2(SIDE, SIDE)
	size_flags_vertical = Control.SIZE_SHRINK_CENTER
	mouse_filter = Control.MOUSE_FILTER_IGNORE


func put(w: Dictionary) -> void:
	var fresh: bool = not _wick.get("flame") is Dictionary
	_wick = w
	visible = w.get("flame") is Dictionary
	if visible:
		var to := pair(w["flame"]["at"])
		# The flame moves thirty times a second, and the screen is often quicker.
		_at = to if fresh else _at.lerp(to, 1.0 - exp(-get_process_delta_time() * 30.0))
		queue_redraw()


func _draw() -> void:
	if _wick.get("flame") is Dictionary:
		paint(self, size / 2.0, size.x / 2.0 - 12.0, _wick, _at)


## Right and up, as the game gives it. Up is less on a screen.
static func pair(v: Variant) -> Vector2:
	return Vector2(v[0], -v[1]) if v is Array and v.size() == 2 else Vector2.ZERO


## `r` is the glass's own radius. The grip is drawn just outside of it.
static func paint(on: CanvasItem, c: Vector2, r: float, w: Dictionary, at: Vector2) -> void:
	var f: Dictionary = w["flame"]
	var thick := r / 72.0
	var inside: bool = f.get("inside", true)
	var ring := float(f.get("ring", 0.4)) * r
	var tone := UiStyle.good() if inside else UiStyle.danger()
	on.draw_circle(c, r, Color(0, 0, 0, 0.45), true, -1, true)
	on.draw_arc(c, r, 0, TAU, 64, UiStyle.LINE, 1.5 * thick, true)
	on.draw_circle(c, ring, Color(tone, 0.12), true, -1, true)
	if inside:
		on.draw_arc(c, ring, 0, TAU, 48, tone, 2.5 * thick, true)
	else:
		for i in 8:
			on.draw_arc(c, ring, i * TAU / 8.0, (i + 0.55) * TAU / 8.0, 8, tone, 4.0 * thick, true)
	for d: Vector2 in [Vector2.RIGHT, Vector2.DOWN]:
		on.draw_line(c - d * 4 * thick, c + d * 4 * thick, UiStyle.SECONDARY, 1.5 * thick)
	var spot := c + at.limit_length(1.0) * (r - 6.0 * thick)
	if w.get("damped") is Dictionary:
		var way := pair(w["damped"]["way"])
		var edge := c + way * r
		on.draw_line(spot, edge, Color(UiStyle.attention(), 0.8), 2.0 * thick, true)
		var wide := way.orthogonal() * 9.0 * thick
		on.draw_colored_polygon(PackedVector2Array([edge + way * 10.0 * thick, edge - way * 5.0 * thick + wide, edge - way * 5.0 * thick - wide]), UiStyle.attention())
	var next := pair(f.get("next"))
	if next.length() > 0.06:
		var tip := spot + next.normalized() * (19.0 * thick + next.length() * r * 0.5)
		var head := next.normalized() * 7.0 * thick
		on.draw_line(spot, tip - head * 0.5, UiStyle.TITLE, 2.0 * thick, true)
		on.draw_colored_polygon(PackedVector2Array([tip, tip - head + head.orthogonal() * 0.7, tip - head - head.orthogonal() * 0.7]), UiStyle.TITLE)
	_flame(on, spot, 8.0 * thick, pair(f.get("push")), inside)
	var grip := float(f.get("grip", 1.0))
	if grip < 1.0 or w.get("damped") is Dictionary:
		var out := r + 7.0 * thick
		on.draw_arc(c, out, -PI / 2, PI * 1.5, 64, UiStyle.TRACK, 4.0 * thick, true)
		if grip > 0.004:
			on.draw_arc(c, out, -PI / 2, -PI / 2 + TAU * grip, 64, UiStyle.FILL if grip >= 0.5 else UiStyle.danger(), 4.0 * thick, true)
		on.draw_line(c + Vector2(0, out - 4 * thick), c + Vector2(0, out + 4 * thick), UiStyle.TEXT, 2.0 * thick) # below half she is pulled short


## A drop with its point leaning the way the draught blows it.
static func _flame(on: CanvasItem, at: Vector2, r: float, push: Vector2, inside: bool) -> void:
	var lean := (Vector2.UP + push * 1.5).normalized()
	for part: Array in [[1.45, Color(0, 0, 0, 0.6)], [1.15, UiStyle.best() if inside else UiStyle.danger()], [0.55, UiStyle.TEXT]]:
		var size_now: float = r * part[0]
		var points := PackedVector2Array()
		for i in 15: # round the bottom, and the tip closes it
			points.append(at + lean.rotated(deg_to_rad(50.0 + i * 260.0 / 14.0)) * size_now)
		points.append(at + lean * size_now * 2.0)
		on.draw_colored_polygon(points, part[1])
