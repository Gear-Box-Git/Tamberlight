class_name UiMarkers
extends Control
## Names and distances over places, ships and people, with a pointer for those out of view.

## Metres. Further than this is another world.
const FAR := 1.0e6

var fov := 75.0
var pitch := 0.0
var heading := 0.0
var camera: Camera3D
var items: Array = []
## The line down to the pad, nearest point first, and whether the ship comes down it well.
var way := PackedVector3Array()
var way_tone := ""
## Panels a label must not cover. The diamond still shows.
var avoid: Array[Rect2] = []
## A panel that nothing at all is drawn over, such as the law's (FightHud).
var cover := Rect2()
## Pointers to things out of view stay inside this.
var ring := Rect2()
var dot := false


static func make() -> UiMarkers:
	var m := UiMarkers.new()
	m.mouse_filter = Control.MOUSE_FILTER_IGNORE
	return m


func show_state(s: UiState, cam: Camera3D, vertical_fov: float) -> void:
	# The first is where to go now, so its name is placed first.
	items = (s.markers + s.calls).filter(func(m: Dictionary) -> bool: return wanted(m, s))
	way = way_down(s)
	way_tone = "attention" if str(s.landing.get("verdict", "")) != "" else "good"
	camera = cam
	fov = vertical_fov
	heading = s.heading
	pitch = float(s.ship.get("pitch", 0.0)) if s.context == "pilot" and s.ship.get("pitch") != null else 0.0
	dot = s.context == "foot" and s.prompts.any(func(p: Dictionary) -> bool: return p.get("action") == "use" and str(p.get("off", "")) == "")
	queue_redraw()


## Other worlds are only in the way at a port or near the ground, unless you are setting off for one.
static func wanted(m: Dictionary, s: UiState) -> bool:
	return m.get("goal", false) or s.context != "pilot" or float(m.get("distance", 0.0)) < FAR or s.here == "" \
		or s.ship.get("mode", "") == "Travel" or str(m.get("name", "")) == str(s.burn.get("to", "-"))


## Only a pilot on the way in is shown the line.
static func way_down(s: UiState) -> PackedVector3Array:
	if s.context != "pilot" or s.landing.get("leaving", false):
		return PackedVector3Array()
	return PackedVector3Array(s.landing.get("way", []))


## The stretches of the line that are in front of the eye, as pairs of places on the screen.
func stretches() -> PackedVector2Array:
	var out := PackedVector2Array()
	if camera == null or not camera.is_inside_tree():
		return out
	var into := camera.global_transform.affine_inverse()
	var per := size / camera.get_viewport().get_visible_rect().size
	for i in way.size() - 1:
		if (into * way[i]).z < -1.0 and (into * way[i + 1]).z < -1.0:
			out.append_array([camera.unproject_position(way[i]) * per, camera.unproject_position(way[i + 1]) * per])
	return out


func _draw_way() -> void:
	var on := stretches()
	var screen := Rect2(Vector2.ZERO, size)
	for i in range(0, on.size(), 2):
		# A gap between them, so that it reads as a mark and not as a thing out there.
		var to := on[i].lerp(on[i + 1], 0.6)
		var hidden := func(r: Rect2) -> bool: return r.has_point(on[i]) or r.has_point(to)
		if hidden.call(screen) and not hidden.call(cover) and not avoid.any(hidden):
			UiHudDraw.stroke(self, PackedVector2Array([on[i], to]), Color(UiStyle.tone(way_tone), 0.75), 2.0)


## {"at": place, "seen": bool, "way": direction for the pointer}, or empty when unknown.
func place(m: Dictionary) -> Dictionary:
	var mid := size / 2.0
	var at: Vector2
	var seen := true
	if m.get("position") is Vector3 and camera != null and camera.is_inside_tree():
		var local := camera.global_transform.affine_inverse() * (m["position"] as Vector3)
		if local.z < -0.01:
			at = camera.unproject_position(m["position"])
			# The camera answers in its viewport's own pixels.
			at *= size / camera.get_viewport().get_visible_rect().size
		else:
			seen = false
			var flat := Vector2(local.x, -local.y)
			at = mid + (flat.normalized() if flat.length() > 0.001 else Vector2.DOWN) * size.length()
	elif m.get("bearing") != null:
		var off := UiHudDraw.turn(heading, m["bearing"])
		var px := size.y / 2.0 / tan(deg_to_rad(fov / 2.0))
		if absf(off) < 80.0:
			at = mid + Vector2(px * tan(deg_to_rad(off)), px * tan(deg_to_rad(clampf(pitch, -80, 80))))
		else:
			seen = false
			at = Vector2(size.x * (2.0 if off > 0 else -1.0), mid.y)
	else:
		return {}
	if not seen or not Rect2(Vector2.ZERO, size).grow(-24).has_point(at):
		var way := (at - ring.get_center()).normalized()
		return {"at": to_edge(ring, way), "seen": false, "way": way}
	return {"at": at, "seen": true, "way": Vector2.ZERO}


static func to_edge(r: Rect2, way: Vector2) -> Vector2:
	var half := r.size / 2.0
	var t := minf(half.x / maxf(absf(way.x), 0.0001), half.y / maxf(absf(way.y), 0.0001))
	return r.get_center() + way * t


static func words(m: Dictionary) -> String:
	var out := str(m.get("name", ""))
	if m.get("distance") != null:
		out += "  " + UiWords.distance(m["distance"])
	if str(m.get("note", "")) != "":
		out += "  " + str(m["note"])
	return out


func _draw() -> void:
	if dot and not cover.has_point(size / 2.0):
		draw_circle(size / 2.0, 3.0, Color(0, 0, 0, 0.5), true, -1, true)
		draw_circle(size / 2.0, 2.0, UiStyle.TEXT, true, -1, true)
	_draw_way()
	var used: Array[Rect2] = []
	for m in items:
		var p := place(m)
		if p.is_empty():
			continue
		var at: Vector2 = p["at"]
		if cover.has_point(at):
			continue
		var colour := UiStyle.tone(str(m.get("tone", "")))
		var goal: bool = m.get("goal", false)
		if p["seen"] and goal:
			UiHudDraw.goal(self, at, 9, colour)
		elif p["seen"]:
			UiHudDraw.diamond(self, at, 7, colour)
		elif goal:
			var w: Vector2 = p["way"]
			var n := Vector2(-w.y, w.x)
			var tip := PackedVector2Array([at + w * 4, at - w * 16 + n * 12, at - w * 11, at - w * 16 - n * 12])
			draw_colored_polygon(tip, colour)
			UiHudDraw.stroke(self, tip, Color(0, 0, 0, 0.6), 1.5)
		else:
			var w: Vector2 = p["way"]
			var n := Vector2(-w.y, w.x)
			UiHudDraw.stroke(self, PackedVector2Array([at - w * 7 + n * 7, at, at - w * 7 - n * 7]), colour, 2)
		var text := words(m)
		var px := UiStyle.px(UiStyle.SIZE_BODY)
		var dims := UiStyle.font(goal).get_string_size(text, HORIZONTAL_ALIGNMENT_LEFT, -1, px)
		var to_left: bool = at.x + 24 + dims.x > size.x - 20 or (not p["seen"] and p["way"].x > 0.3)
		var plate := Rect2(at + Vector2(-20 - dims.x - 6 if to_left else 14, -dims.y / 2.0), dims + Vector2(12, 0))
		for u in used:
			if u.intersects(plate):
				plate.position.y = u.end.y + 2
		for block in avoid:
			if goal and block.intersects(plate): # where to go is always said: beside what is in the way
				plate.position.y = block.end.y + 4 if at.y > block.get_center().y else block.position.y - plate.size.y - 4
		if cover.intersects(plate) or avoid.any(func(r: Rect2) -> bool: return r.intersects(plate)):
			continue
		used.append(plate)
		draw_rect(plate, Color(0, 0, 0, 0.7 if goal else 0.5))
		UiHudDraw.text(self, Vector2(plate.position.x + 6, plate.get_center().y), text, UiStyle.SIZE_BODY, UiStyle.TEXT, 1, goal)
