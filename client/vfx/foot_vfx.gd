class_name FootVfx
extends Node3D
## Dust from footsteps, and breath on a helmet visor. Add one to the world for each walker near the
## camera and call step() when a foot lands.

const POOL := 8

var _puffs: Array[GPUParticles3D] = []
var _left: Array[float] = []
var _next := 0
var _fog: ColorRect
var _clock := 0.0


func _init() -> void:
	for i in POOL:
		var p := ParticleProcessMaterial.new()
		p.direction = Vector3.UP
		p.spread = 82.0
		p.initial_velocity_min = 0.25
		p.initial_velocity_max = 0.8
		p.damping_min = 0.9
		p.damping_max = 1.5
		p.gravity = Vector3(0, -0.12, 0)
		p.emission_shape = ParticleProcessMaterial.EMISSION_SHAPE_BOX
		p.emission_box_extents = Vector3(0.06, 0.01, 0.13)
		p.angle_max = 360.0
		p.anim_offset_max = 1.0
		p.scale_min = 0.13
		p.scale_max = 0.30
		p.scale_curve = PlaceVfx._grow(0.3)
		var g := VfxKit.particles(12, 1.1, p, PlaceVfx._puff(Color.WHITE, 0.2, 0.12, 0.05), VfxKit.quad(), AABB(Vector3(-2, -1, -2), Vector3(4, 3, 4)))
		g.one_shot = true
		g.explosiveness = 0.95
		g.emitting = false
		g.visible = false
		g.top_level = true
		add_child(g)
		_puffs.append(g)
		_left.append(0.0)


## A foot lands at a world position. strength 0-1: about 0.4 for a walk, 1 for a landing.
## `up` is away from the ground, which on a moon can be any way.
func step(at: Vector3, colour := Color(0.659, 0.443, 0.310), strength := 0.4, up := Vector3.UP) -> void:
	if not strength > 0.02 or not is_inside_tree() or not at.is_finite():
		return
	if not up.is_finite() or up.length_squared() < 0.01:
		up = Vector3.UP
	var g := _puffs[_next]
	_left[_next] = g.lifetime * 1.2
	_next = (_next + 1) % POOL
	g.global_transform = Transform3D(ShipVfx._level(up.normalized()), at + up * 0.02)
	var m := g.material_override as ShaderMaterial
	m.set_shader_parameter("colour", colour.lightened(0.2))
	m.set_shader_parameter("density", 0.15 + 0.50 * clampf(strength, 0, 1))
	g.amount_ratio = clampf(0.4 + strength * 0.6, 0.1, 1.0)
	g.visible = true
	g.restart()


func shift_origin(offset: Vector3) -> void:
	for g in _puffs:
		g.global_position += offset


## The world is drawn from another place altogether.
func forget_puffs() -> void:
	for i in POOL:
		_left[i] = 0.0
		_puffs[i].visible = false


## The player has left. Nobody calls breathe() any more.
func forget() -> void:
	forget_puffs()
	if _fog:
		_fog.visible = false


func _process(delta: float) -> void:
	for i in POOL:
		if _left[i] > 0.0:
			_left[i] -= delta
			if _left[i] <= 0.0:
				_puffs[i].visible = false


## Call every frame for the player's own visor. Under the interface, and gone when there is no helmet.
func breathe(dt: float, on: bool, effort: float, cold: float) -> void:
	if on and _fog == null:
		var layer := CanvasLayer.new()
		_fog = ColorRect.new()
		_fog.material = breath_material()
		_fog.mouse_filter = Control.MOUSE_FILTER_IGNORE
		_fog.set_anchors_preset(Control.PRESET_FULL_RECT)
		layer.add_child(_fog)
		add_child(layer)
	if _fog == null:
		return
	# The clock runs at the pace of the breathing, so that a change of effort does not skip a breath.
	_clock = fposmod(_clock + dt * lerpf(1.0, 4.2 / 1.7, clampf(effort, 0.0, 1.0)), 4.2)
	var level := breath_level(_clock, 0.0, cold) if on else 0.0
	_fog.visible = level > 0.01
	_fog.material.set_shader_parameter("fog", level)


## Material for a full-screen ColorRect. Drive "fog" 0-1 with breath_level().
static func breath_material() -> ShaderMaterial:
	return VfxKit.material("breath_fog", {"noise2": VfxKit.noise2(), "fog": 0.0})


## Fog on the visor for a breathing clock in seconds. effort 0-1 breathes faster; cold 0-1 fogs more.
static func breath_level(time: float, effort := 0.0, cold := 0.5) -> float:
	var ph := fposmod(time / lerpf(4.2, 1.7, clampf(effort, 0, 1)), 1.0)
	var out := smoothstep(0.0, 0.22, ph) * (1.0 - smoothstep(0.30, 0.95, ph))
	return clampf(out * lerpf(0.15, 0.75, clampf(cold, 0, 1)), 0, 1)
