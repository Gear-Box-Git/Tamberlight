class_name ShipRooms
extends RefCounted
## Which rooms can be seen from which. Lamps and reflections only cost anything in those.

const MARGIN := 0.3
const MOST := 2.0

class Way:
	var to: int
	## Motion group of the door, or empty for an opening that is never shut.
	var door: StringName

var _boxes: Array[AABB] = []
var _ways: Array[Array] = []


func _init(d: ShipData) -> void:
	var index := {}
	for r in d.rooms:
		index[r.name] = _boxes.size()
		_boxes.append(AABB(r.min, r.max - r.min))
		_ways.append([])
	var doored := {}
	for x in d.doors:
		var a: int = index.get(x.joins[0], -1)
		var b: int = index.get(x.joins[1], -1)
		if a >= 0 and b >= 0:
			_join(a, b, StringName(x.group))
			doored[Vector2i(mini(a, b), maxi(a, b))] = true
	# stairs and ladders look through the floor
	var climbs: Array[AABB] = []
	for s: Dictionary in d.raw.solids:
		if s.kind == "ramp":
			climbs.append(Transform3D(Basis(s.quat), s.pos) * AABB(-s.half, s.half * 2.0))
	for l: Dictionary in d.raw.ladders:
		climbs.append(AABB(l.foot, Vector3.ZERO).expand(l.top))
	for a in _boxes.size():
		for b in range(a + 1, _boxes.size()):
			if doored.has(Vector2i(a, b)):
				continue
			var lo := _boxes[a].position.max(_boxes[b].position)
			var over := _boxes[a].end.min(_boxes[b].end) - lo
			var beside := over.x > -MARGIN and over.z > -MARGIN and over.y > 0.5
			if beside or climbs.any(func(c: AABB) -> bool: return _touch(c, _boxes[a]) and _touch(c, _boxes[b])):
				_join(a, b, &"")


## Rooms in sight of a point, in the order of ShipData.rooms. All of them from outside the rooms.
## is_open takes a door's motion group.
func seen_from(point: Vector3, is_open: Callable) -> PackedByteArray:
	var out := PackedByteArray()
	out.resize(_boxes.size())
	var todo: Array[int] = []
	for i in _boxes.size():
		if _boxes[i].grow(MARGIN).has_point(point):
			out[i] = 1
			todo.append(i)
	if todo.is_empty():
		out.fill(1)
	while not todo.is_empty():
		for w: Way in _ways[todo.pop_back()]:
			if out[w.to] == 0 and (w.door == &"" or is_open.call(w.door)):
				out[w.to] = 1
				todo.append(w.to)
	return out


## Index of the room a lamp or probe belongs to, or -1.
func room_of(point: Vector3) -> int:
	for margin: float in [0.0, MARGIN]:
		for i in _boxes.size():
			if _boxes[i].grow(margin).has_point(point):
				return i
	return -1


## How much brighter each room's own lamps must be to look the same once the lamps beyond its walls go dark.
## lamps: ShipData.lamps. homes: room_of each, -1 to leave it out.
func make_up(lamps: Array[Dictionary], homes: PackedInt32Array) -> PackedFloat32Array:
	var out := PackedFloat32Array()
	for i in _boxes.size():
		var seen := seen_from(_boxes[i].get_center(), func(_door: StringName) -> bool: return false)
		var own := 0.0
		var lost := 0.0
		for corner in 8:
			var at := _boxes[i].get_center().lerp(_boxes[i].get_endpoint(corner), 0.6)
			for k in lamps.size():
				if homes[k] < 0:
					continue
				var far := at.distance_to(lamps[k].pos)
				var light: float = lamps[k].energy * pow(maxf(1.0 - pow(far / lamps[k].range, 4), 0.0), 2) / maxf(far, 0.3)
				if seen[homes[k]]:
					own += light
				else:
					lost += light
		out.append(clampf(1.0 + lost / maxf(own, 0.001), 1.0, MOST))
	return out


func _join(a: int, b: int, door: StringName) -> void:
	for pair: Array in [[a, b], [b, a]]:
		var w := Way.new()
		w.to = pair[1]
		w.door = door
		_ways[pair[0]].append(w)


static func _touch(climb: AABB, box: AABB) -> bool:
	return box.grow(MARGIN).intersects(climb.grow(0.01))
