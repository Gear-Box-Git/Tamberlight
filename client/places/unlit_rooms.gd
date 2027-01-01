class_name UnlitRooms
extends RefCounted
## Finds the rooms of a place that were never marked as rooms, and marks them. An unmarked one has no even light of its
## own, so whatever no lamp reaches is black, or is lit by the sky through its walls.
## Looks round from every spot where a person uses something, and from both sides of every door.

const EYE := 1.5
const HIGH := 2.2                                # over lockers and machines, for where the walls are
const ROOF := 9.0                                # anything higher is no room's ceiling
const WALL := 14.0
const PAINT := "#A09484"
const ENERGY := 0.5
const GLASS := ["_glass_", "_tend_"]             # spots in glasshouses, which the sky does light
const SIDES: Array[Vector3] = [Vector3.RIGHT, Vector3.LEFT, Vector3.BACK, Vector3.FORWARD]


static func add(data: Dictionary) -> void:
	var rooms: Array[AABB] = []
	for p: Dictionary in data.probes:
		if p.interior:
			rooms.append(AABB(Place._v(p.at) - Place._v(p.size) * 0.5, Place._v(p.size)).grow(0.4))
	var spots := _spots(data.points)
	spots = spots.filter(func(at: Vector3) -> bool: return not rooms.any(func(r: AABB) -> bool: return r.has_point(at)))
	if spots.is_empty():
		return
	var solids: Array[Array] = []                # box, and the way into its frame
	for c: Dictionary in data.colliders:
		var half := Place._v(c.half)
		var frame := Transform3D(Basis(Quaternion(c.rot[0], c.rot[1], c.rot[2], c.rot[3]).normalized()), Place._v(c.at))
		solids.append([AABB(-half, half * 2.0), frame.affine_inverse(), frame.origin, half.length()])
	for at: Vector3 in spots:
		if rooms.any(func(r: AABB) -> bool: return r.has_point(at)):
			continue
		var room := _room_round(at, solids)
		if room.has_volume():
			rooms.append(room.grow(0.4))
			var middle := room.get_center()
			data.probes.append({"at": [middle.x, middle.y, middle.z], "size": [room.size.x, room.size.y, room.size.z],
				"ambient": PAINT, "energy": ENERGY, "interior": true})


static func _spots(points: Array) -> Array[Vector3]:
	var out: Array[Vector3] = []
	for p: Dictionary in points:
		if GLASS.any(func(g: String) -> bool: return g in p.name):
			continue
		var at := Place._v(p.at) + Vector3.UP * EYE
		if p.kind == "door":
			var through := Basis(Vector3.UP, deg_to_rad(p.yaw)) * Vector3.BACK * 1.2
			out.append_array([at + through, at - through])
		else:
			out.append(at)
	return out


## No volume if it is not closed: a floor, a roof and at least three walls.
static func _room_round(at: Vector3, solids: Array[Array]) -> AABB:
	var near := solids.filter(func(s: Array) -> bool: return at.distance_to(s[2]) < WALL + s[3] and not (s[0] as AABB).has_point(s[1] * at))
	var up := _free(at, Vector3.UP, ROOF, near)
	var down := _free(at, Vector3.DOWN, 4.0, near)
	if up >= ROOF or down >= 4.0:
		return AABB()
	var high := at + Vector3.UP * minf(HIGH - EYE, up * 0.8)
	var out := AABB(at + Vector3.DOWN * down, Vector3.UP * (up + down))
	var open := 0
	for side in SIDES:
		var far := maxf(_free(at, side, WALL, near), _free(high, side, WALL, near))
		if far >= WALL:
			open += 1
			far = 4.0
		out = out.expand(at + side * far)
	return out if open <= 1 and out.size.x > 1.0 and out.size.z > 1.0 else AABB()


## How far one can go from a point before something solid.
static func _free(from: Vector3, way: Vector3, far: float, solids: Array) -> float:
	for s: Array in solids:
		var into: Transform3D = s[1]
		var hit: Variant = (s[0] as AABB).intersects_segment(into * from, into * (from + way * far))
		if hit != null:
			far = minf(far, (hit as Vector3).distance_to(into * from))
	return far
