class_name UiReadout
extends VBoxContainer
## A large number with its unit below, and small facts under that.

var _number: Label
var _unit: Label
var _facts: Array[Label] = []


static func make(align: HorizontalAlignment, facts := 0) -> UiReadout:
	var r := UiReadout.new()
	r.add_theme_constant_override("separation", 3)
	r.mouse_filter = Control.MOUSE_FILTER_IGNORE
	r._number = UiKit.label("", "HudNumber")
	r._unit = UiKit.label("", "HudSmall")
	r._unit.add_theme_color_override("font_color", UiStyle.TITLE)
	r.add_child(r._number)
	r.add_child(r._unit)
	for i in facts:
		r._facts.append(UiKit.label("", "HudSmall"))
		r.add_child(r._facts[i])
	for c in r.get_children():
		(c as Label).horizontal_alignment = align
	return r


## `reading` is [number, unit], or empty to show nothing.
func put(reading: Array, facts := []) -> void:
	visible = not reading.is_empty()
	if not visible:
		return
	_number.text = reading[0]
	_unit.text = reading[1]
	for i in _facts.size():
		_facts[i].text = facts[i] if i < facts.size() else ""
		_facts[i].visible = _facts[i].text != ""


func words() -> String:
	return "%s %s" % [_number.text, _unit.text] if visible else ""


static func speed_of(s: UiState) -> Array:
	return UiWords.speed(s.ship["speed"]) if s.ship.get("speed") != null else []


static func height_of(s: UiState) -> Array:
	return UiWords.height(s.ship["height"]) if s.ship.get("height") != null else []


static func air_facts(s: UiState) -> Array:
	var out := []
	var climb: Variant = s.ship.get("climb")
	if climb != null and absf(climb) >= 1.0:
		out.append("%s %d m/s" % ["Climbing" if climb > 0 else "Sinking", roundi(absf(climb))])
	var wind: Variant = s.ship.get("wind_speed")
	if wind != null and wind >= 1.0:
		var from := ""
		if s.ship.get("wind_from") != null:
			from = " " + wind_side(UiHudDraw.turn(s.heading, s.ship["wind_from"]))
		out.append("Wind %d m/s%s" % [roundi(wind), from])
	return out


## Where the wind comes from, seen from the seat.
static func wind_side(turn: float) -> String:
	var a := absf(turn)
	if a <= 30.0: return "ahead"
	if a >= 150.0: return "behind"
	return "from the right" if turn > 0 else "from the left"
