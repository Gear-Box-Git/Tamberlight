## Lets a hose that is fixed at both ends swing as its wearer moves, and bends it round a helmet that turns into it, and
## round an arm or a shoulder that comes up under it.
class_name HoseSwing
extends Node3D

const SHADER := preload("res://gear/gear_hose.gdshader")
const PULL := 90.0                                 # spring, per second squared
const DRAG := 9.0                                  # per second
const MOST := 0.03                                 # metres it swings
const WAY := 8                                     # points that say where it runs, as the shader has it
const TRIES := 5
const EASE := 0.05                                 # seconds in which it does most of giving way
const NEAR := 20.0                                 # metres from the camera; further off nobody can see it
## Metres from the joint or the bone to the outside of the plates there, and the hose's own thickness.
const SHOULDER := 0.150
const UPPER := 0.112
const FORE := 0.100
const THICK := 0.022
const FURTHEST := 0.20

var _skeleton: Skeleton3D
var _arms: Array = []
var _looks: Array[ShaderMaterial] = []
var _way := PackedVector3Array()
var _push: Array[PackedVector3Array] = [] ## right, then left
var _sides := 1 ## a pack with one hose has it on the right
var _wide: Array[float] = [1.0, 1.0] ## the wearer's arms against those the hose was made beside
var _off := Vector3.ZERO
var _speed := Vector3.ZERO
var _was := Vector3.INF
var _going := Vector3.ZERO
var _new := true


func set_up(skeleton: Skeleton3D, bones: Dictionary, hose: Node3D, arm := 1.0, fore := 1.0) -> void:
	_skeleton = skeleton
	_wide = [arm, fore]
	for side: String in ["_r", "_l"]:
		_arms.append([skeleton.find_bone(bones["upper_arm" + side]), skeleton.find_bone(bones["forearm" + side]), skeleton.find_bone(bones["hand" + side])])
		var none := PackedVector3Array()
		none.resize(WAY)
		_push.append(none)
	# This node lies where the hose does, so that both speak of the same space.
	transform = hose.transform
	for i in WAY:
		_way.append((hose.find_child("hose_way_%d" % i, true, false) as Node3D).position)
	for mesh: MeshInstance3D in hose.find_children("*", "MeshInstance3D", true, false) + ([hose] if hose is MeshInstance3D else []):
		if mesh.get_aabb().position.x < -0.05:
			_sides = 2
		for i in mesh.mesh.get_surface_count():
			var look := mesh.get_surface_override_material(i).duplicate() as ShaderMaterial
			look.shader = SHADER
			look.set_shader_parameter("end_in", _way[0])
			look.set_shader_parameter("end_out", _way[WAY - 1])
			look.set_shader_parameter("way", _way)
			mesh.set_surface_override_material(i, look)
			_looks.append(look)


func _process(delta: float) -> void:
	step(delta)


func step(delta: float) -> void:
	if delta <= 0.0 or _looks.is_empty():
		return
	var camera := get_viewport().get_camera_3d() if is_inside_tree() else null
	if camera != null and camera.global_position.distance_squared_to(_skeleton.global_position) > NEAR * NEAR:
		_new = true
		return
	var at := global_position
	var going := (at - _was) / delta if _was != Vector3.INF else Vector3.ZERO
	var push := (going - _going) / delta
	if _was == Vector3.INF or going.length() > 60.0:      # just put on, or moved to another place
		going = Vector3.ZERO
		push = Vector3.ZERO
	_was = at
	_going = going
	push = (global_basis.orthonormalized().inverse() * push).limit_length(25.0)
	# Small steps keep the spring steady when frames are slow.
	var left := minf(delta, 0.1)
	while left > 0.0:
		var dt := minf(left, 1.0 / 120)
		_speed += (-_off * PULL - _speed * DRAG - push * 0.35) * dt
		_off = (_off + _speed * dt).limit_length(MOST)
		left -= dt
	var share := 1.0 if _new or delta > 0.25 else 1.0 - exp(-delta / EASE)
	_new = false
	var rooms := HeadRoom.of(_skeleton).filter(func(r: HeadRoom) -> bool: return not r.is_chest)
	for i in _sides:
		var want := give_way(i, rooms)
		for n in WAY:
			_push[i][n] = _push[i][n].lerp(want[n], share)
		for look in _looks:
			look.set_shader_parameter("push_right" if i == 0 else "push_left", _push[i])
	for look in _looks:
		look.set_shader_parameter("swing", _off)


## How far each point of the hose on one side (0 right, 1 left) has to move to lie outside `rooms` and the arm.
func give_way(i: int, rooms: Array) -> PackedVector3Array:
	var side := Vector3(1.0 if i == 0 else -1.0, 1, 1)
	var hold := get_parent() as BoneAttachment3D
	var here := _skeleton.get_bone_global_pose(_skeleton.find_bone(hold.bone_name)) * transform
	var was := PackedVector3Array()
	for p in _way:
		was.append(here * (p * side))
	var now := was.duplicate()
	var shoulder := _skeleton.get_bone_global_pose(_arms[i][0]).origin
	var elbow := _skeleton.get_bone_global_pose(_arms[i][1]).origin
	var hand := _skeleton.get_bone_global_pose(_arms[i][2]).origin
	var round_bones := [[shoulder, shoulder, SHOULDER * _wide[0]], [shoulder, elbow, UPPER * _wide[0]], [elbow, hand, FORE * _wide[1]]]
	var frames: Array[Transform3D] = []
	for room: HeadRoom in rooms:
		frames.append(room.frame(_skeleton, false))
	for i_try in TRIES:
		# Every point, and the middle between it and the next.
		for n in range(1, WAY * 2 - 2):
			var a := n / 2
			var half := n % 2 == 1
			var p := (now[a] + now[a + 1]) * 0.5 if half else now[a]
			var start := p
			for r in rooms.size():
				var out: Vector3 = rooms[r].depth(frames[r] * p, THICK + 0.010)
				if out != Vector3.ZERO:
					p += frames[r].basis.inverse() * out
			for bone: Array in round_bones:
				var along: Vector3 = bone[1] - bone[0]
				var t := clampf((p - bone[0]).dot(along) / maxf(along.length_squared(), 1e-6), 0.0, 1.0)
				var from: Vector3 = p - bone[0] - along * t
				var deep: float = bone[2] + THICK - from.length()
				if deep > 0.0 and from.length() > 0.001:
					p += from.normalized() * deep
			var moved := p - start
			if moved == Vector3.ZERO:
				continue
			if half:
				now[a] += moved * (1.0 if a > 0 else 0.0)
				now[a + 1] += moved * (1.0 if a + 1 < WAY - 1 else 0.0)
			else:
				now[a] += moved
		if i_try < TRIES - 1:
			# A hose is stiff: each point draws the ones beside it along.
			var drawn := now.duplicate()
			for n in range(1, WAY - 1):
				drawn[n] = now[n].lerp(was[n] + (now[n - 1] - was[n - 1] + now[n + 1] - was[n + 1]) * 0.5, 0.35)
			now = drawn
	var back := here.basis.inverse()
	for n in WAY:
		now[n] = back * (now[n] - was[n]).limit_length(FURTHEST)
	return now
