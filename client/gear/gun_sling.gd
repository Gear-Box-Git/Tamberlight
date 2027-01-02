## Guns that someone carries and does not hold: long ones across the back, over the pack if there is one, and a short one at
## the right hip. Out of sight while they sit, when there is a seat where the guns would be.
##   var sling := GunSling.new(); rig.add_child(sling); sling.set_up(rig, [["ostrell_p9", []]], worn)
class_name GunSling
extends Node3D

const SEATED := 6                                  # tl_core::person::Stance
const SHORT := 0.42                                # metres; anything longer goes on the back
const LEAN := deg_to_rad(28.0)                     # across the back, from upright
const APART := 0.075                               # two guns on one back

var _rig: Node3D
var _held: Array[Node3D] = []


## `guns` lists `[id, [parts]]`. `worn` is what ArmourModel.wear returned for everything this person has on.
func set_up(rig: Node3D, guns: Array, worn: Array[Node3D]) -> void:
	_rig = rig
	var skeleton: Skeleton3D = rig.get_skeleton()
	var back := 0
	var hip := 0
	for g: Array in guns:
		var model := GunModel.new()
		var parts: Array[String] = []
		parts.assign(g[1])
		add_child(model)
		model.build(g[0], parts)
		var box := bounds(model)
		remove_child(model)
		var hold := BoneAttachment3D.new()
		skeleton.add_child(hold)
		_held.append(hold)
		var at: Transform3D
		if box.size.z > SHORT:
			hold.bone_name = "spine_03"
			at = _on_back(skeleton, worn, box, back)
			back += 1
		else:
			hold.bone_name = "thigh_r" if hip == 0 else "thigh_l"
			at = _on_hip(skeleton, worn, box, 1.0 if hip == 0 else -1.0)
			hip += 1
		hold.add_child(model)
		model.transform = skeleton.get_bone_global_rest(skeleton.find_bone(hold.bone_name)).affine_inverse() * at
		if hold.bone_name == "spine_03":
			for h in worn:
				if h.name.begins_with("pack_chest") and h.get_child_count() > 0 and h.get_child(0) is PackRide:
					(h.get_child(0) as PackRide).carry(model)
	_look()


func held() -> Array[Node3D]:
	return _held


func _exit_tree() -> void:
	for h in _held:
		if is_instance_valid(h):
			h.queue_free()
	_held.clear()


func _process(_dt: float) -> void:
	_look()


func _look() -> void:
	var sits: bool = _rig != null and _rig.get_stance() == SEATED
	for h in _held:
		h.visible = not sits


## Flat against whatever is furthest out behind, muzzle down and to the left.
func _on_back(skeleton: Skeleton3D, worn: Array[Node3D], box: AABB, nth: int) -> Transform3D:
	var spine := skeleton.get_bone_global_rest(skeleton.find_bone("spine_03")).origin
	var out := spine.z + 0.13 * PersonFigure.widened(skeleton, "spine_03").z.z
	var middle := spine.y - 0.05
	for h in worn:
		if h.name.begins_with("pack_chest") or h.name.begins_with("chest_chest") or h.name.begins_with("chest_spine"):
			var b := _at_rest(skeleton, h)
			out = maxf(out, b.end.z)
			if h.name.begins_with("pack"):
				middle = b.get_center().y + 0.05
	# The longest hang lower, or the stock stands over the wearer's head.
	middle -= maxf(0.0, box.size.z - 0.95) * 0.4
	var side := 1.0 if nth % 2 == 0 else -1.0
	var muzzle := Vector3(-sin(LEAN) * side, -cos(LEAN), 0)
	# The gun's left side lies against the back.
	var x := Vector3.BACK
	var z := -muzzle
	var turn := Basis(x, z.cross(x), z)
	var where := Vector3(0.02 * side, middle, out + box.size.x * 0.5 + 0.004 + APART * nth)
	return Transform3D(turn, where - turn * box.get_center())


## Against the outside of the thigh, muzzle down.
func _on_hip(skeleton: Skeleton3D, worn: Array[Node3D], box: AABB, side: float) -> Transform3D:
	var bone := "thigh_r" if side > 0 else "thigh_l"
	var hip := skeleton.get_bone_global_rest(skeleton.find_bone(bone)).origin
	var out := absf(hip.x) + 0.085 * PersonFigure.widened(skeleton, bone).x.x
	for h in worn:
		if h.name.begins_with("legs_" + bone):
			var b := _at_rest(skeleton, h)
			out = maxf(out, b.end.x if side > 0 else -b.position.x)
	# Sights to the front, so the grip is behind and the hand finds it.
	var turn := Basis(Vector3.RIGHT, Vector3.FORWARD, Vector3.UP)
	var where := Vector3((out + box.size.x * 0.5 + 0.004) * side, hip.y - 0.10, hip.z)
	return Transform3D(turn, where - turn * box.get_center())


## The space a worn piece takes up in the skeleton's own rest pose.
func _at_rest(skeleton: Skeleton3D, hold: Node3D) -> AABB:
	var bone := skeleton.get_bone_global_rest(skeleton.find_bone((hold as BoneAttachment3D).bone_name))
	return bone * bounds(hold)


## The box round every visible mesh under `of`, in its own space. It need not be in the tree.
static func bounds(of: Node3D) -> AABB:
	var out := AABB()
	for m: MeshInstance3D in of.find_children("*", "MeshInstance3D", true, false):
		var at := Transform3D()
		var n: Node = m
		var seen := true
		while n != of:
			seen = seen and (n as Node3D).visible
			at = (n as Node3D).transform * at
			n = n.get_parent()
		if seen:
			var b := at * m.get_aabb()
			out = b if out.size == Vector3.ZERO else out.merge(b)
	return out
