## What the eye sees through a scope: a round picture, its black surround and thin cross hairs. Put it over the whole view and
## hide the gun while `closeness` is 1, because the glass of the model is not see-through.
class_name ScopeView
extends Control

## Sights that magnify at least this much are looked through. Weaker ones are looked over.
const FROM := 2.0
const FILL := 0.46                                 # radius of the picture, in heights of the view

var closeness := 0.0: ## 0 at the hip to 1 with the eye at the glass
	set(v):
		if v != closeness:
			closeness = v
			visible = v > 0.0
			queue_redraw()
var off := Vector2.ZERO: ## where the sights have wandered to, in pixels from the middle
	set(v):
		if v != off:
			off = v
			queue_redraw()


var warm := false: ## a warm sight, whose picture of the world is cold and dim
	set(v):
		if v != warm:
			warm = v
			queue_redraw()


func _init() -> void:
	mouse_filter = Control.MOUSE_FILTER_IGNORE
	set_anchors_preset(Control.PRESET_FULL_RECT)
	clip_contents = true
	visible = false


## How far the eye is to the glass, from how far the gun is aimed. The gun should be hidden above 0.
static func closeness_for(zoom: float, aimed: float) -> float:
	return smoothstep(0.75, 1.0, aimed) if zoom >= FROM else 0.0


func _draw() -> void:
	var middle := size / 2.0 + off
	var r := size.y * FILL
	var wide := size.length()
	if warm:
		draw_circle(middle, r, Color(0.04, 0.08, 0.12, 0.35 * closeness))
	# A ring wide enough to reach every corner, wherever the sights are.
	draw_arc(middle, r + wide / 2.0, 0, TAU, 96, Color(0.01, 0.01, 0.012, closeness), wide)
	draw_arc(middle, r, 0, TAU, 128, Color(0, 0, 0, closeness * 0.8), 6.0, true)
	var line := Color(0.02, 0.02, 0.02, closeness * 0.9)
	for way: Vector2 in [Vector2.LEFT, Vector2.RIGHT, Vector2.DOWN]:
		draw_line(middle + way * r, middle + way * r * 0.45, line, 4.0)
	for way: Vector2 in [Vector2.LEFT, Vector2.RIGHT, Vector2.UP, Vector2.DOWN]:
		draw_line(middle + way * r * (1.0 if way == Vector2.UP else 0.45), middle + way * 5.0, line, 1.2, true)
	draw_circle(middle, 1.6, Color(0.75, 0.1, 0.06, closeness))
