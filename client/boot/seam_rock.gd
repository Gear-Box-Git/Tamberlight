class_name SeamRock
extends Node3D
## A seam of ore in a rock face: a lump with crystals in it that glows as it heats. -Z points out of
## the rock. Shows `SeamState` of tl-core; it decides nothing. What its ore looks like and asks for is `lode`.

const STONE := Color(1.0, 0.62, 0.42)
const CRYSTAL := Color(0.86, 0.71, 0.45)
const SPENT := Color(0.24, 0.2, 0.18)
const SIZE := Vector3(0.75, 0.6, 0.24)
## The rock that a seam in the open is in, half buried, and how far its middle is behind the face.
const MOUND := Vector3(1.15, 0.9, 1.0)
const MOUND_BACK := 0.78
## The usual ore, as `Game.seam` gives it: see crates/tl-client/src/seam.rs.
const USUAL := {"name": "rock", "asks": "warm it with the cutter first", "low": 0.65, "high": 0.9, "enough": 0.72, "bursts": 1.0, "sweet": 0.75, "scorches": 0.95, "cools": 0.03, "crack_s": 1.5, "drill_warms": 0.0}
## Word of a seam comes five times a second, so work on it is taken to go on this long after the last, seconds.
const STILL := 0.45
## Word of a worked seam comes every 0.13 s. The heat is taken to go on as it did for this long after, seconds.
const AHEAD := 0.3
## How far the lump shakes under the drill, metres. Nothing of the view moves.
const TREMBLE := 0.004
## Between two puffs of drill dust. Ships and crates want theirs from the same few.
const PUFF_MS := 600

var state := {"heat": 0.0, "tested": null, "drilled": 0.0, "ready": false, "gone": false, "back_s": 0, "left": 0, "scorched": false, "held": false, "hands": 0}
var lode := USUAL
var _told := 0 # when, in ms
var _stone := VfxKit.material("seam_rock", {"stone": preload("res://assets/places/tex/rock_a.jpg"), "noise": VfxKit.noise2()})
var _crystal := StandardMaterial3D.new()
var _lump: MeshInstance3D
var _spikes: MeshInstance3D
var _glow: OmniLight3D
var _sparks: Node3D
var _warming := 0.0
var _next_puff := 0
## Heat gained a second when it was last told, and the heat as drawn.
var _slope := 0.0
var _heat := 0.0
var _drilling := 0.0
## How far the cracks have spread, 0 to 1. They stay until the rock gives way.
var _cracks := 0.0
var _chips: CPUParticles3D
var _shards: CPUParticles3D


static func create(number: int, ore := {}) -> SeamRock:
	var it := SeamRock.new()
	it.lode = USUAL.merged(ore, true)
	it._build(number)
	return it


## What the glow of hot rock looks like, from dull red to pale yellow.
static func heat_colour(heat: float) -> Color:
	return Color(0.8, 0.09, 0.02).lerp(Color(1.0, 0.62, 0.2), clampf((heat - 0.2) / 0.7, 0.0, 1.0))


func show_state(to: Dictionary) -> void:
	if is_inside_tree():
		_show_work(to)
	var since := (Time.get_ticks_msec() - _told) / 1000.0
	_slope = clampf((to["heat"] - state["heat"]) / since, -0.3, 0.5) if since > 0.03 and since < 0.5 else 0.0
	if to["drilled"] > state["drilled"] or to["drilled"] > 0.0 and to.get("hands", 0) > 0:
		_drilling = STILL
	elif to["drilled"] == 0.0:
		_drilling = 0.0
	state = to
	_told = Time.get_ticks_msec()
	var gone: bool = state["gone"]
	if gone:
		_cracks = 0.0
	set_process(is_inside_tree())
	_spikes.visible = not gone
	# Worked out: only a dark hollow is left where the lump was.
	_lump.scale = Vector3(1.0, 1.0, 0.25) if gone else Vector3.ONE
	_stone.set_shader_parameter("tint", SPENT if gone else _colour("stone", STONE))
	_stone.set_shader_parameter("scorch", 1.0 if state.get("scorched", false) else 0.0)
	# At once when it is told of first, and after a break.
	if absf(_heat - state["heat"]) > 0.2:
		_heat = state["heat"]
	_paint(_heat)


## How hot it is now, between two tellings.
func heat_now() -> float:
	var since := (Time.get_ticks_msec() - _told) / 1000.0
	return clampf(state["heat"] + _slope * minf(since, AHEAD), 0.0, lode["bursts"]) if state.get("hands", 0) > 0 else float(state["heat"])


## Somebody has the drill in it at this moment.
func drilling() -> bool:
	return _drilling > 0.0


func _paint(heat: float) -> void:
	_stone.set_shader_parameter("cracks", _cracks)
	var glow := smoothstep(0.1, 1.0, heat)
	_stone.set_shader_parameter("glow", heat_colour(heat))
	_stone.set_shader_parameter("heat", heat)
	_crystal.emission = heat_colour(heat)
	_crystal.emission_energy_multiplier = glow * 0.5
	_glow.visible = glow > 0.02
	_glow.light_color = heat_colour(heat)
	_glow.light_energy = glow


## Whole minutes until a worked out seam can be dug again, and never less than one.
func minutes_left() -> int:
	return maxi(1, ceili((state.get("back_s", 0) - (Time.get_ticks_msec() - _told) / 1000.0) / 60.0))


## Sparks where the cutter burns, dust from the drill, and a cloud of it when the rock gives way.
func _show_work(to: Dictionary) -> void:
	var up := global_basis.y.normalized()
	var face := to_global(Vector3(0, 0, -SIZE.z))
	var bursts := VfxRoot.current.bursts if VfxRoot.current else null
	var dust := VfxRoot.current.ground_colour() if VfxRoot.current else CRYSTAL
	if to["drilled"] > state["drilled"] and bursts and Time.get_ticks_msec() > _next_puff:
		_next_puff = Time.get_ticks_msec() + PUFF_MS
		bursts.dust(face, up, 0.9, 1.0, dust)
	elif to["heat"] > state["heat"]:
		_warming = STILL
		if _sparks == null:
			_sparks = PlaceVfx.welding_sparks()
			_sparks.position.z = -SIZE.z
			_sparks.rotation.y = PI # they fly out of the rock
			add_child(_sparks)
		if VfxRoot.current:
			PlaceVfx.set_quality(_sparks, VfxRoot.current.quality)
		_light(true)


## It gives way: a cloud of dust, and pieces of ore and stone fly out of it. `how` is `Broke` of tl-core.
func break_open(how: String) -> void:
	_warming = 0.0
	_drilling = 0.0
	_cracks = 0.0
	if VfxRoot.current:
		VfxRoot.current.bursts.dust(to_global(Vector3(0, 0, -SIZE.z)), global_basis.y.normalized(), 1.6, 1.0, VfxRoot.current.ground_colour())
	if _shards == null:
		_shards = _bits(26, 0.075, 1.6, 2.2)
		_shards.one_shot = true
		_shards.explosiveness = 0.95
	_shards.color = SPENT if how == "Shattered" else _colour("crystal", CRYSTAL)
	_shards.restart()


## Small pieces that fly off the face and fall, slowly enough for a moon.
func _bits(count: int, size: float, seconds: float, fast: float) -> CPUParticles3D:
	var bit := PrismMesh.new()
	bit.size = Vector3(size, size * 1.4, size * 0.8)
	var paint := StandardMaterial3D.new()
	paint.vertex_color_use_as_albedo = true
	paint.roughness = 0.6
	bit.material = paint
	var it := CPUParticles3D.new()
	it.mesh = bit
	it.emitting = false
	it.local_coords = true
	it.amount = count
	it.lifetime = seconds
	it.direction = Vector3(0, 0.25, -1)
	it.spread = 48.0
	it.initial_velocity_min = fast * 0.35
	it.initial_velocity_max = fast
	it.angular_velocity_min = -500.0
	it.angular_velocity_max = 500.0
	it.angle_max = 360.0
	it.particle_flag_rotate_y = true
	it.scale_amount_min = 0.25
	it.gravity = Vector3(0, -3.0, 0)
	it.emission_shape = CPUParticles3D.EMISSION_SHAPE_SPHERE
	it.emission_sphere_radius = 0.16
	it.position.z = -SIZE.z
	var fade := Curve.new()
	fade.add_point(Vector2(0, 1))
	fade.add_point(Vector2(0.75, 1))
	fade.add_point(Vector2(1, 0))
	it.scale_amount_curve = fade
	add_child(it)
	return it


func _process(delta: float) -> void:
	_drilling -= delta
	_heat = lerpf(_heat, heat_now(), 1.0 - exp(-delta * 14.0))
	# The cracks run on ahead of the drill, which is told in tenths.
	_cracks = move_toward(_cracks, maxf(_cracks, state["drilled"]) if state["tested"] != null else 0.0, delta * 0.9)
	_paint(_heat)
	if drilling() and _chips == null:
		_chips = _bits(18, 0.022, 0.7, 2.6)
	if _chips != null:
		_chips.color = _colour("stone", STONE) * Color(0.5, 0.5, 0.5)
		_chips.emitting = drilling()
	var shake := TREMBLE if drilling() else 0.0
	for part: Node3D in [_lump, _spikes]:
		part.position = Vector3(randf_range(-1, 1), randf_range(-1, 1), randf_range(-1, 1)) * shake
	_work_sparks(delta)
	# Nothing moves on a rock that nobody works, so it costs nothing.
	if _sparks == null and not drilling() and absf(_heat - state["heat"]) < 0.002 and state.get("hands", 0) == 0:
		set_process(false)


func _work_sparks(delta: float) -> void:
	_warming -= delta
	if _sparks == null or _warming > 0.0:
		return
	_light(false)
	if _warming < -1.0: # the last of them have gone out
		_sparks.queue_free()
		_sparks = null


func _colour(part: String, usual: Color) -> Color:
	var c: Array = lode.get(part, [])
	return usual if c.is_empty() else Color(c[0], c[1], c[2])


func _light(on: bool) -> void:
	PlaceVfx.run(_sparks, on)
	for part: Node3D in _sparks.get_children().slice(1): # the arc and its bright tip
		part.visible = on


func _build(number: int) -> void:
	var rng := RandomNumberGenerator.new()
	rng.seed = number
	_crystal.albedo_color = _colour("crystal", CRYSTAL)
	_crystal.roughness = 0.25
	_crystal.emission_enabled = true
	_lump = _part(_lump_mesh(number, SIZE), _stone)
	if lode.get("rock", false):
		# Plain stone of its own, which does not glow with the seam.
		var bare: ShaderMaterial = _stone.duplicate()
		bare.set_shader_parameter("tint", _colour("stone", STONE).lerp(Color(0.8, 0.8, 0.8), 0.25))
		var mound := _part(_lump_mesh(number + 1, MOUND), bare)
		mound.position = Vector3(0, 0, MOUND_BACK)
	var spikes := SurfaceTool.new()
	spikes.begin(Mesh.PRIMITIVE_TRIANGLES)
	for i in 14:
		var around := rng.randf_range(0.0, TAU)
		var out := sqrt(rng.randf()) * 0.8
		var at := Vector3(cos(around) * out * SIZE.x, sin(around) * out * SIZE.y, -SIZE.z * sqrt(1.0 - out * out) + 0.06)
		var way := (at * Vector3(1.2, 1.2, 1.0) + Vector3(0, 0, -0.25)).normalized()
		_spike(spikes, at, way, rng.randf_range(0.16, 0.36), rng.randf_range(0.035, 0.075))
	spikes.generate_normals()
	_spikes = _part(spikes.commit(), _crystal)
	_glow = OmniLight3D.new()
	_glow.position.z = -0.6
	_glow.omni_range = 4.0
	add_child(_glow)
	show_state(state)


func _part(mesh: Mesh, paint: Material) -> MeshInstance3D:
	var it := MeshInstance3D.new()
	it.mesh = mesh
	it.material_override = paint
	add_child(it)
	return it


## A ball squashed against the wall and knocked about.
func _lump_mesh(number: int, size: Vector3) -> ArrayMesh:
	var ball := SphereMesh.new()
	ball.radius = 1.0
	ball.height = 2.0
	ball.radial_segments = 32
	ball.rings = 18
	var bumps := FastNoiseLite.new()
	bumps.seed = number
	bumps.frequency = 0.9
	var st := SurfaceTool.new()
	st.begin(Mesh.PRIMITIVE_TRIANGLES)
	for v: Vector3 in ball.get_faces():
		st.add_vertex(v * size * (1.0 + 0.5 * bumps.get_noise_3dv(v)))
	st.index()
	st.generate_normals()
	return st.commit()


## A six-sided crystal with a blunt point.
static func _spike(st: SurfaceTool, at: Vector3, way: Vector3, length: float, wide: float) -> void:
	var side := way.cross(Vector3.UP if absf(way.y) < 0.9 else Vector3.RIGHT).normalized()
	var up := side.cross(way)
	st.set_smooth_group(-1)
	for i in 6:
		var a := (side * cos(i * TAU / 6) + up * sin(i * TAU / 6)) * wide
		var b := (side * cos((i + 1) * TAU / 6) + up * sin((i + 1) * TAU / 6)) * wide
		var neck := at + way * length * 0.7
		for v: Vector3 in [at + a, neck + b, neck + a, at + a, at + b, neck + b, neck + a, neck + b, at + way * length]:
			st.add_vertex(v)
