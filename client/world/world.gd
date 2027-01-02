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
	2: {"layered": 1.0, "banding": 1.0, "sand": Color("ad805c"), "sand_red": Color("996749"), "rock_mid": Color("a86e4d"), "rock_dark": Color("73442f"),
		"rock_pale": Color("cc9e75"), "salt": Color("d2c7b3"), "stone": Color("8f6049"), "stone_dust": Color("a37251"),
		"haze": Vector3(0.98, 0.85, 0.735), "rim": Vector3(0.95, 0.80, 0.63), "plain": Vector3(0.39, 0.165, 0.078)},
	3: {"layered": 0.4, "banding": 0.25, "sand": Color("c9d0d6"), "sand_red": Color("b4bec8"), "rock_mid": Color("9fb2c1"), "rock_dark": Color("6d8698"),
		"rock_pale": Color("d3dbe0"), "salt": Color("7f98a8"), "stone": Color("b3bec7"),
		"haze": Vector3(0.80, 0.88, 0.98), "rim": Vector3(0.70, 0.82, 0.98), "plain": Vector3(0.55, 0.60, 0.65)},
	4: {"layered": 0.12, "banding": 0.2, "sand": Color("85827d"), "sand_red": Color("736f69"), "rock_mid": Color("6d6963"), "rock_dark": Color("4b4845"),
		"rock_pale": Color("99948c"), "salt": Color("a5a29b"), "stone": Color("77736d"),
		"haze": Vector3(0.95, 0.90, 0.82), "rim": Vector3(0.95, 0.88, 0.76), "plain": Vector3(0.21, 0.20, 0.19)},
}

## What each kind of storm is made of: dust, ice, metal. `gain` is how many times thicker than the moon's everyday haze it
## is at its worst, which hides everything past a few hundred metres on all three. `gloom` is how much daylight stays inside, and
## `near` what is carried past someone's feet, with
## `streams` of that light on it.
const STORMS: Array[Dictionary] = [
	{"gain": 60.0, "near": Color("b98a5e"), "look": Vector3(0.90, 0.52, 0.28), "gloom": 0.055, "streams": 0.85},
	{"gain": 450.0, "near": Color("dfeaf5"), "look": Vector3(1.05, 1.28, 1.50), "gloom": 0.12, "streams": 1.2},
	{"gain": 1100.0, "near": Color("6c6f77"), "look": Vector3(0.44, 0.46, 0.51), "gloom": 0.05, "streams": 0.75},
]
## Metres a second at which a storm's lobes go round it, and up its front.
const LOBES_ROUND := 15.0
const LOBES_RISE := 7.0
## The size of storm_noise.png in the shader, metres, over a storm nine kilometres high; and for gusts.
const LOBE_SPAN := 27000.0
const GUST_SPAN := 900.0
## Lightning in the cloud, against daylight of 3.
const FLASH := 2.2

const CLOSE_UP := {2: preload("ground_sand.png"), 3: preload("ground_snow.png"), 4: preload("ground_dust.png")}

## Graphics settings, Low to Ultra. High is the look everything was tuned at. Haze thickness, and
## ground within 200 m of the camera, are the same at every level.
## Soft light from the stars on open ground, the same at every graphics level so that nobody sees
## more at night by turning settings down. More where the ground is darker, and
## greyer on orange ground, which swallows blue. Gone at STARLIGHT_TOP metres.
const STARLIGHT := {2: Vector3(0.27, 0.27, 0.27), 3: Vector3(0.070, 0.088, 0.120), 4: Vector3(0.173, 0.216, 0.300)}
## By day, sunny slopes light the shade beside them. Oru's thick air does that by itself. A low Sun still shines
## straight on a cliff, so this does not fade with it until it sets.
const SHADE_LIGHT := {3: Vector3(0.11, 0.12, 0.13), 4: Vector3(0.50, 0.465, 0.43)}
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
## air_density (kg/m³), wind (m/s), dust (0 to 1), storm_kind (place in STORMS), sun_direction, sunlight, and strikes:
## each flash of lightning of the last second. No planet key in open space.
var surroundings := {}

var _sky: ShaderMaterial
var _haze: ShaderMaterial
var _soil: ShaderMaterial
var _stone_skin := ShaderMaterial.new()
var _dressed := -1
var _storm := -1
var _bolt: StormBolt
var _blown := Vector3.ZERO  # how far the wind has carried the gusts, metres, within one GUST_SPAN
var _then := 0.0
var _lean := Vector3.ZERO
var _lean_at := Vector3.INF
var _view := [-1, 0.0, 0.0, 0.0]

@onready var _ground: Node3D = $Ground
@onready var _sun: DirectionalLight3D = $Sun
@onready var _ondra_light: DirectionalLight3D = $OndraLight
@onready var _haze_quad: MeshInstance3D = $Haze


func _ready() -> void:
	_sky = ($Environment as WorldEnvironment).environment.sky.sky_material
	_haze = _haze_quad.material_override
	_soil = _ground.ground_material
	_bolt = StormBolt.new()
	add_child(_bolt)
	_stone_skin.shader = preload("stone.gdshader")
	_stone_skin.set_shader_parameter("rock_close", preload("ground_rock.png"))
	_ground.stone_mesh = _stone(2)
	_ground.pebble_mesh = _stone(1)
	_ground.boulder_mesh = _stone(0)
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
	_view = [frame, x, y, z]
	var near := s.has("planet")
	var sun: Vector3 = s.sun_direction
	var light := STAR * float(s.sunlight)
	var through := Color.WHITE
	_haze_quad.visible = near
	_bolt.visible = false
	var lamps := PlaceGlow.material()  # the far lights of towns, seen through the same air
	lamps.set_shader_parameter("on_planet", 1.0 if near else 0.0)
	var guides := GuideLamps.glow()  # and those a tower leads ships in with
	if near:
		if _dressed != s.planet:
			_dress(s.planet)
		var center: Vector3 = s.planet_center
		var dust: float = s.dust
		var thick: float = s.air_thickness
		_blown = (_blown + (s.wind as Vector3) * clampf(seconds - _then, 0.0, 0.5)).posmod(GUST_SPAN)
		_then = seconds
		var run := (Vector3(fposmod(x, GUST_SPAN), fposmod(y, GUST_SPAN), fposmod(z, GUST_SPAN)) - _blown) * 0.001
		var size: float = s.storm_top / 9000.0
		var turn := fposmod(seconds * LOBES_ROUND / maxf(s.storm_radius, 1.0), TAU)
		var flash := _lightning(s)
		if s.storm_kind != _storm:
			_storm = s.storm_kind
			_dress_storm(STORMS[_storm], [lamps, guides])
		for m: ShaderMaterial in [_sky, _haze, lamps, guides, _bolt.paint] if _bolt.visible else [_sky, _haze, lamps, guides]:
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
			if s.storm_radius > 0.0:
				m.set_shader_parameter("atmo_storm_ahead", s.storm_ahead)
				m.set_shader_parameter("atmo_storm_rim", s.storm_rim)
				m.set_shader_parameter("atmo_storm_turn", Vector2(cos(turn), sin(turn)))
				m.set_shader_parameter("atmo_storm_rise", fposmod(seconds * LOBES_RISE * 1.3 / (LOBE_SPAN * size), 1.0))
				m.set_shader_parameter("atmo_gust_run", run)
				m.set_shader_parameter("atmo_flash", flash)
			m.set_shader_parameter("atmo_stand_in_depth", 3000.0 if s.has_ground else 0.0)
		_soil.set_shader_parameter("planet_center", center)
		_soil.set_shader_parameter("sun", sun)
		through = AtmosphereMath.sun_transmittance(s.altitude, sun.dot(-center.normalized()), dust, s.planet_radius, s.scale_height, 2000.0, thick, STORMS[_storm].gain, s.storm_top * 0.55)
	else:
		for m: ShaderMaterial in [_sky, _haze, lamps, guides]:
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


## The light that hangs in the air inside a storm, linear. What blows past close by has to have some of it, or it is darker
## than the air behind it.
static func storm_light(s: Dictionary) -> Vector3:
	var storm: Dictionary = STORMS[s.get("storm_kind", 0)]
	var day := float(s.get("sunlight", 1.0)) * smoothstep(-0.30, 0.35, sun_height(s))
	return (storm.look as Vector3) * (STAR * storm.gloom * day + Vector3.ONE * 0.027) * storm.streams


## Which way the open ground round the camera faces, in the axes of the view. Straight up where that is not known.
func ground_lean() -> Vector3:
	var up := -(surroundings.get("planet_center", Vector3.DOWN) as Vector3).normalized()
	if _view[0] != surroundings.get("planet", -2):
		return up
	var at := Vector3(_view[1], _view[2], _view[3])
	if at.distance_squared_to(_lean_at) > 4.0:
		_lean_at = at
		var side := up.cross(Vector3.UP if absf(up.y) < 0.9 else Vector3.RIGHT).normalized()
		var points: Array[Vector3] = []
		for i in 3:
			var out := side.rotated(up, TAU * i / 3.0) * 12.0
			points.append(out + up * float(_ground.ground_height(_view[0], at.x + out.x, at.y + out.y, at.z + out.z)))
		_lean = (points[1] - points[0]).cross(points[2] - points[0]).normalized()
	return _lean if _lean.dot(up) > 0.5 else up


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


## How bright a strike is now. With "Soften bright flashes" its two or three strokes are one dim swell.
static func strike_light(strike: Dictionary) -> float:
	if not Soften.on():
		return strike.light
	return Soften.DIM * strike.power * minf(smoothstep(0.0, Soften.RISE, strike.age), 1.0 - smoothstep(Soften.RISE, Soften.RISE + Soften.FALL, strike.age))


## The brightest flash of now, for the air to glow with: the way to it in metres, and how bright. Draws the bolt as well.
func _lightning(s: Dictionary) -> Vector4:
	var best := Vector4.ZERO
	for strike: Dictionary in s.get("strikes", []):
		var light := strike_light(strike)
		if light * FLASH > best.w:
			var at: Vector3 = strike.at
			best = Vector4(at.x, at.y, at.z, light * FLASH)
		if strike.bolt and light > 0.01:
			_bolt.show_strike(strike, light, -(s.planet_center as Vector3).normalized(), s.storm_at, s.storm_top)
	return best


func _dress_storm(look: Dictionary, far_lights: Array[ShaderMaterial]) -> void:
	for m: ShaderMaterial in [_sky, _haze, _bolt.paint] + far_lights:
		m.set_shader_parameter("atmo_storm_noise", preload("storm_noise.png"))
		m.set_shader_parameter("atmo_storm_gain", look.gain)
		m.set_shader_parameter("atmo_storm_albedo", look.look)
		m.set_shader_parameter("atmo_storm_gloom", look.gloom)


func _dress(planet: int) -> void:
	_dressed = planet
	var look: Dictionary = LOOKS[planet]
	for key: String in ["layered", "banding", "sand", "sand_red", "rock_mid", "rock_dark", "rock_pale", "salt"]:
		_soil.set_shader_parameter(key, look[key])
	_soil.set_shader_parameter("loose_close", CLOSE_UP[planet])
	_stone_skin.set_shader_parameter("stone", look.stone)
	_stone_skin.set_shader_parameter("dust", look.get("stone_dust", look.sand))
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


## A broken stone: what is left of a ball when flat pieces have been struck off it. `fine` is how closely it is
## seen, 2 to 0. stone.gdshader turns, stretches and sinks each one another way, so that no two are alike.
func _stone(fine: int) -> Mesh:
	var rng := RandomNumberGenerator.new()
	rng.seed = 11
	var cuts: Array[Plane] = []
	# Few, and at very different distances: many alike would only make a ball.
	for i in [8, 12, 12][fine]:
		var y: float = 1.0 - (i + 0.5) / [4.0, 6.0, 6.0][fine]
		var out := Vector3(cos(i * 2.399963) * sqrt(1.0 - y * y), y, sin(i * 2.399963) * sqrt(1.0 - y * y))
		cuts.append(Plane((out + Vector3(rng.randfn(), rng.randfn(), rng.randfn()) * 0.22).normalized(), rng.randf_range(0.56, 0.92)))
	# Worn corners, for the ones looked at closely.
	for i in 14 if fine == 2 else 0:
		var y := 1.0 - (i + 0.5) / 7.0
		cuts.append(Plane(Vector3(cos(i * 2.399963 + 1.0) * sqrt(1.0 - y * y), y, sin(i * 2.399963 + 1.0) * sqrt(1.0 - y * y)), 0.97))
	# No taller than STONE_TOP in crates/tl-world, which is as high as people may walk through them.
	var tall := 0.0
	for p in Geometry3D.compute_convex_mesh_points(cuts):
		tall = maxf(tall, p.y)
	for i in cuts.size():
		cuts[i].d *= minf(1.0, 0.96 / tall)
	var corners := Geometry3D.compute_convex_mesh_points(cuts)
	var st := SurfaceTool.new()
	st.begin(Mesh.PRIMITIVE_TRIANGLES)
	# Tells these from the big boulders, which are solid and must keep their shape.
	# Green are those whose edges the shader wears down, for which it needs to know their faces.
	st.set_color(Color.GREEN if fine == 2 else Color.BLACK)
	if fine == 2:
		_stone_skin.set_shader_parameter("cuts", PackedVector4Array(cuts.map(func(c: Plane) -> Vector4: return Vector4(c.normal.x, c.normal.y, c.normal.z, c.d))))
	for cut in cuts:
		var face := Array(corners).filter(func(p: Vector3) -> bool: return absf(cut.distance_to(p)) < 0.001)
		if face.size() < 3:
			continue
		var middle: Vector3 = face.reduce(func(a: Vector3, p: Vector3) -> Vector3: return a + p, Vector3.ZERO) / face.size()
		var side: Vector3 = (face[0] - middle).normalized()
		var over := cut.normal.cross(side)
		var turn := func(p: Vector3) -> float: return atan2((p - middle).dot(over), (p - middle).dot(side))
		# Godot wants clockwise.
		face.sort_custom(func(p: Vector3, q: Vector3) -> bool: return turn.call(p) > turn.call(q))
		for i in range(2, face.size()):
			for p: Vector3 in [face[0], face[i - 1], face[i]]:
				st.set_normal((cut.normal * 0.82 + p.normalized() * 0.18).normalized())
				st.add_vertex(p)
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
