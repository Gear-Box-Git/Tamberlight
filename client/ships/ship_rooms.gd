class_name ShipRooms
extends RefCounted
## Which rooms can be seen from which. Lamps, reflections and the rooms' own parts only cost anything in those.

const SLIVER := 0.002                            # square metres of a doorway nobody sees through. So thin a gap no longer clips what is behind it
const MARGIN := 0.3
const MOST := 2.0
const DOOR_EDGE := 0.08                          # doorways count as this much wider than they are
const HATCH_EDGE := 0.25                         # and hatches: they are measured straight down or across, and a slanting look gets past a step or a rail
const DOORWAY := 0.15                            # metres either side of an opening
const MOST_STEPS := 400                          # looks through holes before giving up and drawing it all

class Way:
	var to: int
	## Motion group of the door, or empty for an opening that is never shut.
	var door: StringName

class Hole:
	var to: int
	## Motion group of the door, or empty for an opening that is never shut.
	var door: StringName
	## Corners of the opening.
	var open: PackedVector3Array
	## Standing in here, both rooms are all round you.
	var reach: AABB
	## Corners of what can be seen through while the door is shut: the window in it. Empty without one.
	var shut: PackedVector3Array

## True if the kit has measured the openings of this ship, so drawn_from can leave rooms out.
var measured := false
var _holes: Array[Array] = []
var _steps := 0
var _boxes: Array[AABB] = []
var _ways: Array[Array] = []


func _init(d: ShipData) -> void:
	var index := {}
	for r in d.rooms:
		index[r.name] = _boxes.size()
		_boxes.append(AABB(r.min, r.max - r.min))
		_ways.append([])
		_holes.append([])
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
	measured = d.raw.has("openings")
	for o: Dictionary in d.raw.get("openings", []):
		var box := AABB(o.min, Vector3.ZERO).expand(o.max)
		var wide := box.grow(HATCH_EDGE)
		var thin := box.size.min_axis_index()
		wide.position[thin] = box.position[thin]
		wide.size[thin] = box.size[thin]
		_cut(index[o.joins[0]], index[o.joins[1]], &"", _corners(wide), PackedVector3Array())


## Doors with what is seen through each while shut: the box round its panes, by motion group.
func add_doors(d: ShipData, panes: Dictionary[StringName, AABB]) -> void:
	var names := d.rooms.map(func(r: Dictionary) -> String: return r.name)
	for x in d.doors:
		var a := names.find(x.joins[0])
		var b := names.find(x.joins[1])
		if a < 0 or b < 0 or a == b:
			continue
		var over := _boxes[a].end.min(_boxes[b].end) - _boxes[a].position.max(_boxes[b].position)
		var along := Vector3.BACK if over.x < over.z else Vector3.RIGHT
		var half: Vector3 = along * (x.size.x / 2 + DOOR_EDGE)
		var box := AABB(x.pos - half - Vector3.UP * DOOR_EDGE, Vector3.ZERO).expand(x.pos + half + Vector3.UP * (x.size.y + DOOR_EDGE))
		var pane := PackedVector3Array()
		if panes.has(StringName(x.group)):
			var p := panes[StringName(x.group)].grow(0.03)
			var thin := 0 if along == Vector3.BACK else 2
			var mid := p.get_center()[thin]
			p.position[thin] = mid
			p.size[thin] = 0.0
			pane = _corners(p)
		_cut(a, b, StringName(x.group), _corners(box), pane)


## Rooms of which any part can be seen from a point, in the order of ShipData.rooms, looking only through openings
## that are in line. All of them from outside the rooms, and on ships whose openings are not measured.
## view: corners of the picture, any distance ahead of the point, to leave out what is beyond its edges too.
func drawn_from(point: Vector3, is_open: Callable, view := PackedVector3Array()) -> PackedByteArray:
	var out := PackedByteArray()
	out.resize(_boxes.size())
	_steps = 0
	if measured:
		for margin: float in [0.0, MARGIN]:
			for i in _boxes.size():
				if _boxes[i].grow(margin).has_point(point):
					_peer(point, i, view, [i], out, is_open)
			if out.count(1) > 0:
				break
	if out.count(1) == 0 or _steps > MOST_STEPS:
		out.fill(1)
	return out


## through: corners of what is left to look through, empty for no limit.
func _peer(point: Vector3, room: int, through: PackedVector3Array, been: Array[int], out: PackedByteArray, is_open: Callable) -> void:
	out[room] = 1
	for h: Hole in _holes[room]:
		if h.to in been:
			continue
		_steps += 1
		if _steps > MOST_STEPS:
			return
		var gap := h.open
		if h.reach.has_point(point):                 # in the doorway itself
			var on: Array[int] = been.duplicate()
			on.append(h.to)
			_peer(point, h.to, through, on, out, is_open)
			continue
		if h.door != &"" and not is_open.call(h.door):
			gap = h.shut
			if through.is_empty() or _through(point, through, h.open).size() >= 3:
				out[h.to] = 1                        # there are cracks round a shut door, and between its leaves
		if not gap.is_empty() and not through.is_empty():
			gap = _through(point, through, gap)
		if gap.size() >= 3:
			var on: Array[int] = been.duplicate()
			on.append(h.to)
			_peer(point, h.to, gap, on, out, is_open)


## The piece of `gap` in sight of a point that looks through `frame`.
static func _through(point: Vector3, frame: PackedVector3Array, gap: PackedVector3Array) -> PackedVector3Array:
	var mid := Vector3.ZERO
	for c in frame:
		mid += c / frame.size()
	for i in frame.size():
		var n := (frame[i] - point).cross(frame[(i + 1) % frame.size()] - point)
		if n.length_squared() < 1e-10:
			continue
		n = n.normalized()
		if n.dot(mid - point) < 0.0:
			n = -n
		var kept := PackedVector3Array()
		for k in gap.size():                         # not Geometry3D.clip_polygon, which drops whole polygons that touch the plane
			var a := gap[k]
			var b := gap[(k + 1) % gap.size()]
			var in_a := n.dot(a - point) + 1e-4
			var in_b := n.dot(b - point) + 1e-4
			if in_a >= 0.0:
				kept.append(a)
			if (in_a >= 0.0) != (in_b >= 0.0):
				kept.append(a.lerp(b, in_a / (in_a - in_b)))
		gap = kept
		if gap.size() < 3:
			return PackedVector3Array()
	var area := Vector3.ZERO
	for k in range(2, gap.size()):
		area += (gap[k - 1] - gap[0]).cross(gap[k] - gap[0]) * 0.5
	return gap if area.length() > SLIVER else PackedVector3Array()


func _cut(a: int, b: int, door: StringName, open: PackedVector3Array, shut: PackedVector3Array) -> void:
	for pair: Array in [[a, b], [b, a]]:
		var h := Hole.new()
		h.to = pair[1]
		h.door = door
		h.open = open
		h.reach = AABB(open[0], Vector3.ZERO).expand(open[2]).grow(DOORWAY)
		h.shut = shut
		_holes[pair[0]].append(h)


## Corners, in turn, of a box that is flat one way.
static func _corners(box: AABB) -> PackedVector3Array:
	var thin := box.size.min_axis_index()
	var u := Vector3.ZERO
	var w := Vector3.ZERO
	u[(thin + 1) % 3] = box.size[(thin + 1) % 3]
	w[(thin + 2) % 3] = box.size[(thin + 2) % 3]
	return [box.position, box.position + u, box.position + u + w, box.position + w]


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


## Index of the only room a thing touches, if it stands wholly inside it, or -1.
func home_of(box: AABB) -> int:
	var found := -1
	for i in _boxes.size():
		if _boxes[i].grow(0.02).intersects(box):
			if found >= 0 or not _boxes[i].encloses(box):
				return -1
			found = i
	return found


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
