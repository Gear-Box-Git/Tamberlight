## Carries a shoulder plate. It follows the arm out to the side but only part of the way forward and up, so it
## stays on top of the shoulder when aiming instead of standing on end. Beside a helmet, a collar or a chest plate it
## rocks aside.
class_name ShoulderCap
extends Node3D

const FORWARD := 0.35
const OUT := 0.7
const MOST_OUT := 0.7 # radians
## With the arm up the shoulder under it swells behind and on top, more than the plate has turned. It rides on that: how
## far, outwards, up and back, and between which angles of the arm from hanging down.
const RIDE := Vector3(0.012, 0.028, 0.033)
const NO_RIDE := 0.05 ## metres inside a helmet or collar at which it does not ride at all
const RAISED := Vector2(0.8, 1.6)
## The most it makes way for a helmet: radians, and metres.
const MOST_ROCK := 0.9
const MOST_SLIDE := 0.09
const TRIES := 7
## Metres deeper at which a place counts for a third as much.
const CHOOSY := 0.015
## Seconds in which it does most of that, so that it never jumps.
const EASE := 0.045
## The same for riding higher or lower.
const RISE := 0.09
## Seconds in which it would fall back to its own place, if nothing kept it out.
const BACK := 0.12
## Metres from the camera within which anyone could see it.
const NEAR := 25.0
const CORNERS := 24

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
var _ride := 1.0 ## how much of RIDE there is room for
var _ride_goal := 1.0
var _new := true
var _frame := -1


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
		_ride = 1.0
		_ride_goal = 1.0
		transform = at
		return
	# Seen for the first time, or again after a while, it is there already.
	var again := _new or dt > 0.25
	_new = false
	var share := 1.0 if again else 1.0 - exp(-dt / EASE)
	var rising := 1.0 if again else 1.0 - exp(-dt / RISE)
	_ride_goal = lerpf(_ride_goal, _room_to_ride(), rising)
	_ride = lerpf(_ride, _ride_goal, rising)
	at = where(_skeleton, _bone, _hang, _ride)
	# It starts from where it was, because from its own place the way out can be to another side a frame later.
	var kept := 0.0 if again else exp(-dt / BACK)
	var to := _make_way(at, _turn_goal * kept, _slide_goal * kept)
	var q := (to.basis * at.basis.inverse()).orthonormalized().get_rotation_quaternion()
	if q.w < 0.0:
		q = -q
	var turn := q.get_axis() * minf(q.get_angle(), MOST_ROCK) if q.get_angle() > 0.0001 else Vector3.ZERO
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
	_new = true


## Riding high brings a plate nearer to a wide helmet or collar. The deeper it would be in one without that, the less it rides.
func _room_to_ride() -> float:
	var at := _skeleton.get_bone_global_pose(_skeleton.get_bone_parent(_bone)) * where(_skeleton, _bone, _hang, 0.0)
	var deepest := 0.0
	for room: HeadRoom in _rooms:
		if not room.is_chest:
			var into := room.frame(_skeleton, false)
			for p in _corners:
				deepest = maxf(deepest, room.depth(into * (at * p)).length())
	return 1.0 - clampf(deepest / NO_RIDE, 0.0, 1.0)


func _make_way(at: Transform3D, turned: Vector3, slid: Vector3) -> Transform3D:
	var parent := _skeleton.get_bone_global_pose(_skeleton.get_bone_parent(_bone))
	var now := parent * Transform3D(_turned(turned) * at.basis, at.origin + slid)
	# What frees it from a collar may push it into the helmet, so the better of the places it came by count for more.
	# To take the best alone would make it jump from one to another.
	var turn_sum := Quaternion(0, 0, 0, 0)
	var place_sum := Vector3.ZERO
	var weights := 0.0
	var first := now.basis.orthonormalized().get_rotation_quaternion()
	for i_try in TRIES + 1:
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
				var deep := out.length()
				if deep > 0.0:
					push += back * out.normalized() * deep
					lever += (p - now.origin) * deep
					deepest = maxf(deepest, deep)
					sum += deep
		var weight := exp(-deepest / CHOOSY)
		var q := now.basis.orthonormalized().get_rotation_quaternion()
		turn_sum += (q if q.dot(first) >= 0.0 else -q) * weight
		place_sum += now.origin * weight
		weights += weight
		if sum <= 0.0 or i_try == TRIES:
			break
		push = push.normalized() * deepest
		lever /= sum
		var axis := lever.cross(push)
		if axis.length() > 1e-6:
			var turn := minf(0.7 * push.length() / lever.length(), MOST_ROCK / TRIES)
			now.basis = Basis(axis.normalized(), turn) * now.basis
		now.origin += (push * 0.3).limit_length(MOST_SLIDE / TRIES)
	return parent.affine_inverse() * Transform3D(Basis(turn_sum.normalized()), place_sum / weights)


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
static func where(skeleton: Skeleton3D, bone: int, hang: Basis, ride_share := 1.0) -> Transform3D:
	var parent := skeleton.get_bone_global_rest(skeleton.get_bone_parent(bone)).basis.orthonormalized()
	var rest := skeleton.get_bone_rest(bone)
	var swing := parent * Basis(skeleton.get_bone_pose_rotation(bone)) * rest.basis.orthonormalized().inverse() * parent.inverse() * hang
	var q := swing.orthonormalized().get_rotation_quaternion()
	if q.w < 0.0:
		q = -q
	var turn := q.get_axis() * q.get_angle() if q.get_angle() > 0.0001 else Vector3.ZERO
	turn = Vector3(turn.x * FORWARD, turn.y * FORWARD, clampf(turn.z * OUT, -MOST_OUT, MOST_OUT))
	var kept := Basis(turn.normalized(), turn.length()) if turn.length() > 0.0001 else Basis.IDENTITY
	# `hang` turns an arm that hangs straight down into the rest pose.
	var along := (swing * Vector3.DOWN)
	var ride := RIDE * ride_share * smoothstep(RAISED.x, RAISED.y, along.angle_to(Vector3.DOWN))
	ride.x *= signf(skeleton.get_bone_global_rest(bone).origin.x)
	return Transform3D(parent.inverse() * kept, rest.origin + parent.inverse() * ride)
