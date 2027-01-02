## Carries a backpack. When its wearer turns or bends at the waist, the pouches and plates on their belt come up
## against the front of the pack, and push its lower end away from the back; the straps hold its upper end.
class_name PackRide
extends Node3D

const NAME := &"belt_rooms"
## Where the straps hold the pack, from the chest joint of the person it was made on.
const TOP := Vector3(0, 0.33, 0.13)
const MOST := 0.22 # radians
const CLEAR := 0.004
## A pack is measured in this many layers from bottom to top, and a belt every so many degrees and metres.
const LAYERS := 24
const TURN := 10.0
const RISE := 0.03
## In front of the wearer no pack reaches the belt.
const FRONT := 20.0
## Metres in from the side of a pack over which it starts to give way, so that nothing jumps.
const SIDE := 0.015
## Seconds in which it does most of that.
const EASE := 0.05
const NEAR := 25.0

static var _packs := {}
static var _belts := {}

var _skeleton: Skeleton3D
var _bone := -1
var _pack: Node3D
var _shape: Array = []
var _rooms: Array = []
var _points: Array[PackedVector3Array] = [] ## of each room, in the space of its bone
var _seen: Array[Transform3D] = [] ## where each room was when the lean was last worked out
var _goal := 0.0
var _lean := 0.0
var _new := true
var _frame := -1
var _carried: Array = [] ## what else leans with the pack: [node, where it hangs on the same bone]


## Whatever a chest plate has at the hips or the waist, for packs to keep out of.
static func add_belt(skeleton: Skeleton3D, bone: int, node: Node3D) -> void:
	skeleton.set_meta(NAME, belts(skeleton) + [[node, bone]])


## Those still worn.
static func belts(skeleton: Skeleton3D) -> Array:
	return skeleton.get_meta(NAME, []).filter(func(r: Array) -> bool:
		return is_instance_valid(r[0]) and not r[0].is_queued_for_deletion() and not r[0].get_parent().is_queued_for_deletion())


## This node hangs where the pack belongs on `bone`, and holds the pack.
func set_up(skeleton: Skeleton3D, bone: int, pack: Node3D) -> void:
	_skeleton = skeleton
	_bone = bone
	_pack = pack
	pack.transform = Transform3D.IDENTITY
	_shape = _measure(pack)
	skeleton.skeleton_updated.connect(_follow)
	_follow()


## A gun slung over the pack leans with it. `node` is a child of something on the same bone.
func carry(node: Node3D) -> void:
	_carried.append([node, node.transform])
	_put()


func lean() -> float:
	return _lean


func _follow() -> void:
	var frame := Engine.get_process_frames()
	step(get_process_delta_time() if frame != _frame and is_inside_tree() else 0.0)
	_frame = frame


func step(dt: float) -> void:
	# While its wearer sits the pack hangs on their seat (pack_stow.gd).
	var on_back := get_parent() is BoneAttachment3D
	var camera := get_viewport().get_camera_3d() if is_inside_tree() else null
	if not on_back or camera != null and camera.global_position.distance_squared_to(_skeleton.global_position) > NEAR * NEAR:
		_new = true
		if _lean != 0.0:
			_lean = 0.0
			_goal = 0.0
			_put()
		return
	_look_round()
	_goal = wanted()
	var share := 1.0 if _new or dt > 0.25 else 1.0 - exp(-dt / EASE)
	_new = false
	var was := _lean
	_lean = lerpf(_lean, _goal, share)
	if _lean != was:
		_put()


func _put() -> void:
	var turn := Transform3D(Basis(Vector3.RIGHT, -_lean), TOP) * Transform3D(Basis.IDENTITY, -TOP)
	_pack.transform = turn
	_carried = _carried.filter(func(c: Array) -> bool: return is_instance_valid(c[0]))
	if _carried.is_empty():
		return
	var all := transform * turn * transform.affine_inverse()
	for c: Array in _carried:
		c[0].transform = all * c[1]


## The chest plate may be put on after the pack, or taken off.
func _look_round() -> void:
	var now := belts(_skeleton)
	if now == _rooms:
		return
	_rooms = now
	_points.clear()
	_seen.clear()
	for room: Array in _rooms:
		_points.append(_outline(room[0]))
		_seen.append(Transform3D(Basis.IDENTITY, Vector3.INF))
	_new = true


## Radians that the pack has to lean for the belt to clear it.
func wanted() -> float:
	var back := (_skeleton.get_bone_global_pose(_bone) * transform).affine_inverse()
	var moved := false
	for r in _rooms.size():
		var at: Transform3D = back * _skeleton.get_bone_global_pose(_rooms[r][1]) * _rooms[r][0].transform
		if not at.is_equal_approx(_seen[r]):
			_seen[r] = at
			moved = true
	if not moved:
		return _goal
	var low: float = _shape[0]
	var tall: float = _shape[1]
	var half: PackedFloat32Array = _shape[2]
	var front: PackedFloat32Array = _shape[3]
	var nearest: float = _shape[4]
	var most := 0.0
	for r in _rooms.size():
		for p in _seen[r] * _points[r]:
			var deep := p.z + CLEAR - nearest
			if deep <= 0.0:
				continue
			var h := (p.y - low) / tall * LAYERS
			if h < -0.3 or h >= LAYERS:
				continue
			var i := maxi(int(h), 0)
			var side := half[i] - absf(p.x)
			if side <= 0.0:
				continue
			deep = (p.z + CLEAR - front[i]) * minf(side / SIDE, 1.0)
			most = maxf(most, deep / maxf(TOP.y - p.y, 0.1))
	return minf(most, MOST)


## For each layer of a pack, how wide it is from the middle and how near to the back it comes:
## [bottom, height, half widths, fronts, the nearest of all].
static func _measure(pack: Node3D) -> Array:
	var key := _meshes(pack).map(func(m: MeshInstance3D) -> Mesh: return m.mesh)
	if _packs.has(key):
		return _packs[key]
	var faces := _faces(pack)
	var low := INF
	var high := -INF
	for p in faces:
		low = minf(low, p.y)
		high = maxf(high, p.y)
	var tall := maxf(high - low, 0.01)
	var half := PackedFloat32Array()
	var front := PackedFloat32Array()
	half.resize(LAYERS)
	front.resize(LAYERS)
	front.fill(INF)
	var nearest := INF
	for i in range(0, faces.size(), 3):
		var a := faces[i]
		var b := faces[i + 1]
		var c := faces[i + 2]
		var wide := maxf(absf(a.x), maxf(absf(b.x), absf(c.x)))
		var near := minf(a.z, minf(b.z, c.z))
		nearest = minf(nearest, near)
		var from := clampi(int((minf(a.y, minf(b.y, c.y)) - low) / tall * LAYERS), 0, LAYERS - 1)
		var to := clampi(int((maxf(a.y, maxf(b.y, c.y)) - low) / tall * LAYERS), 0, LAYERS - 1)
		for n in range(from, to + 1):
			half[n] = maxf(half[n], wide)
			front[n] = minf(front[n], near)
	var out := [low, tall, half, front, nearest]
	_packs[key] = out
	return out


## The points of a belt that stand out furthest, in the belt's own space.
static func _outline(belt: Node3D) -> PackedVector3Array:
	var key := _meshes(belt).map(func(m: MeshInstance3D) -> Mesh: return m.mesh)
	if _belts.has(key):
		return _belts[key]
	var best := {}
	for p in _faces(belt):
		var a := rad_to_deg(atan2(p.x, -p.z))
		if absf(a) < FRONT:
			continue
		var spot := Vector2i(floori(a / TURN), floori(p.y / RISE))
		if not best.has(spot) or Vector2(p.x, p.z).length_squared() > Vector2(best[spot].x, best[spot].z).length_squared():
			best[spot] = p
	var out := PackedVector3Array(best.values())
	_belts[key] = out
	return out


static func _faces(of: Node3D) -> PackedVector3Array:
	var out := PackedVector3Array()
	for m: MeshInstance3D in _meshes(of):
		var at := Transform3D.IDENTITY
		var up: Node3D = m
		while up != of:
			at = up.transform * at
			up = up.get_parent()
		out.append_array(at * m.mesh.get_faces())
	return out


static func _meshes(of: Node3D) -> Array:
	return of.find_children("*", "MeshInstance3D", true, false) + ([of] if of is MeshInstance3D else [])
