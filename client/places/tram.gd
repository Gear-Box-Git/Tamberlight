class_name Tram
extends Node
## Moves Vantry's cable cars. Add it as a child of the Vantry Place, then call run_to(seconds)
## each frame with the shared world clock, so every player sees the cars in the same spot.
## With `own_clock` on it runs by itself, for previews.

const FILE := "res://assets/places/vantry_tram.json"
const EASE := 0.12

@export var own_clock := false
var data: Dictionary = {}
var _t := 0.0


func _ready() -> void:
	data = JSON.parse_string(FileAccess.get_file_as_string(FILE))
	set_process(own_clock)


func _process(delta: float) -> void:
	_t += delta
	run_to(_t)


func run_to(seconds: float) -> void:
	for car: Dictionary in data.cars:
		var node := get_parent().get_node_or_null(NodePath(car.node)) as Node3D
		if node:
			# The model is stored where the car stands at clock 0.
			var home := Transform3D(Basis(Vector3.UP, deg_to_rad(car.yaw)), Place._v(car.at))
			node.transform = car_at(seconds + car.offset) * home.affine_inverse()


## Where a car is at `t` seconds into its lap. Same sum as car_at() in art/places/vantry/canyon.py.
func car_at(t: float) -> Transform3D:
	var leg := _leg(t)
	if fposmod(t, data.lap_seconds) < leg.start:
		return _at_stop(leg, fposmod(t, data.lap_seconds))
	var u := clampf((fposmod(t, data.lap_seconds) - leg.start) / leg.seconds, 0.0, 1.0)
	var s := u - EASE / 2.0
	if u < EASE:
		s = u * u / (2.0 * EASE)
	elif u > 1.0 - EASE:
		s = 1.0 - EASE - (1.0 - u) * (1.0 - u) / (2.0 * EASE)
	s /= 1.0 - EASE
	var path: Array = leg.path
	var x := s * (path.size() - 1)
	var k := mini(int(x), path.size() - 2)
	return Transform3D(Basis(Vector3.UP, _heading(path)), Place._v(path[k]).lerp(Place._v(path[k + 1]), x - k))


## Changes to the next cable, or goes round the wheel at either end of the line.
func _at_stop(leg: Dictionary, t: float) -> Transform3D:
	var i: int = data.legs.find(leg)
	var old: Array = data.legs[i - 1].path
	var from := Place._v(old[-1])
	var to := Place._v(leg.path[0])
	var w := smoothstep(0.25, 0.75, (t - leg.start) / data.dwell + 1.0)
	var yaw := _heading(old)
	if int(data.order[i]) in [0, data.stops.size() - 1]:
		var way := Vector3(cos(yaw), 0, -sin(yaw))
		return Transform3D(Basis(Vector3.UP, yaw + PI * w),
			from.lerp(to, (1.0 - cos(PI * w)) / 2.0) + way * data.wheel * sin(PI * w))
	return Transform3D(Basis(Vector3.UP, lerp_angle(yaw, _heading(leg.path), w)), from.lerp(to, w))


static func _heading(path: Array) -> float:
	var d := Place._v(path[-1]) - Place._v(path[0])
	return atan2(-d.z, d.x)


## The stop a car is standing at, or "" while it is moving.
func stop_at(t: float) -> String:
	var leg := _leg(t)
	if fposmod(t, data.lap_seconds) < leg.start:
		return data.stops[int(data.order[data.legs.find(leg)])]
	return ""


func _leg(t: float) -> Dictionary:
	t = fposmod(t, data.lap_seconds)
	var out: Dictionary = data.legs[0]
	for leg: Dictionary in data.legs:
		if leg.start - data.dwell <= t:
			out = leg
	return out
