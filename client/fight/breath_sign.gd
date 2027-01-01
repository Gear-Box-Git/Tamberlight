## How much of a held breath is left: a thin arc below the middle of the view, and what is heard of it.
## The same in a fight and at the firing range.
class_name BreathSign
extends RefCounted

const AROUND := 46.0
const WIDE := 1.1 ## half of the arc, radians

var _was := 0.0
var _held := false
var _gasping := false


## Once a tick or a frame. Gives the sound to play now, or "".
func step(winded: float) -> String:
	var up := winded > _was + 0.0001
	var down := winded < _was - 0.0001
	_was = winded
	if winded <= 0.0:
		_gasping = false
	if up and not _held:
		_held = true
		return "body/breath_in"
	if _held and winded >= 0.995:
		_held = false
		_gasping = true
		return "body/gasp"
	if _held and down:
		_held = false
		return "body/breath_out"
	return ""


func draw(on: Control, centre: Vector2) -> void:
	if _was < 0.01:
		return
	var colour := UiStyle.danger() if _gasping else UiStyle.attention() if _was > 0.65 else UiStyle.TEXT
	on.draw_arc(centre, AROUND, PI / 2 - WIDE, PI / 2 + WIDE, 24, Color(0, 0, 0, 0.45), 5.0, true)
	var half := WIDE * (1.0 - _was)
	if half > 0.01:
		on.draw_arc(centre, AROUND, PI / 2 - half, PI / 2 + half, 24, Color(colour, 0.95), 2.5, true)
	if _gasping:
		var words := "Out of breath"
		var font := on.get_theme_font("font", "Label")
		var long := font.get_string_size(words, HORIZONTAL_ALIGNMENT_LEFT, -1, 16).x
		on.draw_string_outline(font, centre + Vector2(-long / 2, AROUND + 24), words, HORIZONTAL_ALIGNMENT_LEFT, -1, 16, 5, Color(0, 0, 0, 0.6))
		on.draw_string(font, centre + Vector2(-long / 2, AROUND + 24), words, HORIZONTAL_ALIGNMENT_LEFT, -1, 16, colour)
