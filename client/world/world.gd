class_name World
extends Node3D
## Draws the Tamber system around one camera. See README.md in this folder.

## Light from the star before any air, linear.
const STAR := Vector3(3.0, 2.88, 2.7)
const AIR := Vector3(0.0032, 0.0029, 0.0026)
const DUST := Vector3(0.104, 0.122, 0.152)
const MOON_COLORS := {2: Vector3(0.36, 0.20, 0.12), 3: Vector3(0.42, 0.45, 0.48), 4: Vector3(0.25, 0.24, 0.23)}

## The last answer from the world, for sound, the HUD and effects. Useful keys: altitude,
## air_density (kg/m³), wind (m/s), dust (0 to 1), sun_direction, sunlight. No planet key in open space.
var surroundings := {}

var _sky: ShaderMaterial
var _haze: ShaderMaterial
var _soil: ShaderMaterial
var _last_sky := {}

@onready var _ground: Node3D = $Ground
@onready var _sun: DirectionalLight3D = $Sun
@onready var _ondra_light: DirectionalLight3D = $OndraLight
@onready var _haze_quad: MeshInstance3D = $Haze


func _ready() -> void:
	_sky = ($Environment as WorldEnvironment).environment.sky.sky_material
	_haze = _haze_quad.material_override
	_soil = _ground.ground_material
	_ground.stone_mesh = _stone()
	_ground.scrub_mesh = _scrub()


## Call every frame, after moving this node to the camera. `frame` is a body id from
## data/world/system.ron, or -1 for the system frame. x, y, z is the camera's place in that frame.
func set_view(frame: int, x: float, y: float, z: float, seconds: float) -> void:
	var s: Dictionary = _ground.look(frame, x, y, z, seconds)
	surroundings = s
	var near := s.has("planet")
	var sun: Vector3 = s.sun_direction
	var light := STAR * float(s.sunlight)
	var through := Color.WHITE
	_haze_quad.visible = near
	if near:
		var center: Vector3 = s.planet_center
		var dust: float = s.dust
		var thick: float = s.air_thickness
		for m: ShaderMaterial in [_sky, _haze]:
			m.set_shader_parameter("atmo_planet_center", center)
			m.set_shader_parameter("atmo_camera_altitude", s.altitude)
			m.set_shader_parameter("atmo_ground_radius", s.planet_radius)
			m.set_shader_parameter("atmo_top_altitude", s.air_top)
			m.set_shader_parameter("atmo_scale_height", s.scale_height)
			m.set_shader_parameter("atmo_air_scattering", AIR * thick)
			m.set_shader_parameter("atmo_dust_extinction", DUST * thick)
			m.set_shader_parameter("atmo_sun_direction", sun)
			m.set_shader_parameter("atmo_sun_color", light)
			m.set_shader_parameter("atmo_dust_amount", dust)
			m.set_shader_parameter("atmo_stand_in_depth", 3000.0 if s.has_ground else 0.0)
		_soil.set_shader_parameter("planet_center", center)
		through = AtmosphereMath.sun_transmittance(s.altitude, sun.dot(-center.normalized()), dust, s.planet_radius, s.scale_height)
	else:
		for m: ShaderMaterial in [_sky, _haze]:
			m.set_shader_parameter("atmo_air_scattering", Vector3.ZERO)
			m.set_shader_parameter("atmo_dust_extinction", Vector3.ZERO)
	_set_sky(s, sun, light)
	_shine(_sun, sun, Vector3(light.x * through.r, light.y * through.g, light.z * through.b))
	# Half of Ondra is always lit. She gives a faint warm light, seen at night.
	var ondra: Vector3 = s.ondra_position
	var size := 2.0 / ondra.length()
	_shine(_ondra_light, ondra.normalized(), Vector3(1.0, 0.84, 0.66) * 1.4 * size * size * 4.0)


func _set_sky(s: Dictionary, sun: Vector3, light: Vector3) -> void:
	var count := (s.moon_id as PackedInt32Array).size()
	var place := PackedVector3Array(s.moon_position)
	var radius := PackedFloat32Array(s.moon_radius)
	var color := PackedVector3Array()
	for id in s.moon_id:
		color.push_back(MOON_COLORS.get(id, Vector3(0.3, 0.3, 0.3)))
	place.resize(3)
	radius.resize(3)
	color.resize(3)
	var want := {
		"sun_direction": sun, "sun_color": light,
		"ondra_position": s.ondra_position, "ondra_pole": s.ondra_pole, "ondra_spin": s.ondra_spin,
		"moon_count": count, "moon_position": place, "moon_radius": radius, "moon_color": color,
	}
	for key: String in want:
		_sky.set_shader_parameter(key, want[key])


func _shine(lamp: DirectionalLight3D, from: Vector3, color: Vector3) -> void:
	var energy := maxf(color.x, maxf(color.y, color.z))
	lamp.visible = energy > 0.0005
	if lamp.visible:
		lamp.light_energy = energy
		lamp.light_color = Color(color.x / energy, color.y / energy, color.z / energy).linear_to_srgb()
		lamp.basis = Basis.looking_at(-from, Vector3.UP if absf(from.y) < 0.95 else Vector3.RIGHT)


func _stone() -> Mesh:
	var ball := SphereMesh.new()
	ball.radius = 1.0
	ball.height = 2.0
	ball.radial_segments = 6
	ball.rings = 3
	var lumps := FastNoiseLite.new()
	lumps.frequency = 0.8
	var from := SurfaceTool.new()
	from.create_from(ball, 0)
	var arrays := from.commit_to_arrays()
	var points: PackedVector3Array = arrays[Mesh.ARRAY_VERTEX]
	for i in points.size():
		var p := points[i]
		p *= 0.85 + 0.55 * lumps.get_noise_3dv(p)
		points[i] = Vector3(p.x, p.y * 0.62 + 0.18, p.z * 0.8)
	var st := SurfaceTool.new()
	st.begin(Mesh.PRIMITIVE_TRIANGLES)
	# Unshared corners give flat broken faces.
	for i: int in arrays[Mesh.ARRAY_INDEX]:
		st.add_vertex(points[i])
	st.generate_normals()
	var skin := StandardMaterial3D.new()
	skin.albedo_color = Color("a3785a")
	skin.roughness = 0.95
	st.set_material(skin)
	return st.commit()


func _scrub() -> Mesh:
	var st := SurfaceTool.new()
	st.begin(Mesh.PRIMITIVE_TRIANGLES)
	var rng := RandomNumberGenerator.new()
	rng.seed = 7
	for i in 26:
		var a := rng.randf() * TAU
		var out := Vector3(cos(a), 0.0, sin(a))
		var side := out.cross(Vector3.UP) * 0.035
		var tip := out * rng.randf_range(0.3, 0.8) + Vector3.UP * rng.randf_range(0.4, 0.95)
		var foot := out * 0.08
		for p: Vector3 in [foot - side, tip, foot + side]:
			st.set_normal((Vector3.UP * 0.8 + out * 0.4).normalized())
			st.add_vertex(p)
	var skin := StandardMaterial3D.new()
	skin.albedo_color = Color("6d6640")
	skin.roughness = 1.0
	skin.cull_mode = BaseMaterial3D.CULL_DISABLED
	st.set_material(skin)
	return st.commit()
