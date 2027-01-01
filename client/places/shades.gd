class_name PlaceShades
## Plain meshes that only cast shadows. A stall made of eight materials takes eight draws in every shadow pass; its
## shadow needs one. They are made as places and ships are imported (shade_import.gd) and kept on the mesh they belong to.

const KEY := &"shade"
## How far off a shadow's shape may be, metres. A dot of a shadow is about as wide.
const OFF := 0.015


static func of(mesh: Mesh) -> Mesh:
	return mesh.get_meta(KEY) if mesh.has_meta(KEY) else null


## Lets the plain mesh cast the shadow of `n`, if there is one. Call it once `n` is set up.
## `plainer` is a simpler version of the whole thing, if it has one. That casts the shadow instead.
static func use(n: GeometryInstance3D, plainer: Mesh = null) -> GeometryInstance3D:
	var copies := n as MultiMeshInstance3D
	var plain := of(copies.multimesh.mesh if copies else (n as MeshInstance3D).mesh)
	if plainer:
		plain = of(plainer) if of(plainer) else plainer
	if plain == null or n.cast_shadow != GeometryInstance3D.SHADOW_CASTING_SETTING_ON:
		return null
	var s: GeometryInstance3D
	if copies:
		var mm := MultiMesh.new()
		mm.transform_format = MultiMesh.TRANSFORM_3D
		mm.mesh = plain
		mm.instance_count = copies.multimesh.instance_count
		for i in mm.instance_count:
			mm.set_instance_transform(i, copies.multimesh.get_instance_transform(i))
		s = MultiMeshInstance3D.new()
		s.multimesh = mm
	else:
		s = MeshInstance3D.new()
		s.mesh = plain
	s.name = "Shade"
	s.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_SHADOWS_ONLY
	s.gi_mode = GeometryInstance3D.GI_MODE_DISABLED
	s.layers = n.layers
	s.visibility_range_end = n.visibility_range_end
	n.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	n.add_child(s)  # so it goes and hides with it
	return s


## The surfaces of `mesh` that cast shadows, joined: solid ones in one surface, those seen from both sides in another.
## Null if that saves nothing, or if a surface has holes cut in it, because the shadow needs its picture then.
## `spec` says how named materials differ from what is in the model, as in assets/places/materials.json. "*" is for the rest.
static func make(mesh: ArrayMesh, spec := {}) -> ArrayMesh:
	var parts: Array[Array] = [[], []]
	var count := 0
	for i in mesh.get_surface_count():
		var m := mesh.surface_get_material(i) as BaseMaterial3D
		var how: Dictionary = spec.get(m.resource_name, spec.get("*", {})) if m else {}
		if how.get("cut", false) or mesh.surface_get_primitive_type(i) != Mesh.PRIMITIVE_TRIANGLES:
			return null
		if how.has("alpha") or (how.is_empty() and m and m.transparency != BaseMaterial3D.TRANSPARENCY_DISABLED):
			continue
		var both: bool = how.get("double", false) or (how.is_empty() and m and m.cull_mode == BaseMaterial3D.CULL_DISABLED)
		parts[int(both)].append(mesh.surface_get_arrays(i))
		count += 1
	if count == 0 or count <= parts.filter(func(p: Array) -> bool: return p.size() > 0).size():
		return null
	var made := ImporterMesh.new()
	for side in 2:
		if parts[side]:
			var m := StandardMaterial3D.new()
			m.cull_mode = BaseMaterial3D.CULL_DISABLED if side else BaseMaterial3D.CULL_BACK
			made.add_surface(Mesh.PRIMITIVE_TRIANGLES, _join(parts[side]), [], {}, m)
	made.generate_lods(25.0, 60.0, [])
	var out := ArrayMesh.new()
	for i in made.get_surface_count():
		var all: PackedVector3Array = made.get_surface_arrays(i)[Mesh.ARRAY_VERTEX]
		var index: PackedInt32Array = made.get_surface_arrays(i)[Mesh.ARRAY_INDEX]
		var points: Dictionary[Vector3, int] = {}  # only those in use
		var levels := {}
		for j in made.get_surface_lod_count(i):
			if made.get_surface_lod_size(i, j) <= OFF:
				index = made.get_surface_lod_indices(i, j)
			else:
				levels[made.get_surface_lod_size(i, j)] = _renumber(made.get_surface_lod_indices(i, j), all, points)
		var arrays := []
		arrays.resize(Mesh.ARRAY_MAX)
		arrays[Mesh.ARRAY_INDEX] = _renumber(index, all, points)
		arrays[Mesh.ARRAY_VERTEX] = PackedVector3Array(points.keys())  # in the order they were numbered
		out.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, arrays, [], levels)
		out.surface_set_material(i, made.get_surface_material(i))
	return out


## Numbers points anew in the order they are met, with one number for all points in the same place.
static func _renumber(index: PackedInt32Array, all: PackedVector3Array, points: Dictionary[Vector3, int]) -> PackedInt32Array:
	for k in index.size():
		var at := all[index[k]]
		if not points.has(at):
			points[at] = points.size()
		index[k] = points[at]
	return index


## One surface with one point for each corner, where the mesh itself has one for each side that meets there. Joined up like
## this it can be made much simpler. All points face the same way, so that only the shape counts in that.
static func _join(surfaces: Array) -> Array:
	var points: Dictionary[Vector3, int] = {}
	var index := PackedInt32Array()
	for s: Array in surfaces:
		var all: PackedVector3Array = s[Mesh.ARRAY_VERTEX]
		var order := PackedInt32Array(range(all.size())) if s[Mesh.ARRAY_INDEX] == null else PackedInt32Array(s[Mesh.ARRAY_INDEX])
		index.append_array(_renumber(order, all, points))
	var facing := PackedVector3Array()
	facing.resize(points.size())
	facing.fill(Vector3.UP)
	var out := []
	out.resize(Mesh.ARRAY_MAX)
	out[Mesh.ARRAY_VERTEX] = PackedVector3Array(points.keys())
	out[Mesh.ARRAY_NORMAL] = facing
	out[Mesh.ARRAY_INDEX] = index
	return out
