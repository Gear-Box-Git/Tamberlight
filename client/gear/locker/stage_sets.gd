## What stands round the person or the gun on a GearStage: a workbench with its mat and a few fitting things, or a
## row of lockers and shelves. All of it is plain shapes dressed in the gear's own looks, so nothing new is loaded.
extends RefCounted

static var _cache := {}


## The top of the bench is at y 0. `spot` turns a place on the screen, 0 to 1 from the top left, into the place on
## the bench seen there, and `wide` is how much of the bench the picture shows from side to side.
static func bench(spot: Callable, wide: float) -> Node3D:
	var out := Node3D.new()
	# Boards, with a thin gap between them.
	for i in range(-9, 10):
		_box(out, Vector3(8.0, 0.04, 0.217), Vector3(0, -0.027, i * 0.22), "plank", 0.42)
	var left: Vector3 = spot.call(Vector2(0.045, 0.5))
	var right: Vector3 = spot.call(Vector2(0.955, 0.5))
	var far: Vector3 = spot.call(Vector2(0.5, 0.07))
	var near: Vector3 = spot.call(Vector2(0.5, 0.93))
	var mat := Vector3(right.x - left.x, 0.006, near.z - far.z)
	var middle := Vector3((left.x + right.x) / 2.0, -0.005, (far.z + near.z) / 2.0)
	_box(out, mat, middle, "canvas_grey", 0.34)
	_stitches(out, mat, middle)
	# Real sizes, but no larger than the picture can take when a pistol brings it close.
	var size := clampf(wide / 1.7, 0.4, 0.9)
	_rod(_thing(out, spot.call(Vector2(0.64, 0.055)), 3.0, size))
	_driver(_thing(out, spot.call(Vector2(0.075, 0.8)), 38.0, size))
	_rounds(_thing(out, spot.call(Vector2(0.17, 0.9)), -12.0, size))
	_tray(_thing(out, spot.call(Vector2(0.915, 0.84)), -14.0, size))
	_rag(_thing(out, spot.call(Vector2(0.935, 0.2)), 20.0, size))
	_bottle(_thing(out, spot.call(Vector2(0.06, 0.3)), 0.0, size))
	return out


## A row of stitches just inside the edge of the mat, all of it one mesh.
static func _stitches(to: Node3D, mat: Vector3, middle: Vector3) -> void:
	var one := Node3D.new()
	var stitch := _box(one, Vector3(0.012, 0.001, 0.0016), Vector3.ZERO, "canvas_grey", 0.55).mesh
	one.free()
	var all := SurfaceTool.new()
	var turned := Basis(Vector3.UP, PI / 2.0)
	for side: float in [-1.0, 1.0]:
		var long := int(mat.x / 0.022)
		for i in long:
			all.append_from(stitch, 0, Transform3D(Basis(), middle + Vector3((i - (long - 1) / 2.0) * 0.021, 0.0035, side * (mat.z / 2.0 - 0.014))))
		var deep := int(mat.z / 0.022)
		for i in deep:
			all.append_from(stitch, 0, Transform3D(turned, middle + Vector3(side * (mat.x / 2.0 - 0.014), 0.0035, (i - (deep - 1) / 2.0) * 0.021)))
	var mesh := all.commit()
	mesh.surface_set_material(0, _look("canvas_grey", 0.55))
	var node := MeshInstance3D.new()
	node.mesh = mesh
	node.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	to.add_child(node)


## Behind someone who stands at the origin and is looked at from +Z.
static func lockers() -> Node3D:
	var out := Node3D.new()
	_box(out, Vector3(9, 0.1, 5), Vector3(0, -0.05, 0.6), "dark_steel", 0.32)
	_shade(out, Vector2(0.95, 0.6))
	# A painted line to stand behind.
	_box(out, Vector3(1.5, 0.002, 0.05), Vector3(0, 0.001, 0.42), "harrow_yellow", 0.6)
	for x: float in [-0.55, 0.55]:
		_box(out, Vector3(0.012, 0.002, 1.3), Vector3(x * 1.36, 0.001, -0.2), "harrow_yellow", 0.6)
	_box(out, Vector3(9, 3.6, 0.1), Vector3(0, 1.75, -1.3), "ostrell_dark", 0.5)
	# The open shelves in the middle.
	for x: float in [-0.66, 0.0, 0.66]:
		_box(out, Vector3(0.05, 2.5, 0.38), Vector3(x, 1.25, -1.05), "harrow_grey", 0.32)
	for y: float in [0.16, 0.68, 1.22, 1.76, 2.3]:
		_box(out, Vector3(1.37, 0.035, 0.4), Vector3(0, y, -1.04), "harrow_grey", 0.42)
	for crate: Array in [[-0.34, 1.76, 0.42, 0.26, "warn_red"], [0.36, 1.76, 0.36, 0.3, "dray_white"], [-0.36, 1.22, 0.4, 0.2, "kraft"], [0.4, 1.22, 0.28, 0.24, "dray_olive"],
			[-0.3, 0.16, 0.5, 0.34, "dray_grey"], [0.42, 0.68, 0.34, 0.22, "harrow_yellow"], [0.34, 2.3, 0.5, 0.2, "kraft"]]:
		var at := Vector3(crate[0], crate[1] + crate[3] / 2.0 + 0.018, -0.98)
		_box(out, Vector3(crate[2], crate[3], 0.28), at, crate[4], 0.42)
		_box(out, Vector3(crate[2] * 0.42, 0.06, 0.006), at + Vector3(0, 0.02, 0.143), "paper", 0.4)
		_box(out, Vector3(crate[2] + 0.012, 0.03, 0.292), at + Vector3(0, crate[3] / 2.0, 0), "dark_steel", 0.8)
	for i in 3: # air bottles
		var x := -0.52 + i * 0.16
		_round(out, 0.062, 0.062, 0.36, Vector3(x, 0.878, -0.98), "ostrell_grey", 0.4)
		_round(out, 0.022, 0.022, 0.07, Vector3(x, 1.09, -0.98), "brass", 0.5)
	for i in 4: # a coiled hose
		var coil := _mesh(out, _torus(0.1, 0.135), "rubber", 1.0)
		coil.position = Vector3(0.34, 0.2 + i * 0.032, -0.96)
	# The doors either side.
	for side: float in [-1.0, 1.0]:
		for i in 5:
			var x := side * (0.93 + i * 0.47)
			_box(out, Vector3(0.45, 2.25, 0.34), Vector3(x, 1.13, -1.1), "ostrell_grey" if i % 2 == 0 else "dray_grey", 0.34)
			for y: float in [1.9, 1.855, 1.81, 1.765, 0.42, 0.375, 0.33]:
				_box(out, Vector3(0.24, 0.016, 0.005), Vector3(x, y, -0.927), "bore", 1.0)
			_box(out, Vector3(0.028, 0.15, 0.028), Vector3(x - side * 0.15, 1.12, -0.915), "steel", 0.5)
			_box(out, Vector3(0.16, 0.055, 0.005), Vector3(x, 1.6, -0.927), "paper", 0.35)
	return out


## The soft dark under someone's feet, which is what makes them stand on the floor and not over it.
static func _shade(to: Node3D, size: Vector2) -> void:
	var fall := Gradient.new()
	fall.set_color(0, Color(0, 0, 0, 0.75))
	fall.set_color(1, Color(0, 0, 0, 0))
	fall.add_point(0.45, Color(0, 0, 0, 0.5))
	var picture := GradientTexture2D.new()
	picture.gradient = fall
	picture.fill = GradientTexture2D.FILL_RADIAL
	picture.fill_from = Vector2(0.5, 0.5)
	picture.fill_to = Vector2(1.0, 0.5)
	var look := StandardMaterial3D.new()
	look.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	look.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	look.albedo_texture = picture
	var shape := PlaneMesh.new()
	shape.size = size
	shape.material = look
	var node := MeshInstance3D.new()
	node.mesh = shape
	node.position.y = 0.003
	node.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	to.add_child(node)


static func _thing(to: Node3D, at: Vector3, turn: float, size: float) -> Node3D:
	var n := Node3D.new()
	n.position = Vector3(at.x, 0, at.z)
	n.rotation_degrees.y = turn
	n.scale = Vector3.ONE * size
	to.add_child(n)
	return n


## A cleaning rod with its brush, lying along x.
static func _rod(to: Node3D) -> void:
	_lying(to, 0.0045, 0.0045, 0.46, Vector3(0, 0.006, 0), "steel")
	_lying(to, 0.011, 0.011, 0.07, Vector3(-0.255, 0.012, 0), "walnut")
	_lying(to, 0.009, 0.009, 0.055, Vector3(0.255, 0.01, 0), "brass")


static func _driver(to: Node3D) -> void:
	_lying(to, 0.016, 0.016, 0.1, Vector3(-0.07, 0.017, 0), "harrow_yellow")
	_lying(to, 0.017, 0.017, 0.014, Vector3(-0.015, 0.018, 0), "rubber")
	_lying(to, 0.0045, 0.0045, 0.11, Vector3(0.046, 0.017, 0), "milled")
	_lying(to, 0.004, 0.004, 0.13, Vector3(0.0, 0.006, 0.055), "dark_steel") # a pin punch beside it
	_lying(to, 0.008, 0.008, 0.05, Vector3(-0.08, 0.009, 0.055), "milled")


static func _rounds(to: Node3D) -> void:
	for i in 5:
		var at := Vector3((i % 2) * 0.004, 0.0065, i * 0.019)
		_lying(to, 0.0062, 0.0062, 0.044, at, "brass")
		_lying(to, 0.0012, 0.0055, 0.018, at + Vector3(0.031, 0, 0), "copper")


static func _tray(to: Node3D) -> void:
	_box(to, Vector3(0.17, 0.004, 0.11), Vector3(0, 0.003, 0), "harrow_grey", 0.8)
	for z: float in [-0.056, 0.056]:
		_box(to, Vector3(0.174, 0.026, 0.005), Vector3(0, 0.013, z), "harrow_grey", 1.0)
	for x: float in [-0.086, 0.086]:
		_box(to, Vector3(0.005, 0.026, 0.11), Vector3(x, 0.013, 0), "harrow_grey", 1.0)
	for at: Vector2 in [Vector2(-0.05, -0.02), Vector2(-0.02, 0.025), Vector2(0.01, -0.01), Vector2(0.045, 0.02), Vector2(0.055, -0.028), Vector2(-0.055, 0.03)]:
		_round(to, 0.007, 0.007, 0.007, Vector3(at.x, 0.009, at.y), "steel", 1.0)
	_lying(to, 0.004, 0.004, 0.06, Vector3(0.015, 0.01, 0.03), "brass")


## A square of cloth, dropped and creased.
static func _rag(to: Node3D) -> void:
	var tool := SurfaceTool.new()
	tool.begin(Mesh.PRIMITIVE_TRIANGLES)
	const N := 12
	var at := func(i: int, j: int) -> Vector3:
		var u := i / float(N) - 0.5
		var v := j / float(N) - 0.5
		var high := 0.018 * maxf(0.0, sin(u * 11.0 + v * 4.0)) + 0.012 * maxf(0.0, sin(v * 15.0 - u * 6.0))
		return Vector3(u * 0.2 * (1.0 - 0.25 * absf(v)), 0.002 + high * (1.0 - 1.6 * maxf(absf(u), absf(v))), v * 0.17 * (1.0 - 0.3 * u * u))
	for i in N:
		for j in N:
			for c: Vector2i in [Vector2i(0, 0), Vector2i(1, 0), Vector2i(1, 1), Vector2i(0, 0), Vector2i(1, 1), Vector2i(0, 1)]:
				tool.set_color(Color(0, 1, 0.5))
				tool.add_vertex(at.call(i + c.x, j + c.y))
	tool.generate_normals()
	var mesh := tool.commit()
	mesh.surface_set_material(0, _look("canvas_tan", 0.75))
	var node := MeshInstance3D.new()
	node.mesh = mesh
	to.add_child(node)


static func _bottle(to: Node3D) -> void:
	_round(to, 0.03, 0.03, 0.08, Vector3(0, 0.04, 0), "dray_green", 0.9)
	_round(to, 0.0305, 0.0305, 0.034, Vector3(0, 0.043, 0), "paper", 0.55)
	_round(to, 0.009, 0.03, 0.02, Vector3(0, 0.09, 0), "dray_green", 0.9)
	_round(to, 0.009, 0.009, 0.022, Vector3(0, 0.111, 0), "brass", 0.8)


## A gear look, as bright as `light` of its own. The shader reads the vertex colours as edge wear, shade and chance.
static func _look(name: String, light: float) -> Material:
	var key := [name, light]
	if not _cache.has(key):
		var m := GearLook.surface(name, [] as Array[Color], 0.25, 0.12).duplicate() as ShaderMaterial
		for p in ["base", "bare"]:
			var c: Color = m.get_shader_parameter(p)
			m.set_shader_parameter(p, Color(c.r * light, c.g * light, c.b * light))
		_cache[key] = m
	return _cache[key]


static func _mesh(to: Node3D, shape: PrimitiveMesh, look: String, light: float) -> MeshInstance3D:
	var arrays := shape.get_mesh_arrays()
	var colours := PackedColorArray()
	colours.resize((arrays[Mesh.ARRAY_VERTEX] as PackedVector3Array).size())
	colours.fill(Color(0, 1, 0.5))
	arrays[Mesh.ARRAY_COLOR] = colours
	var mesh := ArrayMesh.new()
	mesh.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, arrays)
	mesh.surface_set_material(0, _look(look, light))
	var node := MeshInstance3D.new()
	node.mesh = mesh
	to.add_child(node)
	return node


static func _box(to: Node3D, size: Vector3, at: Vector3, look: String, light: float) -> MeshInstance3D:
	var shape := BoxMesh.new()
	shape.size = size
	var out := _mesh(to, shape, look, light)
	out.position = at
	return out


static func _round(to: Node3D, top: float, bottom: float, tall: float, at: Vector3, look: String, light: float) -> MeshInstance3D:
	var shape := CylinderMesh.new()
	shape.top_radius = top
	shape.bottom_radius = bottom
	shape.height = tall
	shape.radial_segments = 20
	shape.rings = 1
	var out := _mesh(to, shape, look, light)
	out.position = at
	return out


## A round thing on its side, its `top` towards +x.
static func _lying(to: Node3D, top: float, bottom: float, long: float, at: Vector3, look: String) -> void:
	_round(to, top, bottom, long, at, look, 0.8).rotation_degrees.z = -90


static func _torus(inner: float, outer: float) -> TorusMesh:
	var shape := TorusMesh.new()
	shape.inner_radius = inner
	shape.outer_radius = outer
	shape.rings = 24
	shape.ring_segments = 8
	return shape
