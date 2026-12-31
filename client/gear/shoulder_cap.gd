## Carries a shoulder plate. It follows the arm out to the side but only part of the way forward and up, so it
## stays on top of the shoulder when aiming instead of standing on end.
class_name ShoulderCap
extends Node3D

const FORWARD := 0.5
const OUT := 0.9
const MOST_OUT := 1.05 # radians

var _skeleton: Skeleton3D
var _bone := -1
var _hang := Basis.IDENTITY


## `hang` turns an arm that hangs down into the skeleton's rest pose.
func set_up(skeleton: Skeleton3D, bone: int, plate: Node3D, hang: Basis, size: float) -> void:
	_skeleton = skeleton
	_bone = bone
	_hang = hang
	plate.transform = Transform3D(Basis.from_scale(Vector3.ONE * size), Vector3.ZERO)
	skeleton.skeleton_updated.connect(_follow)
	_follow()


func _follow() -> void:
	transform = where(_skeleton, _bone, _hang)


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
