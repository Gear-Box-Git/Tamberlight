## Names over the gun on the workbench, each with a hairline to the place on the gun it means.
class_name GunLabels
extends Control

const GAP := 14.0

var stage: GearStage
var places: Array = []: ## [marker on the gun, words, chosen]
	set(v):
		places = v
		queue_redraw()
var _yaw := INF


func _init() -> void:
	mouse_filter = Control.MOUSE_FILTER_IGNORE
	set_anchors_preset(Control.PRESET_FULL_RECT)


func _process(_dt: float) -> void:
	if stage.turntable.rotation.y != _yaw:
		_yaw = stage.turntable.rotation.y
		queue_redraw()


## Where each label goes: `[words, chosen, its left end, the point on the gun]`. In one row over the gun, in the
## order of the points they mean, moved apart until none touch.
func laid_out() -> Array:
	var gun := stage.turntable.get_child(0) as GunModel if stage.turntable.get_child_count() > 0 else null
	if gun == null:
		return []
	var out := []
	var seen := {}
	for p: Array in places:
		var mark := gun.point(p[0])
		if mark == null or seen.has(p[1]):
			continue
		seen[p[1]] = true
		var at := stage.camera.unproject_position(mark.global_position)
		out.append([p[1], p[2], at.x - _wide(p[1]) / 2.0, at])
	out.sort_custom(func(a: Array, b: Array) -> bool: return a[3].x < b[3].x)
	var least := -INF
	var moved := 0.0
	for o: Array in out:
		var to := maxf(o[2], least)
		moved += to - o[2]
		o[2] = to
		least = to + _wide(o[0]) + GAP
	if out.is_empty():
		return out
	# The row as a whole stays over the gun, and on the screen when it can.
	var back := minf(-moved / out.size(), size.x - (least - GAP))
	back = maxf(back, -out[0][2])
	for o: Array in out:
		o[2] += back
	return out


func _wide(words: String) -> float:
	return UiStyle.font().get_string_size(words, HORIZONTAL_ALIGNMENT_LEFT, -1, UiStyle.px(UiStyle.SIZE_BODY)).x


func _draw() -> void:
	var tall := float(UiStyle.px(UiStyle.SIZE_BODY))
	for o: Array in laid_out():
		var colour := UiStyle.TEXT if o[1] else UiStyle.SECONDARY
		draw_string(UiStyle.font(o[1]), Vector2(o[2], tall), o[0], HORIZONTAL_ALIGNMENT_LEFT, -1, int(tall), colour)
		var from := Vector2(o[2] + _wide(o[0]) / 2.0, tall * 1.4)
		draw_line(from, o[3], Color(colour, 1.0 if o[1] else 0.45), 2.0 if o[1] else 1.0, true)
		draw_circle(o[3], 4.0 if o[1] else 2.5, colour)
