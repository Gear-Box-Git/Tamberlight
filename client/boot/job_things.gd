class_name JobThings
## Things that jobs put into the world: cases, lamp posts, panels, torn plates and rocks. Small enough to be
## made here, with the same steel, paint and stone textures as the places they stand in.

const TEX := "res://assets/places/tex/"
const STEEL := Color(0.42, 0.43, 0.45)
const DARK := Color(0.13, 0.13, 0.14)
const PAINT := Color(0.8, 0.43, 0.13)
const PALE := Color(0.78, 0.77, 0.72)
const LIT := Color(1.0, 0.72, 0.3)

static var _paints := {}


static func make(look: String, number: int) -> Node3D:
	match look:
		"Crate":
			return CargoCrate.create("crate")
		"Beacon":
			return _beacon()
		"Panel":
			return _panel(number)
		"Scrap":
			return _scrap(number)
	return rock(number, 0.75)


## A lamp on a post with three feet, a battery box and a dish.
static func _beacon() -> Node3D:
	var it := Node3D.new()
	for i in 3:
		var turn := TAU * i / 3.0
		var foot := _rod(it, Vector3(0, 0.55, 0), Vector3(sin(turn), 0, cos(turn)) * 0.55, 0.022, STEEL)
		foot.name = "foot_%d" % i
		_drum(it, Vector3(sin(turn), 0.0, cos(turn)) * 0.55 + Vector3.UP * 0.015, 0.07, 0.03, DARK)
	_drum(it, Vector3(0, 1.0, 0), 0.035, 1.3, STEEL)
	_box(it, Vector3(0, 0.62, 0.1), Vector3(0.24, 0.3, 0.16), PAINT)
	_box(it, Vector3(0, 0.79, 0.1), Vector3(0.26, 0.03, 0.18), DARK)
	_drum(it, Vector3(0, 1.67, 0), 0.085, 0.05, DARK)
	_drum(it, Vector3(0, 1.76, 0), 0.065, 0.14, LIT, 3.0)
	_drum(it, Vector3(0, 1.85, 0), 0.09, 0.035, DARK)
	# The dish looks up at a slant.
	var dish := _drum(it, Vector3(0, 1.38, -0.2), 0.2, 0.06, PALE)
	(dish.mesh as CylinderMesh).bottom_radius = 0.07
	dish.rotation.x = -0.9
	_rod(it, Vector3(0, 1.38, 0), Vector3(0, 1.38, -0.18), 0.018, STEEL)
	return it


## Its middle is the point itself, at chest height. -Z and +Z look alike, for it is seen from any side.
static func _panel(number: int) -> Node3D:
	var it := Node3D.new()
	_drum(it, Vector3(0, -0.72, 0), 0.05, 1.0, STEEL)
	_drum(it, Vector3(0, -1.19, 0), 0.2, 0.04, DARK)
	_box(it, Vector3.ZERO, Vector3(0.5, 0.6, 0.2), PALE)
	_box(it, Vector3(0, 0.315, 0), Vector3(0.54, 0.035, 0.26), DARK)
	for side: float in [-1.0, 1.0]:
		var face := Node3D.new()
		face.rotation.y = 0.0 if side > 0.0 else PI
		it.add_child(face)
		for x: float in [-0.13, 0.13]:
			var dial := _drum(face, Vector3(x, 0.14, 0.105), 0.085, 0.02, DARK)
			dial.rotation.x = PI / 2
			var glass := _drum(face, Vector3(x, 0.14, 0.112), 0.07, 0.016, Color(0.92, 0.9, 0.8), 0.25)
			glass.rotation.x = PI / 2
			var hand := _box(face, Vector3(x, 0.14, 0.122), Vector3(0.008, 0.06, 0.004), Color(0.7, 0.1, 0.06))
			hand.rotation.z = 0.9 - 0.7 * ((number + int(x > 0.0) * 2) % 4)
		_box(face, Vector3(0, -0.14, 0.108), Vector3(0.1, 0.2, 0.02), DARK)
		var lever := _rod(face, Vector3(0, -0.16, 0.11), Vector3(0, -0.06, 0.2), 0.012, STEEL)
		lever.name = "lever"
		_drum(face, Vector3(0, -0.05, 0.205), 0.022, 0.044, PAINT)
		_box(face, Vector3(0.18, -0.06, 0.105), Vector3(0.03, 0.03, 0.02), Color(0.2, 0.9, 0.4), 1.5)
		_box(face, Vector3(-0.17, -0.2, 0.102), Vector3(0.1, 0.06, 0.006), PAINT)
	return it


## A bent sheet off a hull with two ribs still on it and a torn edge.
static func _scrap(number: int) -> Node3D:
	var rng := RandomNumberGenerator.new()
	rng.seed = number * 7919 + 3
	const ACROSS := 14
	const ALONG := 10
	var torn: Array[float] = []
	for i in ACROSS + 1:
		torn.append(rng.randf_range(0.62, 1.0))
	var bend := rng.randf_range(0.18, 0.34)
	var at := func(i: int, j: int) -> Vector3:
		var x := (float(i) / ACROSS - 0.5) * 2.0
		var z := (float(j) / ALONG * torn[i] - 0.5) * 1.5
		return Vector3(x, 0.2 + bend * x * x + 0.1 * sin(z * 3.0 + number) + 0.1 * maxf(0.0, z) * maxf(0.0, z), z)
	var tool := SurfaceTool.new()
	tool.begin(Mesh.PRIMITIVE_TRIANGLES)
	for i in ACROSS:
		for j in ALONG:
			for c: Array in [[0, 0], [1, 0], [1, 1], [0, 0], [1, 1], [0, 1]]:
				tool.set_uv(Vector2(float(i + c[0]) / ACROSS, float(j + c[1]) / ALONG) * 2.0)
				tool.add_vertex(at.call(i + c[0], j + c[1]))
	tool.index()
	tool.generate_normals()
	tool.generate_tangents()
	var it := Node3D.new()
	var sheet := MeshInstance3D.new()
	sheet.mesh = tool.commit()
	sheet.material_override = _paint([PALE, PAINT, STEEL][number % 3], 0.0, true)
	it.add_child(sheet)
	for j: int in [2, 6]:
		for i in ACROSS:
			if float(j) / ALONG < minf(torn[i], torn[i + 1]):
				_rod(it, at.call(i, j) + Vector3.DOWN * 0.045, at.call(i + 1, j) + Vector3.DOWN * 0.045, 0.03, DARK)
	return it


## A rough stone this big across its middle, metres.
static func rock(number: int, size: float) -> Node3D:
	var ball := SphereMesh.new()
	ball.radius = 0.5
	ball.height = 1.0
	ball.radial_segments = 40
	ball.rings = 24
	var noise := FastNoiseLite.new()
	noise.seed = number * 31 + 5
	noise.noise_type = FastNoiseLite.TYPE_CELLULAR
	noise.cellular_return_type = FastNoiseLite.RETURN_DISTANCE
	noise.frequency = 1.1
	var fine := FastNoiseLite.new()
	fine.seed = number
	fine.frequency = 2.6
	var parts := ball.get_mesh_arrays()
	var spots: PackedVector3Array = parts[Mesh.ARRAY_VERTEX]
	for i in spots.size():
		var way := spots[i].normalized()
		spots[i] = way * (0.5 + 0.2 * noise.get_noise_3dv(way) + 0.07 * fine.get_noise_3dv(way * 1.5)) * Vector3(1.15, 0.8, 0.95)
	parts[Mesh.ARRAY_VERTEX] = spots
	var mesh := ArrayMesh.new()
	mesh.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, parts)
	var tool := SurfaceTool.new()
	tool.create_from(mesh, 0)
	tool.generate_normals()
	tool.generate_tangents()
	var it := Node3D.new()
	var lump := MeshInstance3D.new()
	lump.mesh = tool.commit()
	lump.scale = Vector3.ONE * size
	lump.position.y = size * 0.22
	lump.material_override = _stone(size)
	it.add_child(lump)
	return it


static func _stone(size: float) -> StandardMaterial3D:
	var key := "stone%.1f" % size
	if not _paints.has(key):
		var m := StandardMaterial3D.new()
		m.albedo_texture = load(TEX + "rock_a.jpg")
		m.albedo_color = Color(0.85, 0.8, 0.76)
		m.uv1_triplanar = true
		m.uv1_scale = Vector3.ONE * 0.9 * maxf(1.0, size / 6.0)
		m.roughness = 0.95
		_paints[key] = m
	return _paints[key]


static func _paint(c: Color, glow := 0.0, both := false) -> StandardMaterial3D:
	var key := [c, glow, both]
	if not _paints.has(key):
		var m := StandardMaterial3D.new()
		m.albedo_color = c
		m.metallic = 0.85 if c == STEEL else 0.1
		m.roughness = 0.45 if c == STEEL else 0.62
		if both:
			m.cull_mode = BaseMaterial3D.CULL_DISABLED
		if glow > 0.0:
			m.emission_enabled = true
			m.emission = c
			m.emission_energy_multiplier = glow
		_paints[key] = m
	return _paints[key]


static func _put(into: Node3D, mesh: Mesh, at: Vector3, c: Color, glow: float) -> MeshInstance3D:
	var it := MeshInstance3D.new()
	it.mesh = mesh
	it.position = at
	it.material_override = _paint(c, glow)
	into.add_child(it)
	return it


static func _box(into: Node3D, at: Vector3, size: Vector3, c: Color, glow := 0.0) -> MeshInstance3D:
	var mesh := BoxMesh.new()
	mesh.size = size
	return _put(into, mesh, at, c, glow)


static func _drum(into: Node3D, at: Vector3, radius: float, height: float, c: Color, glow := 0.0) -> MeshInstance3D:
	var mesh := CylinderMesh.new()
	mesh.top_radius = radius
	mesh.bottom_radius = radius
	mesh.height = height
	mesh.radial_segments = 20
	mesh.rings = 1
	return _put(into, mesh, at, c, glow)


static func _rod(into: Node3D, from: Vector3, to: Vector3, radius: float, c: Color) -> MeshInstance3D:
	var it := _drum(into, (from + to) * 0.5, radius, from.distance_to(to), c)
	it.quaternion = Quaternion(Vector3.UP, (to - from).normalized())
	return it
