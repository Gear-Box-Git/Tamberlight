class_name CombatSparks
extends Node3D
## Everything small, bright and brief in a ship fight, and smoke, drawn in three calls however many there are.
## Each one is written once, when it starts. The shaders move it, fade it and hide it when its time is up.
## Positions are drawn-world ones, so call `shift` when the game moves its origin.

const MOST := 1536
const YELLOW := Color(4.5, 3.4, 1.5)
const WHITE := Color(5, 4.8, 4.2)
const ORANGE := Color(4.0, 1.5, 0.35)
const SHIELD := Color(0.7, 1.9, 2.4)
const STUN := Color(1.6, 2.2, 4.5)
## Softened, a flash swells and fades over this long, and another starting in its place within half of it is
## left out: the two halves add up to a steady glow.
const SOFT_LIFE := 0.72

var _dash: Batch
var _flash: Batch
var _smoke: Batch
## Softened flashes that are still young: [at, velocity, size, age, whether it is a beam].
var _young: Array[Array] = []


func _ready() -> void:
	_dash = _batch("dash", MOST)
	_flash = _batch("flash", MOST)
	_smoke = _batch("smoke", MOST / 4)


func _batch(shader: String, most: int) -> Batch:
	var mesh := QuadMesh.new()
	mesh.size = Vector2(2, 1) if shader == "dash" else Vector2(2, 2)
	var paint := ShaderMaterial.new()
	paint.shader = load("res://combat/shaders/%s.gdshader" % shader)
	mesh.material = paint
	var m := MultiMesh.new()
	m.transform_format = MultiMesh.TRANSFORM_3D
	m.use_colors = true
	m.mesh = mesh
	m.instance_count = most
	m.visible_instance_count = 0
	var at := Batch.new()
	at.multimesh = m
	at.layers = VfxKit.AIR_LAYER
	at.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	at.custom_aabb = AABB(Vector3.ONE * -30000, Vector3.ONE * 60000)
	at.paint = paint
	add_child(at)
	return at


## A round or spark that flies.
func dash(at: Vector3, vel: Vector3, life: float, length: float, width: float, colour: Color) -> void:
	_dash.add(at, vel, life, width, (vel.normalized() if vel.length_squared() > 0.01 else Vector3.UP) * length, colour)


## A beam that is there at once and fades.
func beam(from: Vector3, to: Vector3, width: float, colour: Color) -> void:
	if from.distance_to(to) <= 0.1:
		return
	var life := 0.12
	if Soften.on():
		if _covered((from + to) / 2.0, Vector3.ZERO, width, true):
			return
		life = SOFT_LIFE
		colour *= Soften.DIM
	_dash.add((from + to) / 2.0, Vector3.ZERO, life, width, to - from, colour)


func flash(at: Vector3, vel: Vector3, life: float, size: float, colour: Color) -> void:
	if Soften.on():
		if _covered(at, vel, size, false):
			return
		life = maxf(life, SOFT_LIFE)
		colour *= Soften.DIM
	_flash.add(at, vel, life, size, Vector3.UP, colour)


## Smoke: spreads to three times its size and thins out. The alpha of `colour` is how thick it starts.
func smoke(at: Vector3, vel: Vector3, life: float, size: float, colour: Color) -> void:
	_smoke.add(at, vel, life, size, Vector3.UP, colour)


## Whether a softened flash about as big is young where this one would be. Remembers it if not.
func _covered(at: Vector3, vel: Vector3, size: float, line: bool) -> bool:
	for y: Array in _young:
		if y[4] == line and y[2] >= size * 0.7 and at.distance_to(y[0] + y[1] * y[3]) < maxf(size, 1.0):
			return true
	_young.append([at, vel, size, 0.0, line])
	return false


func burst(at: Vector3, vel: Vector3, count: int, speed: float, life: float, colour: Color, toward := Vector3.ZERO) -> void:
	if Soften.on():
		colour *= 0.5
	for i in count:
		var way := (Vector3(randfn(0, 1), randfn(0, 1), randfn(0, 1)).normalized() + toward).normalized()
		dash(at, vel + way * speed * randf_range(0.3, 1.0), life * randf_range(0.4, 1.0), 0.02 * speed, 0.05, colour)


func shift(by: Vector3) -> void:
	for b: Batch in [_dash, _flash, _smoke]:
		if b.multimesh.visible_instance_count > 0:
			b.position += by
	for y: Array in _young:
		y[0] += by


func clear() -> void:
	_young.clear()
	for b: Batch in [_dash, _flash, _smoke]:
		b.clear()


## How many are drawn, counting those that have gone out since the last quiet moment.
func count() -> int:
	return _dash.multimesh.visible_instance_count + _flash.multimesh.visible_instance_count + _smoke.multimesh.visible_instance_count


func _process(dt: float) -> void:
	for y: Array in _young:
		y[3] += dt
	_young = _young.filter(func(y: Array) -> bool: return y[3] < SOFT_LIFE / 2.0)
	for b: Batch in [_dash, _flash, _smoke]:
		b.step(dt)
	for b: Batch in [_dash, _flash]:
		b.paint.set_shader_parameter("soft", 1.0 if Soften.on() else 0.0)
	# One haze for all of them: toward the newest, as a fight is mostly in one place.
	var camera := get_viewport().get_camera_3d()
	if count() > 0 and camera and VfxRoot.current:
		for b: Batch in [_dash, _flash]:
			b.paint.set_shader_parameter("haze", VfxRoot.current.haze_between(camera.global_position, b.newest + b.position))


## One kind of them. When it is full the oldest makes way.
class Batch:
	extends MultiMeshInstance3D
	var paint: ShaderMaterial
	## Where the last one began, from this node.
	var newest := Vector3.ZERO
	var _clock := 0.0
	## When the last of them goes out.
	var _until := 0.0
	var _next := 0

	func add(at: Vector3, vel: Vector3, life: float, width: float, along: Vector3, colour: Color) -> void:
		var m := multimesh
		newest = at - position
		# Not a real basis: the shaders read [width, start, life], the line and the velocity out of it.
		m.set_instance_transform(_next, Transform3D(Vector3(width, _clock, life), along, vel, newest))
		m.set_instance_color(_next, colour)
		_next += 1
		m.visible_instance_count = maxi(m.visible_instance_count, _next)
		_next %= m.instance_count
		_until = maxf(_until, _clock + life)

	func clear() -> void:
		multimesh.visible_instance_count = 0
		position = Vector3.ZERO
		_clock = 0.0
		_until = 0.0
		_next = 0

	func step(dt: float) -> void:
		if multimesh.visible_instance_count == 0:
			return
		_clock += dt
		if _clock > _until:
			clear()
		paint.set_shader_parameter("clock", _clock)
