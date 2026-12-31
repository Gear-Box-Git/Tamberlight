## Armour as worn: hangs each piece on a character's skeleton.
## Every piece is built round a stand-in person of 1.80 m (art/gear/worn.py), one node for each part of the
## body. `wear` moves each node to the matching bone, turned to that bone's own rest pose, so arms may
## rest out to the side or down.
class_name ArmourModel
extends RefCounted

const FILE := "res://assets/gear/armour/%s_%s_%s.glb"
const SLOTS: Array[String] = ["helmet", "chest", "arms", "legs", "boots", "pack"]
## Joints of the stand-in in game axes, right side. The same numbers as JOINTS in worn.py.
const JOINTS := {
	"hips": Vector3(0, 0.96, 0), "spine": Vector3(0, 1.08, 0), "chest": Vector3(0, 1.22, 0), "head": Vector3(0, 1.52, 0),
	"upper_arm": Vector3(0.190, 1.420, 0.010), "forearm": Vector3(0.262, 1.150, 0.005), "hand": Vector3(0.312, 0.905, -0.030),
	"thigh": Vector3(0.095, 0.930, 0), "shin": Vector3(0.115, 0.500, -0.008), "foot": Vector3(0.125, 0.095, 0.012),
}
## The next joint along, which gives a limb its direction. The rest stay upright.
const NEXT := {"upper_arm": "forearm", "forearm": "hand", "hand": "", "thigh": "shin", "shin": "foot"}


## `bones` names the skeleton's bone for each part: hips, spine, chest, head, and upper_arm_r, upper_arm_l and
## so on. The skeleton must face -Z at rest. Returns the attachments; free them to take the piece off.
static func wear(skeleton: Skeleton3D, bones: Dictionary, maker: String, weight: String, slot: String, paint: Array[Color] = [], wear_amount := 0.2, dirt := 0.05) -> Array[Node3D]:
	var out: Array[Node3D] = []
	var piece := (load(FILE % [maker, weight, slot]) as PackedScene).instantiate() as Node3D
	GearLook.dress(piece, paint, wear_amount, dirt)
	for part: String in bones:
		var node := piece.find_child(part, true, false) as Node3D
		if not node:
			continue
		var bone := skeleton.find_bone(bones[part])
		if bone < 0:
			push_error("gear: the skeleton has no bone '%s' for %s" % [bones[part], part])
			continue
		var hold := BoneAttachment3D.new()
		hold.name = "%s_%s" % [slot, part]
		skeleton.add_child(hold)
		hold.bone_name = bones[part]
		node.owner = null
		node.reparent(hold, false)
		node.transform = skeleton.get_bone_global_rest(bone).affine_inverse() * place(skeleton, bones, part)
		out.append(hold)
	piece.free()
	return out


## Where a part of the stand-in belongs on this skeleton at rest, in the skeleton's own space.
static func place(skeleton: Skeleton3D, bones: Dictionary, part: String) -> Transform3D:
	var at := skeleton.get_bone_global_rest(skeleton.find_bone(bones[part])).origin
	var side := -1.0 if part.ends_with("_l") else 1.0
	var limb := part.trim_suffix("_l").trim_suffix("_r")
	var turn := Quaternion.IDENTITY
	if NEXT.has(limb):
		# The hand follows the line of the forearm.
		var from := limb if NEXT[limb] else "forearm"
		var ends := [from + part.right(2), str(NEXT[from]) + part.right(2)]
		if bones.has(ends[0]) and bones.has(ends[1]):
			var mirror := Vector3(side, 1, 1)
			var ours: Vector3 = ((JOINTS[NEXT[from]] - JOINTS[from]) * mirror).normalized()
			var start := skeleton.get_bone_global_rest(skeleton.find_bone(bones[ends[0]])).origin
			var end := skeleton.get_bone_global_rest(skeleton.find_bone(bones[ends[1]])).origin
			turn = Quaternion(ours, (end - start).normalized())
	return Transform3D(Basis(turn), at)
