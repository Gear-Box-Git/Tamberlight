## Development only: hard poses for checking armour, and a list of where every part goes in each of them.
## godot --headless --path client -s res://gear/dev/poses.gd -- out.json   (then art/gear/check_worn.py)
class_name GearPoses
extends SceneTree

## Joints turned by [forward, out] degrees in the person's own axes, from the rest pose.
const POSES := {
	"stand": {"upperarm": [0, -33]},
	"squat": {"pelvis": [-20, 0], "spine_01": [-15, 0], "thigh": [95, 0], "calf": [-110, 0], "foot": [20, 0], "upperarm": [40, -10], "lowerarm": [60, 0]},
	"reach": {"upperarm": [30, 85], "lowerarm": [20, 0]},
	"aim": {"upperarm_r": [50, -35], "lowerarm_r": [50, 0], "upperarm_l": [70, -35], "lowerarm_l": [15, 0]},
	"run": {"spine_01": [-10, 0], "thigh_r": [70, 0], "calf_r": [-80, 0], "thigh_l": [-25, 0], "calf_l": [-35, 0], "upperarm_r": [-50, -30], "upperarm_l": [45, -30], "lowerarm": [90, 0]},
	"sit": {"thigh": [88, 5], "calf": [-88, 0], "upperarm": [35, -30], "lowerarm": [50, 0]},
}


static func strike(skeleton: Skeleton3D, pose: String) -> void:
	skeleton.reset_bone_poses()
	for joint: String in POSES.get(pose, {}):
		var turn: Array = POSES[pose][joint]
		for side: String in ["", "_r", "_l"]:
			var bone := skeleton.find_bone(joint + side)
			if bone >= 0:
				var out := -1.0 if (joint + side).ends_with("_l") else 1.0
				skeleton.set_bone_pose_rotation(bone, Quaternion(Vector3.RIGHT, deg_to_rad(turn[0])) * Quaternion(Vector3.BACK, deg_to_rad(turn[1] * out)))


func _initialize() -> void:
	await process_frame
	var out := {}
	for body: String in BodyFit.PEOPLE:
		var person := (load("res://assets/character/suit_dray_%s.glb" % body) as PackedScene).instantiate() as Node3D
		root.add_child(person)
		var skeleton := person.find_children("*", "Skeleton3D", true, false)[0] as Skeleton3D
		var one := {"place": {}, "poses": {}}
		for slot: String in ["", "helmet", "pack"]:
			one["place"][slot] = {}
			for part: String in ArmourModel.BONES:
				var bone := skeleton.find_bone(ArmourModel.BONES[part])
				if part.begins_with("shoulder"):
					one["place"][slot][part] = [part, _flat(Transform3D(Basis.from_scale(Vector3.ONE * BodyFit.PEOPLE[body]["upper_arm"][0]), Vector3.ZERO))]
					continue
				one["place"][slot][part] = [ArmourModel.BONES[part], _flat(skeleton.get_bone_global_rest(bone).affine_inverse() * ArmourModel.place(skeleton, ArmourModel.BONES, part, slot, body))]
		for pose: String in ["rest"] + POSES.keys():
			strike(skeleton, pose)
			var now := {}
			for bone in skeleton.get_bone_count():
				now[skeleton.get_bone_name(bone)] = _flat(skeleton.get_bone_global_pose(bone))
			for part: String in ["shoulder_r", "shoulder_l"]:
				var bone := skeleton.find_bone(ArmourModel.BONES[part])
				var hang := ArmourModel.place(skeleton, ArmourModel.BONES, "upper_arm" + part.right(2)).basis
				now[part] = _flat(skeleton.get_bone_global_pose(skeleton.get_bone_parent(bone)) * ShoulderCap.where(skeleton, bone, hang))
			one["poses"][pose] = now
		out[body] = one
		person.free()
	FileAccess.open(OS.get_cmdline_user_args()[0], FileAccess.WRITE).store_string(JSON.stringify(out))
	quit()


static func _flat(t: Transform3D) -> Array:
	var b := t.basis
	return [b.x.x, b.y.x, b.z.x, t.origin.x, b.x.y, b.y.y, b.z.y, t.origin.y, b.x.z, b.y.z, b.z.z, t.origin.z]
