class_name BurstVfx
extends Node3D
## Short one-off effects from a few emitters used in turn: sparks and dust where metal strikes something, dust
## under what is set down, and the breath of air that leaves a door opened on vacuum.

const POOL := 3

enum Kind { SPARKS, DUST, AIR }

## Of the way to the camera, per metre, for what starts next. See VfxRoot.haze_between().
var haze := 0.0
var _all: Array[Array] = [[], [], []]
var _left: Dictionary[GPUParticles3D, float] = {}
## For those that go along with a moving ship: what gives its drawn position, and that position a frame ago.
var _riding: Dictionary[GPUParticles3D, Array] = {}
var _next: Array[int] = [0, 0, 0]


func _init() -> void:
	for i in POOL:
		_add(Kind.SPARKS, _sparks())
		_add(Kind.DUST, _dust())
		_add(Kind.AIR, _air())


## Metal on something hard. `gravity` is zero in free fall, where sparks fly straight. `ride` gives the drawn
## position of the ship they come from, or they would be left behind by one under way.
func sparks(at: Vector3, away: Vector3, strength: float, gravity: Vector3, ride := Callable()) -> void:
	var p := _start(Kind.SPARKS, at, away, strength, ride)
	if p:
		(p.process_material as ParticleProcessMaterial).gravity = p.global_basis.inverse() * gravity
		(p.material_override as ShaderMaterial).set_shader_parameter("gain", 4.0 * (Soften.DIM if Soften.on() else 1.0))


## A low ring of dust, `size` metres across. Needs air to hang in.
func dust(at: Vector3, up: Vector3, size: float, strength: float, colour: Color) -> void:
	var p := _start(Kind.DUST, at, up, strength)
	if p:
		p.global_basis = p.global_basis.scaled(Vector3.ONE * maxf(size, 0.1))
		var m := p.material_override as ShaderMaterial
		m.set_shader_parameter("colour", colour.lightened(0.15))
		m.set_shader_parameter("density", 0.20 + 0.30 * clampf(strength, 0.0, 1.0))
		m.set_shader_parameter("soft", 0.35 * size)


## White breath of a room's air rushing out. It spreads and is gone within two seconds.
func air(at: Vector3, away: Vector3, size: float, ride := Callable()) -> void:
	var p := _start(Kind.AIR, at, away, 1.0, ride)
	if p:
		p.global_basis = p.global_basis.scaled(Vector3.ONE * size)


func materials() -> Array[ShaderMaterial]:
	var out: Array[ShaderMaterial] = []
	for p in _left:
		out.append(p.material_override)
	return out


func shift_origin(offset: Vector3) -> void:
	for p in _left:
		p.global_position += offset
	for r: Array in _riding.values():
		r[1] += offset


func forget() -> void:
	_riding.clear()
	for p in _left:
		_left[p] = 0.0
		p.visible = false


func _process(delta: float) -> void:
	for p in _left:
		if _left[p] > 0.0:
			_left[p] -= delta
			if _left[p] <= 0.0:
				p.visible = false
				_riding.erase(p)
	for p in _riding:
		var now: Vector3 = _riding[p][0].call()
		# A crossing or another frame takes the ship away from its sparks.
		if now.distance_to(_riding[p][1]) < 1000.0:
			p.global_position += now - _riding[p][1]
		_riding[p][1] = now


func _start(kind: Kind, at: Vector3, away: Vector3, strength: float, ride := Callable()) -> GPUParticles3D:
	if not is_inside_tree() or strength <= 0.02 or not at.is_finite() or not away.is_finite() or away.length_squared() < 0.0001:
		return null
	var p: GPUParticles3D = _all[kind][_next[kind]]
	_next[kind] = (_next[kind] + 1) % POOL
	_left[p] = p.lifetime * 1.2
	_riding.erase(p)
	if ride.is_valid():
		_riding[p] = [ride, ride.call()]
	p.global_transform = Transform3D(ShipVfx._level(away.normalized()), at)
	(p.material_override as ShaderMaterial).set_shader_parameter("haze", haze)
	p.amount_ratio = clampf(strength, 0.15, 1.0)
	p.visible = true
	p.restart()
	return p


func _add(kind: Kind, p: GPUParticles3D) -> void:
	p.one_shot = true
	p.emitting = false
	p.visible = false
	p.top_level = true
	add_child(p)
	_all[kind].append(p)
	_left[p] = 0.0


static func _sparks() -> GPUParticles3D:
	var m := PlaceVfx._process(Vector3.UP, 75.0, 2.0, 11.0)
	m.particle_flag_align_y = true
	m.damping_min = 1.0
	m.damping_max = 3.0
	m.scale_min = 0.2
	m.scale_max = 0.8
	m.emission_shape = ParticleProcessMaterial.EMISSION_SHAPE_SPHERE
	m.emission_sphere_radius = 0.6
	var p := VfxKit.particles(130, 1.0, m, VfxKit.material("streak", {"width": 0.028, "hot_kelvin": 2200.0, "gain": 4.0, "use_custom_w": 0.0}),
			VfxKit.quad(Vector2(1, 1)), AABB(Vector3(-9, -9, -9), Vector3(18, 18, 18)))
	p.explosiveness = 0.85
	p.randomness = 0.5
	return p


## Sizes are for a puff one metre across and grow with the node.
static func _dust() -> GPUParticles3D:
	var m := PlaceVfx._process(Vector3.UP, 85.0, 0.5, 1.4)
	m.flatness = 0.0
	m.gravity = Vector3(0, 0.05, 0)
	m.damping_min = 0.8
	m.damping_max = 1.4
	m.emission_shape = ParticleProcessMaterial.EMISSION_SHAPE_RING
	m.emission_ring_axis = Vector3.UP
	m.emission_ring_radius = 0.5
	m.emission_ring_inner_radius = 0.3
	m.emission_ring_height = 0.02
	m.scale_min = 0.25
	m.scale_max = 0.5
	m.scale_curve = PlaceVfx._grow(0.3)
	var p := VfxKit.particles(26, 2.0, m, PlaceVfx._puff(Color.WHITE, 0.2, 0.35, 0.08), VfxKit.quad(), AABB(Vector3(-4, -1, -4), Vector3(8, 4, 8)))
	p.explosiveness = 0.9
	return p


static func _air() -> GPUParticles3D:
	var m := PlaceVfx._process(Vector3.UP, 28.0, 2.5, 6.0)
	m.gravity = Vector3.ZERO
	m.emission_shape = ParticleProcessMaterial.EMISSION_SHAPE_BOX
	m.emission_box_extents = Vector3(0.35, 0.02, 0.4)
	m.scale_min = 0.5
	m.scale_max = 1.1
	m.scale_curve = PlaceVfx._grow(0.3)
	var p := VfxKit.particles(34, 1.7, m, PlaceVfx._puff(Color(0.86, 0.88, 0.90), 0.26, 0.3, 0.05), VfxKit.quad(), AABB(Vector3(-6, -2, -6), Vector3(12, 14, 12)))
	p.explosiveness = 0.55
	return p
