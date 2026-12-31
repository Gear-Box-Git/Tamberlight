## The cloth hood under every helmet. It is cut from the wearer's own neck and jaw, a little larger, so it bends
## exactly as they do and no skin shows between helmet and collar when they look down.
class_name NeckSeal
extends RefCounted

const OFF := 0.004                                 # clear of the skin
const LEVEL := 0.027                               # the cut at the head joint, above that joint
const SLOPE := 0.8                                 # it runs from under the chin up to the back of the skull
const CHIN := -0.030                               # but in front never lower than this: over the chin, under the mouth
const CLOTH := {"harrow": "3a2d20", "ostrell": "25282b", "reefwright": "43372f", "calloway": "17181e", "dray": "3c4146"}

static var _cut := {}


## The seal for the person under `skeleton`, already in place, or null if they have no head to cover.
static func make(skeleton: Skeleton3D, maker: String) -> MeshInstance3D:
	var skin: MeshInstance3D
	for m: MeshInstance3D in skeleton.find_children("skin_head*", "MeshInstance3D", true, false):
		if not skin or m.name.length() < skin.name.length():
			skin = m                                  # the shortest name is the nearest level of detail
	if not skin:
		return null
	var out := MeshInstance3D.new()
	out.name = "helmet_seal"
	out.mesh = _hood(skin, skeleton)
	out.skin = skin.skin
	var cloth := StandardMaterial3D.new()
	cloth.albedo_color = Color(CLOTH.get(maker, CLOTH["dray"]) as String)
	cloth.roughness = 0.9
	out.material_override = cloth
	skin.get_parent().add_child(out)
	out.transform = skin.transform
	out.skeleton = skin.skeleton
	return out


static func _hood(skin: MeshInstance3D, skeleton: Skeleton3D) -> ArrayMesh:
	if _cut.has(skin.mesh):
		return _cut[skin.mesh]
	var joint := skeleton.get_bone_global_rest(skeleton.find_bone(ArmourModel.BONES["head"])).origin
	var from := skin.mesh.surface_get_arrays(0)
	var at: PackedVector3Array = from[Mesh.ARRAY_VERTEX]
	var normals: PackedVector3Array = from[Mesh.ARRAY_NORMAL]
	var faces := PackedInt32Array()
	var all: PackedInt32Array = from[Mesh.ARRAY_INDEX]
	for i in range(0, all.size(), 3):
		var middle := (at[all[i]] + at[all[i + 1]] + at[all[i + 2]]) / 3.0
		if middle.y < joint.y + maxf(LEVEL + SLOPE * (middle.z - joint.z), CHIN):
			faces.append_array([all[i], all[i + 1], all[i + 2]])
	for i in at.size():
		at[i] += normals[i] * OFF
	var made := []
	made.resize(Mesh.ARRAY_MAX)
	made[Mesh.ARRAY_VERTEX] = at
	made[Mesh.ARRAY_NORMAL] = normals
	made[Mesh.ARRAY_BONES] = from[Mesh.ARRAY_BONES]
	made[Mesh.ARRAY_WEIGHTS] = from[Mesh.ARRAY_WEIGHTS]
	made[Mesh.ARRAY_INDEX] = faces
	var hood := ArrayMesh.new()
	hood.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, made)
	_cut[skin.mesh] = hood
	return hood
