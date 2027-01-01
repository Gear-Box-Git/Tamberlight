class_name World
extends Node3D
## Draws the Tamber system around one camera. See README.md in this folder.

## Light from the star before any air, linear.
const STAR := Vector3(3.0, 2.88, 2.7)
## Of the star, and how far Ondra is from it, in 1,000 km. See data/world/system.ron.
const STAR_RADIUS := 3.5
const STAR_TO_ONDRA := 400.0
const AIR := Vector3(0.0032, 0.0029, 0.0026)
const DUST := Vector3(0.104, 0.122, 0.152)
const MOON_COLORS := {2: Vector3(0.36, 0.20, 0.12), 3: Vector3(0.42, 0.45, 0.48), 4: Vector3(0.25, 0.24, 0.23)}

## Ground and haze colours for each moon. Ground colours are paint; haze is linear.
const LOOKS := {
	2: {"layered": 1.0, "sand": Color("ad805c"), "sand_red": Color("996749"), "rock_mid": Color("a86e4d"), "rock_dark": Color("73442f"),
		"rock_pale": Color("cc9e75"), "salt": Color("dbd1bf"), "stone": Color("a3785a"),
		"haze": Vector3(0.98, 0.85, 0.735), "rim": Vector3(0.95, 0.80, 0.63), "plain": Vector3(0.39, 0.165, 0.078)},
	3: {"layered": 0.7, "sand": Color("c9d0d6"), "sand_red": Color("b4bec8"), "rock_mid": Color("9fb2c1"), "rock_dark": Color("6d8698"),
		"rock_pale": Color("d3dbe0"), "salt": Color("7f98a8"), "stone": Color("b3bec7"),
		"haze": Vector3(0.80, 0.88, 0.98), "rim": Vector3(0.70, 0.82, 0.98), "plain": Vector3(0.55, 0.60, 0.65)},
	4: {"layered": 0.45, "sand": Color("85827d"), "sand_red": Color("736f69"), "rock_mid": Color("6d6963"), "rock_dark": Color("4b4845"),
		"rock_pale": Color("99948c"), "salt": Color("a5a29b"), "stone": Color("77736d"),
		"haze": Vector3(0.95, 0.90, 0.82), "rim": Vector3(0.95, 0.88, 0.76), "plain": Vector3(0.21, 0.20, 0.19)},
}

const CLOSE_UP := {2: preload("ground_sand.png"), 3: preload("ground_snow.png"), 4: preload("ground_dust.png")}

## Graphics settings, Low to Ultra. High is the look everything was tuned at. Haze thickness, and
## ground within 200 m of the camera, are the same at every level.
## Soft light from the stars on open ground, the same at every graphics level so that nobody sees
## more at night by turning settings down. More where the ground is darker, and
## greyer on orange ground, which swallows blue. Gone at STARLIGHT_TOP metres.
const STARLIGHT := {2: Vector3(0.27, 0.27, 0.27), 3: Vector3(0.070, 0.088, 0.120), 4: Vector3(0.173, 0.216, 0.300)}
## By day, sunny slopes light the shade beside them. Oru's thick air does that by itself. A low Sun still shines
## straight on a cliff, so this does not fade with it until it sets.
const SHADE_LIGHT := {3: Vector3(0.11, 0.12, 0.13), 4: Vector3(0.28, 0.26, 0.24)}
const STARLIGHT_TOP := 30000.0
const HAZE_STEPS: Array[int] = [6, 8, 12, 16]
const SKY_OCTAVES: Array[int] = [3, 4, 5, 7]
const SKY_LIGHT := [Sky.RADIANCE_SIZE_64, Sky.RADIANCE_SIZE_128, Sky.RADIANCE_SIZE_128, Sky.RADIANCE_SIZE_256]
const GROUND_DETAIL: Array[float] = [0.7, 1.0, 1.3, 1.8]
const STONES_REACH: Array[float] = [200.0, 260.0, 350.0, 600.0]
## How far off boulders are drawn. They are what makes open ground look near or far from the air.
const BOULDERS_REACH: Array[float] = [500.0, 800.0, 1400.0, 2200.0]
const QUALITY := "res://ui/settings/quality.gd"

## The last answer from the world, for sound, the HUD and effects. Useful keys: altitude,
## air_density (kg/m³), wind (m/s), dust (0 to 1), sun_direction, sunlight. No planet key in open space.
var surroundings := {}

var _sky: ShaderMaterial
var _haze: ShaderMaterial
var _soil: ShaderMaterial
var _stone_skin := ShaderMaterial.new()
var _dressed := -1

@onready var _ground: Node3D = $Ground
@onready var _sun: DirectionalLight3D = $Sun
@onready var _ondra_light: DirectionalLight3D = $OndraLight
@onready var _haze_quad: MeshInstance3D = $Haze


func _ready() -> void:
	_sky = ($Environment as WorldEnvironment).environment.sky.sky_material
	_haze = _haze_quad.material_override
	_soil = _ground.ground_material
	_stone_skin.shader = preload("stone.gdshader")
	_stone_skin.set_shader_parameter("rock_close", preload("ground_rock.png"))
	_ground.stone_mesh = _stone(14)
	_ground.pebble_mesh = _stone(6)
	_ground.boulder_mesh = _stone(5)
	_ground.scrub_mesh = _scrub()
	# The settings live with the interface, which the lab does not have.
	if ResourceLoader.exists(QUALITY):
		var quality: GDScript = load(QUALITY)
		quality.follow(self, func() -> void: set_quality(quality.level("sky"), quality.level("detail")))


## Levels 0 (Low) to 3 (Ultra). Can be called at any time.
func set_quality(sky: int, detail: int) -> void:
	_haze.set_shader_parameter("view_steps", HAZE_STEPS[sky])
	_sky.set_shader_parameter("cloud_octaves", SKY_OCTAVES[sky])
	($Environment as WorldEnvironment).environment.sky.radiance_size = SKY_LIGHT[sky]
	_ground.set_detail_level(GROUND_DETAIL[detail], STONES_REACH[detail], BOULDERS_REACH[detail])
	_soil.set_shader_parameter("rubble_shown", detail > 0)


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
	var lamps := PlaceGlow.material()  # the far lights of towns, seen through the same air
	lamps.set_shader_parameter("on_planet", 1.0 if near else 0.0)
	if near:
		if _dressed != s.planet:
			_dress(s.planet)
		var center: Vector3 = s.planet_center
		var dust: float = s.dust
		var thick: float = s.air_thickness
		for m: ShaderMaterial in [_sky, _haze, lamps]:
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
			m.set_shader_parameter("atmo_storm_at", s.storm_at)
			m.set_shader_parameter("atmo_storm_radius", s.storm_radius)
			m.set_shader_parameter("atmo_storm_top", s.storm_top)
			m.set_shader_parameter("atmo_storm_dust", s.storm_dust)
			m.set_shader_parameter("atmo_stand_in_depth", 3000.0 if s.has_ground else 0.0)
		_soil.set_shader_parameter("planet_center", center)
		_soil.set_shader_parameter("sun", sun)
		through = AtmosphereMath.sun_transmittance(s.altitude, sun.dot(-center.normalized()), dust, s.planet_radius, s.scale_height, 2000.0, thick)
	else:
		for m: ShaderMaterial in [_sky, _haze, lamps]:
			m.set_shader_parameter("atmo_air_scattering", Vector3.ZERO)
			m.set_shader_parameter("atmo_dust_extinction", Vector3.ZERO)
			# No ground below, so none of its light on ships either.
			m.set_shader_parameter("atmo_ground_albedo", Vector3.ZERO)
			_dressed = -1
	_sky.set_shader_parameter("starlight", soft_light(s) if near else Vector3.ZERO)
	_set_sky(s, sun, STAR)
	_sky.set_shader_parameter("sun_angular_radius", star_size(frame, Vector3(x, y, z), sun, s.ondra_position))
	_shine(_sun, sun, Vector3(light.x * through.r, light.y * through.g, light.z * through.b))
	# Half of Ondra is always lit. She gives a faint warm light, seen at night.
	var ondra: Vector3 = s.ondra_position
	var size := 2.0 / ondra.length()
	_shine(_ondra_light, ondra.normalized(), Vector3(1.0, 0.84, 0.66) * 1.4 * size * size * 4.0)


## The even light on open ground that the air does not give, from the stars and from sunny slopes.
static func soft_light(s: Dictionary) -> Vector3:
	var day: float = float(s.sunlight) * smoothstep(-0.03, 0.06, sun_height(s))
	var soft: Vector3 = STARLIGHT.get(s.planet, Vector3.ZERO) + SHADE_LIGHT.get(s.planet, Vector3.ZERO) * day
	return soft * (1.0 - smoothstep(5000.0, STARLIGHT_TOP, s.altitude))


## The sine of the Sun's height over the horizon of the planet below.
static func sun_height(s: Dictionary) -> float:
	return (s.sun_direction as Vector3).dot(-(s.planet_center as Vector3).normalized())


## Half the angle the star fills, in radians. The star is the middle of the system frame and of its own. In any other
## frame, all of which are near Ondra, her place and the star's direction give how far off it is.
static func star_size(frame: int, at: Vector3, sun: Vector3, ondra: Vector3) -> float:
	var away := at.length() / 1.0e6
	if frame > 0:
		var b := sun.dot(ondra)
		away = b + sqrt(maxf(b * b - ondra.length_squared() + STAR_TO_ONDRA * STAR_TO_ONDRA, 0.0))
	return asin(clampf(STAR_RADIUS / maxf(away, STAR_RADIUS), 0.0, 1.0))


func _dress(planet: int) -> void:
	_dressed = planet
	var look: Dictionary = LOOKS[planet]
	for key: String in ["layered", "sand", "sand_red", "rock_mid", "rock_dark", "rock_pale", "salt"]:
		_soil.set_shader_parameter(key, look[key])
	_soil.set_shader_parameter("loose_close", CLOSE_UP[planet])
	_stone_skin.set_shader_parameter("stone", look.stone)
	_stone_skin.set_shader_parameter("dust", look.sand)
	for m: ShaderMaterial in [_sky, _haze]:
		m.set_shader_parameter("atmo_dust_albedo", look.haze)
		m.set_shader_parameter("atmo_space_tint", look.rim)
		m.set_shader_parameter("atmo_ground_albedo", look.plain)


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


## A broken boulder, sunk a little into the ground: a ball with flat pieces struck off it. `fine` is how
## many sides it has round the middle.
func _stone(fine: int) -> Mesh:
	var ball := SphereMesh.new()
	ball.radius = 1.0
	ball.height = 2.0
	ball.radial_segments = fine
	ball.rings = fine / 2
	var from := SurfaceTool.new()
	from.create_from(ball, 0)
	var arrays := from.commit_to_arrays()
	var points: PackedVector3Array = arrays[Mesh.ARRAY_VERTEX]
	var rng := RandomNumberGenerator.new()
	rng.seed = 11
	var cuts: Array[Plane] = []
	for i in 13:
		var out := Vector3(rng.randfn(), rng.randfn() * 0.8, rng.randfn()).normalized()
		cuts.append(Plane(out, rng.randf_range(0.52, 0.86)))
	for i in points.size():
		var p := points[i]
		for cut in cuts:
			p -= cut.normal * maxf(cut.distance_to(p), 0.0)
		# Worn unevenly. The same for points in the same place, so that the seam stays closed.
		p *= 1.0 + 0.045 * sin(p.x * 7.0 + p.y * 5.0) * cos(p.z * 8.0 - p.y * 3.0)
		points[i] = Vector3(p.x * 1.15, p.y * 0.78 + 0.16, p.z * 0.9)
	var order: PackedInt32Array = arrays[Mesh.ARRAY_INDEX]
	var round_at := {}
	var flat: PackedVector3Array = []
	for i in range(0, order.size(), 3):
		var across := (points[order[i + 2]] - points[order[i]]).cross(points[order[i + 1]] - points[order[i]])
		flat.append(across.normalized())
		for k in 3:
			var key := points[order[i + k]].snappedf(0.001)
			round_at[key] = round_at.get(key, Vector3.ZERO) + across
	var st := SurfaceTool.new()
	st.begin(Mesh.PRIMITIVE_TRIANGLES)
	# Broken faces with worn edges: halfway between flat and round.
	for i in order.size():
		var at := points[order[i]]
		st.set_normal((flat[i / 3] * 0.45 + (round_at[at.snappedf(0.001)] as Vector3).normalized() * 0.55).normalized())
		st.add_vertex(at)
	st.set_material(_stone_skin)
	return st.commit()


## A tussock: stiff blades that bend over, dry at the tips.
func _scrub() -> Mesh:
	var st := SurfaceTool.new()
	st.begin(Mesh.PRIMITIVE_TRIANGLES)
	var rng := RandomNumberGenerator.new()
	rng.seed = 7
	for i in 24:
		var a := rng.randf() * TAU
		var out := Vector3(cos(a), 0.0, sin(a))
		var side := out.cross(Vector3.UP).rotated(Vector3.UP, rng.randf_range(-0.7, 0.7)) * rng.randf_range(0.012, 0.022)
		var foot := out * rng.randf_range(0.02, 0.14) + Vector3.DOWN * 0.04
		var lean := rng.randf_range(0.15, 0.75)
		var tall := rng.randf_range(0.45, 0.95) * (1.1 - lean * 0.5)
		var bend := foot + out * lean * 0.35 + Vector3.UP * tall * 0.62
		var tip := foot + out * lean + Vector3.UP * tall * rng.randf_range(0.75, 1.0)
		var root := Color(0.30, 0.27, 0.15)
		var middle := Color(0.45, 0.41, 0.22).lerp(Color(0.40, 0.45, 0.24), rng.randf())
		var dry := Color(0.74, 0.62, 0.38)
		var up := (Vector3.UP * 0.8 + out * 0.4).normalized()
		for corner: Array in [[foot - side, root], [bend - side * 0.8, middle], [foot + side, root],
				[foot + side, root], [bend - side * 0.8, middle], [bend + side * 0.8, middle],
				[bend - side * 0.8, middle], [tip, dry], [bend + side * 0.8, middle]]:
			st.set_normal(up)
			st.set_color(corner[1])
			st.add_vertex(corner[0])
	var skin := StandardMaterial3D.new()
	skin.vertex_color_use_as_albedo = true
	skin.vertex_color_is_srgb = true
	skin.roughness = 1.0
	skin.cull_mode = BaseMaterial3D.CULL_DISABLED
	st.set_material(skin)
	return st.commit()
