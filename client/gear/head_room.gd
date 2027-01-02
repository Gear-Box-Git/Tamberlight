## The space a helmet, its collar or a chest plate takes up, for shoulder plates to keep out of: how wide it is at
## each height.
class_name HeadRoom
extends RefCounted

const BANDS := 10
const NAME := &"head_rooms"
## Metres to stay clear of it: it is rounder in places than it is measured.
const CLEAR := 0.007

var _node: Node3D ## the helmet, collar or chest plate, hanging from its bone
var is_chest := false ## a chest plate, where hoses end
var _bone := -1
var _low := 0.0
var _tall := 0.0
var _middle: PackedVector2Array = []
var _half: PackedVector2Array = []

static var _shapes := {}


static func add(skeleton: Skeleton3D, bone: int, node: Node3D, chest := false) -> void:
	var room := HeadRoom.new()
	room.is_chest = chest
	room._node = node
	room._bone = bone
	room._measure()
	skeleton.set_meta(NAME, of(skeleton) + [room])


## Those still worn.
static func of(skeleton: Skeleton3D) -> Array:
	return skeleton.get_meta(NAME, []).filter(func(r: HeadRoom) -> bool: return r.is_worn())


func is_worn() -> bool:
	return is_instance_valid(_node) and not _node.is_queued_for_deletion() and not _node.get_parent().is_queued_for_deletion()


## From the skeleton to the helmet's own upright space.
func frame(skeleton: Skeleton3D, rest: bool) -> Transform3D:
	return ((skeleton.get_bone_global_rest(_bone) if rest else skeleton.get_bone_global_pose(_bone)) * _node.transform).affine_inverse()


## How far inside a point is, in the helmet's own space: the way out sideways, or zero.
## `grow` is the radius of something round it.
func depth(p: Vector3, grow := 0.0) -> Vector3:
	var h := (p.y - _low) / _tall * BANDS - 0.5
	if h < -0.5 or h > BANDS - 0.5:
		return Vector3.ZERO
	var i := clampi(floori(h), 0, BANDS - 2)
	var part := clampf(h - i, 0.0, 1.0)
	var half := _half[i].lerp(_half[i + 1], part) + Vector2(grow, grow)
	var middle := _middle[i].lerp(_middle[i + 1], part)
	var from := Vector2(p.x, p.z) - middle
	# Between an ellipse and a box, because helmets are.
	var far := pow(pow(absf(from.x) / half.x, 3.0) + pow(absf(from.y) / half.y, 3.0), 1.0 / 3.0)
	if far >= 1.0 or far < 0.01:
		return Vector3.ZERO
	var out := from / far - from
	# Nothing jumps as a plate slips under the edge.
	return Vector3(out.x, 0.0, out.y) * smoothstep(0.0, 0.015, minf(p.y - _low, _low + _tall - p.y))


func _measure() -> void:
	var meshes := _node.find_children("*", "MeshInstance3D", true, false)
	if _node is MeshInstance3D:
		meshes.append(_node)
	var key: Array = meshes.map(func(m: MeshInstance3D) -> Mesh: return m.mesh)
	if not _shapes.has(key):
		var points := PackedVector3Array()
		for m: MeshInstance3D in meshes:
			var at := Transform3D.IDENTITY
			var up: Node3D = m
			while up != _node:
				at = up.transform * at
				up = up.get_parent()
			points.append_array(at * m.mesh.get_faces())
		_shapes[key] = _bands(points)
	var shape: Array = _shapes[key]
	_low = shape[0]
	_tall = shape[1]
	_middle = shape[2]
	_half = shape[3]


## `points` are three to a triangle.
static func _bands(points: PackedVector3Array) -> Array:
	var box := AABB(points[0], Vector3.ZERO)
	for p in points:
		box = box.expand(p)
	var least: PackedVector2Array = []
	var most: PackedVector2Array = []
	least.resize(BANDS)
	most.resize(BANDS)
	least.fill(Vector2.INF)
	most.fill(-Vector2.INF)
	for t in range(0, points.size(), 3):
		var low := points[t].min(points[t + 1]).min(points[t + 2])
		var high := points[t].max(points[t + 1]).max(points[t + 2])
		# A triangle counts for the band beside it too, and a long one for every band between its ends.
		var from := clampi(floori((low.y - box.position.y) / box.size.y * BANDS - 0.5), 0, BANDS - 1)
		var to := clampi(floori((high.y - box.position.y) / box.size.y * BANDS + 0.5), 0, BANDS - 1)
		for i in range(from, to + 1):
			least[i] = least[i].min(Vector2(low.x, low.z))
			most[i] = most[i].max(Vector2(high.x, high.z))
	var middle: PackedVector2Array = []
	var half: PackedVector2Array = []
	for i in BANDS:
		if least[i].x > most[i].x:
			# No points at this height: as wide as the nearest that has some.
			var near := range(BANDS).filter(func(j: int) -> bool: return least[j].x <= most[j].x)
			near.sort_custom(func(a: int, b: int) -> bool: return absi(a - i) < absi(b - i))
			middle.append((least[near[0]] + most[near[0]]) / 2)
			half.append((most[near[0]] - least[near[0]]) / 2)
		else:
			middle.append((least[i] + most[i]) / 2)
			half.append((most[i] - least[i]) / 2)
		half[i] = half[i].max(Vector2(0.01, 0.01)) + Vector2(CLEAR, CLEAR)
	return [box.position.y, box.size.y, middle, half]
