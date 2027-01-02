class_name CombatFires
extends Node3D
## Flames on the decks of the ship we are in: one draw call, three lights at most.

const MOST := 48
const LIGHTS := 3
## Tongues in a room that burns from end to end.
const FLAMES := 18.0

var _flames := MultiMesh.new()
var _lights: Array[OmniLight3D] = []
var _paint: ShaderMaterial
## Where each room's flames stand, in the ship's axes: smoke and embers rise from these.
var _roots: Dictionary[int, PackedVector3Array] = {}


func _init() -> void:
	var mesh := QuadMesh.new()
	mesh.size = Vector2(2, 2)
	var paint := ShaderMaterial.new()
	paint.shader = preload("res://combat/shaders/flame.gdshader")
	mesh.material = paint
	_paint = paint
	_flames.transform_format = MultiMesh.TRANSFORM_3D
	_flames.use_colors = true
	_flames.mesh = mesh
	_flames.instance_count = MOST
	_flames.visible_instance_count = 0
	var at := MultiMeshInstance3D.new()
	at.layers = VfxKit.AIR_LAYER
	at.multimesh = _flames
	at.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	at.custom_aabb = AABB(Vector3.ONE * -300, Vector3.ONE * 600)
	add_child(at)
	for i in LIGHTS:
		var l := OmniLight3D.new()
		l.light_color = Color(1.0, 0.5, 0.16)
		l.shadow_enabled = true # or it shines through the deck into the room above
		l.visible = false
		_lights.append(l)
		add_child(l)


## `rooms` is the list in the combat state, in the axes of the ship that `ship` places. `now` is in seconds.
func show_rooms(rooms: Array, ship: Transform3D, now := Time.get_ticks_msec() * 0.001) -> void:
	transform = ship
	_paint.set_shader_parameter("pace", 0.35 if Soften.on() else 1.0)
	_roots.clear()
	var n := 0
	var lit := 0
	for i in rooms.size():
		var r: Dictionary = rooms[i]
		var fire: float = r["fire"]
		if fire <= 0.02:
			continue
		var half: Vector3 = r["half"]
		# The same places every time, more of them as it grows.
		var dice := RandomNumberGenerator.new()
		dice.seed = i + 1
		var patch := Vector3.ZERO
		var roots := PackedVector3Array()
		for f in mini(ceili(fire * FLAMES), MOST - n):
			if f % 3 == 0: # in clumps of three
				patch = Vector3(dice.randf_range(-0.7, 0.7) * half.x, -half.y, dice.randf_range(-0.8, 0.8) * half.z)
			var spot := patch + Vector3(dice.randf_range(-0.4, 0.4), 0, dice.randf_range(-0.4, 0.4)) * minf(half.x, 1.0)
			# The newest of them is still growing, so none is there all at once.
			var grown := smoothstep(0.0, 1.0, fire * FLAMES - f)
			var tall := dice.randf_range(0.55, 1.15) * (0.6 + fire) * minf(half.y, 1.1) * lerpf(0.3, 1.0, grown)
			var wide := tall * dice.randf_range(0.75, 1.15)
			_flames.set_instance_transform(n, Transform3D(Basis.from_scale(Vector3(wide, tall, wide)), r["at"] + spot))
			_flames.set_instance_color(n, Color(dice.randf(), grown, 0))
			roots.append(r["at"] + spot + Vector3(0, tall * 0.75, 0))
			n += 1
		_roots[i] = roots
		if lit < LIGHTS:
			var l := _lights[lit]
			# It wavers and leans as the flames do, and never jumps from one picture to the next.
			var w := Vector3.ZERO if Soften.on() else waver(now, i)
			l.position = r["at"] + Vector3(w.y * 0.25, -half.y * 0.4 + w.z * 0.12, w.z * 0.25)
			l.light_energy = (0.7 + 2.6 * fire) * (1.0 + 0.28 * w.x)
			l.omni_range = 3.0 + half.length()
			lit += 1
	_flames.visible_instance_count = n
	for i in LIGHTS:
		_lights[i].visible = i < lit


## How a fire's light shakes: three numbers, each about -1 to 1. Fires of different rooms shake apart.
static func waver(now: float, room: int) -> Vector3:
	var t := now + room * 17.3
	return Vector3(
		0.5 * sin(t * 7.1) + 0.3 * sin(t * 12.7 + 1.3) + 0.2 * sin(t * 19.9 + 0.4),
		0.6 * sin(t * 5.3 + 2.0) + 0.4 * sin(t * 9.1),
		0.6 * sin(t * 4.3) + 0.4 * sin(t * 10.3 + 0.9))


## The top of one of a room's flames, in the ship's axes, or null where nothing burns.
func flame_of(room: int) -> Variant:
	var all: PackedVector3Array = _roots.get(room, PackedVector3Array())
	return all[randi() % all.size()] if all.size() > 0 else null


func put_out() -> void:
	show_rooms([], transform)
