class_name UiCompassStrip
extends Control
## Heading strip, top centre. A tick every 5 degrees, a name every 15.

const PER_DEGREE := 8.25
const REACH := 26.0

var heading := 0.0
var marks: Array = []


static func make() -> UiCompassStrip:
	var c := UiCompassStrip.new()
	c.custom_minimum_size = Vector2(REACH * 2.0 * PER_DEGREE, 50)
	c.mouse_filter = Control.MOUSE_FILTER_IGNORE
	return c


func show_state(s: UiState, cam: Camera3D = null) -> void:
	visible = s.heading_known
	heading = s.heading
	var tilt: Variant = s.ship.get("pitch") if s.context == "pilot" else s.person.get("look_pitch")
	var pitch := 0.0 if tilt == null else (deg_to_rad(tilt) if s.context == "pilot" else float(tilt)) # looks are in radians, as in tl-core
	marks = []
	for m: Dictionary in s.markers + s.calls:
		if m.has("bearing"):
			marks.append(m)
		elif m.get("goal", false) and m.get("position") is Vector3 and cam != null and cam.is_inside_tree():
			var local := cam.global_transform.affine_inverse() * (m["position"] as Vector3)
			var ahead := -local.z * cos(pitch) - local.y * sin(pitch)
			marks.append(m.merged({"bearing": heading + rad_to_deg(atan2(local.x, ahead))}))
	queue_redraw()


## Where a bearing sits, in pixels from the middle.
func offset_of(bearing: float) -> float:
	return UiHudDraw.turn(heading, bearing) * PER_DEGREE


func _draw() -> void:
	var mid := size.x / 2.0
	var labels_every := 15 if UiStyle.px(17) < 27 else 30
	for d in range(ceili((heading - REACH) / 5.0) * 5, floori((heading + REACH) / 5.0) * 5 + 1, 5):
		var x := mid + (d - heading) * PER_DEGREE
		var c := Color(UiStyle.TITLE, _fade(x - mid))
		var major := posmod(d, 15) == 0
		UiHudDraw.stroke(self, PackedVector2Array([Vector2(x, 0), Vector2(x, 10 if major else 5)]), c, 1.2)
		if posmod(d, labels_every) == 0:
			UiHudDraw.text(self, Vector2(x, 14 + UiStyle.px(17) * 0.55), UiWords.compass(d), 17, c, 0, posmod(d, 45) == 0)
	for m in marks:
		if not m.has("bearing"):
			continue
		var off := clampf(offset_of(m["bearing"]), -REACH * PER_DEGREE + 6, REACH * PER_DEGREE - 6)
		if m.get("goal", false):
			UiHudDraw.goal(self, Vector2(mid + off, 8), 5.5, _tone(m))
		else:
			UiHudDraw.diamond(self, Vector2(mid + off, 5), 5, _tone(m))
	var y := 18.0 + UiStyle.px(17) * 1.15
	draw_colored_polygon(PackedVector2Array([Vector2(mid, y), Vector2(mid + 5, y + 7), Vector2(mid - 5, y + 7)]), UiStyle.TEXT)


func _fade(off: float) -> float:
	return clampf((1.0 - absf(off) / (REACH * PER_DEGREE)) * 4.0 + 0.25, 0, 1)


static func _tone(m: Dictionary) -> Color:
	return UiStyle.tone(str(m.get("tone", "")))
