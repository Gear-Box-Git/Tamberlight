class_name ShipTurret
extends RefCounted
## One aimed gun on a ship: comes out of the hull, turns, tilts, and folds away again. Made and stepped by ShipModel.

const FOLD_SECONDS := 1.2
const HOMING := 2.5                 # radians a second, when putting the gun away
const FASTEST := 6.0                # and when following an aim
const CATCH_UP := 18.0              # how tightly it follows, per second

## ShipData.turrets entry.
var data: Dictionary
## Every detail level's part.
var turning: Array[Node3D] = []
var tilting: Array[Node3D] = []
## 0 folded, 1 out. Kept up to date by ShipModel.
var out := 1.0
## Where the gun should point, in ship coordinates. Zero: fold away.
var want := Vector3.ZERO
## The same for each hardpoint that shares this turret.
var wants: Dictionary[StringName, Vector3] = {}

var _turn := 0.0
var _tilt := 0.0


## Angles that point the gun at `way`: turn about "up", then tilt.
func angles(way: Vector3) -> Vector2:
	var up: Vector3 = data.up
	var rest: Vector3 = data.rest
	way = way.normalized()
	var flat := way - up * way.dot(up)
	# straight up it can face any way, so it stays as it is
	var turn := _turn if flat.length() < 0.02 else rest.signed_angle_to(flat, up)
	return Vector2(turn, clampf(asin(clampf(way.dot(up), -1.0, 1.0)), data.low, data.high))


## Point one of its guns, or with zero let go of it. Guns on one turret point the same way: the last word counts.
func set_want(gun: StringName, way: Vector3) -> void:
	wants[gun] = way
	want = way
	for other: Vector3 in wants.values():
		if want == Vector3.ZERO:
			want = other


## Where the gun points now, in ship coordinates.
func aim() -> Vector3:
	return _basis() * data.rest


## Mouth of one gun's barrel, -Z the way it fires, in ship coordinates.
func muzzle(gun: StringName) -> Transform3D:
	var way := aim()
	var at: Vector3 = data.pivot + Basis(data.up, _turn) * (data.arm + beside(gun)) + way * data.muzzle
	return Transform3D(Basis.looking_at(way, Vector3.UP if absf(way.y) < 0.99 else Vector3.FORWARD), at)


func beside(gun: StringName) -> Vector3:
	for g: Dictionary in data.guns:
		if g.name == gun:
			return g.at
	return Vector3.ZERO


func folded() -> bool:
	return absf(_turn) < 0.002 and absf(_tilt) < 0.002


## Returns whether there is more to do.
func step(delta: float) -> bool:
	var to := Vector2.ZERO
	var most := HOMING * delta
	if want != Vector3.ZERO:
		if out < 1.0:
			return false                 # ShipModel is bringing it out and will call again
		to = angles(want)
		most = FASTEST * delta
	var turn := wrapf(to.x - _turn, -PI, PI)
	var tilt := to.y - _tilt
	if want != Vector3.ZERO:
		var k := 1.0 - exp(-CATCH_UP * delta)
		turn *= k if absf(turn) > 0.001 else 1.0
		tilt *= k if absf(tilt) > 0.001 else 1.0
	_turn = wrapf(_turn + clampf(turn, -most, most), -PI, PI)
	_tilt += clampf(tilt, -most, most)
	for n in turning:
		n.basis = Basis(data.up, _turn)
	for n in tilting:
		n.basis = Basis(_across(), _tilt)
	return absf(wrapf(to.x - _turn, -PI, PI)) > 0.0001 or absf(to.y - _tilt) > 0.0001


func _across() -> Vector3:
	return data.rest.cross(data.up)


func _basis() -> Basis:
	return Basis(data.up, _turn) * Basis(_across(), _tilt)
