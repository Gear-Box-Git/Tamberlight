class_name PersonCamera
extends Camera3D
## The view of the person this client plays: from their eyes, or over a shoulder.
## Works for any stance, seats included. Direction comes only from the player's look angles, so
## nothing the head or body does can roll or shake the view.

## The PersonRig being played.
@export var rig: Node3D
@export var third_person := false: set = set_third_person
## 1 or -1: which shoulder.
@export_enum("Right:1", "Left:-1") var shoulder := 1
## How much of the head's movement reaches the view. 0 is perfectly smooth, 1 is all of it.
@export_range(0.0, 1.0) var bob := 0.35
@export var distance := 2.3
## Physics layers that push the third-person camera in.
@export_flags_3d_physics var collision_mask := 1
## Looking around without turning the body, in radians: x to the left, y up.
var around := Vector2.ZERO
## Times `distance`.
var zoom := 1.0
## Knocked down. From their eyes they would see only their own collar, so the view stands over them instead.
var down := false
## Off when the game reads the keys itself.
@export var handle_keys := true

## Finds walls where there are no physics bodies, such as inside ships:
## `(from: Vector3, move: Vector3, radius: float) -> float`, all global, giving how much of `move`
## a ball can do before it touches something, 0 to 1. Used as well as physics.
var wall_probe := Callable()

const SWITCH_TIME := 0.35
const TILT_TIME := 0.25
const PROBE_RADIUS := 0.16
## Closer than this to the eyes, the camera would see the inside of the head.
const HEAD_CLEAR := 0.35
const STANCE_FLOAT := 5
## How far over the head of someone lying down the view goes, and how far behind it.
const OVER := 0.9
const OVER_BACK := 1.5

## 0 first person, 1 third.
var _blend := 0.0
var _side := 1.0
## 0 as ever, 1 over someone lying down.
var _over := 0.0
var _back := 0.0
var _tilt := Quaternion.IDENTITY
var _up := Vector3.ZERO
var _steady := Vector3.ZERO
var _steadier := Vector3.ZERO
var _stance := -1
var _stance_age := 0.0
var _probe := PhysicsShapeQueryParameters3D.new()


func _ready() -> void:
	process_priority = 100 # after the rig has moved
	top_level = true
	near = 0.04
	_blend = float(third_person)
	_side = shoulder
	var ball := SphereShape3D.new()
	ball.radius = PROBE_RADIUS
	_probe.shape = ball


func _unhandled_key_input(event: InputEvent) -> void:
	var key := event as InputEventKey
	if not handle_keys or not key.pressed or key.echo:
		return
	match key.physical_keycode:
		KEY_V: third_person = not third_person
		KEY_X: swap_shoulder()


func set_third_person(on: bool) -> void:
	third_person = on


func swap_shoulder() -> void:
	shoulder = -shoulder


## Forget all smoothing: after a teleport or a change of ship.
func snap() -> void:
	_up = Vector3.ZERO
	_stance = -1
	_tilt = Quaternion.IDENTITY
	_blend = float(third_person or down)
	_over = float(down)


func _process(dt: float) -> void:
	if rig:
		follow(dt)


func follow(dt: float) -> void:
	var stance: int = rig.get_stance()
	var body := rig.global_transform.orthonormalized()
	var view := _level(body.basis.y, stance, dt) * Basis(rig.view_basis())
	# From the eyes no further than a neck turns, over the shoulder all the way round.
	var turn := around.x if third_person or down else clampf(around.x, -1.4, 1.4)
	view = view * Basis(Vector3.UP, turn) * Basis(Vector3.RIGHT, around.y)
	var eye := body * _eye(body, stance, dt)

	_blend = move_toward(_blend, float(third_person or down), dt / SWITCH_TIME)
	_over = move_toward(_over, float(down), dt / SWITCH_TIME)
	_side = lerpf(_side, shoulder, 1.0 - exp(-dt / 0.12))
	var at := eye
	if _blend > 0.0:
		at = eye.lerp(_behind(eye, view, body.basis.y, dt), smoothstep(0.0, 1.0, _blend))
	else:
		_back = 0.0
	global_transform = Transform3D(view, at)

	var inside := at.distance_to(eye) < HEAD_CLEAR
	rig.set_first_person(inside)
	set_cull_mask_value(20, not inside) # PersonRig.OWN_HEAD_LAYER


## Turns in gravity's direction arrive a little late; floating, the player steers the tilt directly.
func _level(up: Vector3, stance: int, dt: float) -> Basis:
	if _up != Vector3.ZERO and stance != STANCE_FLOAT and up.dot(_up) > -0.999:
		_tilt = _tilt * Quaternion(up, _up)
	_up = up
	_tilt = _tilt.slerp(Quaternion.IDENTITY, 1.0 - exp(-dt / TILT_TIME)).normalized()
	return Basis(_tilt)


## Eye position in the body's space, with most of the bob taken out.
func _eye(body: Transform3D, stance: int, dt: float) -> Vector3:
	var eye: Vector3 = body.affine_inverse() * rig.eye_transform().origin
	if _stance < 0:
		_steady = eye
		_steadier = eye
		_stance_age = 1.0
	elif stance != _stance:
		_stance_age = 0.0
	_stance = stance
	_stance_age += dt
	# Quick while standing up, sitting down or standing still; slow over the rhythm of steps.
	var slow: bool = _stance_age > 0.6 and rig.get_speed() > 0.3
	var k := 1.0 - exp(-dt / (0.5 if slow else 0.07))
	_steady = _steady.lerp(eye, k)
	_steadier = _steadier.lerp(_steady, k)
	# Sights line up only with the true eye.
	return _steadier.lerp(eye, maxf(bob, rig.get_aimed()))


func _behind(eye: Vector3, view: Basis, up: Vector3, dt: float) -> Vector3:
	var pivot := eye + up * 0.05
	var rise := up * (OVER * _over)
	pivot += rise * _clear(pivot, rise)
	var side := view.x * (0.42 * _side * (1.0 - _over))
	pivot += side * _clear(pivot, side)
	var far := lerpf(distance * zoom, OVER_BACK, _over)
	var back := view.z * far
	var room := far * _clear(pivot, back)
	# In at once, so walls never cut into the picture; out again gently.
	_back = room if room < _back else lerpf(_back, room, 1.0 - exp(-dt / 0.2))
	return pivot + view.z * _back


## How much of `move` a small ball at `from` can do before it touches something, 0 to 1.
func _clear(from: Vector3, move: Vector3) -> float:
	_probe.transform.origin = from
	_probe.motion = move
	_probe.collision_mask = collision_mask
	_probe.exclude = rig.ground_exclude
	var space := get_world_3d().direct_space_state
	var clear := space.cast_motion(_probe)[0] if space else 1.0
	if wall_probe.is_valid():
		clear = minf(clear, wall_probe.call(from, move, PROBE_RADIUS))
	return clear
