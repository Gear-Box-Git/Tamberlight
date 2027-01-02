class_name WorkGauge
extends Control
## Work with the hands, drawn round the point the tool is on, so that the eyes can stay on it. On the left how hot
## a seam of ore is against what it wants, on the right how far the work is, and beside that what it is and what to
## do. Every kind of work uses it, and only while it goes on. Shapes and words say all that the colours do.

const RING := 116.0
## Each side of the ring covers this far up and down from the middle, degrees.
const HALF := 56.0
const THICK := 9.0
## Time to put one head away and bring the next to bear, as in crates/tl-market/src/dig.rs.
const CHANGE := 1.5
## How long it says what came of the work, seconds.
const STAYS := 2.6
const FADE := 0.18
const BEHIND := Color(0, 0, 0, 0.5)

## What to draw: "title", "about", "say" [words, tone], "done" 0 to 1 or below for none, and for a seam "heat",
## "lode", "known", "ends" (the heat it will have when the drill is through) and "scorched", when it can no longer
## break clean.
var now := {}
var _seen := {}
var _shown := 0.0
var _done := 0.0
var _result := []
var _left := 0.0


func _init() -> void:
	mouse_filter = Control.MOUSE_FILTER_IGNORE
	set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)


## `{}` when there is no work in front.
func put(what: Dictionary, dt: float) -> void:
	_left -= dt
	now = what
	if not what.is_empty():
		var to := float(what.get("done", -1.0))
		# It comes in steps. A new piece of work starts from nothing, and never runs backwards.
		_done = to if to < _done or _seen.get("title") != what["title"] else move_toward(_done, to, dt * maxf(0.4, (to - _done) * 8.0))
		_seen = what
	_shown = move_toward(_shown, float(not what.is_empty() or _left > 0.0), dt / FADE)
	visible = _shown > 0.0
	if visible:
		queue_redraw()


## What came of it: a heading, a line and a tone.
func tell(title: String, line: String, tone: String) -> void:
	_result = [title, line, tone]
	_left = STAYS


func _draw() -> void:
	modulate.a = _shown * float(UiSettings.shared().get_value("hud_opacity"))
	var c := size / 2.0
	var ended := _left > 0.0
	if _seen.has("heat") and not now.is_empty():
		_heat(c, _seen)
	if _seen.get("done", -1.0) >= 0.0 and not now.is_empty() and not ended:
		_side(c, -0.02, 1.02, BEHIND, THICK + 12.0, RING, false)
		_side(c, 0.0, 1.0, UiStyle.TRACK, THICK, RING, false)
		_side(c, 0.0, _done, UiStyle.FILL, THICK, RING, false)
		for part: float in [0.0, 1.0]:
			_notch(c, part, 9.0, UiStyle.TEXT, false)
	var at := c + Vector2(RING + 24.0, 0.0)
	var line := UiStyle.px(22) * 1.05
	if ended:
		var tone := UiStyle.tone(_result[2])
		_plate([[_result[0], 26], [_result[1], 19]], at + Vector2(24, -line * 0.5), line, 1, 24.0)
		UiHudDraw.diamond(self, at + Vector2(7, -line * 0.5), 7.0, tone, _result[2] != "danger")
		UiHudDraw.text(self, at + Vector2(24, -line * 0.5), _result[0], 26, tone, 1, true)
		UiHudDraw.text(self, at + Vector2(24, line * 0.55), _result[1], 19, UiStyle.TEXT)
		return
	if _seen.is_empty():
		return
	var say: Array = _seen.get("say", ["", ""])
	var rows := [[_seen["title"], 22]]
	if _seen.get("about", "") != "":
		rows.append([_seen["about"], 18])
	if say[0] != "":
		rows.append([say[0], 21])
	_plate(rows, at + Vector2(0, -line), line, 1)
	UiHudDraw.text(self, at + Vector2(0, -line), _seen["title"], 22, UiStyle.TEXT, 1, true)
	if _seen.get("about", "") != "":
		UiHudDraw.text(self, at, _seen["about"], 18, UiStyle.SECONDARY)
	if say[0] != "":
		UiHudDraw.text(self, at + Vector2(0, line if _seen.get("about", "") != "" else 0.0), say[0], 21, UiStyle.tone(say[1]), 1, true)


## Something dark behind lines of [words, size], the first with its middle at `at`. `more` is room on the left.
func _plate(rows: Array, at: Vector2, line: float, side: int, more := 0.0) -> void:
	var wide := 0.0
	for r: Array in rows:
		wide = maxf(wide, UiStyle.font(true).get_string_size(r[0], HORIZONTAL_ALIGNMENT_LEFT, -1, UiStyle.px(r[1])).x)
	var x := at.x - more if side > 0 else at.x - wide
	draw_rect(Rect2(x - 9.0, at.y - line * 0.5 - 5.0, wide + more + 18.0, line * rows.size() + 10.0), BEHIND)


func _heat(c: Vector2, s: Dictionary) -> void:
	var lode: Dictionary = s["lode"]
	var full: float = lode["bursts"]
	var part := func(heat: float) -> float: return clampf(heat / full, 0.0, 1.0)
	var heat: float = part.call(s["heat"])
	# Glowing rock is as bright as the gauge, so that stands on something dark.
	_side(c, -0.03, 1.03, BEHIND, THICK + 34.0, RING + 4.0, true)
	_side(c, 0.0, 1.0, UiStyle.TRACK, THICK, RING, true)
	if heat > 0.004:
		_side(c, 0.0, heat, SeamRock.heat_colour(heat).lightened(0.15), THICK, RING, true)
	if s["known"]:
		# Outside the ring, or what is hot would hide it: a bracket where the drill works, and in it a broad band for
		# a clean break. Above it a row of teeth, where the rock is ruined.
		var out := RING + THICK + 3.0
		var low: float = part.call(lode["low"])
		var high: float = part.call(lode["high"])
		_side(c, low, high, UiStyle.good(), 2.0, out, true)
		_notch(c, low, 12.0, UiStyle.good(), true)
		_notch(c, high, 12.0, UiStyle.good(), true)
		if not s["scorched"]:
			_side(c, part.call(lode["sweet"]), high, UiStyle.best(), 6.0, out + 3.0, true)
		var tooth := high + 0.03
		while tooth < 1.0:
			var along := _way(tooth, true)
			draw_line(c + along * (out - 2.0), c + along * (out + 7.0), UiStyle.danger(), 2.5, true)
			tooth += 0.035
		_notch(c, 1.0, 14.0, UiStyle.danger(), true)
		if s["ends"] >= 0.0 and heat > 0.05:
			# Where it will have cooled to by the time the drill is through.
			var to := _way(part.call(s["ends"]), true)
			UiHudDraw.stroke(self, PackedVector2Array([c + to * (RING - THICK * 0.5), c + to * (RING + THICK + 9.0)]), UiStyle.TEXT, 2.5)
	var way := _way(heat, true)
	var point := c + way * (RING - THICK + 1.0)
	var wide := way.orthogonal() * 7.0
	draw_colored_polygon(PackedVector2Array([point + way * 2.0, point - way * 14.0 + wide * 1.25, point - way * 14.0 - wide * 1.25]), Color(0, 0, 0, 0.5))
	draw_colored_polygon(PackedVector2Array([point, point - way * 12.0 + wide, point - way * 12.0 - wide]), UiStyle.TEXT)
	var number := "%d%%" % roundi(s["heat"] * 100.0)
	_plate([[number, 26]], c + Vector2(-RING - 40.0, 0.0), UiStyle.px(26) * 1.05, -1)
	UiHudDraw.text(self, c + Vector2(-RING - 40.0, 0.0), number, 26, UiStyle.TEXT, -1, true)


## From the middle towards a part of one side of the ring, 0 at its foot and 1 at its head.
static func _way(part: float, left: bool) -> Vector2:
	var up := deg_to_rad(lerpf(HALF, -HALF, part))
	return Vector2(-cos(up) if left else cos(up), sin(up))


func _side(c: Vector2, from: float, to: float, colour: Color, thick: float, r: float, left: bool) -> void:
	if to - from < 0.003:
		return
	var points := PackedVector2Array()
	var steps := maxi(2, ceili((to - from) * 28.0))
	for i in steps + 1:
		points.append(c + _way(lerpf(from, to, float(i) / steps), left) * r)
	draw_polyline(points, colour, thick, true)


## A short line across the ring.
func _notch(c: Vector2, part: float, long: float, colour: Color, left: bool) -> void:
	var way := _way(part, left)
	draw_line(c + way * (RING - THICK * 0.5), c + way * (RING - THICK * 0.5 + long), colour, 2.0, true)


# What to say of a seam

## `head` is the one in hand and `heat` how hot the rock is at this moment.
static func seam(state: Dictionary, lode: Dictionary, heat: float, head: String, minutes: int) -> Dictionary:
	var known: bool = state["tested"] != null
	var name: String = lode["name"] if known else "rock"
	var out := {"title": name.left(1).to_upper() + name.substr(1), "about": "", "say": ["", ""], "done": -1.0}
	if state["gone"]:
		out["about"] = "Nothing left in it"
		out["say"] = ["Back in %d min" % minutes, "quiet"]
		return out
	var drilled: float = state["drilled"]
	out.merge({"heat": heat, "lode": lode, "known": known, "scorched": state.get("scorched", false) or state.get("held", false), "ends": -1.0, "done": drilled if head == "Drill" or drilled > 0.0 else -1.0}, true)
	if known:
		out["about"] = UiWords.crates(maxi(1, state.get("left", 1))) + " in it"
		out["ends"] = after(heat, lode, CHANGE if head == "Cutter" else 0.0, drilled)
	if state.get("scorched", false):
		out["about"] += (", " if known else "") + "scorched"
	if state.get("hands", 0) > 1:
		out["about"] += (", " if out["about"] != "" else "") + "%d of you at work" % state["hands"]
	out["say"] = _advice(state, lode, heat, head, out["ends"])
	return out


## How hot it is once somebody has waited so long and then drilled the rest.
static func after(heat: float, lode: Dictionary, wait: float, drilled: float) -> float:
	var drill: float = lode["crack_s"] * (1.0 - drilled)
	return heat * exp(-lode["cools"] * (wait + drill)) + lode["drill_warms"] * drill


static func _advice(state: Dictionary, lode: Dictionary, heat: float, head: String, ends: float) -> Array:
	if state["tested"] == null:
		if state["drilled"] > 0.0:
			return ["Testing it", ""]
		return ["Hold the drill on it to test it" if head == "Drill" else "Test it with the drill", "attention"]
	var clean: bool = ends >= lode["sweet"] and not state.get("scorched", false) and not state.get("held", false)
	if heat > lode["high"]:
		return ["Too hot, let it cool" if head == "Drill" else "Stop, or it is ruined", "danger"]
	if head == "Cutter":
		if clean:
			return ["Now for a clean break", "best"]
		if ends >= lode["low"]:
			return ["Hot enough to crack", "good"]
		return ["Keep warming it", ""]
	if heat < lode["low"]:
		return ["Too cold, warm it with the cutter", "attention"]
	var left := seconds_left(heat, lode)
	var time := ", %d s left" % floori(left) if left < 20.0 and state["drilled"] <= 0.0 else ""
	return ["Clean break" + time if clean else "Crack it" + time, "best" if clean else "good"]


## Until it is too cold for the drill.
static func seconds_left(heat: float, lode: Dictionary) -> float:
	return log(heat / lode["low"]) / maxf(lode["cools"], 0.001) if heat > lode["low"] else 0.0


## What came of it, for `tell`. `heat` is what it had at the last.
static func broke(how: String, lode: Dictionary, heat: float) -> Array:
	match how:
		"Clean":
			return ["Clean break", "The rock held: one more crate in it", "best"]
		"Plain":
			return ["Cracked", "One crate of " + lode["name"], "good"]
	return ["It burst", "Too hot, nothing is left of it", "danger"] if heat > lode["high"] else ["It splintered", "Drilled at the wrong heat", "danger"]
