class_name UiLadder
extends Control
## Horizon ladder and flight path marker. Air only. They stay round the nose when the view turns away.

var on := false
var pitch := 0.0
var roll := 0.0
var path: Variant = null
var fov := 75.0
## The ship's axes as the camera sees them. As they are, the middle of the screen is the nose.
var turn := Basis.IDENTITY
## The part of the screen that is free of other readouts.
var clear := Rect2()


static func make() -> UiLadder:
	var l := UiLadder.new()
	l.mouse_filter = Control.MOUSE_FILTER_IGNORE
	return l


func show_state(s: UiState, vertical_fov: float) -> void:
	on = s.ship.get("mode", "") == "Air" and s.ship.get("pitch") != null and s.ship.get("roll") != null
	if on:
		pitch = s.ship["pitch"]
		roll = s.ship["roll"]
		path = s.ship.get("path")
		fov = vertical_fov
	queue_redraw()


## Screen pixels from the middle for an angle off the nose.
func reach(degrees: float) -> float:
	return size.y / 2.0 / tan(deg_to_rad(fov / 2.0)) * tan(deg_to_rad(clampf(degrees, -80, 80)))


## Screen place of the flight path marker.
func path_point() -> Vector2:
	var p: Vector2 = path if path is Vector2 else Vector2.ZERO
	return size / 2.0 + Vector2(reach(p.x), -reach(p.y))


## A place on the screen: `up` degrees above the horizon, `along` pixels sideways.
## Rolling left (positive) turns the horizon clockwise.
func rung(up: float, along: float) -> Vector2:
	return size / 2.0 + Vector2(along, -reach(up - pitch)).rotated(deg_to_rad(roll))


## Where something is with the view turned, given its place when looking along the nose. Far off
## the screen when it is behind.
func seen(at: Vector2) -> Vector2:
	var far := reach(45.0)
	var off := at - size / 2.0
	var way := turn * Vector3(off.x, -off.y, -far)
	if way.z > -0.1 * far:
		return size * 10.0
	return size / 2.0 + Vector2(way.x, -way.y) * far / -way.z


func _draw() -> void:
	if not on:
		return
	var fpm := path_point()
	var side := (fpm - size / 2.0).rotated(-deg_to_rad(roll)).x
	for e in range(-90, 91, 5):
		if absf(e - pitch) > 11.0:
			continue
		var gap := 34.0
		var long := 120.0 if e == 0 else 36.0
		for way in [-1.0, 1.0]:
			var a := seen(rung(e, side + way * gap))
			var b := seen(rung(e, side + way * (gap + long)))
			if not (clear.has_point(a) and clear.has_point(b)):
				continue
			if e < 0:
				for i in 3:
					UiHudDraw.stroke(self, PackedVector2Array([a.lerp(b, i / 2.7), a.lerp(b, i / 2.7 + 0.24)]), UiStyle.TEXT, 1.5)
			else:
				UiHudDraw.stroke(self, PackedVector2Array([a, b]), UiStyle.TEXT, 1.5)
			if way > 0 and e != 0:
				UiHudDraw.text(self, b + Vector2(8, 0), str(e), 17, UiStyle.TITLE)
	fpm = seen(fpm)
	if path is Vector2 and clear.has_point(fpm):
		draw_arc(fpm, 8, 0, TAU, 28, UiHudDraw.SHADE, 4, true)
		draw_arc(fpm, 8, 0, TAU, 28, UiStyle.TEXT, 1.6, true)
		for d in [Vector2(1, 0), Vector2(-1, 0), Vector2(0, -1)]:
			UiHudDraw.stroke(self, PackedVector2Array([fpm + d * 8, fpm + d * (17 if d.y < 0 else 26)]), UiStyle.TEXT, 1.6)
