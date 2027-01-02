## Carries the armour of a thigh. On a bent hip the top of a thigh plate would go into the belt and the belly plates, so it
## slides towards the knee, and its upper end stands off the leg to ride over them, as a hinged plate does.
class_name ThighPlate
extends Node3D

const SLIDE := 0.055 # metres
const LIFT := 0.10 # radians, about the knee
## The bend at the hip, in radians, at which it has done all of that.
const FULL := 1.0
## Beyond this, as on a seat, hands rest on the thighs and it lies down again.
const LIES := Vector2(1.0, 1.35)
## Metres from the wrist to the line of the thigh. A hand that rests on the plate holds it where it is.
const HAND := Vector2(0.19, 0.25)

var _skeleton: Skeleton3D
var _bone := -1
var _hand := -1
var _rest := Transform3D.IDENTITY
var _knee := Vector3.ZERO ## all of these in the space of the thigh
var _down := Vector3.DOWN
var _across := Vector3.RIGHT ## turning about this brings the knee forward


## This node goes on the thigh, where the plate belongs with the leg straight.
func set_up(skeleton: Skeleton3D, bone: int, knee: int, hand: int) -> void:
	_skeleton = skeleton
	_bone = bone
	_hand = hand
	_knee = skeleton.get_bone_rest(knee).origin
	_down = _knee.normalized()
	_across = skeleton.get_bone_global_rest(bone).basis.orthonormalized().inverse() * Vector3.RIGHT
	_rest = transform
	skeleton.skeleton_updated.connect(_follow)
	_follow()


func _follow() -> void:
	var parent := _skeleton.get_bone_parent(_bone)
	var still := (_skeleton.get_bone_global_rest(parent).affine_inverse() * _skeleton.get_bone_global_rest(_bone)).basis.orthonormalized()
	var now := (_skeleton.get_bone_global_pose(parent).affine_inverse() * _skeleton.get_bone_global_pose(_bone)).basis.orthonormalized()
	# The way the thigh points, in its own resting space: how far it has come forward.
	var way := still.inverse() * now * _down
	var bend := atan2(way.dot(_across.cross(_down)), way.dot(_down))
	var share := clampf(bend / FULL, 0.0, 1.0)
	if _hand >= 0 and share > 0.0:
		var thigh := _skeleton.get_bone_global_pose(_bone)
		var hand := _skeleton.get_bone_global_pose(_hand).origin
		share *= smoothstep(HAND.x, HAND.y, hand.distance_to(Geometry3D.get_closest_point_to_segment(hand, thigh.origin, thigh * _knee)))
	var lift := Basis(_across, -LIFT * share * (1.0 - smoothstep(LIES.x, LIES.y, bend)))
	transform = Transform3D(lift, _knee - lift * _knee + _down * SLIDE * share) * _rest
