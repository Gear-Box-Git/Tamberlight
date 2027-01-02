class_name RoverView
extends RefCounted
## The view of a rover from behind and a little above, over its driver's head. It follows where the nose points a
## moment later and does not jolt with every stone.

const FAR := 5.0
const DOWN := 0.2
const STEEPEST := 1.3
const RADIUS := 0.25
## How high over the wheels it turns round, metres.
const OVER := 2.1
const LAG := 0.22

var _turn := Quaternion.IDENTITY
var _out := 0.0
var _fresh := true


## `up` is away from the ground. `turn` is how far the player has turned the view: x to the left, y up. `clear`:
## `(from: Vector3, way: Vector3, radius: float) -> float`, global, how much of the way is free.
func place(rover: Transform3D, up: Vector3, turn: Vector2, zoom: float, dt: float, clear: Callable) -> Transform3D:
	# Half with the slope it stands on, so that a hill is not a wall.
	var level := rover.basis.y.slerp(up, 0.5).normalized()
	var nose := (-rover.basis.z).slide(level)
	if nose.length() < 0.1:
		nose = rover.basis.y.slide(level)
	var to := Basis.looking_at(nose.normalized(), level).get_rotation_quaternion()
	_turn = to if _fresh else _turn.slerp(to, 1.0 - exp(-dt / LAG)).normalized()
	var high := clampf(turn.y - DOWN, -STEEPEST, STEEPEST)
	var view := Basis(_turn) * Basis(Vector3.UP, turn.x) * Basis(Vector3.RIGHT, high)
	# The roof over a hold may be low.
	var low := rover.origin + level * 1.0
	var rise := level * (OVER - 1.0)
	var from := low + rise * float(clear.call(low + rise * 0.0, rise, RADIUS))
	var far := view.z * FAR * zoom
	var free := far.length() * float(clear.call(from, far, RADIUS))
	_out = free if free < _out or _fresh else lerpf(_out, free, 1.0 - exp(-dt / 0.2))
	_fresh = false
	return Transform3D(view, from + view.z * _out)


func forget() -> void:
	_fresh = true
