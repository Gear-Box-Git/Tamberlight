## The lamp clamped to the neck ring of somebody's suit, at the left of the chin. It belongs to the suit and not to
## the helmet, so it is there with and without one, whoever made the armour. It looks like a lamp and knows where
## its light should start; the light itself is made by whoever needs one.
## Node "SuitLamp" on the chest bone. Put on by `SuitCollar`. The model is made by art/gear/suit_lamp.py.
class_name SuitLampFitting
extends BoneAttachment3D

const MODEL := preload("res://assets/gear/tool/suit_lamp.glb")
const TURN := 0.72                                 ## how far round the ring from the front, radians
const LENS := Vector3(0.027, -0.003, -0.0285)      ## the middle of the glass, from the edge of the ring
## Not worth drawing beyond this, metres. The lit glass is seen from farther off than the rest.
const NEAR := 14.0
const LENS_NEAR := 45.0

var lit := false

var _lens: MeshInstance3D


## `edge` is a point on the outside of the ring at rest, in the skeleton's space.
static func make(skeleton: Skeleton3D, edge: Vector3) -> SuitLampFitting:
	var s := SuitLampFitting.new()
	s.name = "SuitLamp"
	s.bone_name = "spine_03"
	skeleton.add_child(s)
	var at := Node3D.new()
	at.transform = skeleton.get_bone_global_rest(skeleton.find_bone(s.bone_name)).affine_inverse() * Transform3D(Basis.IDENTITY, edge)
	s.add_child(at)
	# The person's left is -x, and the model's +x leads away from the neck.
	at.basis *= Basis.from_scale(Vector3(-1, 1, 1))
	var model := MODEL.instantiate()
	GearLook.dress(model, [], 0.3, 0.1)
	for part: String in ["lamp", "lens"]:
		var n := model.find_child(part, true, false) as MeshInstance3D
		n.owner = null
		n.reparent(at, false)
		n.visibility_range_end = NEAR if part == "lamp" else LENS_NEAR
	model.free()
	s._lens = at.get_node("lens")
	s._lens.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	s.shine(false)
	return s


## Where the light leaves the lamp, in the world: -z is the way the lamp points, which is the way the chest does.
func beam() -> Transform3D:
	var chest := global_transform.orthonormalized()
	var rest := (get_parent() as Skeleton3D).get_bone_global_rest((get_parent() as Skeleton3D).find_bone(bone_name)).basis
	return Transform3D(chest.basis * rest.inverse(), _lens.global_transform * LENS)


## Lights the glass or puts it out.
func shine(on: bool) -> void:
	lit = on
	_lens.set_surface_override_material(0, GearLook.surface("lamp" if on else "glass", [], 0.0, 0.0))
