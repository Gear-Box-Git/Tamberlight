## Armour as worn: hangs each piece on a character's skeleton.
## Every piece is built round one measured person (art/gear/worn.py), one node for each part of the body.
## `wear` moves each node to the matching bone, turned to that bone's own rest pose, so arms may rest out to
## the side or down, and stretched to the build of the person wearing it (see body_fit.gd).
class_name ArmourModel
extends RefCounted

const FILE := "res://assets/gear/armour/%s_%s_%s.glb"
const SOLE := 0.022
const HOSE_BACK := 0.17 # from the chest joint back to where hoses leave a pack
const SLOTS: Array[String] = ["helmet", "chest", "arms", "legs", "boots", "pack"]
## The game's own skeleton (art/character), for `wear`.
const BONES := {
	"hips": "pelvis", "spine": "spine_01", "chest": "spine_03", "hose": "spine_03", "head": "head",
	"shoulder_r": "upperarm_r", "upper_arm_r": "upperarm_r", "forearm_r": "lowerarm_r", "hand_r": "hand_r", "thigh_r": "thigh_r", "knee_r": "calf_r", "shin_r": "calf_r", "foot_r": "foot_r",
	"shoulder_l": "upperarm_l", "upper_arm_l": "upperarm_l", "forearm_l": "lowerarm_l", "hand_l": "hand_l", "thigh_l": "thigh_l", "knee_l": "calf_l", "shin_l": "calf_l", "foot_l": "foot_l",
}
## Parts of the shared suit that a piece takes the place of. For PersonRig.set_covered.
const COVERS := {"helmet": ["helmet", "visor"], "boots": ["boots"]}
## The next joint along, which gives a limb its direction. The rest stay upright.
const NEXT := {"upper_arm": "forearm", "forearm": "hand", "hand": "", "thigh": "shin", "shin": "foot"}


## `bones` names the skeleton's bone for each part: hips, spine, chest, head, and shoulder_r, shoulder_l (both the
## upper arm bone), upper_arm_r and so on. The skeleton must face -Z at rest. `body` is the person's name in body_fit.gd, or empty for any
## other skeleton, which gets the pieces at the size they were made. `number` is painted on, unless it is below 0. `looks` are what they earned by teaching and have on. Returns the attachments; free them to take the piece off.
static func wear(skeleton: Skeleton3D, bones: Dictionary, maker: String, weight: String, slot: String, paint: Array[Color] = [], wear_amount := 0.2, dirt := 0.05, body := "", number := -1, looks := []) -> Array[Node3D]:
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
		GearLook.number(node, slot, number, maker, weight, looks)
		var hold := BoneAttachment3D.new()
		hold.name = "%s_%s" % [slot, part]
		skeleton.add_child(hold)
		if part.begins_with("shoulder"):
			var parent := skeleton.get_bone_parent(bone)
			hold.bone_name = skeleton.get_bone_name(parent)
			var cap := ShoulderCap.new()
			hold.add_child(cap)
			node.owner = null
			node.reparent(cap, false)
			cap.set_up(skeleton, bone, node, place(skeleton, bones, "upper_arm" + part.right(2)).basis, BodyFit.PEOPLE[body]["upper_arm"][0] if body else 1.0)
			out.append(hold)
			continue
		if part.begins_with("knee"):
			hold.bone_name = skeleton.get_bone_name(skeleton.get_bone_parent(bone))
			var cap := KneeCap.new()
			hold.add_child(cap)
			node.owner = null
			node.reparent(cap, false)
			cap.set_up(skeleton, bone, node, place(skeleton, bones, "shin" + part.right(2), slot, body))
			out.append(hold)
			continue
		hold.bone_name = bones[part]
		node.owner = null
		node.reparent(hold, false)
		node.transform = skeleton.get_bone_global_rest(bone).affine_inverse() * place(skeleton, bones, part, slot, body)
		if slot == "legs" and part.begins_with("thigh"):
			var plate := ThighPlate.new()
			hold.add_child(plate)
			plate.transform = node.transform
			node.reparent(plate, false)
			node.transform = Transform3D.IDENTITY
			plate.set_up(skeleton, bone, skeleton.find_bone(bones["shin" + part.right(2)]), skeleton.find_bone(bones["hand" + part.right(2)]))
		if slot == "pack" and part == "chest" and weight != "powered": # whose pack is bolted on
			var ride := PackRide.new()
			hold.add_child(ride)
			ride.transform = node.transform
			node.reparent(ride, false)
			ride.set_up(skeleton, bone, node)
		if part == "hose":
			var swing := HoseSwing.new()
			hold.add_child(swing)
			swing.set_up(skeleton, bones, node, BodyFit.PEOPLE[body]["upper_arm"][0] if body else 1.0, BodyFit.PEOPLE[body]["forearm"][0] if body else 1.0)
		if slot == "helmet" and part in ["head", "chest"] or slot == "chest" and part == "chest":
			HeadRoom.add(skeleton, bone, node, slot == "chest")
		if slot == "chest" and part in ["hips", "spine"]:
			PackRide.add_belt(skeleton, bone, node)
		out.append(hold)
	if slot == "helmet":
		var seal := NeckSeal.make(skeleton, maker)
		if seal:
			out.append(seal)
	piece.free()
	for h in out:
		PersonFigure.fit(h)
	return out


## Which lights and cameras see these pieces. The wearer's own camera leaves out PersonRig.OWN_HEAD_LAYER, so in
## first person give a helmet that layer and the rest the rig's `light_layer`.
static func set_layer(held: Array[Node3D], layer: int) -> void:
	for h in held:
		for m: VisualInstance3D in h.find_children("*", "VisualInstance3D", true, false) + ([h] if h is VisualInstance3D else []):
			m.layers = layer


## Where a part belongs on this skeleton at rest, in the skeleton's own space.
static func place(skeleton: Skeleton3D, bones: Dictionary, part: String, slot := "", body := "") -> Transform3D:
	var at := skeleton.get_bone_global_rest(skeleton.find_bone(bones[part])).origin
	var limb := part.trim_suffix("_l").trim_suffix("_r")
	var fit: Dictionary = BodyFit.PEOPLE.get(body, {})
	var mirror := Vector3(-1.0 if part.ends_with("_l") else 1.0, 1, 1)
	if NEXT.has(limb):
		# Off the measured bodies the hand follows the line of the forearm.
		var from := limb if NEXT[limb] else "forearm"
		var ours: Vector3 = ((BodyFit.JOINTS[NEXT[from]] - BodyFit.JOINTS[from]) * mirror).normalized()
		if limb == "hand" and fit:
			var h: Array = fit["hand"]
			var theirs := _hand(Vector3(h[1], h[2], h[3]) * mirror, Vector3(h[4], h[5], h[6]) * mirror)
			return Transform3D(theirs * _hand(ours, Vector3.RIGHT * mirror).transposed() * Basis.from_scale(Vector3.ONE * h[0]), at)
		var basis := Basis.IDENTITY
		var ends := [from + part.right(2), str(NEXT[from]) + part.right(2)]
		if bones.has(ends[0]) and bones.has(ends[1]):
			var start := skeleton.get_bone_global_rest(skeleton.find_bone(bones[ends[0]])).origin
			var end := skeleton.get_bone_global_rest(skeleton.find_bone(bones[ends[1]])).origin
			basis = Basis(Quaternion(ours, (end - start).normalized()))
		if fit:
			var thick: float = fit[limb][0]
			var extra: float = fit[limb][1] - thick
			basis *= Basis(Vector3(thick, 0, 0) + ours * ours.x * extra, Vector3(0, thick, 0) + ours * ours.y * extra, Vector3(0, 0, thick) + ours * ours.z * extra)
		return Transform3D(basis, at)
	if fit:
		if limb == "foot":
			# Height goes by the ankle, so every sole meets the floor, 22 mm under the bare foot.
			var high := (at.y + SOLE) / (BodyFit.JOINTS["foot"].y + SOLE)
			return Transform3D(Basis.from_scale(Vector3(fit["foot"], high, fit["foot"])), at)
		# Collars and packs keep their size and sit at the neck and against the back.
		if limb in ["chest", "hose"] and slot in ["helmet", "pack"]:
			var spot: Array = fit["neck" if slot == "helmet" else "back"]
			var size := Vector3.ONE
			var at_neck := Vector3(spot[0], spot[1], spot[2])
			if slot == "helmet":
				# On the narrowest chest the straps lie where a full-sized collar would be.
				var narrow := minf(1.0, 0.478 + 0.6 * fit["chest"][0])
				size = Vector3(narrow, 1.0, narrow)
			elif limb == "hose":
				# From the pack, which keeps its size, to a chest plate, which does not.
				size.z = fit["chest"][2] + 0.03
				at_neck.z += HOSE_BACK * (1.0 - size.z)
			return Transform3D(Basis.from_scale(size), at_neck)
		if fit.has(limb):
			var f: Array = fit[limb]
			return Transform3D(Basis.from_scale(Vector3(f[0], f[1], f[2])), at + Vector3(0, f[4], -f[3]))
	return Transform3D(Basis.IDENTITY, at)


## Axes of a hand from the way it points and the way its back faces.
static func _hand(along: Vector3, back: Vector3) -> Basis:
	along = along.normalized()
	back = (back - along * back.dot(along)).normalized()
	return Basis(back, along, back.cross(along))
