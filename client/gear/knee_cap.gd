## Carries a knee plate. A kneecap turns less than half as far as the shin, so on the shin alone its plate would swing down off
## the knee, as it did, and leave the knee bare.
class_name KneeCap
extends Node3D

const SHARE := 0.42
## Metres it sinks towards a knee bent double. The flesh over a bent joint is not as far out.
const SINK := 0.10

var _skeleton: Skeleton3D
var _bone := -1
var _rest := Transform3D.IDENTITY ## the plate from the knee joint, with the leg straight
var _ahead := Vector3.FORWARD ## in the space of the thigh


## `at` is where the plate belongs with the leg straight, in the skeleton's space. This node goes on the thigh.
func set_up(skeleton: Skeleton3D, bone: int, plate: Node3D, at: Transform3D) -> void:
	_skeleton = skeleton
	_bone = bone
	var thigh := skeleton.get_bone_global_rest(skeleton.get_bone_parent(bone))
	_rest = Transform3D(Basis.IDENTITY, -skeleton.get_bone_rest(bone).origin) * thigh.affine_inverse() * at
	_ahead = thigh.basis.orthonormalized().inverse() * Vector3.FORWARD
	plate.transform = Transform3D.IDENTITY
	skeleton.skeleton_updated.connect(_follow)
	_follow()


func _follow() -> void:
	var bend := (Basis(_skeleton.get_bone_pose_rotation(_bone)) * _skeleton.get_bone_rest(_bone).basis.orthonormalized().inverse()).get_rotation_quaternion()
	if bend.w < 0.0:
		bend = -bend
	var half := Quaternion.IDENTITY.slerp(bend, SHARE)
	var sink := SINK * (1.0 - cos(bend.get_angle() * SHARE))
	transform = Transform3D(Basis(half), _skeleton.get_bone_pose_position(_bone) - half * _ahead * sink) * _rest
