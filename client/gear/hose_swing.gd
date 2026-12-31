## Lets a hose that is fixed at both ends swing as its wearer moves, and rise out of the way of a raised arm.
class_name HoseSwing
extends Node3D

const SHADER := preload("res://gear/gear_hose.gdshader")
const PULL := 90.0                                 # spring, per second squared
const DRAG := 9.0                                  # per second
const MOST := 0.03                                 # metres it swings
const LIFT := Vector3(-0.045, 0.075, 0.0)          # for an arm straight up on the right side; mirrored on the left
const ASIDE := Vector3(-0.10, 0.015, -0.01)        # for an arm held straight forward, as when aiming

var _skeleton: Skeleton3D
var _arms: Array = []
var _looks: Array[ShaderMaterial] = []
var _off := Vector3.ZERO
var _speed := Vector3.ZERO
var _was := Vector3.INF
var _going := Vector3.ZERO


func set_up(skeleton: Skeleton3D, bones: Dictionary, hose: Node3D) -> void:
	_skeleton = skeleton
	for side: String in ["_r", "_l"]:
		_arms.append([skeleton.find_bone(bones["upper_arm" + side]), skeleton.find_bone(bones["forearm" + side])])
	var ends := {}
	for end: String in ["hose_in", "hose_out"]:
		ends[end] = (hose.find_child(end, true, false) as Node3D).position
	for mesh: MeshInstance3D in hose.find_children("*", "MeshInstance3D", true, false) + ([hose] if hose is MeshInstance3D else []):
		for i in mesh.mesh.get_surface_count():
			var look := mesh.get_surface_override_material(i).duplicate() as ShaderMaterial
			look.shader = SHADER
			look.set_shader_parameter("end_in", ends["hose_in"])
			look.set_shader_parameter("end_out", ends["hose_out"])
			mesh.set_surface_override_material(i, look)
			_looks.append(look)


func _process(delta: float) -> void:
	step(delta)


func step(delta: float) -> void:
	if delta <= 0.0 or _looks.is_empty():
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
	var up := global_basis.orthonormalized().inverse() * _skeleton.global_basis.orthonormalized()
	for i in 2:
		var shoulder := _skeleton.get_bone_global_pose(_arms[i][0]).origin
		var elbow := _skeleton.get_bone_global_pose(_arms[i][1]).origin
		var arm := up * (elbow - shoulder).normalized()
		var side := Vector3(1.0 if i == 0 else -1.0, 1, 1)
		var forward := smoothstep(0.2, 0.8, -arm.z)
		var lift := LIFT * side * smoothstep(-0.2, 0.9, arm.y) * (1.0 - forward)
		for look in _looks:
			look.set_shader_parameter("swing_right" if i == 0 else "swing_left", _off + lift)
			look.set_shader_parameter("aside_right" if i == 0 else "aside_left", ASIDE * side * forward)
