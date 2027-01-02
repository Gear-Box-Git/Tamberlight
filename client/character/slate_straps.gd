class_name SlateStraps
extends Node3D
## What holds the slate on a forearm: a cradle whose two wings fold down on to the sleeve, and two straps pulled tight
## round whatever is worn there. The straps stay with the arm and the cradle stays square on it, while the slate turns
## on its joint to face its reader. `PersonRig` measures the arm again when clothes change, and the straps follow.
## Child of `PersonRig.cradle_mount()`. The model is made by art/gear/slate.py.

const MODEL := preload("res://assets/gear/tool/slate.glb")
const WIDTH := 0.025
const THICK := 0.0028
## Points across a strap.
const SECTION := 6
## How far a strap lies above what it is pulled over.
const PROUD := 0.0008
## Not worth drawing beyond this, metres: about ten pixels wide there. A slate with its straps takes as many draws as the
## rest of its wearer, and a full hall has a hundred of them.
const NEAR := 14.0
const BONES: Array[String] = ["lowerarm_l", "upperarm_l", "hand_l"]

var rig: Node3D

var _wings: Array[Node3D] = []
var _round: MeshInstance3D
var _buckle: Mesh
var _version := -1


static func make(person: Node3D) -> SlateStraps:
	var s := SlateStraps.new()
	s.rig = person
	var model := MODEL.instantiate()
	for part: String in ["cradle", "wing_far", "wing_near"]:
		var n: Node3D = model.find_child(part, true, false)
		n.owner = null
		n.reparent(s, false)
		GearLook.dress(n)
		_look(n)
		for m: GeometryInstance3D in n.find_children("*", "GeometryInstance3D", true, false) + ([n] if n is GeometryInstance3D else []):
			m.visibility_range_end = NEAR
		if part != "cradle":
			s._wings.append(n)
	s._buckle = (model.find_child("buckle", true, false) as MeshInstance3D).mesh
	model.free()
	return s


## Looks for the materials of a mesh that is itself the node, which `GearLook.dress` leaves to its owner.
static func _look(n: Node) -> void:
	var m := n as MeshInstance3D
	if m != null:
		for i in m.mesh.get_surface_count():
			m.set_surface_override_material(i, GearLook.surface(m.mesh.surface_get_material(i).resource_name, [], 0.25, 0.05))


## Everything that has to be lit like the person.
func parts() -> Array[Node]:
	var out := find_children("*", "VisualInstance3D", true, false)
	if is_instance_valid(_round):
		out.append(_round)
	return out


## Call after the rig has moved. True when the straps were made again.
func step() -> bool:
	var down: Vector2 = rig.cradle_wings()
	_wings[0].rotation.x = -down.x
	_wings[1].rotation.x = down.y
	if _version == rig.sleeve_version() and is_instance_valid(_round):
		return false
	_version = rig.sleeve_version()
	_fit()
	return true


func _exit_tree() -> void:
	if is_instance_valid(_round):
		_round.queue_free()
	_round = null
	_version = -1


func _fit() -> void:
	if is_instance_valid(_round):
		_round.free()
	_round = null
	var skeleton: Skeleton3D = rig.get_skeleton()
	var straps: Array = rig.slate_straps()
	if skeleton == null or straps.size() < 2:
		return
	var pulls: Array = rig.slate_pulls()
	var elbow := skeleton.get_bone_global_rest(skeleton.find_bone("lowerarm_l")).origin
	var axis := (skeleton.get_bone_global_rest(skeleton.find_bone("hand_l")).origin - elbow).normalized()
	_round = MeshInstance3D.new()
	_round.name = "SlateStraps"
	# So that `PersonRig` leaves them out when it measures the arm again.
	_round.add_to_group("slate_straps")
	var mesh := ArrayMesh.new()
	for i in 2:
		var middle := axis * ((straps[i][0] as Vector3) - elbow).dot(axis) + elbow
		_add(mesh, band(straps[i], middle, axis), 0, Transform3D.IDENTITY, pulls[i])
		mesh.surface_set_material(mesh.get_surface_count() - 1, GearLook.surface("skin_cloth", [], 0.0, 0.05))
		var at := _inside(straps[i], middle)
		for k in _buckle.get_surface_count():
			_add(mesh, _buckle, k, _buckled(straps[i], at, middle, axis), PackedVector2Array([pulls[i][at]]))
			mesh.surface_set_material(mesh.get_surface_count() - 1, GearLook.surface(_buckle.surface_get_material(k).resource_name, [], 0.25, 0.05))
	_round.mesh = mesh
	var skin := Skin.new()
	for bone in BONES:
		skin.add_named_bind(bone, skeleton.get_bone_global_rest(skeleton.find_bone(bone)).affine_inverse())
	_round.skin = skin
	_round.visibility_range_end = NEAR
	skeleton.add_child(_round)
	_round.skeleton = NodePath("..")


## One surface more, that moves with the arm as `pulls` says: for a strap one for each step round it, or one for all.
static func _add(to: ArrayMesh, from: Mesh, surface: int, place: Transform3D, pulls: PackedVector2Array) -> void:
	var arrays := from.surface_get_arrays(surface)
	var at: PackedVector3Array = arrays[Mesh.ARRAY_VERTEX]
	var out: PackedVector3Array = arrays[Mesh.ARRAY_NORMAL]
	var bones := PackedInt32Array()
	var weights := PackedFloat32Array()
	bones.resize(at.size() * 4)
	weights.resize(at.size() * 4)
	for v in at.size():
		at[v] = place * at[v]
		out[v] = (place.basis * out[v]).normalized()
		var pull := pulls[v / SECTION % pulls.size()]
		for k in 3:
			bones[v * 4 + k] = k
			weights[v * 4 + k] = [1.0 - pull.x - pull.y, pull.x, pull.y][k]
	arrays[Mesh.ARRAY_VERTEX] = at
	arrays[Mesh.ARRAY_NORMAL] = out
	arrays[Mesh.ARRAY_BONES] = bones
	arrays[Mesh.ARRAY_WEIGHTS] = weights
	to.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, arrays)


## The buckle goes on the inside of the arm, a little to the front, where the other hand reaches it.
func _inside(points: PackedVector3Array, middle: Vector3) -> int:
	var side := (Vector3.RIGHT + Vector3.FORWARD * 0.35).normalized()
	var best := 0
	for i in points.size():
		if (points[i] - middle).normalized().dot(side) > (points[best] - middle).normalized().dot(side):
			best = i
	return best


func _buckled(points: PackedVector3Array, at: int, middle: Vector3, axis: Vector3) -> Transform3D:
	var n := points.size()
	var along := (points[(at + 1) % n] - points[posmod(at - 1, n)]).normalized()
	var out := along.cross(axis).normalized()
	if out.dot(points[at] - middle) < 0.0:
		out = -out
	return Transform3D(Basis(axis, out, axis.cross(out)), points[at] + out * (PROUD + THICK))


## A flat strap round these points, with its edges turned over.
static func band(points: PackedVector3Array, middle: Vector3, axis: Vector3) -> ArrayMesh:
	var st := SurfaceTool.new()
	st.begin(Mesh.PRIMITIVE_TRIANGLES)
	st.set_smooth_group(0)
	var n := points.size()
	var half := WIDTH * 0.5
	# Across the strap: how far along the arm, how far out, and which way that faces.
	var section: Array[Vector2] = [Vector2(-half, -THICK), Vector2(-half, THICK * 0.5), Vector2(-half + 0.0012, THICK), Vector2(half - 0.0012, THICK), Vector2(half, THICK * 0.5), Vector2(half, -THICK)]
	var length := 0.0
	for i in n + 1:
		var p := points[i % n]
		var way := (points[(i + 1) % n] - points[posmod(i - 1, n)]).normalized()
		var out := way.cross(axis).normalized()
		if out.dot(p - middle) < 0.0:
			out = -out
		if i > 0:
			length += p.distance_to(points[i - 1])
		for k in section.size():
			var s := section[k]
			var slant := clampf(s.x / half, -1, 1)
			st.set_color(Color(0.0, 1.0, 0.5))
			st.set_uv(Vector2(length, s.x))
			st.set_normal((out * (1.0 - 0.75 * absf(slant) ** 6) + axis * slant ** 7).normalized())
			st.add_vertex(p + axis * s.x + out * (PROUD + s.y))
	var wide := section.size()
	var turned := (points[1] - points[0]).cross(axis).dot(points[0] - middle) < 0.0
	for i in n:
		for k in wide - 1:
			var a := i * wide + k
			var quad := [a, a + 1, a + wide + 1, a, a + wide + 1, a + wide]
			if turned:
				quad.reverse()
			for v: int in quad:
				st.add_index(v)
	return st.commit()
