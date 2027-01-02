class_name PlaceGlow
## Keeps the lights of places lit from far off. Godot simplifies far things and leaves out panes smaller than about a
## pixel, so a city would go dark a few hundred metres away. Instead each small lamp or lit window hands over to one soft
## point of light, which gives the same light however far it is, and each group of them lights the air round it a little.
## The points are made as places are imported (shade_import.gd) and kept on the mesh they belong to.

const KEY := &"glow"
const FADES := &"glow_fades"
const ENDS := &"glow_ends"
const AIR := &"glow_air"
const BLOCK := 150.0
## Farther than this a town is smaller than a few dots, so only its light at night is drawn, metres. That shows much farther.
const SPACE := 100_000.0
const SHADER := preload("place_glow.gdshader")
const BRIGHT := 0.5                              ## Things that shine less than this are not lamps.
const LARGEST := 4.0                             ## Lights longer than this, metres, are never lost, so they stay as they are.
const CROWD := 12                                ## So many lights together make the air glow.
const LOST := 0.8                                ## Panes this wide, metres, are the first Godot leaves out,
const EARLY := 0.7                               ## so they have handed over at this part of the distance where it does.
const FROM := 0.6                                ## The handing over takes the rest of the way from this part of it.

static var _light: ShaderMaterial
static var _fading: Dictionary[String, StandardMaterial3D] = {}
static var _far := 400.0
static var as_tall := 0.0                        ## If not 0, as if the picture were this many pixels high: for counting what is drawn.


static func material() -> ShaderMaterial:
	if _light == null:
		_light = ShaderMaterial.new()
		_light.shader = SHADER
		_light.render_priority = 1               # over the haze round it
		_reach(_far)
	return _light


## The lamp material `of` for surfaces that have points of light, which fades out as those come in.
static func fading(of: StandardMaterial3D) -> StandardMaterial3D:
	var name := of.resource_name
	if not _fading.has(name):
		var m := of.duplicate() as StandardMaterial3D
		m.distance_fade_mode = BaseMaterial3D.DISTANCE_FADE_PIXEL_DITHER
		_fading[name] = m
		_reach(_far)
	return _fading[name]


static func show_wear(on: bool) -> void:
	for m: StandardMaterial3D in _fading.values():
		if m.detail_albedo:
			PlaceMaterials.show_over(m, on)


## Sets where lights hand over, from what the camera sees. Call it every frame: it hardly ever has anything to do.
static func tune(view: Viewport) -> void:
	var camera := view.get_camera_3d() if view else null
	if camera == null:
		return
	var tall := view.get_visible_rect().size.y * view.scaling_3d_scale
	var side := camera.fov if camera.keep_aspect == Camera3D.KEEP_HEIGHT else rad_to_deg(2.0 * atan(tan(deg_to_rad(camera.fov) * 0.5) / view.get_visible_rect().size.aspect()))
	var off := view.mesh_lod_threshold
	if as_tall > 0.0:
		off *= as_tall / tall
		tall = as_tall
	var far := handover(tall, side, off)
	if absf(far - _far) > _far * 0.03:
		_reach(far)
		for n: GeometryInstance3D in view.get_tree().get_nodes_in_group(KEY):
			_start(n)
		for n: GeometryInstance3D in view.get_tree().get_nodes_in_group(ENDS):
			_end(n)


## How far away a light has become a point: `tall` pixels high, `fov` degrees high, simpler meshes off by `off` pixels.
static func handover(tall: float, fov: float, off: float) -> float:
	var pixel := 2.0 * tan(deg_to_rad(fov) * 0.5) / maxf(tall, 1.0)      # metres, one metre away
	return EARLY * LOST / (pixel * maxf(off, 1.0))


## Nearer than where its first point of light shows, there is nothing of `n` to draw. A hall once drew forty for nothing.
static func _start(n: GeometryInstance3D) -> void:
	n.visibility_range_begin = maxf(_far * FROM - n.get_aabb().size.length() * 0.5, 0.0)


## Small lamps, all of whose light comes from their points from there on, are not drawn themselves any more.
static func ends(n: GeometryInstance3D) -> void:
	if _has(n.multimesh.mesh if n is MultiMeshInstance3D else n.mesh):
		n.add_to_group(ENDS)
		_end(n)


static func _end(n: GeometryInstance3D) -> void:
	n.visibility_range_end = _far + n.get_aabb().size.length() * 0.5


static func _reach(far: float) -> void:
	_far = far
	if _light:
		_light.set_shader_parameter(&"from", far * FROM)
		_light.set_shader_parameter(&"to", far)
	for m: StandardMaterial3D in _fading.values():
		m.distance_fade_min_distance = far
		m.distance_fade_max_distance = far * FROM


## Adds the points of light of `n`, as a child so that they go and hide with it.
static func use(n: GeometryInstance3D) -> GeometryInstance3D:
	var copies := n as MultiMeshInstance3D
	var out: GeometryInstance3D
	if copies:
		var at: Array[Transform3D] = []
		for i in copies.multimesh.instance_count:
			at.append(copies.multimesh.get_instance_transform(i))
		out = of_copies(copies.multimesh.mesh, at)
	elif _has(n.mesh):
		out = _dressed(MeshInstance3D.new())
		out.mesh = n.mesh.get_meta(KEY)
	if out:
		n.add_child(out)
		out.add_to_group(KEY)
		_start(out)
	return out


## The points of light of many copies of one mesh, or null if it has none.
static func of_copies(mesh: Mesh, at: Array[Transform3D]) -> GeometryInstance3D:
	if at.is_empty() or not _has(mesh):
		return null
	var mm := MultiMesh.new()
	mm.transform_format = MultiMesh.TRANSFORM_3D
	mm.mesh = mesh.get_meta(KEY)
	mm.instance_count = at.size()
	for i in at.size():
		mm.set_instance_transform(i, at[i])
	var out := _dressed(MultiMeshInstance3D.new()) as MultiMeshInstance3D
	out.multimesh = mm
	return out


## All the light a whole town throws about, `BLOCK` metres of it at a time, for when it is too far off to draw anything else
## of it. Null if it has none. Its middle is the town's.
static func from_space(town: Node3D) -> MeshInstance3D:
	var blocks := {}
	for n: GeometryInstance3D in town.find_children("*", "GeometryInstance3D", true, false):
		if n.material_override != material():
			continue
		var copies := n as MultiMeshInstance3D
		var mesh: Mesh = copies.multimesh.mesh if copies else (n as MeshInstance3D).mesh
		if not mesh.has_meta(AIR):
			continue
		var l: Dictionary = mesh.get_meta(AIR)
		var from := Transform3D.IDENTITY
		var up: Node = n
		while up != town:
			from = (up as Node3D).transform * from
			up = up.get_parent()
		for i in copies.multimesh.instance_count if copies else 1:
			var at := from * copies.multimesh.get_instance_transform(i) if copies else from
			var area: float = l.area * pow(at.basis.determinant(), 2.0 / 3.0)
			var middle := at * (l.at as Vector3)
			var b: Dictionary = blocks.get_or_add(Vector3i((middle / BLOCK).floor()), {"at": Vector3.ZERO, "color": Color.BLACK, "area": 0.0})
			b.at += middle * area
			b.color += l.color * area
			b.area += area
	if blocks.is_empty():
		return null
	var lights: Array[Dictionary] = []
	for b: Dictionary in blocks.values():
		lights.append({"at": b.at / b.area, "color": b.color * (1.0 / b.area), "area": b.area, "half": Vector3.ONE * BLOCK * 0.3, "way": Vector3.ZERO, "air": true})
	var out := _dressed(MeshInstance3D.new()) as MeshInstance3D
	out.mesh = _squares(lights, AABB(lights[0].at, Vector3.ZERO), 0.0)
	var box := AABB(lights[0].at, Vector3.ZERO)
	for l in lights:
		box = box.expand(l.at)
	out.custom_aabb = box.grow(20_000.0)          # drawn a little nearer than it is, and wider when far off
	return out


static func _has(mesh: Mesh) -> bool:
	return mesh != null and mesh.has_meta(KEY)


static func _dressed(n: GeometryInstance3D) -> GeometryInstance3D:
	n.name = "Glow"
	n.material_override = material()
	n.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	n.gi_mode = GeometryInstance3D.GI_MODE_DISABLED
	return n


## Finds the lights of a mesh and keeps their points on it. `spec` is assets/places/materials.json.
static func bake(mesh: ArrayMesh, spec: Dictionary) -> void:
	var lights: Array[Dictionary] = []
	var fades: Array[int] = []
	for i in mesh.get_surface_count():
		var m := mesh.surface_get_material(i)
		var how: Dictionary = spec.get(m.resource_name, {}) if m else {}
		if how.get("emit", 0.0) < BRIGHT or mesh.surface_get_primitive_type(i) != Mesh.PRIMITIVE_TRIANGLES:
			continue
		var found := lights_of(mesh.surface_get_arrays(i))
		if found.is_empty() or found.any(func(l: Dictionary) -> bool: return (l.half as Vector3)[(l.half as Vector3).max_axis_index()] > LARGEST * 0.5):
			continue
		# A room behind a window gives what its picture gives, not what a white lamp of that size would. Whole towns were speckled white.
		var color := Color(how.get("mean", how.color) as String).srgb_to_linear() * float(how.emit)
		for l in found:
			l.color = color
		lights.append_array(found)
		fades.append(i)
	mesh.set_meta(FADES, fades)
	if lights:
		mesh.set_meta(KEY, _points(lights, mesh.get_aabb()))


## The separate lights in a surface: middle, half its size, which way it faces (zero if all round) and area.
static func lights_of(arrays: Array) -> Array[Dictionary]:
	var at: PackedVector3Array = arrays[Mesh.ARRAY_VERTEX]
	var index: PackedInt32Array = arrays[Mesh.ARRAY_INDEX] if arrays[Mesh.ARRAY_INDEX] != null else PackedInt32Array(range(at.size()))
	var first := {}                              # corners in the same place count as one
	var parent := PackedInt32Array()
	parent.resize(at.size())
	for i in at.size():
		parent[i] = first.get_or_add(at[i].snappedf(0.001), i)
	for t in range(0, index.size(), 3):
		var a := _root(parent, index[t])
		for k: int in [1, 2]:
			parent[_root(parent, index[t + k])] = a
	var of := {}
	for t in range(0, index.size(), 3):
		var a := at[index[t]]
		var b := at[index[t + 1]]
		var c := at[index[t + 2]]
		var turn := (c - a).cross(b - a) * 0.5   # Godot's front faces go clockwise
		var l: Dictionary = of.get_or_add(_root(parent, index[t]), {"box": AABB(a, Vector3.ZERO), "way": Vector3.ZERO, "area": 0.0})
		l.box = (l.box as AABB).expand(a).expand(b).expand(c)
		l.way += turn
		l.area += turn.length()
	var out: Array[Dictionary] = []
	for l: Dictionary in of.values():
		if l.area > 1e-6:
			var flat: bool = (l.way as Vector3).length() > 0.98 * l.area
			out.append({"at": l.box.get_center(), "half": l.box.size * 0.5, "way": l.way.normalized() if flat else Vector3.ZERO, "area": l.area})
	return out


static func _root(parent: PackedInt32Array, i: int) -> int:
	while parent[i] != i:
		parent[i] = parent[parent[i]]
		i = parent[i]
	return i


## One square for each light, which place_glow.gdshader turns to the camera. The last one is for the air round them all.
static func _points(lights: Array[Dictionary], box: AABB) -> ArrayMesh:
	var crowd := 4.0 if lights.size() >= CROWD else 0.0
	if crowd:
		var all := 0.0
		var middle := Vector3.ZERO
		var color := Color.BLACK
		for l in lights:
			all += l.area
			middle += l.at * l.area
			color += l.color * l.area
		middle /= all
		var wide := Vector3.ZERO
		for l in lights:
			var d: Vector3 = l.at - middle
			wide += d * d * l.area
		wide = Vector3(sqrt(wide.x / all), sqrt(wide.y / all), sqrt(wide.z / all)).max(Vector3.ONE)
		# an open lamp shows a quarter of its area from any side; a window in a wall about as much, taken all round
		lights = lights + ([{"at": middle, "half": wide, "way": Vector3.ZERO, "area": all, "color": color * (1.0 / all), "air": true}] as Array[Dictionary])
	var out := _squares(lights, box, crowd)
	if crowd:
		out.set_meta(AIR, lights[-1])
	return out


static func _squares(lights: Array[Dictionary], box: AABB, crowd: float) -> ArrayMesh:
	var at := PackedVector3Array()
	var way := PackedVector3Array()
	var corner := PackedVector2Array()
	var more := PackedVector2Array()
	var half := PackedFloat32Array()
	var color := PackedFloat32Array()
	var index := PackedInt32Array()
	for l in lights:
		var k := at.size()
		for c: Vector2 in [Vector2(-1, -1), Vector2(1, -1), Vector2(1, 1), Vector2(-1, 1)]:
			at.append(l.at)
			way.append(l.way if l.way != Vector3.ZERO else Vector3.UP)
			corner.append(c)
			more.append(Vector2(l.area, 2.0 if l.has("air") else crowd + (1.0 if l.way != Vector3.ZERO else 0.0)))
			half.append_array([l.half.x, l.half.y, l.half.z])
			color.append_array([l.color.r, l.color.g, l.color.b])
		index.append_array([k, k + 1, k + 2, k, k + 2, k + 3])
	var arrays := []
	arrays.resize(Mesh.ARRAY_MAX)
	arrays[Mesh.ARRAY_VERTEX] = at
	arrays[Mesh.ARRAY_NORMAL] = way
	arrays[Mesh.ARRAY_TEX_UV] = corner
	arrays[Mesh.ARRAY_TEX_UV2] = more
	arrays[Mesh.ARRAY_CUSTOM0] = half
	arrays[Mesh.ARRAY_CUSTOM1] = color
	arrays[Mesh.ARRAY_INDEX] = index
	var out := ArrayMesh.new()
	out.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, arrays, [], {},
		(Mesh.ARRAY_CUSTOM_RGB_FLOAT << Mesh.ARRAY_FORMAT_CUSTOM0_SHIFT) | (Mesh.ARRAY_CUSTOM_RGB_FLOAT << Mesh.ARRAY_FORMAT_CUSTOM1_SHIFT))
	out.custom_aabb = box
	return out
