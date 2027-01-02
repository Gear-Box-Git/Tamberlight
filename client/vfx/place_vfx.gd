class_name PlaceVfx
## Ready-made effects for the city and the hangar. Each call returns a new Node3D, already running.
## Place it in the world: the particles live in its own axes, so moving the node moves the effect.

## Particles by effects quality, 0 to 3. Each is thicker when there are fewer, so that all hide the same.
const COUNT := [0.5, 0.75, 1.0, 1.4]


## White steam from a vent or pipe, about 3 m tall. Rises along the node's +Y.
static func steam_vent() -> Node3D:
	var p := _process(Vector3(0, 1, 0), 7.0, 1.6, 2.6)
	p.gravity = Vector3(0.35, 0.5, 0.0)
	p.damping_min = 0.7
	p.damping_max = 1.1
	p.scale_min = 0.45
	p.scale_max = 0.85
	p.scale_curve = _grow(0.28)
	return _wrap("SteamVent", VfxKit.particles(56, 3.0, p, _puff(Color(0.80, 0.82, 0.84), 0.34, 0.15, 0.03), VfxKit.quad(), AABB(Vector3(-3, -1, -3), Vector3(7, 9, 6))))


## Thin dark smoke from something broken, about 8 m tall, leaning with the wind along the node's +X.
static func dark_smoke() -> Node3D:
	var p := _process(Vector3(0.1, 1, 0), 10.0, 1.2, 2.0)
	p.gravity = Vector3(0.4, 0.25, 0.0)
	p.damping_min = 0.2
	p.damping_max = 0.4
	p.scale_min = 0.7
	p.scale_max = 1.4
	p.scale_curve = _grow(0.25)
	return _wrap("DarkSmoke", VfxKit.particles(30, 4.5, p, _puff(Color(0.07, 0.065, 0.06), 0.5, 0.4, 0.05), VfxKit.quad(), AABB(Vector3(-3, -1, -3), Vector3(12, 14, 6))))


## Slow low dust hanging over a street or yard. size is the area in metres.
static func street_dust(size := Vector3(12, 1.5, 30)) -> Node3D:
	var p := _process(Vector3(1, 0.05, 0), 40.0, 0.15, 0.55)
	p.emission_shape = ParticleProcessMaterial.EMISSION_SHAPE_BOX
	p.emission_box_extents = size * 0.5
	p.gravity = Vector3.ZERO
	p.scale_min = 1.4
	p.scale_max = 3.0
	p.scale_curve = _grow(0.6)
	var n := clampi(int(size.x * size.z * 0.14), 14, 110)
	var g := VfxKit.particles(n, 9.0, p, _puff(Color(0.70, 0.58, 0.47), 0.10, 1.4, 0.3), VfxKit.quad(), AABB(-size * 0.5, size).grow(7.0))
	g.position.y = size.y * 0.5
	g.preprocess = 9.0
	return _wrap("StreetDust", g)


## Wind-driven dust crossing an open place along the node's +X, with thin sheets near the ground.
static func blowing_dust(size := Vector3(40, 4, 30)) -> Node3D:
	var p := _process(Vector3(1, 0.04, 0), 6.0, 5.0, 9.0)
	p.emission_shape = ParticleProcessMaterial.EMISSION_SHAPE_BOX
	p.emission_box_extents = size * 0.5
	p.gravity = Vector3.ZERO
	p.turbulence_enabled = true
	p.turbulence_noise_strength = 0.6
	p.turbulence_noise_scale = 6.0
	p.turbulence_influence_min = 0.03
	p.turbulence_influence_max = 0.08
	p.scale_min = 1.4
	p.scale_max = 3.4
	p.scale_curve = _grow(0.4)
	var n := clampi(int(size.x * size.z * 0.10), 20, 160)
	var g := VfxKit.particles(n, 4.0, p, _puff(Color(0.70, 0.56, 0.44), 0.36, 1.6, 0.3), VfxKit.quad(), AABB(-size * 0.5, size).grow(12.0).merge(AABB(-size * 0.5, size + Vector3(38, 0, 0))))
	g.position.y = size.y * 0.35
	g.preprocess = 4.0
	return _wrap("BlowingDust", g)


## Sparks and a small arc light from welding or cutting. Sparks fall with gravity;
## pass Vector3.ZERO where there is none and they fly straight.
static func welding_sparks(gravity := Vector3(0, -9.8, 0)) -> Node3D:
	var p := _process(Vector3(0.25, 0.8, 0.35), 55.0, 1.5, 5.5)
	p.gravity = gravity
	p.particle_flag_align_y = true
	p.damping_min = 0.2
	p.damping_max = 0.8
	p.scale_min = 0.05
	p.scale_max = 0.16
	var g := VfxKit.particles(90, 0.75, p, VfxKit.material("streak", {"width": 0.006, "hot_kelvin": 2000.0, "gain": 2.2, "use_custom_w": 0.0}),
			VfxKit.quad(Vector2(1, 1)), AABB(Vector3(-5, -6, -5), Vector3(10, 10, 10)))
	g.randomness = 0.6
	g.explosiveness = 0.15
	var root := _wrap("WeldingSparks", g)
	var arc := ArcLight.new()
	arc.light_color = Color(0.80, 0.88, 1.0)
	arc.omni_range = 7.0
	arc.shadow_enabled = false
	arc.position = Vector3(0, 0.08, 0.08)
	root.add_child(arc)
	var tip := SphereMesh.new()
	tip.radius = 0.018
	tip.height = 0.036
	tip.radial_segments = 8
	tip.rings = 4
	var m := StandardMaterial3D.new()
	m.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	m.albedo_color = Color(5, 5.4, 6)
	var dot := VfxKit.volume(tip, m)
	root.add_child(dot)
	arc.tip = dot
	arc.paint = m
	return root



## Starts or stops new particles. Those in the air live out their time.
static func run(effect: Node3D, on: bool) -> void:
	var g: GPUParticles3D = effect.get_child(0)
	if g.emitting != on:
		g.emitting = on


static func set_quality(effect: Node3D, level: int) -> void:
	var g: GPUParticles3D = effect.get_child(0)
	if not g.has_meta("amount"):
		g.set_meta("amount", g.amount)
	var share: float = COUNT[clampi(level, 0, 3)]
	g.amount = maxi(int(g.get_meta("amount") * share), 1)
	var m := g.material_override as ShaderMaterial
	var density: Variant = m.get_shader_parameter("density")
	if density != null:
		if not g.has_meta("density"):
			g.set_meta("density", density)
		m.set_shader_parameter("density", 1.0 - pow(1.0 - float(g.get_meta("density")), 1.0 / share))


class ArcLight extends OmniLight3D:
	## Uneven flicker, with short gaps while the welder moves.
	var tip: Node3D
	var paint: StandardMaterial3D ## the tip's
	var _t := randf() * 50.0
	var _soft := 0.0

	func _process(delta: float) -> void:
		_t += delta
		var on := sin(_t * 1.3) + sin(_t * 0.57 + 1.0) > -0.9
		light_energy = (1.3 + 0.9 * sin(_t * 71.0) * sin(_t * 43.0)) if on else 0.0
		var shown := on
		var bright := 1.0
		if Soften.on():
			# No flicker: a dim glow that comes and goes with the welding.
			_soft = move_toward(_soft, 1.0 if on else 0.0, delta / Soften.FALL)
			light_energy = 0.6 * _soft
			shown = _soft > 0.0
			bright = Soften.DIM * _soft
		if paint:
			paint.albedo_color = Color(5.0 * bright, 5.4 * bright, 6.0 * bright)
		if tip:
			tip.visible = shown


static func _process(dir: Vector3, spread: float, v0: float, v1: float) -> ParticleProcessMaterial:
	var p := ParticleProcessMaterial.new()
	p.direction = dir
	p.spread = spread
	p.initial_velocity_min = v0
	p.initial_velocity_max = v1
	p.angle_min = 0.0
	p.angle_max = 360.0
	p.anim_offset_min = 0.0
	p.anim_offset_max = 1.0
	return p


static func _puff(c: Color, density: float, soft: float, fade_in: float) -> ShaderMaterial:
	return VfxKit.material("puff", {"noise2": VfxKit.noise2(), "colour": c, "density": density, "soft": soft, "fade_in": fade_in})


static func _grow(from: float) -> CurveTexture:
	var c := Curve.new()
	c.add_point(Vector2(0, from), 0, 1.6)
	c.add_point(Vector2(1, 1), 0.3, 0)
	var t := CurveTexture.new()
	t.curve = c
	return t


static func _wrap(title: String, p: GPUParticles3D) -> Node3D:
	var root := Node3D.new()
	root.name = title
	root.add_child(p)
	return root
