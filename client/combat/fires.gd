class_name CombatFires
extends Node3D
## Flames on the decks of the ship we are in: one draw call, three lights at most.

const MOST := 48
const LIGHTS := 3

var _flames := MultiMesh.new()
var _lights: Array[OmniLight3D] = []
var _paint: ShaderMaterial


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


## `rooms` is the list in the combat state, in the axes of the ship that `ship` places.
func show_rooms(rooms: Array, ship: Transform3D) -> void:
	transform = ship
	_paint.set_shader_parameter("pace", 0.35 if Soften.on() else 1.0)
	var n := 0
	var lit := 0
	for i in rooms.size():
		var r: Dictionary = rooms[i]
		var fire: float = r["fire"]
		if fire <= 0.02:
			continue
		var half: Vector3 = r["half"]
		if lit < LIGHTS:
			var l := _lights[lit]
			l.position = r["at"] - Vector3(0, half.y * 0.4, 0)
			l.light_energy = (0.6 + 2.4 * fire) * (0.9 if Soften.on() else randf_range(0.8, 1.0))
			l.omni_range = 3.0 + half.length()
			lit += 1
		# The same places every time, more of them as it grows.
		var dice := RandomNumberGenerator.new()
		dice.seed = i + 1
		var patch := Vector3.ZERO
		for f in mini(ceili(fire * 18.0), MOST - n):
			if f % 3 == 0: # in clumps of three
				patch = Vector3(dice.randf_range(-0.7, 0.7) * half.x, -half.y, dice.randf_range(-0.8, 0.8) * half.z)
			var spot := patch + Vector3(dice.randf_range(-0.4, 0.4), 0, dice.randf_range(-0.4, 0.4)) * minf(half.x, 1.0)
			var tall := dice.randf_range(0.5, 1.0) * (0.5 + fire) * minf(half.y, 1.1)
			var wide := tall * dice.randf_range(0.6, 0.95)
			_flames.set_instance_transform(n, Transform3D(Basis.from_scale(Vector3(wide, tall, wide)), r["at"] + spot))
			_flames.set_instance_color(n, Color(dice.randf(), 0, 0))
			n += 1
	_flames.visible_instance_count = n
	for i in LIGHTS:
		_lights[i].visible = i < lit


func put_out() -> void:
	show_rooms([], transform)
