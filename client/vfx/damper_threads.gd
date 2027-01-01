class_name DamperThreads
extends Node3D
## The thread of light between a ship's damper and the flame it draws at, as everyone near sees it. It is
## never thinner than a pixel or two, for the ships may be twenty kilometres apart. See docs/WICK_DRIVE.md.

const SHADER := preload("res://vfx/shaders/damper_thread.gdshader")

var _holds: Dictionary[int, int] = {} ## the ship that damps to the one it holds
var _threads: Dictionary[int, MeshInstance3D] = {}
var _game: Node ## the `Game` autoload, which has no name of its own in a test script


func _ready() -> void:
	_game = get_node_or_null("/root/Game")
	if _game == null or not _game.has_signal("event"):
		set_process(false)
		return
	_game.event.connect(on_event)
	_game.despawned.connect(func(id: int) -> void:
		for by: int in _holds.keys():
			if by == id or _holds[by] == id:
				_drop(by))
	_game.disconnected.connect(func(_why: String) -> void:
		for by: int in _holds.keys():
			_drop(by))


func on_event(e: Dictionary) -> void:
	if str(e.get("type", "")) != "Damper":
		return
	var by := int(e["by"])
	if e.get("on") == null:
		_drop(by)
		return
	_holds[by] = int(e["on"])
	if not _threads.has(by):
		var m := MeshInstance3D.new()
		m.mesh = QuadMesh.new()
		m.material_override = ShaderMaterial.new()
		m.material_override.shader = SHADER
		m.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		m.extra_cull_margin = 16384.0
		m.ignore_occlusion_culling = true
		add_child(m)
		_threads[by] = m


func _process(_dt: float) -> void:
	for by: int in _threads:
		lay(_threads[by], _game.transform_of(by).origin, _game.transform_of(_holds[by]).origin)


## Stretches one from ship to ship. The shader makes the line; this only says where it runs.
static func lay(m: MeshInstance3D, from: Vector3, to: Vector3) -> void:
	m.visible = from != Vector3.ZERO and to != Vector3.ZERO and from.distance_to(to) > 1.0
	m.position = (from + to) / 2.0
	m.material_override.set_shader_parameter("along", to - from)
	m.custom_aabb = AABB(-(to - from).abs() / 2.0 - Vector3.ONE, (to - from).abs() + Vector3.ONE * 2.0)


func _drop(by: int) -> void:
	_holds.erase(by)
	if _threads.has(by):
		_threads[by].queue_free()
		_threads.erase(by)
