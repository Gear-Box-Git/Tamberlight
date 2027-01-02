## Carries a shoulder plate. It follows the arm out to the side but only part of the way forward and up, so it
## stays on top of the shoulder when aiming instead of standing on end. Beside a helmet or a collar it rocks aside.
class_name ShoulderCap
extends Node3D

const FORWARD := 0.5
const OUT := 0.9
const MOST_OUT := 1.05 # radians
## The most it makes way for a helmet: radians, and metres.
const MOST_ROCK := 0.9
const MOST_SLIDE := 0.09
const TRIES := 7
## Seconds in which it does most of that, so that it never jumps.
const EASE := 0.035
## Seconds in which it would fall back to its own place, if nothing kept it out.
const BACK := 0.12
## Metres from the camera within which anyone could see it.
const NEAR := 25.0
const CORNERS := 14

static var _shapes := {}

var _skeleton: Skeleton3D
var _bone := -1
var _hang := Basis.IDENTITY
var _corners: PackedVector3Array = []
var _rooms: Array = []
var _turn := Vector3.ZERO ## how it makes way now, in the space of the arm's parent bone
var _slide := Vector3.ZERO
var _turn_goal := Vector3.ZERO
var _slide_goal := Vector3.ZERO
var _new := true
var _frame := -1
var _allowed := {} ## by room, how deep each corner is with the arms hanging, which is how they were made to fit


## `hang` turns an arm that hangs down into the skeleton's rest pose.
func set_up(skeleton: Skeleton3D, bone: int, plate: Node3D, hang: Basis, size: float) -> void:
	_skeleton = skeleton
	_bone = bone
	_hang = hang
	plate.transform = Transform3D(Basis.from_scale(Vector3.ONE * size), Vector3.ZERO)
	_find_corners(plate)
	skeleton.skeleton_updated.connect(_follow)
	_follow()


func _follow() -> void:
	# More than one update in a frame takes no more time than one.
	var frame := Engine.get_process_frames()
	step(get_process_delta_time() if frame != _frame and is_inside_tree() else 0.0)
	_frame = frame


func step(dt: float) -> void:
	_look_round()
	var at := where(_skeleton, _bone, _hang)
	var camera := get_viewport().get_camera_3d() if is_inside_tree() else null
	if _rooms.is_empty() or camera != null and camera.global_position.distance_squared_to(_skeleton.global_position) > NEAR * NEAR:
		_turn = Vector3.ZERO
		_slide = Vector3.ZERO
		_turn_goal = Vector3.ZERO
		_slide_goal = Vector3.ZERO
		transform = at
		return
	# It starts from where it was, because from its own place the way out can be to another side a frame later.
	var kept := 0.0 if _new or dt > 0.25 else exp(-dt / BACK)
	var to := _make_way(at, _turn_goal * kept, _slide_goal * kept)
	var q := (to.basis * at.basis.inverse()).orthonormalized().get_rotation_quaternion()
	if q.w < 0.0:
		q = -q
	var turn := q.get_axis() * minf(q.get_angle(), MOST_ROCK) if q.get_angle() > 0.0001 else Vector3.ZERO
	# Seen for the first time, or again after a while, it is there already.
	var share := 1.0 if _new or dt > 0.25 else 1.0 - exp(-dt / EASE)
	_new = false
	# Twice over, so that its speed does not jump either.
	_turn_goal = _turn_goal.lerp(turn, share)
	_slide_goal = _slide_goal.lerp((to.origin - at.origin).limit_length(MOST_SLIDE), share)
	_turn = _turn.lerp(_turn_goal, share)
	_slide = _slide.lerp(_slide_goal, share)
	transform = Transform3D(_turned(_turn) * at.basis, at.origin + _slide)


static func _turned(by: Vector3) -> Basis:
	return Basis(by.normalized(), by.length()) if by.length() > 0.0001 else Basis.IDENTITY


## The helmet may be put on after the arms, or taken off.
func _look_round() -> void:
	var now := HeadRoom.of(_skeleton)
	if now == _rooms:
		return
	_rooms = now
	_allowed.clear()
	_new = true
	var parent := _skeleton.get_bone_global_rest(_skeleton.get_bone_parent(_bone))
	var rest := parent * Transform3D(parent.basis.orthonormalized().inverse() * _hang, _skeleton.get_bone_rest(_bone).origin)
	for room: HeadRoom in _rooms:
		var into := room.frame(_skeleton, true)
		var each: PackedFloat32Array = []
		for c in _corners:
			each.append(room.depth(into * (rest * c)).length())
		_allowed[room] = each


func _make_way(at: Transform3D, turned: Vector3, slid: Vector3) -> Transform3D:
	var parent := _skeleton.get_bone_global_pose(_skeleton.get_bone_parent(_bone))
	var now := parent * Transform3D(_turned(turned) * at.basis, at.origin + slid)
	for i_try in TRIES:
		var push := Vector3.ZERO
		var lever := Vector3.ZERO
		var deepest := 0.0
		var sum := 0.0
		for room: HeadRoom in _rooms:
			var into := room.frame(_skeleton, false)
			var back := into.basis.inverse()
			for i in _corners.size():
				var p := now * _corners[i]
				var out := room.depth(into * p)
				var deep: float = out.length() - _allowed[room][i]
				if deep > 0.0:
					push += back * out.normalized() * deep
					lever += (p - now.origin) * deep
					deepest = maxf(deepest, deep)
					sum += deep
		if sum <= 0.0:
			break
		push = push.normalized() * deepest
		lever /= sum
		var axis := lever.cross(push)
		if axis.length() > 1e-6:
			var turn := minf(0.7 * push.length() / lever.length(), MOST_ROCK / TRIES)
			now.basis = Basis(axis.normalized(), turn) * now.basis
		now.origin += (push * 0.3).limit_length(MOST_SLIDE / TRIES)
	return parent.affine_inverse() * now


## Points of the plate to keep out of the helmet.
func _find_corners(plate: Node3D) -> void:
	var meshes: Array = plate.find_children("*", "MeshInstance3D", true, false) + ([plate] if plate is MeshInstance3D else [])
	var key := [meshes.map(func(m: MeshInstance3D) -> Mesh: return m.mesh), plate.transform]
	if _shapes.has(key):
		_corners = _shapes[key]
		return
	var points := PackedVector3Array()
	for m: MeshInstance3D in meshes:
		var at := m.transform
		var up := m.get_parent()
		while m != plate and up != self:
			at = up.transform * at
			up = up.get_parent()
		for i in m.mesh.get_surface_count():
			points.append_array(at * (m.mesh.surface_get_arrays(i)[Mesh.ARRAY_VERTEX] as PackedVector3Array))
	# As far apart as they can be, on the half of the plate towards the neck.
	var inward := -signf(_skeleton.get_bone_global_rest(_bone).origin.x)
	var middle := 0.0
	for p in points:
		middle += p.x / points.size()
	points = PackedVector3Array(Array(points).filter(func(p: Vector3) -> bool: return (p.x - middle) * inward >= 0.0))
	var far: PackedFloat32Array = []
	far.resize(points.size())
	far.fill(INF)
	var next := 0
	for i in points.size():
		if points[i].x * inward > points[next].x * inward:
			next = i
	for n in mini(CORNERS, points.size()):
		_corners.append(points[next])
		var from := points[next]
		for i in points.size():
			far[i] = minf(far[i], points[i].distance_squared_to(from))
			if far[i] > far[next]:
				next = i
	_shapes[key] = _corners


## In the space of the arm's parent bone.
static func where(skeleton: Skeleton3D, bone: int, hang: Basis) -> Transform3D:
	var parent := skeleton.get_bone_global_rest(skeleton.get_bone_parent(bone)).basis.orthonormalized()
	var rest := skeleton.get_bone_rest(bone)
	var swing := parent * Basis(skeleton.get_bone_pose_rotation(bone)) * rest.basis.orthonormalized().inverse() * parent.inverse() * hang
	var q := swing.orthonormalized().get_rotation_quaternion()
	if q.w < 0.0:
		q = -q
	var turn := q.get_axis() * q.get_angle() if q.get_angle() > 0.0001 else Vector3.ZERO
	turn = Vector3(turn.x * FORWARD, turn.y * FORWARD, clampf(turn.z * OUT, -MOST_OUT, MOST_OUT))
	var kept := Basis(turn.normalized(), turn.length()) if turn.length() > 0.0001 else Basis.IDENTITY
	return Transform3D(parent.inverse() * kept, rest.origin)
