class_name ShipView
extends RefCounted
## The view of a ship from outside: straight behind it and a little above, looking the way it flies,
## or from wherever the player has turned it to. It turns with the ship, a moment later.

## How far off, for each metre of the longest side of the ship.
const FAR := 1.05
## Looking down by this much, radians.
const DOWN := 0.14
const STEEPEST := 1.45
## Room to keep round the camera, metres, or the last where that much is not to be had. Beams hang
## further down than the ceiling that counts.
const ROOMY := 2.0
const RADIUS := 0.5
## Seconds it lags behind a turning ship, and the most it may, radians. It shows the ship answering the stick.
const LAG := 0.12
const MOST := 0.14
## Longest ship of each size, metres. A view is remembered for each.
const SIZES := {"small": 30.0, "medium": 70.0, "large": INF}

var _out := 0.0
var _turn := Quaternion.IDENTITY
var _fresh := true


static func size_of(length: float) -> String:
	for s: String in SIZES:
		if length < SIZES[s]:
			return s
	return "large"


## `box` is the ship's own, in its axes. `turn` is how far the player has turned the view, in
## radians: x to the left, y up. `clear`: `(from: Vector3, way: Vector3, radius: float) -> float`,
## how much of the way is free, 0 to 1, starting `from` the ship's middle.
func place(ship: Transform3D, box: AABB, turn: Vector2, zoom: float, dt: float, clear: Callable) -> Transform3D:
	_follow(ship.basis.get_rotation_quaternion(), dt)
	var high := clampf(DOWN - turn.y, -STEEPEST, STEEPEST)
	var view := Basis(_turn) * Basis(Vector3.UP, turn.x) * Basis(Vector3.RIGHT, -high)
	var longest := maxf(box.size.x, box.size.z)
	# It looks past the ship, not at it: over its back, or under its belly when seen from below.
	var over := smoothstep(-0.9, -0.1, high)
	var room := 0.08 * longest
	var lift := Vector3(0, lerpf(box.position.y - room, box.end.y + room, over), 0)
	lift = ship.basis * (lift + Vector3(0, 0, box.get_center().z))
	var up := lift.normalized()
	lift = up * maxf(0.0, (lift.length() + ROOMY) * float(clear.call(Vector3.ZERO, lift + up * ROOMY, RADIUS)) - ROOMY)
	var far := FAR * longest * zoom
	var part := float(clear.call(lift, view.z * far, ROOMY))
	if part < 0.1:
		part = float(clear.call(lift, view.z * far, RADIUS))
	var free := far * part
	# In at once, so that walls never cut into the picture; out again gently.
	_out = free if free < _out or _fresh else lerpf(_out, free, 1.0 - exp(-dt / 0.2))
	_fresh = false
	return Transform3D(view, ship.origin + lift + view.z * _out)


func _follow(ship: Quaternion, dt: float) -> void:
	if _fresh:
		_turn = ship
		return
	_turn = _turn.slerp(ship, 1.0 - exp(-dt / LAG)).normalized()
	var behind := _turn.angle_to(ship)
	if behind > MOST:
		_turn = ship.slerp(_turn, MOST / behind).normalized()


## The next picture starts afresh, not from where the camera last was.
func forget() -> void:
	_fresh = true
