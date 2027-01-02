class_name VfxKit
## Shared noise, meshes and small helpers. All textures are made here at run time.

const DIR := "res://vfx/shaders/"
## Render layer of smoke, dust, sparks and flames. Decals paint whatever they reach, puffs of smoke too, so each decal
## leaves this layer out of its `cull_mask`.
const AIR_LAYER := 1 << 14
const SOLID := 0xFFFFF & ~AIR_LAYER

static var _n2: ImageTexture
static var _n3: ImageTexture3D
static var _box: ArrayMesh


static func noise2() -> Texture2D:
	if _n2 == null:
		var n := FastNoiseLite.new()
		n.seed = 11
		n.noise_type = FastNoiseLite.TYPE_PERLIN
		n.frequency = 0.022
		n.fractal_octaves = 5
		var img := n.get_seamless_image(256, 256)
		img.generate_mipmaps()
		_n2 = ImageTexture.create_from_image(img)
	return _n2


static func noise3() -> Texture3D:
	if _n3 == null:
		var n := FastNoiseLite.new()
		n.seed = 5
		n.noise_type = FastNoiseLite.TYPE_PERLIN
		n.frequency = 0.09
		n.fractal_octaves = 3
		var imgs := n.get_seamless_image_3d(48, 48, 48)
		_n3 = ImageTexture3D.new()
		_n3.create(imgs[0].get_format(), 48, 48, 48, false, imgs)
	return _n3


static func material(shader: String, params := {}) -> ShaderMaterial:
	var m := ShaderMaterial.new()
	m.shader = load(DIR + shader + ".gdshader")
	for k in params:
		m.set_shader_parameter(k, params[k])
	return m


## Box with xy -1..1 and z 0..1, for plumes.
static func plume_box() -> ArrayMesh:
	if _box == null:
		var b := BoxMesh.new()
		b.size = Vector3(2, 2, 1)
		var a := b.get_mesh_arrays()
		var v: PackedVector3Array = a[Mesh.ARRAY_VERTEX]
		for i in v.size():
			v[i].z += 0.5
		a[Mesh.ARRAY_VERTEX] = v
		_box = ArrayMesh.new()
		_box.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, a)
	return _box


static func quad(size := Vector2(2, 2)) -> QuadMesh:
	var q := QuadMesh.new()
	q.size = size
	return q


static func particles(amount: int, life: float, process: Material, draw: Material, mesh: Mesh, aabb: AABB) -> GPUParticles3D:
	var p := GPUParticles3D.new()
	p.layers = AIR_LAYER
	p.amount = maxi(amount, 1)
	p.lifetime = life
	p.local_coords = true
	p.process_material = process
	p.draw_pass_1 = mesh
	p.material_override = draw
	p.visibility_aabb = aabb
	p.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	p.gi_mode = GeometryInstance3D.GI_MODE_DISABLED
	return p


static func volume(mesh: Mesh, mat: Material) -> MeshInstance3D:
	var m := MeshInstance3D.new()
	m.mesh = mesh
	m.layers = AIR_LAYER
	m.material_override = mat
	m.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	m.gi_mode = GeometryInstance3D.GI_MODE_DISABLED
	return m


## See shaders/rooms.gdshaderinc. For materials whose shader has it.
static func keep_out_of(material: ShaderMaterial, count: int, into: Transform3D, low: PackedVector3Array, high: PackedVector3Array) -> void:
	material.set_shader_parameter("room_count", count)
	if count > 0:
		material.set_shader_parameter("to_rooms", into)
		material.set_shader_parameter("room_low", low)
		material.set_shader_parameter("room_high", high)


## Drawn after windows and canopies for a camera outside, or they would show through any cloud; before them for one
## that looks out through one.
static func over_glass(material: ShaderMaterial, outside: bool) -> void:
	var order := 1 if outside else -1
	if material.render_priority != order:
		material.render_priority = order


static func approach(from: float, to: float, seconds: float, delta: float) -> float:
	var v := lerpf(from, to, 1.0 - exp(-delta / seconds))
	return to if absf(v - to) < 0.0005 else v
