class_name StuckThing
extends Node3D
## Foam that has set, or a light stuck to something. The origin is the middle of the underside.

const FOAM := Color(0.80, 0.70, 0.50)
const LAMP := Color("fff0d0")
const RISES := 0.5


static func create(kind: String, size: Array) -> StuckThing:
	var made := StuckThing.new()
	if size[0] > 0.0:
		made._foam(Vector3(size[0], size[1], size[2]))
	else:
		made._lamp(kind)
	return made


## Many overlapping blobs that fill the box and bulge a little out of it.
func _foam(size: Vector3) -> void:
	var blob := SphereMesh.new()
	blob.radius = 0.5
	blob.height = 1.0
	blob.radial_segments = 14
	blob.rings = 7
	var look := StandardMaterial3D.new()
	look.albedo_color = FOAM
	look.roughness = 0.95
	var bumps := FastNoiseLite.new()
	bumps.frequency = 0.03
	bumps.fractal_octaves = 4
	var normal := NoiseTexture2D.new()
	normal.noise = bumps
	normal.as_normal_map = true
	normal.seamless = true
	look.normal_enabled = true
	look.normal_scale = 1.6
	look.normal_texture = normal
	look.uv1_triplanar = true
	look.uv1_scale = Vector3.ONE * 2.0
	blob.material = look
	var step := 0.24
	var count := Vector3i((size / step).ceil()).clamp(Vector3i.ONE * 2, Vector3i(9, 12, 6))
	var many := MultiMesh.new()
	many.transform_format = MultiMesh.TRANSFORM_3D
	many.mesh = blob
	many.instance_count = count.x * count.y * count.z
	var random := RandomNumberGenerator.new()
	random.seed = 7
	var i := 0
	for x in count.x:
		for y in count.y:
			for z in count.z:
				var part := (Vector3(x, y, z) + Vector3.ONE * 0.5) / Vector3(count) - Vector3(0.5, 0.0, 0.5)
				var wide := random.randf_range(0.26, 0.46)
				var at := part * size + Vector3(random.randf_range(-0.1, 0.1), random.randf_range(-0.1, 0.1), random.randf_range(-0.1, 0.1))
				many.set_instance_transform(i, Transform3D(Basis().scaled(Vector3(wide, wide * random.randf_range(0.8, 1.0), wide)), at))
				i += 1
	var shown := MultiMeshInstance3D.new()
	shown.multimesh = many
	add_child(shown)
	shown.scale = Vector3.ONE * 0.2
	shown.ready.connect(func() -> void: shown.create_tween().tween_property(shown, "scale", Vector3.ONE, RISES).set_ease(Tween.EASE_OUT).set_trans(Tween.TRANS_CUBIC))


func _lamp(kind: String) -> void:
	var made := (load("res://assets/gear/thrown/%s.glb" % kind) as PackedScene).instantiate() as Node3D
	GearLook.dress(made)
	add_child(made)
	var lamp := OmniLight3D.new()
	lamp.light_color = LAMP
	lamp.omni_range = 18.0
	lamp.light_energy = 2.0
	lamp.shadow_enabled = true
	lamp.position.y = 0.15
	add_child(lamp)
