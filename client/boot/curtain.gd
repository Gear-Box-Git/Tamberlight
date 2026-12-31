class_name Curtain
extends CanvasLayer
## A dark screen with Oru going round Tamber on it, shown while something loads.
## It only moves if the game does, so do the slow work on another thread or a little at a time.

const STEADY_MS := 60.0
const STEADY_FRAMES := 20
const LONGEST := 25.0

## 0 to 1, or below 0 when how far it has got is not known.
var progress := -1.0
var words := "Loading"
var _face := Control.new()
var _time := 0.0
var _steady := 0
var _last := 0


func _init() -> void:
	layer = 50
	process_mode = PROCESS_MODE_ALWAYS


func _ready() -> void:
	_face.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	_face.draw.connect(_draw_face)
	add_child(_face)


func _process(dt: float) -> void:
	_time += minf(dt, 0.1)
	_face.queue_redraw()


## Goes away once the game runs smoothly behind it.
func lift_when_steady() -> void:
	var since := Time.get_ticks_msec()
	_last = since
	while _steady < STEADY_FRAMES and Time.get_ticks_msec() - since < LONGEST * 1000.0:
		await get_tree().process_frame
		var now := Time.get_ticks_msec()
		_steady = _steady + 1 if now - _last < STEADY_MS else 0
		_last = now
	var fade := create_tween()
	fade.tween_property(_face, "modulate:a", 0.0, 0.4)
	fade.tween_callback(queue_free)


func _draw_face() -> void:
	var size := _face.size
	_face.draw_rect(Rect2(Vector2.ZERO, size), UiStyle.DARK)
	var mid := size * Vector2(0.5, 0.45)
	var r := size.y * 0.07
	_face.draw_circle(mid, r, Color("4d5f68"))
	_face.draw_arc(mid, r * 1.9, 0, TAU, 96, UiStyle.LINE, 1.5, true)
	_face.draw_circle(mid + Vector2.from_angle(_time * 1.6) * r * 1.9, r * 0.16, UiStyle.TITLE)
	var font := UiStyle.font(true)
	var px := int(size.y * 0.026)
	var at := Vector2(0, size.y * 0.68)
	_face.draw_string(font, at, words, HORIZONTAL_ALIGNMENT_CENTER, size.x, px, UiStyle.TITLE)
	if progress >= 0.0:
		var bar := Rect2(size.x * 0.4, size.y * 0.72, size.x * 0.2, maxf(3.0, size.y * 0.004))
		_face.draw_rect(bar, UiStyle.TRACK)
		_face.draw_rect(Rect2(bar.position, bar.size * Vector2(clampf(progress, 0, 1), 1)), UiStyle.FILL)
