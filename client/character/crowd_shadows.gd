class_name CrowdShadows
extends RefCounted
## In a crowd only the people nearest the camera cast shadows from lamps and the Sun. A lamp draws everybody near it again
## for its shadows, every frame while they move: with 100 people in one hall that was four times the work of the hall itself.
## The rest still stand on the soft contact shadow that the picture as a whole has.

## By shadow quality: how many cast one, and how far off at most, metres.
const MOST: Array[int] = [0, 4, 6, 24]
const FAR: Array[float] = [0.0, 15.0, 40.0, 80.0]

var _next := 0
var _near: Dictionary[Node3D, bool] = {}


## Call every frame. Looks at two people a frame, so nobody notices the change and it costs nothing.
func run(rigs: Array, eye: Vector3, level: int) -> void:
	if rigs.is_empty():
		return
	for k in 2:
		if _next >= rigs.size():
			_next = 0
		if _next == 0:
			var by := rigs.filter(func(r: Node3D) -> bool: return r.is_inside_tree())
			by.sort_custom(func(a: Node3D, b: Node3D) -> bool: return a.global_position.distance_squared_to(eye) < b.global_position.distance_squared_to(eye))
			_near.clear()
			for r: Node3D in by.slice(0, MOST[level]):
				if r.global_position.distance_to(eye) < FAR[level]:
					_near[r] = true
		cast(rigs[_next], _near.has(rigs[_next]))
		_next += 1


## Parts that never cast one, such as eyes, stay as they were made.
static func cast(rig: Node3D, on: bool) -> void:
	for m: GeometryInstance3D in rig.find_children("*", "GeometryInstance3D", true, false):
		if on and m.has_meta("cast"):
			m.cast_shadow = m.get_meta("cast")
			m.remove_meta("cast")
		elif not on and not m.has_meta("cast"):
			m.set_meta("cast", m.cast_shadow)
			m.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
