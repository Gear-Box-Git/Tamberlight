class_name CombatSparks
extends Node3D
## Everything small, bright and brief in a ship fight, and smoke, drawn in three calls however many there are.
## Positions are drawn-world ones, so call `shift` when the game moves its origin.

const MOST := 1536
const YELLOW := Color(4.5, 3.4, 1.5)
const WHITE := Color(5, 4.8, 4.2)
const ORANGE := Color(4.0, 1.5, 0.35)
const SHIELD := Color(0.7, 1.9, 2.4)
const STUN := Color(1.6, 2.2, 4.5)

## Each is [position, velocity, seconds left, full life, length or size, width, colour, node to stay on].
var dashes: Array[Array] = []
var flashes: Array[Array] = []
var puffs: Array[Array] = []
var _dash: MultiMesh
var _flash: MultiMesh
var _smoke: MultiMesh


func _ready() -> void:
	_dash = _batch("dash")
	_flash = _batch("flash")
	_smoke = _batch("smoke")


func _batch(shader: String) -> MultiMesh:
	var mesh := QuadMesh.new()
	mesh.size = Vector2(2, 1) if shader == "dash" else Vector2(2, 2)
	var paint := ShaderMaterial.new()
	paint.shader = load("res://combat/shaders/%s.gdshader" % shader)
	mesh.material = paint
	var m := MultiMesh.new()
	m.transform_format = MultiMesh.TRANSFORM_3D
	m.use_colors = true
	m.mesh = mesh
	m.instance_count = MOST
	m.visible_instance_count = 0
	var at := MultiMeshInstance3D.new()
	at.multimesh = m
	at.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	at.custom_aabb = AABB(Vector3.ONE * -30000, Vector3.ONE * 60000)
	add_child(at)
	return m


## A round or spark that flies.
func dash(at: Vector3, vel: Vector3, life: float, length: float, width: float, colour: Color) -> void:
	if dashes.size() < MOST:
		dashes.append([at, vel, life, life, length, width, colour])


## A beam that is there at once and fades.
func beam(from: Vector3, to: Vector3, width: float, colour: Color) -> void:
	if dashes.size() < MOST and from.distance_to(to) > 0.1:
		dashes.append([(from + to) / 2.0, Vector3.ZERO, 0.12, 0.12, from.distance_to(to), width, colour, (to - from).normalized()])


func flash(at: Vector3, vel: Vector3, life: float, size: float, colour: Color) -> void:
	if flashes.size() < MOST:
		flashes.append([at, vel, life, life, size, 0.0, colour])


## Smoke: spreads to three times its size and thins out. The alpha of `colour` is how thick it starts.
func smoke(at: Vector3, vel: Vector3, life: float, size: float, colour: Color) -> void:
	if puffs.size() < MOST / 4:
		puffs.append([at, vel, life, life, size, 0.0, colour])


func burst(at: Vector3, vel: Vector3, count: int, speed: float, life: float, colour: Color, toward := Vector3.ZERO) -> void:
	for i in count:
		var way := (Vector3(randfn(0, 1), randfn(0, 1), randfn(0, 1)).normalized() + toward).normalized()
		dash(at, vel + way * speed * randf_range(0.3, 1.0), life * randf_range(0.4, 1.0), 0.02 * speed, 0.05, colour)


func shift(by: Vector3) -> void:
	for d in dashes:
		d[0] += by
	for f in flashes + puffs:
		f[0] += by


func clear() -> void:
	dashes.clear()
	flashes.clear()
	puffs.clear()


func _process(dt: float) -> void:
	if _dash.visible_instance_count == 0 and _flash.visible_instance_count == 0 and dashes.is_empty() and flashes.is_empty() \
			and _smoke.visible_instance_count == 0 and puffs.is_empty():
		return
	dashes = _age(dashes, dt)
	flashes = _age(flashes, dt)
	for i in dashes.size():
		var d := dashes[i]
		var vel: Vector3 = d[1]
		var way: Vector3 = d[7] if d.size() > 7 else (vel.normalized() if vel.length_squared() > 0.01 else Vector3.UP)
		var side := way.cross(Vector3.UP if absf(way.y) < 0.9 else Vector3.RIGHT).normalized()
		_dash.set_instance_transform(i, Transform3D(Basis(side * d[5], way * d[4], side.cross(way) * d[5]), d[0]))
		var c: Color = d[6]
		c.a = clampf(d[2] / d[3] * 3.0, 0, 1)
		_dash.set_instance_color(i, c)
	for i in flashes.size():
		var f := flashes[i]
		var left: float = f[2] / f[3]
		var size: float = f[4] * (1.0 + (1.0 - left) * 0.7)
		_flash.set_instance_transform(i, Transform3D(Basis().scaled(Vector3.ONE * size), f[0]))
		var c: Color = f[6]
		c.a = left * left
		_flash.set_instance_color(i, c)
	puffs = _age(puffs, dt)
	for i in puffs.size():
		var p := puffs[i]
		var left: float = p[2] / p[3]
		_smoke.set_instance_transform(i, Transform3D(Basis().scaled(Vector3.ONE * p[4] * (3.0 - 2.0 * left)), p[0]))
		var c: Color = p[6]
		c.a *= minf(left, (1.0 - left) * 8.0)
		_smoke.set_instance_color(i, c)
	_smoke.visible_instance_count = puffs.size()
	_dash.visible_instance_count = dashes.size()
	_flash.visible_instance_count = flashes.size()


func _age(from: Array[Array], dt: float) -> Array[Array]:
	var out: Array[Array] = []
	for d in from:
		d[2] -= dt
		if d[2] > 0.0:
			d[0] += d[1] * dt
			out.append(d)
	return out
