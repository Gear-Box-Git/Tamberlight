class_name UiCockpitPanel
extends Control
## One physical screen in a cockpit, drawn at 640 x 480. Reads UiState only.
## Kinds: "course", "load", "systems" (also called "ship"), "flight", "radar", "crew", and "main",
## which is the flight screen, or the ground below while the gear or lift engines are out.

const SIZE := Vector2(640, 480)
const KINDS: Array[String] = ["course", "load", "systems", "ship", "flight", "radar", "crew", "main"]
const BACK := Color("0a1214")
const FAINT := Color(0.84, 0.91, 0.92, 0.28)
## The smallest letters. The glass is small and a panel pixel is about a quarter of a pixel at 1080p, so
## these make capitals of 10 pixels on what is flown by (course, flight) and 8 on the rest.
const NEAR := 57
const REST := 52
## A radar names no more ships than this; the others keep their marks.
const RADAR_NAMES := 6

var kind := "flight"
var state: UiState
var below: Texture2D ## what a camera under the hull sees, 90 degrees across, nose at the top
var eye_at := Vector3.ZERO ## where that camera is, in the ship's own axes
## Every word of the last drawing: {"text", "size", "rect", "tilted"}. Tests measure and compare them.
var written: Array[Dictionary] = []
## Every tone shape of the last drawing: {"at", "tone"}.
var marked: Array[Dictionary] = []


static func make(k: String, s: UiState) -> UiCockpitPanel:
	var p := UiCockpitPanel.new()
	p.kind = k
	p.state = s
	p.size = SIZE
	p.clip_contents = true
	return p


func _draw() -> void:
	written.clear()
	marked.clear()
	draw_rect(Rect2(Vector2.ZERO, SIZE), BACK)
	if state == null or state.ship.is_empty():
		_mid("No power", 260, NEAR, UiStyle.SECONDARY)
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


## Words, no smaller than `size`. The text size setting grows them as far as `most` and `width` allow,
## and what is still too wide is cut off with an ellipsis. `align` -1 ends at `at`, 0 centres on it, 1 starts there.
## Returns how wide they came out.
func _text(t: String, at: Vector2, size := REST, colour := UiStyle.TITLE, width := 600.0, most := 0, align := 1) -> float:
	var f := UiStyle.font(true)
	var big := clampi(roundi(size * float(UiSettings.shared().get_value("text_scale"))), size, maxi(size, most))
	while big > size and _width(t, big) > width:
		big -= 1
	if _width(t, big) > width:
		while not t.is_empty() and _width(t + "…", big) > width:
			t = t.left(-1)
		t = t.strip_edges() + "…"
	var wide := _width(t, big)
	at.x -= 0.0 if align > 0 else (wide if align < 0 else wide / 2.0)
	_note(t, at, big)
	draw_string(f, at, t, HORIZONTAL_ALIGNMENT_LEFT, -1, big, colour)
	return wide


func _right(t: String, at: Vector2, size := REST, colour := UiStyle.TITLE, width := 600.0, most := 0) -> float:
	return _text(t, at, size, colour, width, most, -1)


func _mid(t: String, y: float, size := REST, colour := UiStyle.TITLE, most := 0) -> float:
	return _text(t, Vector2(320, y), size, colour, 608.0, most, 0)


## A sentence over several lines, each centred. `y` is the first baseline.
func _wrap(t: String, y: float, size: int, colour: Color) -> void:
	var line := ""
	var lines: Array[String] = []
	for word in t.split(" "):
		var longer := word if line == "" else line + " " + word
		if line != "" and _width(longer, size) > 600.0:
			lines.append(line)
			line = word
		else:
			line = longer
	lines.append(line)
	for i in mini(lines.size(), 3):
		_mid(lines[i], y + i * (size + 2), size, colour)


func _note(t: String, at: Vector2, size: int, tilted := false) -> void:
	var box := Rect2(at.x, at.y - size * 0.7, _width(t, size), size * 0.88)
	written.append({"text": t, "size": size, "rect": box, "tilted": tilted})


func _width(t: String, size: int) -> float:
	return UiStyle.font(true).get_string_size(t, HORIZONTAL_ALIGNMENT_LEFT, -1, size).x


## The HUD's shape for a tone, so that no state is told by colour alone.
func _mark(tone: String, at: Vector2, r := 16.0) -> void:
	marked.append({"at": at, "tone": tone})
	UiToneMark.paint(self, at, r, tone)


## A word at the right with its tone's shape before it. No tone, no shape.
func _state_word(t: String, at: Vector2, tone: String, size: int, width: float, most := 0) -> void:
	var wide := _right(t, at, size, UiStyle.tone(tone), width, most)
	if tone != "":
		_mark(tone, at - Vector2(wide + 26, size * 0.35))


func _head(left: String, right := "", size := REST, tone := "quiet") -> void:
	var wide := 0.0
	if right != "":
		wide = _right(right, Vector2(620, 48), size, UiStyle.tone(tone), 380.0, size + 6) + 20.0
	_text(left, Vector2(20, 48), size, UiStyle.TITLE, 600.0 - wide, size + 6)
	draw_line(Vector2(20, 64), Vector2(620, 64), FAINT, 2)


func _bar(at: Vector2, width: float, v: float, colour: Color) -> void:
	draw_rect(Rect2(at, Vector2(width, 10)), UiStyle.TRACK)
	draw_rect(Rect2(at, Vector2(width * clampf(v, 0, 1), 10)), colour)


static func _health_tone(v: float) -> String:
	return "" if v > 0.75 else ("attention" if v > 0.35 else "danger")


static func _up(h: float) -> String:
	return "%s m up" % UiWords.number(h) if h < 9999.5 else "%s km up" % UiWords.number(h / 1000.0)


## The two facts along the bottom of the course screen.
func _along_the_foot(left: String, right: String, colour := UiStyle.TEXT) -> void:
	var used := 0.0
	if right != "":
		used = _right(right, Vector2(620, 464), NEAR, UiStyle.TEXT, 260.0, 66) + 24.0
	if left != "":
		_text(left, Vector2(20, 464), NEAR, colour, 600.0 - used, 66)


## A course has two lines of head: where to, which gets a whole line so that no place is cut short, and under
## it what we are doing and how far along with it we are.
func _course_head(top: String, second: String, word: String, tone: String) -> void:
	_text(top, Vector2(20, 50), NEAR, UiStyle.TITLE, 600.0, 60)
	var used := 0.0
	if word != "":
		_state_word(word, Vector2(620, 110), tone, NEAR, 300.0, 60)
		used = _width(word, 60) + 60.0
	if second != "":
		_text(second, Vector2(20, 110), NEAR, UiStyle.TITLE, 600.0 - used, 60)
	draw_line(Vector2(20, 126), Vector2(620, 126), FAINT, 2)


## Where you are going: the burn in space, the pad when landing.
func _course() -> void:
	var land := state.landing
	var burn := state.burn
	var open: bool = land.get("state", "") == "open"
	if land.get("state", "none") not in ["none", "landed", "down"] and not (open and land.get("distance") == null):
		var pad: Variant = land.get("pad")
		_course_head(str(land.get("base", "Open ground")) if open else str(land.get("station", "")),
			("Hangar %d" if land.get("hangar", false) else "Pad %d") % int(pad) if pad != null and not open else "",
			{"asked": "Asked", "queued": "Waiting", "cleared": "Cleared", "open": "Landing"}.get(land["state"], ""),
			"good" if land["state"] in ["cleared", "open"] else "attention")
		# Looking down the approach: the pad is the ring, you are the mark.
		var c := Vector2(320, 268)
		for r in [40.0, 82.0, 124.0]:
			draw_arc(c, r, 0, TAU, 64, FAINT, 3, true)
		var side: Variant = land.get("side")
		if side != null:
			var x := clampf(float(side) / 100.0, -1, 1) * 124.0
			draw_line(c - Vector2(0, 124), c + Vector2(0, 124), FAINT, 3)
			_diamond(c + Vector2(x, 0), 18, UiStyle.best())
		_along_the_foot(UiWords.distance(land["distance"]) if land.get("distance") != null else "",
			"" if land.get("height") == null else _up(land["height"]))
		return
	if state.wick.get("to", "") != "" or float(state.wick.get("dark_s", 0.0)) > 0.0:
		_crossing(state.wick)
		return
	if burn.is_empty() or burn.get("to", "") == "":
		_head("Course", "", NEAR)
		_mid("No course set", 230, 64, UiStyle.SECONDARY, 72)
		_wrap("Choose a place on the map", 310, NEAR, UiStyle.SECONDARY)
		return
	var st: String = burn.get("state", "plan")
	_course_head(str(burn["to"]), "Course", {"plan": "Planned", "align": "Line up", "ready": "Ready", "burning": "Burning"}.get(st, ""),
		"attention" if st == "align" else "good")
	var pts := PackedVector2Array()
	for i in 41:
		var t := i / 40.0
		pts.append(Vector2(60, 372).bezier_interpolate(Vector2(190, 352), Vector2(380, 280), Vector2(560, 164), t))
	draw_polyline(pts, FAINT, 4, true)
	var done := 0.0
	if st == "burning" and float(burn.get("total_s", 0.0)) > 0.0:
		done = clampf(1.0 - float(burn.get("left_s", 0.0)) / float(burn["total_s"]), 0, 1)
	var upto := maxi(1, int(done * 40))
	draw_polyline(pts.slice(0, upto + 1), UiStyle.FILL, 7, true)
	draw_circle(pts[40], 20, UiStyle.best(), false, 6, true)
	_diamond(pts[upto if done > 0.0 else 0], 16, UiStyle.TEXT)
	var left := UiWords.time_left(burn["left_s"]) if burn.get("left_s") != null else ""
	if st == "align" and burn.get("off_line") != null:
		_along_the_foot("%.1f° off" % float(burn["off_line"]), left, UiStyle.attention())
	else:
		_along_the_foot(UiWords.distance(burn["distance"]) if burn.get("distance") != null else "", left)


## The ship's lamps go out from tail to nose while the wick warms, so these do too.
func _crossing(w: Dictionary) -> void:
	if float(w.get("dark_s", 0.0)) > 0.0:
		_wrap("Engines back in %s" % UiWords.time_left(w["dark_s"]), 230, 64, UiStyle.SECONDARY)
		return
	var st: String = w.get("state", "align")
	var warmed := float(w.get("warmed", 0.0))
	_course_head(str(w["to"]), "Crossing", {"align": "Line up", "ready": "Ready", "warming": "Warming"}.get(st, ""),
		"good" if st == "ready" else "attention")
	for i in 12:
		var lit := warmed * 12.0 <= i
		draw_circle(Vector2(56 + i * 48, 150), 15, UiStyle.TEXT if lit else FAINT, lit, -1.0 if lit else 3.0, true)
	var why := UiWords.wick_trouble(w)
	var under := 225.0
	if w.get("flame") is Dictionary and why == "":
		UiFlameGauge.paint(self, Vector2(320, 292), 96.0, w, UiFlameGauge.pair(w["flame"]["at"]))
	elif w.get("glass") != null and float(w.get("glass_max", 0.0)) > 0.0:
		_text("Lampglass", Vector2(20, 220), NEAR, UiStyle.SECONDARY, 340.0)
		_right(UiWords.glass(w["glass"]), Vector2(620, 220), NEAR, UiStyle.TITLE, 240.0)
		_bar(Vector2(20, 238), 600, float(w["glass"]) / float(w["glass_max"]), UiStyle.best())
		under = 296.0
	if why != "":
		_wrap(why, under, NEAR, UiStyle.attention())
	var left := UiWords.time_left(float(w["warm_s"]) * (1.0 - warmed)) if w.get("warm_s") != null else ""
	if why != "" and why.length() > 50:
		return # three lines of why reach the foot
	if w.get("off_line") != null and float(w["off_line"]) > 1.0:
		_along_the_foot("%.1f° off" % float(w["off_line"]), left, UiStyle.attention())
	else:
		_along_the_foot(UiWords.distance(w["distance"]) if w.get("distance") != null else "", left)


func _load() -> void:
	var cargo: Dictionary = state.ship.get("cargo", {})
	if cargo.is_empty():
		_head("Load")
		_mid("Standby", 260, 64, UiStyle.SECONDARY, 72)
		return
	var n := int(cargo.get("crates", 0))
	var room := int(cargo.get("room", 0))
	_head("Load", "%d of %d crates" % [n, room])
	# The hold from above: stacks of two along each side. Nose to the right.
	var cols := maxi(1, ceili(room / 4.0))
	var w := minf(92.0, 592.0 / cols)
	for i in room:
		var col := i / 4
		var in_col := i % 4
		var y := (82.0 if in_col < 2 else 220.0) + (0.0 if in_col % 2 == 0 else 58.0)
		var r := Rect2(20 + col * w + 3, y, w - 6, 50)
		draw_rect(r, UiStyle.FILL if i < n else FAINT, i < n, -1 if i < n else 3)
	draw_line(Vector2(20, 203), Vector2(20 + cols * w, 203), FAINT, 3)
	var used := 0.0
	if cargo.get("balance") != null:
		var b := clampf(float(cargo["balance"]), -1, 1)
		var off := absf(b) > 0.3
		var words := "Balanced" if not off else ("Nose heavy" if b > 0 else "Tail heavy")
		_state_word(words, Vector2(620, 392), "attention" if off else "good", REST, 280.0, 58)
		used = _width(words, 58) + 64.0
		draw_line(Vector2(20, 440), Vector2(620, 440), UiStyle.TRACK, 6)
		draw_line(Vector2(320, 420), Vector2(320, 460), UiStyle.SECONDARY, 3)
		_diamond(Vector2(320 + b * 292, 440), 18, UiStyle.attention() if off else UiStyle.TEXT)
	if cargo.get("kg") != null:
		_text("%s kg" % UiWords.number(cargo["kg"]), Vector2(20, 392), REST, UiStyle.TEXT, 600.0 - used, 60)


func _systems() -> void:
	var p: Dictionary = state.ship.get("power", {})
	var hull: Variant = _num("hull")
	if hull != null and (hull <= 0.75 or not p.has("total")):
		_head("Systems", "Hull %s" % UiWords.percent(hull), REST, _health_tone(hull))
		if hull <= 0.75:
			_mark(_health_tone(hull), Vector2(620 - _width("Hull %s" % UiWords.percent(hull), REST + 6) - 30, 30))
	else:
		_head("Systems", "Power %d of %d" % [int(p["used"]), int(p["total"])] if p.has("used") and p.has("total") else "")
	var parts: Array = state.ship.get("parts", [])
	if parts.is_empty():
		_mid("Standby", 260, 64, UiStyle.SECONDARY, 72)
		return
	# Two columns of four: each part's name, what is wrong with it under that, and a gauge at its side.
	for i in mini(parts.size(), 8):
		var part: Dictionary = parts[i]
		var at := Vector2(10 + (i % 2) * 318, 66 + (i / 2) * 103)
		var v := clampf(float(part.get("state", 0.0)), 0.0, 1.0)
		var word := short_word(part)
		var tone := _health_tone(v) if word != "Hot" or v <= 0.75 else "attention"
		draw_rect(Rect2(at + Vector2(0, 10), Vector2(10, 88)), UiStyle.TRACK)
		draw_rect(Rect2(at + Vector2(0, 98 - 88 * v), Vector2(10, 88 * v)), UiStyle.FILL if tone == "" else UiStyle.tone(tone))
		_text(str(part.get("name", "")), at + Vector2(20, 44), REST, UiStyle.TITLE, 286.0)
		var x := 20.0
		if tone != "":
			_mark(tone, at + Vector2(36, 74))
			x = 60.0
		_text(word, at + Vector2(x, 92), REST, UiStyle.SECONDARY if tone == "" else UiStyle.tone(tone), 306.0 - x)


## What is wrong with a part: what the ship says of it, or else how far gone it is.
static func part_word(part: Dictionary) -> String:
	var note := str(part.get("note", ""))
	if note != "":
		return note
	var v := float(part.get("state", 0.0))
	return "Good" if v > 0.75 else ("Worn" if v > 0.35 else ("Failing" if v > 0.0 else "Off"))


## The same in a word or two, for a small glass: the worst of what the ship says.
static func short_word(part: Dictionary) -> String:
	var said := part_word(part).split(", ")
	if "hot" in said:
		return "Hot"
	var word := said[0].replace(" of ", "/")
	return word.left(1).to_upper() + word.substr(1)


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
			draw_line(Vector2(-half, y), Vector2(half, y), UiStyle.FILL if d == 0 else Color(UiStyle.FILL, 0.6), 5 if d == 0 else 3, true)
			if d != 0 and d % 20 == 0:
				_note(str(absi(d)), Vector2(100, y + 20), NEAR, true)
				draw_string(UiStyle.font(true), Vector2(100, y + 20), str(absi(d)), HORIZONTAL_ALIGNMENT_LEFT, -1, NEAR, UiStyle.SECONDARY)
		draw_set_transform_matrix(Transform2D.IDENTITY)
	for s in [-1.0, 1.0]:
		draw_line(c + Vector2(s * 26, 0), c + Vector2(s * 90, 0), UiStyle.best(), 9)
	draw_circle(c, 8, UiStyle.best(), false, 5, true)
	draw_rect(Rect2(0, 0, 640, 76), BACK)
	draw_rect(Rect2(0, 398, 640, 82), BACK)
	var word: String = UiWords.MODES.get(mode, mode)
	var used := 0.0
	if word != "":
		used = _right(word, Vector2(620, 60), NEAR, UiStyle.TITLE, 240.0, 66) + 24.0
	var sp: Variant = _num("speed")
	if sp != null:
		_text("%s %s" % UiWords.speed(sp), Vector2(20, 60), 64, UiStyle.TEXT, 600.0 - used, 76)
	var f: Variant = _num("fuel")
	used = 0.0
	if f != null:
		var tone := "" if f > 0.35 else _health_tone(f)
		var say := "Fuel %s" % UiWords.percent(f)
		var wide := _right(say, Vector2(620, 462), NEAR, UiStyle.TITLE if tone == "" else UiStyle.tone(tone), 300.0, 66)
		used = wide + 24.0
		if tone != "":
			_mark(tone, Vector2(620 - wide - 26, 442))
			used += 44.0
	var h: Variant = _num("height")
	if h != null:
		_text("%s m" % UiWords.number(h) if h < 9999.5 else "%s km" % UiWords.number(h / 1000.0), Vector2(20, 462), NEAR, UiStyle.TEXT, 600.0 - used, 66)
	# What the pilot has to do something about, on a plate over the foot of the horizon.
	var g: Variant = _num("gear")
	if state.ship.get("stalling", false):
		_plate("Stall", "danger")
	elif g != null and g > 0.0:
		_plate("Wheels down" if g >= 0.99 else "Wheels moving", "good" if g >= 0.99 else "attention")


func _plate(t: String, tone: String) -> void:
	var wide := _width(t, NEAR) + 48.0
	draw_rect(Rect2(320 - wide / 2.0 - 20, 338, wide + 40, 58), BACK)
	_mark(tone, Vector2(320 - wide / 2.0 + 16, 368))
	_text(t, Vector2(320 - wide / 2.0 + 48, 387), NEAR, UiStyle.tone(tone))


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
			draw_circle(at, 26, BACK, false, 10, true)
			draw_circle(at, 26, UiStyle.best(), false, 5, true)
			for d: Vector2 in [Vector2.UP, Vector2.DOWN, Vector2.LEFT, Vector2.RIGHT]:
				draw_line(at + d * 26, at + d * 46, BACK, 10)
				draw_line(at + d * 26, at + d * 46, UiStyle.best(), 5)
	draw_rect(Rect2(0, 0, 640, 76), BACK)
	draw_rect(Rect2(0, 398, 640, 82), BACK)
	var used := 0.0
	var sp: Variant = _num("speed")
	if sp != null:
		used = _right("%s %s" % UiWords.speed(sp), Vector2(620, 58), NEAR, UiStyle.TEXT, 360.0, 66) + 24.0
	_text("Below", Vector2(20, 58), NEAR, UiStyle.TITLE, 600.0 - used, 66)
	used = 0.0
	var climb: Variant = _num("climb")
	if climb != null and absf(climb) >= 0.05:
		var say := "%s %.1f m/s" % ["Up" if climb > 0.0 else "Down", absf(climb)]
		var wide := _right(say, Vector2(620, 462), NEAR, UiStyle.attention() if climb < -3.0 else UiStyle.TITLE, 320.0)
		used = wide + 24.0
		if climb < -3.0:
			_mark("attention", Vector2(620 - wide - 26, 442))
			used += 44.0
	if h != null:
		_text(_up(h), Vector2(20, 462), NEAR, UiStyle.TEXT, 600.0 - used)


func _crew() -> void:
	_head("Crew", str(state.crew.size()) if not state.crew.is_empty() else "")
	if state.crew.is_empty():
		_wrap("Nobody else aboard", 260, REST, UiStyle.SECONDARY)
		return
	# A few get two lines each; a full ship gets one.
	var few := state.crew.size() <= 4
	for i in mini(state.crew.size(), 8):
		var who: Dictionary = state.crew[i]
		var doing := str(who.get("doing", ""))
		if doing == "":
			doing = str(who.get("where", ""))
		elif doing == UiWords.ELSEWHERE and not few:
			doing = "Elsewhere"
		if few:
			var y := 112.0 + i * 103.0
			_text(str(who.get("name", "")), Vector2(20, y), REST, UiStyle.TITLE, 600.0, 56)
			_text(doing, Vector2(44, y + 48), REST, UiStyle.SECONDARY, 576.0)
		else:
			var y := 104.0 + i * 52.0
			var used := 0.0
			if doing != "":
				used = _right(doing, Vector2(620, y), REST, UiStyle.SECONDARY, 300.0) + 20.0
			_text(str(who.get("name", "")), Vector2(20, y), REST, UiStyle.TITLE, 600.0 - used)


func _radar() -> void:
	_head("Radar", UiWords.distance(state.radar_range))
	var c := Vector2(320, 272)
	for i in 3:
		draw_arc(c, 62.0 * (i + 1), 0, TAU, 72, FAINT, 3, true)
	draw_colored_polygon(PackedVector2Array([c, c + Vector2(-107, -152), c + Vector2(107, -152)]), Color(UiStyle.SCAN, 0.1))
	draw_colored_polygon(PackedVector2Array([c + Vector2(0, -18), c + Vector2(13, 15), c + Vector2(-13, 15)]), UiStyle.TEXT)
	var seen: Array = []
	for r: Dictionary in state.radar:
		var at := Vector2(float(r.get("x", 0.0)), -float(r.get("y", 0.0))) / maxf(state.radar_range, 1.0) * 186.0
		if at.length() <= 186.0:
			seen.append([str(r.get("tone", "")), c + at, str(r.get("name", ""))])
	# The worst are named first, so that they get the room.
	var worst := func(tone: String) -> int: return posmod(["danger", "attention", "best", "good"].find(tone), 5)
	seen.sort_custom(func(a: Array, b: Array) -> bool: return worst.call(a[0]) < worst.call(b[0]))
	var taken: Array[Rect2] = [Rect2(c - Vector2(16, 20), Vector2(32, 40))]
	for s: Array in seen:
		_mark(s[0], s[1])
		taken.append(Rect2(s[1] - Vector2(16, 16), Vector2(32, 32)))
	var named := 0
	for s: Array in seen:
		if named < RADAR_NAMES and s[2] != "" and _label(s[2], s[1], UiStyle.tone(s[0]), taken):
			named += 1


## A name beside its mark, wherever there is room for it among the others. Left off when there is none.
func _label(t: String, at: Vector2, colour: Color, taken: Array[Rect2]) -> bool:
	var wide := minf(_width(t, REST), 300.0)
	var glass := Rect2(4, 68, 632, 412)
	var tall := REST * 0.88
	for off: Vector2 in [Vector2(22, -0.5), Vector2(-22 - wide, -0.5), Vector2(-wide / 2.0, -1.4), Vector2(-wide / 2.0, 0.4),
			Vector2(22, -1.4), Vector2(22, 0.4), Vector2(-22 - wide, -1.4), Vector2(-22 - wide, 0.4)]:
		var box := Rect2(at.x + off.x, at.y + off.y * tall, wide, tall)
		if not glass.encloses(box) or taken.any(func(o: Rect2) -> bool: return o.intersects(box)):
			continue
		taken.append(box)
		_text(t, Vector2(box.position.x, box.position.y + REST * 0.7), REST, colour, wide + 0.5)
		return true
	return false


func _diamond(at: Vector2, r: float, colour: Color) -> void:
	draw_colored_polygon(PackedVector2Array([at + Vector2(0, -r), at + Vector2(r, 0), at + Vector2(0, r), at + Vector2(-r, 0)]), colour)
