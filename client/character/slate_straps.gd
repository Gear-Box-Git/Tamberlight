class_name SlateStraps
extends Node3D
## What holds the slate on a forearm: a plate over the sleeve that its hinge is fixed to, and two
## straps round the arm. In the slate's own space; `UiWristSlate` says what that is.

const CLOTH := Color("34373a")
const PLATE := Color("2a2d2e")
const BUCKLE := Color("9a9da0")
const WIDTH := 0.026
const THICK := 0.0035
const STEPS := 28


## `arm`: what `PersonRig.slate_straps()` gives.
func fit(arm: Array) -> void:
	for old in get_children():
		old.free()
	if arm.size() < 4:
		return
	var back: float = arm[0].z
	var cloth := _paint(CLOTH, 0.85, 0.0)
	# Under the closed lid, from the hinge to a little past the top of the arm.
	_box(Vector3(0.150, 0.005, back + 0.030), Vector3(0, -0.0125, back * 0.5 - 0.005), _paint(PLATE, 0.55, 0.5))
	for i in [0, 2]:
		var strap := MeshInstance3D.new()
		strap.mesh = _band(arm[i + 1] * 0.94)
		strap.material_override = cloth
		strap.position = arm[i]
		add_child(strap)
		# On the outside of the arm, where the other hand reaches it.
		_box(Vector3(WIDTH + 0.006, 0.018, 0.004), arm[i] + Vector3(0, 0, -arm[i + 1].y * 0.94 - 0.0045), _paint(BUCKLE, 0.4, 0.8))


## A flat strap round an arm that is this much high and deep from its middle.
static func _band(half: Vector2) -> ArrayMesh:
	var st := SurfaceTool.new()
	st.begin(Mesh.PRIMITIVE_TRIANGLES)
	var out := half + Vector2.ONE * THICK
	# Round the strap's own section, a rectangle: edge by edge, so that its corners stay sharp.
	var rim: Array = [[half, -1.0], [out, -1.0], [out, 1.0], [half, 1.0]]
	for edge in 4:
		var a: Array = rim[edge]
		var b: Array = rim[(edge + 1) % 4]
		var way := Vector3(0, a[1], 0) if a[1] == b[1] else Vector3.ZERO
		for k in STEPS:
			var quad: Array[Vector3] = []
			var normals: Array[Vector3] = []
			for c: Array in [[a, k], [b, k], [b, k + 1], [a, k + 1]]:
				var t: float = TAU * c[1] / STEPS
				var size: Vector2 = c[0][0]
				quad.append(Vector3(c[0][1] * WIDTH * 0.5, cos(t) * size.x, sin(t) * size.y))
				var n := Vector3(0, cos(t) / size.x, sin(t) / size.y).normalized()
				normals.append(Vector3(way.y, 0, 0) if way != Vector3.ZERO else n * (1.0 if edge == 1 else -1.0))
			for j: int in [0, 1, 2, 0, 2, 3]:
				st.set_normal(normals[j])
				st.add_vertex(quad[j])
	return st.commit()


func _box(size: Vector3, at: Vector3, paint: Material) -> void:
	var m := MeshInstance3D.new()
	m.mesh = BoxMesh.new()
	m.mesh.size = size
	m.position = at
	m.material_override = paint
	add_child(m)


static func _paint(colour: Color, rough: float, metallic: float) -> StandardMaterial3D:
	var m := StandardMaterial3D.new()
	m.albedo_color = colour
	m.roughness = rough
	m.metallic = metallic
	m.cull_mode = BaseMaterial3D.CULL_DISABLED
	return m
