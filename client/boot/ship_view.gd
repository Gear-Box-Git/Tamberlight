class_name ShipView
extends RefCounted
## The view of a ship from outside: behind it, a little above and to one side, until the player looks around.

## Where it is when nobody looks around, for a ship one metre long.
const PLACE := Vector3(0.35, 0.225, 0.85)
const STEEPEST := 1.45
const RADIUS := 0.5

var _out := 0.0


## `turn` is how far the player has looked around, in radians: x to the left, y up.
## `clear`: `(way: Vector3, radius: float) -> float`, how much of the way out from the ship is free, 0 to 1.
func place(ship: Transform3D, length: float, turn: Vector2, zoom: float, dt: float, clear: Callable) -> Transform3D:
	var far := PLACE.length() * length * zoom
	var high := clampf(asin(PLACE.normalized().y) - turn.y, -STEEPEST, STEEPEST)
	var side := atan2(PLACE.x, PLACE.z) + turn.x
	var way := ship.basis * (Vector3(sin(side) * cos(high), sin(high), cos(side) * cos(high)))
	var room := far * float(clear.call(way * far, RADIUS))
	# In at once, so that walls never cut into the picture; out again gently.
	_out = room if room < _out or _out == 0.0 else lerpf(_out, room, 1.0 - exp(-dt / 0.2))
	return Transform3D(Basis.looking_at(-way, ship.basis.y), ship.origin + way * _out)


## The next picture starts afresh, not from where the camera last was.
func forget() -> void:
	_out = 0.0
