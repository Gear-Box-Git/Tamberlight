class_name FarPieces
## What is far off in one piece. A hull or the leaf of a big door is painted with five to ten materials, and each is a draw of its
## own. The bays round Corrin had 150 leaves and 26 hulls in one view. From here on all of its paint is one surface with its
## colours on the mesh. Lamps and lit windows stay as they are.

const KEY := &"far_piece"
const FROM := 260.0    ## Metres, for doors. Hulls have versions of their own for far off.
const LEAST := 3       ## Fewer materials than this save too little.
## What is left of a plain colour under its picture, on the whole.
const PICTURES := {"hull": 0.84, "concrete": 0.75, "metal_paint": 0.92}

static var _paint: StandardMaterial3D


## Adds the plain piece to `n` as a child, so that it moves and hides with it. Null if it would save nothing.
static func use(n: MeshInstance3D) -> MeshInstance3D:
	if n.mesh.get_surface_count() < LEAST or n.visibility_range_end > 0.0:
		return null
	var far := MeshInstance3D.new()
	far.name = "Far"
	far.mesh = of(n.mesh)
	far.layers = n.layers
	far.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	far.gi_mode = GeometryInstance3D.GI_MODE_DISABLED
	var half := n.mesh.get_aabb().get_longest_axis_size() * 0.5
	far.visibility_range_begin = FROM + half
	n.visibility_range_end = FROM + half
	for s: Node in n.get_children():  # what a shut door keeps in shadow is not drawn from there
		if s is GeometryInstance3D and s.cast_shadow == GeometryInstance3D.SHADOW_CASTING_SETTING_SHADOWS_ONLY:
			s.visibility_range_end = FROM + half
	n.add_child(far)
	return far


## True for the versions of a hull that take over hundreds of metres off.
static func is_far(piece: String) -> bool:
	return piece.ends_with("_far2") or piece.ends_with("_far3")


static func of(mesh: Mesh) -> Mesh:
	if not mesh.has_meta(KEY):
		mesh.set_meta(KEY, joined(mesh))
	return mesh.get_meta(KEY)


static func joined(mesh: Mesh) -> ArrayMesh:
	var at := PackedVector3Array()
	var out := PackedVector3Array()
	var tint := PackedColorArray()
	var order := PackedInt32Array()
	var made := ImporterMesh.new()
	for i in mesh.get_surface_count():
		var a := mesh.surface_get_arrays(i)
		var m := mesh.surface_get_material(i) as BaseMaterial3D
		if m == null or m.emission_enabled or m.cull_mode != BaseMaterial3D.CULL_BACK or m.distance_fade_mode != BaseMaterial3D.DISTANCE_FADE_DISABLED:
			made.add_surface(Mesh.PRIMITIVE_TRIANGLES, a, [], {}, mesh.surface_get_material(i))
			continue
		var plain := m.albedo_color.srgb_to_linear()
		if m.albedo_texture:
			plain *= PICTURES.get(m.albedo_texture.resource_path.get_file().trim_suffix("_a.jpg"), 0.7)
		if m.transparency != BaseMaterial3D.TRANSPARENCY_DISABLED:
			plain = Color(0.02, 0.022, 0.025)  # glass, with nothing to be seen behind it
		plain.a = 1.0
		var first := at.size()
		var points: PackedVector3Array = a[Mesh.ARRAY_VERTEX]
		at.append_array(points)
		out.append_array(a[Mesh.ARRAY_NORMAL])
		var own: Variant = a[Mesh.ARRAY_COLOR]
		for k in points.size():
			tint.append(plain * own[k] if own else plain)
		for k: int in a[Mesh.ARRAY_INDEX]:
			order.append(first + k)
	if not order.is_empty():
		var all := []
		all.resize(Mesh.ARRAY_MAX)
		all[Mesh.ARRAY_VERTEX] = at
		all[Mesh.ARRAY_NORMAL] = out
		all[Mesh.ARRAY_COLOR] = tint
		all[Mesh.ARRAY_INDEX] = order
		if _paint == null:
			_paint = StandardMaterial3D.new()
			_paint.resource_name = "far_piece"
			_paint.vertex_color_use_as_albedo = true
			_paint.roughness = 0.6
		made.add_surface(Mesh.PRIMITIVE_TRIANGLES, all, [], {}, _paint)
	made.generate_lods(25.0, 60.0, [])
	return made.get_mesh()
