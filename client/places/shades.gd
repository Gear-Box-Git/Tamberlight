class_name PlaceShades
## Plain meshes that only cast shadows. A stall made of eight materials takes eight draws in every shadow pass; its
## shadow needs one. They are made as places and ships are imported (shade_import.gd) and kept on the mesh they belong to.

const KEY := &"shade"
## How far off a shadow's shape may be, metres. A dot of a shadow is about as wide.
const OFF := 0.015
## From FAR metres on the shadow of a hull may be that much further off. The wheel and the bays of Corrin cast 800,000 triangles
## into the Sun's shadows from half a kilometre away.
const FAR := 300.0
const FAR_OFF := 0.2
const FAR_LEAST := 2.0  ## Separate parts smaller than this cast no shadow from there: a dot of the Sun's shadows is half a metre wide.
const FAR_KEY := &"far_shade"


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
		s = MultiMeshInstance3D.new()
		s.multimesh = _copies(copies.multimesh, plain)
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


## Gives way to a simpler shape from far off. `n` only casts a shadow and is set up.
static func use_far(n: GeometryInstance3D) -> GeometryInstance3D:
	var copies := n as MultiMeshInstance3D
	var mesh: ArrayMesh = copies.multimesh.mesh if copies else (n as MeshInstance3D).mesh
	var half := n.get_aabb().get_longest_axis_size() * 0.5
	if mesh == null or n.visibility_range_begin > 0.0 or n.visibility_range_end > 0.0 and n.visibility_range_end <= FAR + half:
		return null
	if not mesh.has_meta(FAR_KEY):
		mesh.set_meta(FAR_KEY, simpler(mesh, FAR_OFF))
	var s: GeometryInstance3D
	if copies:
		s = MultiMeshInstance3D.new()
		s.multimesh = _copies(copies.multimesh, mesh.get_meta(FAR_KEY))
	else:
		s = MeshInstance3D.new()
		s.mesh = mesh.get_meta(FAR_KEY)
	s.name = "FarShade"
	s.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_SHADOWS_ONLY
	s.gi_mode = GeometryInstance3D.GI_MODE_DISABLED
	s.layers = n.layers
	s.visibility_range_begin = FAR + half
	s.visibility_range_end = n.visibility_range_end
	n.visibility_range_end = FAR + half
	n.add_child(s)
	return s


static func _copies(of_these: MultiMesh, mesh: Mesh) -> MultiMesh:
	var mm := MultiMesh.new()
	mm.transform_format = MultiMesh.TRANSFORM_3D
	mm.mesh = mesh
	mm.instance_count = of_these.instance_count
	for i in mm.instance_count:
		mm.set_instance_transform(i, of_these.get_instance_transform(i))
	return mm


## `mesh` with as few triangles as keep its shape to within `off` metres, and without its smallest parts.
static func simpler(mesh: ArrayMesh, off: float) -> ArrayMesh:
	var made := ImporterMesh.new()
	for i in mesh.get_surface_count():
		made.add_surface(Mesh.PRIMITIVE_TRIANGLES, _without_small(_join([mesh.surface_get_arrays(i)]), FAR_LEAST), [], {}, mesh.surface_get_material(i))
	made.generate_lods(25.0, 60.0, [])
	var out := ArrayMesh.new()
	for i in made.get_surface_count():
		var a := made.get_surface_arrays(i)
		var index: PackedInt32Array = a[Mesh.ARRAY_INDEX]
		for j in made.get_surface_lod_count(i):
			if made.get_surface_lod_size(i, j) <= off:
				index = made.get_surface_lod_indices(i, j)
		var points: Dictionary[Vector3, int] = {}
		var arrays := []
		arrays.resize(Mesh.ARRAY_MAX)
		arrays[Mesh.ARRAY_INDEX] = _renumber(index, a[Mesh.ARRAY_VERTEX], points)
		arrays[Mesh.ARRAY_VERTEX] = PackedVector3Array(points.keys())
		out.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, arrays)
		out.surface_set_material(i, made.get_surface_material(i))
	return out


## Leaves out the separate parts of a surface that are less than `least` metres wide. Corners in one place have one number.
static func _without_small(a: Array, least: float) -> Array:
	var at: PackedVector3Array = a[Mesh.ARRAY_VERTEX]
	var index: PackedInt32Array = a[Mesh.ARRAY_INDEX]
	var part := PackedInt32Array(range(at.size()))  # each point leads to another of its part, and at last to the first
	for k in range(0, index.size(), 3):
		var x := _first(part, index[k])
		part[_first(part, index[k + 1])] = x
		part[_first(part, index[k + 2])] = x
	var boxes: Dictionary[int, AABB] = {}
	for i in at.size():
		var x := _first(part, i)
		boxes[x] = boxes[x].expand(at[i]) if boxes.has(x) else AABB(at[i], Vector3.ZERO)
	var kept := PackedInt32Array()
	for k in range(0, index.size(), 3):
		if _width(boxes[_first(part, index[k])].size) >= least:
			kept.append_array([index[k], index[k + 1], index[k + 2]])
	if not kept.is_empty():
		a[Mesh.ARRAY_INDEX] = kept
	return a


## The middle one of three sizes: a rib along a hull is long, and still hides no light.
static func _width(size: Vector3) -> float:
	return size.x + size.y + size.z - size[size.max_axis_index()] - size[size.min_axis_index()]


static func _first(part: PackedInt32Array, i: int) -> int:
	while part[i] != i:
		part[i] = part[part[i]]
		i = part[i]
	return i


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
