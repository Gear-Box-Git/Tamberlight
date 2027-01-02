class_name UiCockpitPanel
extends Control
## One physical screen in a cockpit, drawn at 640 x 480. Reads UiState only.
## Kinds: "course", "load", "systems" (also called "ship"), "flight", "radar", "crew", and "main",
## which is the flight screen, or the ground below while the gear or lift engines are out.

const SIZE := Vector2(640, 480)
const KINDS: Array[String] = ["course", "load", "systems", "ship", "flight", "radar", "crew", "main"]
const BACK := Color("0a1214")
const FAINT := Color(0.84, 0.91, 0.92, 0.28)

var kind := "flight"
var state: UiState
var below: Texture2D ## what a camera under the hull sees, 90 degrees across, nose at the top
var eye_at := Vector3.ZERO ## where that camera is, in the ship's own axes


static func make(k: String, s: UiState) -> UiCockpitPanel:
	var p := UiCockpitPanel.new()
	p.kind = k
	p.state = s
	p.size = SIZE
	p.clip_contents = true
	return p


func _draw() -> void:
	draw_rect(Rect2(Vector2.ZERO, SIZE), BACK)
	if state == null or state.ship.is_empty():
		_mid("No power", Vector2(320, 250), 34, UiStyle.SECONDARY)
		return
	match kind:
		"course": _course()
		"load": _load()
		"systems", "ship": _systems()
		"flight": _flight()
		"crew": _crew()
		"main":
			if shows_below(): _below()
			else: _flight()
		"radar": _radar()


func _num(key: String) -> Variant:
	var v: Variant = state.ship.get(key)
	return float(v) if v is float or v is int else null


func _text(t: String, at: Vector2, size := 28, colour := UiStyle.TITLE, strong := true) -> void:
	draw_string(UiStyle.font(strong), at, t, HORIZONTAL_ALIGNMENT_LEFT, -1, size, colour)


func _width(t: String, size: int) -> float:
	return UiStyle.font(true).get_string_size(t, HORIZONTAL_ALIGNMENT_LEFT, -1, size).x


func _right(t: String, at: Vector2, size := 28, colour := UiStyle.TITLE) -> void:
	_text(t, at - Vector2(_width(t, size), 0), size, colour)


func _mid(t: String, at: Vector2, size := 28, colour := UiStyle.TITLE) -> void:
	_text(t, at - Vector2(_width(t, size) / 2.0, 0), size, colour)


func _head(left: String, right := "", colour := UiStyle.SECONDARY) -> void:
	_text(left, Vector2(24, 44), 32)
	_right(right, Vector2(616, 44), 28, colour)
	draw_line(Vector2(24, 60), Vector2(616, 60), FAINT, 2)


func _bar(at: Vector2, width: float, v: float, colour: Color) -> void:
	draw_rect(Rect2(at, Vector2(width, 10)), UiStyle.TRACK)
	draw_rect(Rect2(at, Vector2(width * clampf(v, 0, 1), 10)), colour)


func _health_colour(v: float) -> Color:
	return UiStyle.FILL if v > 0.75 else (UiStyle.attention() if v > 0.35 else UiStyle.danger())


## Where you are going: the burn in space, the pad when landing.
func _course() -> void:
	var land := state.landing
	var burn := state.burn
	var open: bool = land.get("state", "") == "open"
	if land.get("state", "none") not in ["none", "landed", "down"] and not (open and land.get("distance") == null):
		var pad: Variant = land.get("pad")
		_head(str(land.get("base", "Open ground")) if open else str(land.get("station", "")) + ((", hangar %d" if land.get("hangar", false) else ", pad %d") % int(pad) if pad != null else ""),
			{"asked": "Asked", "queued": "Waiting", "cleared": "Cleared", "open": "Landing"}.get(land["state"], ""),
			UiStyle.good() if land["state"] in ["cleared", "open"] else UiStyle.attention())
		# Looking down the approach: the pad is the ring, you are the mark.
		var c := Vector2(320, 245)
		for r in [45.0, 90.0, 135.0]:
			draw_arc(c, r, 0, TAU, 64, FAINT, 2, true)
		var side: Variant = land.get("side")
		if side != null:
			var x := clampf(float(side) / 100.0, -1, 1) * 135.0
			draw_line(c - Vector2(0, 135), c + Vector2(0, 135), FAINT, 2)
			_diamond(c + Vector2(x, 0), 14, UiStyle.best())
		if land.get("distance") != null:
			_text(UiWords.distance(land["distance"]), Vector2(24, 450), 40, UiStyle.TEXT)
		if land.get("height") != null:
			_right("%s m up" % UiWords.number(land["height"]), Vector2(616, 450), 40, UiStyle.TEXT)
		return
	if state.wick.get("to", "") != "" or float(state.wick.get("dark_s", 0.0)) > 0.0:
		_crossing(state.wick)
		return
	if burn.is_empty() or burn.get("to", "") == "":
		_head("Course")
		_mid("No course set", Vector2(320, 240), 36, UiStyle.SECONDARY)
		_mid("Choose a place on the map", Vector2(320, 282), 26, UiStyle.SECONDARY)
		return
	var st: String = burn.get("state", "plan")
	_head("Course to %s" % burn["to"], {"plan": "Planned", "align": "Line up", "ready": "Ready", "burning": "Burning"}.get(st, ""),
		UiStyle.attention() if st == "align" else UiStyle.good())
	var pts := PackedVector2Array()
	for i in 41:
		var t := i / 40.0
		pts.append(Vector2(70, 350).bezier_interpolate(Vector2(190, 330), Vector2(380, 250), Vector2(560, 110), t))
	draw_polyline(pts, FAINT, 3, true)
	var done := 0.0
	if st == "burning" and float(burn.get("total_s", 0.0)) > 0.0:
		done = clampf(1.0 - float(burn.get("left_s", 0.0)) / float(burn["total_s"]), 0, 1)
	var upto := maxi(1, int(done * 40))
	draw_polyline(pts.slice(0, upto + 1), UiStyle.FILL, 5, true)
	draw_circle(pts[40], 16, UiStyle.best(), false, 4, true)
	_diamond(pts[upto if done > 0.0 else 0], 12, UiStyle.TEXT)
	if st == "align" and burn.get("off_line") != null:
		_text("%.1f° off" % float(burn["off_line"]), Vector2(24, 450), 40, UiStyle.attention())
	elif burn.get("distance") != null:
		_text(UiWords.distance(burn["distance"]), Vector2(24, 450), 40, UiStyle.TEXT)
	if burn.get("left_s") != null:
		_right(UiWords.time_left(burn["left_s"]), Vector2(616, 450), 40, UiStyle.TEXT)


## The ship's lamps go out from tail to nose while the wick warms, so these do too.
func _crossing(w: Dictionary) -> void:
	if float(w.get("dark_s", 0.0)) > 0.0:
		_mid("Engines back in %s" % UiWords.time_left(w["dark_s"]), Vector2(320, 250), 36, UiStyle.SECONDARY)
		return
	var st: String = w.get("state", "align")
	var warmed := float(w.get("warmed", 0.0))
	_head("Crossing to %s" % w["to"], {"align": "Line up", "ready": "Ready", "warming": "Warming"}.get(st, ""),
		UiStyle.good() if st == "ready" else UiStyle.attention())
	for i in 12:
		var lit := warmed * 12.0 <= i
		draw_circle(Vector2(56 + i * 48, 150), 13, UiStyle.TEXT if lit else FAINT, lit, -1.0 if lit else 2.0, true)
	if w.get("flame") is Dictionary and UiWords.wick_trouble(w) == "":
		UiFlameGauge.paint(self, Vector2(320, 318), 118.0, w, UiFlameGauge.pair(w["flame"]["at"]))
	elif w.get("glass") != null and float(w.get("glass_max", 0.0)) > 0.0:
		_text("Lampglass", Vector2(24, 250), 28, UiStyle.SECONDARY)
		_right(UiWords.glass(w["glass"]), Vector2(616, 250), 28)
		_bar(Vector2(24, 268), 592, float(w["glass"]) / float(w["glass_max"]), UiStyle.best())
	var why := UiWords.wick_trouble(w)
	if why != "":
		_mid(why, Vector2(320, 350), 25, UiStyle.attention())
	if w.get("off_line") != null and float(w["off_line"]) > 1.0:
		_text("%.1f° off" % float(w["off_line"]), Vector2(24, 450), 40, UiStyle.attention())
	elif w.get("distance") != null:
		_text(UiWords.distance(w["distance"]), Vector2(24, 450), 40, UiStyle.TEXT)
	if w.get("warm_s") != null:
		_right(UiWords.time_left(float(w["warm_s"]) * (1.0 - warmed)), Vector2(616, 450), 40, UiStyle.TEXT)


func _load() -> void:
	var cargo: Dictionary = state.ship.get("cargo", {})
	if cargo.is_empty():
		_head("Load")
		_mid("Standby", Vector2(320, 250), 32, UiStyle.SECONDARY)
		return
	var n := int(cargo.get("crates", 0))
	var room := int(cargo.get("room", 0))
	_head("Load", "%d of %d crates" % [n, room])
	# The hold from above: six stacks a side, two high. Nose to the right.
	var cols := maxi(1, ceili(room / 4.0))
	var w := minf(92.0, 560.0 / cols)
	for i in room:
		var col := i / 4
		var in_col := i % 4
		var y := (90.0 if in_col < 2 else 245.0) + (0.0 if in_col % 2 == 0 else 52.0)
		var r := Rect2(24 + col * w + 4, y, w - 8, 44)
		draw_rect(r, UiStyle.FILL if i < n else FAINT, i < n, -1 if i < n else 2)
	draw_line(Vector2(24, 217), Vector2(24 + cols * w, 217), FAINT, 2)
	if cargo.get("kg") != null:
		_text("%s kg" % UiWords.number(cargo["kg"]), Vector2(24, 400), 36, UiStyle.TEXT)
	if cargo.get("balance") != null:
		var b := clampf(float(cargo["balance"]), -1, 1)
		var off := absf(b) > 0.3
		var words := "Balanced" if not off else ("Nose heavy" if b > 0 else "Tail heavy")
		_right(words, Vector2(616, 400), 32, UiStyle.attention() if off else UiStyle.good())
		draw_line(Vector2(24, 440), Vector2(616, 440), UiStyle.TRACK, 4)
		draw_line(Vector2(320, 428), Vector2(320, 452), UiStyle.SECONDARY, 2)
		_diamond(Vector2(320 + b * 296, 440), 12, UiStyle.attention() if off else UiStyle.TEXT)


func _systems() -> void:
	var p: Dictionary = state.ship.get("power", {})
	var hull: Variant = _num("hull")
	_head("Systems", "Power %d of %d" % [int(p["used"]), int(p["total"])] if p.has("used") and p.has("total") else ("Hull %s" % UiWords.percent(hull) if hull != null else ""),
		UiStyle.SECONDARY if hull == null or hull > 0.75 else _health_colour(hull))
	var parts: Array = state.ship.get("parts", [])
	if parts.is_empty():
		_mid("Standby", Vector2(320, 250), 32, UiStyle.SECONDARY)
		return
	var step := minf(50.0, 400.0 / parts.size())
	for i in parts.size():
		var part: Dictionary = parts[i]
		var y := 98.0 + i * step
		var v := float(part.get("state", 0.0))
		var c := _health_colour(v)
		_text(str(part.get("name", "")), Vector2(24, y), 28)
		_bar(Vector2(210, y - 15), 240, v, c)
		_right(part_word(part), Vector2(616, y), 28, UiStyle.TITLE if v > 0.75 else c)


## What is wrong with a part: what the ship says of it, or else how far gone it is.
static func part_word(part: Dictionary) -> String:
	var note := str(part.get("note", ""))
	if note != "":
		return note
	var v := float(part.get("state", 0.0))
	return "Good" if v > 0.75 else ("Worn" if v > 0.35 else ("Failing" if v > 0.0 else "Off"))


## Where the horizon line sits: x along it, origin at its middle. 7 px a degree.
## Rolling left is positive, and turns the world clockwise on the glass.
static func horizon(pitch: float, roll: float, centre: Vector2) -> Transform2D:
	var t := Transform2D(deg_to_rad(roll), centre)
	return t.translated_local(Vector2(0, pitch * 7.0))


func _flight() -> void:
	var mode: String = str(state.ship.get("mode", ""))
	var air := mode == "Air"
	var pitch: Variant = _num("pitch")
	var roll: Variant = _num("roll")
	var c := Vector2(320, 240)
	if pitch != null and roll != null:
		draw_set_transform_matrix(horizon(pitch, roll, c))
		var y0 := 0.0
		if air:
			draw_rect(Rect2(-600, y0, 1200, 1200), Color("33231a"))
			draw_rect(Rect2(-600, y0 - 1200, 1200, 1200), Color("14262c"))
		for d in range(-90, 91, 10):
			var y := y0 - d * 7.0
			if absf(y + pitch * 7.0) > 140.0:
				continue
			var half := 170.0 if d == 0 else 80.0
			draw_line(Vector2(-half, y), Vector2(half, y), UiStyle.FILL if d == 0 else Color(UiStyle.FILL, 0.6), 3 if d == 0 else 2, true)
			if d != 0:
				draw_string(UiStyle.font(true), Vector2(90, y + 8), str(absi(d)), HORIZONTAL_ALIGNMENT_LEFT, -1, 22, UiStyle.SECONDARY)
		draw_set_transform_matrix(Transform2D.IDENTITY)
	for s in [-1.0, 1.0]:
		draw_line(c + Vector2(s * 26, 0), c + Vector2(s * 90, 0), UiStyle.best(), 6)
	draw_circle(c, 6, UiStyle.best(), false, 3, true)
	draw_rect(Rect2(0, 0, 640, 66), BACK)
	draw_rect(Rect2(0, 398, 640, 82), BACK)
	var sp: Variant = _num("speed")
	if sp != null:
		var v := UiWords.speed(sp)
		_text("%s %s" % v, Vector2(24, 48), 42, UiStyle.TEXT)
	_right(UiWords.MODES.get(mode, mode), Vector2(616, 46), 34, UiStyle.good())
	var h: Variant = _num("height")
	if h != null:
		_text("%s m" % UiWords.number(h) if h < 9999.5 else "%s km" % UiWords.number(h / 1000.0), Vector2(24, 446), 38, UiStyle.TEXT)
	if state.ship.get("stalling", false):
		_mid("Stall", Vector2(320, 446), 38, UiStyle.danger())
	else:
		var g: Variant = _num("gear")
		if g != null and g > 0.0:
			_mid("Wheels down" if g >= 0.99 else "Wheels moving", Vector2(320, 446), 30, UiStyle.good() if g >= 0.99 else UiStyle.attention())
	var f: Variant = _num("fuel")
	if f != null:
		_right("Fuel %s" % UiWords.percent(f), Vector2(616, 446), 32, UiStyle.TITLE if f > 0.35 else _health_colour(f))


func shows_below() -> bool:
	return below != null and (float(state.ship.get("gear", 0.0)) > 0.01 or float(state.ship.get("lift", 0.0)) > 0.01)


## Where the point under the ship's middle is in the picture, for a level ship this high up.
static func middle(eye: Vector3, height: float) -> Vector2:
	var far := maxf(height + eye.y, 1.0)
	return SIZE / 2.0 + Vector2(-eye.x, -eye.z) / far * SIZE.x / 2.0


func _below() -> void:
	draw_texture_rect(below, Rect2(0, (SIZE.y - SIZE.x * below.get_height() / below.get_width()) / 2.0, SIZE.x, SIZE.x * below.get_height() / below.get_width()), false)
	var h: Variant = state.landing.get("height")
	if h == null: h = _num("height")
	if h != null:
		var at := middle(eye_at, h)
		if Rect2(40, 90, 560, 290).has_point(at):
			draw_circle(at, 26, BACK, false, 7, true)
			draw_circle(at, 26, UiStyle.best(), false, 3, true)
			for d: Vector2 in [Vector2.UP, Vector2.DOWN, Vector2.LEFT, Vector2.RIGHT]:
				draw_line(at + d * 26, at + d * 44, BACK, 7)
				draw_line(at + d * 26, at + d * 44, UiStyle.best(), 3)
	draw_rect(Rect2(0, 0, 640, 66), BACK)
	draw_rect(Rect2(0, 398, 640, 82), BACK)
	_text("Below", Vector2(24, 48), 36)
	var sp: Variant = _num("speed")
	if sp != null:
		_right("%s %s" % UiWords.speed(sp), Vector2(616, 48), 36, UiStyle.TEXT)
	if h != null:
		_text("%s m up" % UiWords.number(h) if h < 9999.5 else "%s km up" % UiWords.number(h / 1000.0), Vector2(24, 450), 40, UiStyle.TEXT)
	var climb: Variant = _num("climb")
	if climb != null and absf(climb) >= 0.05:
		_right("%s %.1f m/s" % ["Up" if climb > 0.0 else "Down", absf(climb)], Vector2(616, 450), 36, UiStyle.attention() if climb < -3.0 else UiStyle.TITLE)


func _crew() -> void:
	_head("Crew", str(state.crew.size()) if not state.crew.is_empty() else "")
	if state.crew.is_empty():
		_mid("Nobody else aboard", Vector2(320, 250), 32, UiStyle.SECONDARY)
		return
	for i in mini(state.crew.size(), 8):
		var who: Dictionary = state.crew[i]
		var y := 104.0 + i * 46.0
		_text(str(who.get("name", "")), Vector2(24, y), 30)
		var doing := str(who.get("doing", ""))
		_right(doing if doing != "" else str(who.get("where", "")), Vector2(616, y), 26, UiStyle.SECONDARY)


func _radar() -> void:
	_head("Radar", UiWords.distance(state.radar_range))
	var c := Vector2(320, 268)
	for i in 3:
		draw_arc(c, 62.0 * (i + 1), 0, TAU, 72, FAINT, 2, true)
	draw_colored_polygon(PackedVector2Array([c, c + Vector2(-107, -152), c + Vector2(107, -152)]), Color(UiStyle.SCAN, 0.1))
	draw_colored_polygon(PackedVector2Array([c + Vector2(0, -12), c + Vector2(8, 10), c + Vector2(-8, 10)]), UiStyle.TEXT)
	for r in state.radar:
		var at := Vector2(float(r.get("x", 0.0)), -float(r.get("y", 0.0))) / maxf(state.radar_range, 1.0) * 186.0
		if at.length() > 186.0:
			continue
		var col := UiStyle.tone(str(r.get("tone", "")))
		_diamond(c + at, 9, col)
		var name := str(r.get("name", ""))
		var flip := c.x + at.x + 18 + _width(name, 24) > 624
		if flip: _right(name, c + at + Vector2(-16, 8), 24, col)
		else: _text(name, c + at + Vector2(16, 8), 24, col)


func _diamond(at: Vector2, r: float, colour: Color) -> void:
	draw_colored_polygon(PackedVector2Array([at + Vector2(0, -r), at + Vector2(r, 0), at + Vector2(0, r), at + Vector2(-r, 0)]), colour)
