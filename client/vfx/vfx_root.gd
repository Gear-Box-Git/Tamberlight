class_name VfxRoot
extends Node3D
## Flight effects for every ship. Add one to the main scene: it finds the `Game` autoload by itself.
## When a ship's model is ready, call `fit(id, model)` so flames come out of the real nozzles.

## Metres within which a ship's effects change every frame.
const FULL_RATE := 120.0
const SETTINGS := "res://ui/settings/quality.gd"

static var current: VfxRoot

## 0 low to 3 ultra, for ships here now and ships still to come.
var quality := 2
var ships: Dictionary[int, ShipVfx] = {}
var steps := FootVfx.new()
var _states: Dictionary[int, Dictionary] = {}
var _waited: Dictionary[int, float] = {}  # seconds since each ship's last update
var _frame := 0
var _game: Node


func _enter_tree() -> void:
	current = self


func _exit_tree() -> void:
	if current == self:
		current = null


func _ready() -> void:
	add_child(steps)
	_follow_settings()
	listen_to(get_node_or_null("/root/Game"))


func listen_to(game: Node) -> void:
	_game = game
	if game == null:
		return
	game.connect("spawned", func(id: int, info: Dictionary) -> void:
		_remove(id)
		if info.get("kind", {}).get("type") == "Ship":
			_add(id))
	game.connect("despawned", _remove)
	game.connect("state_changed", func(id: int, state: Dictionary) -> void:
		if ships.has(id):
			_states[id] = state)
	game.connect("disconnected", func(_why: Variant) -> void:
		for id: int in ships.keys():
			_remove(id))


## The player's "effects" setting. Looked up by path so effects still run without the interface.
func _follow_settings() -> void:
	if ResourceLoader.exists(SETTINGS):
		var settings: GDScript = load(SETTINGS)
		settings.call("follow", self, func() -> void: set_quality(int(settings.call("level", "effects"))))


## Uses the engine_*, panel_* and hull shapes of the finished model instead of the built-in Tern ones.
func fit(id: int, model: Node3D) -> void:
	if ships.has(id):
		ships[id].setup(model)


func set_quality(level: int) -> void:
	quality = clampi(level, 0, 3)
	for id: int in ships:
		ships[id].quality = quality


func _add(id: int) -> void:
	var v := ShipVfx.new()
	add_child(v)
	var bare := Node3D.new()
	v.add_child(bare)
	v.setup(bare)
	v.quality = quality
	ships[id] = v
	_states[id] = {}


func _remove(id: int) -> void:
	if ships.has(id):
		ships[id].queue_free()
		ships.erase(id)
		_states.erase(id)
		_waited.erase(id)


func _process(dt: float) -> void:
	var cam := get_viewport().get_camera_3d()
	_frame += 1
	for id: int in ships:
		var at: Transform3D = _game.call("transform_of", id)
		ships[id].global_transform = at
		_waited[id] = _waited.get(id, 0.0) + dt
		var every := frames_between(cam.global_position.distance_to(at.origin)) if cam else 1
		if (_frame + id) % every == 0:
			ships[id].update(ship_state(_states[id]), _waited[id])
			_waited[id] = 0.0


## Flames far away move with their ship every frame but change less often. In a fight of 22 ships, that is most of them.
static func frames_between(away: float) -> int:
	return 1 if away < FULL_RATE else 2 if away < FULL_RATE * 3.0 else 4


## Turns what `Game` sends into what ShipVfx reads: one flat dictionary, velocity in ship axes.
static func ship_state(state: Dictionary) -> Dictionary:
	var out: Dictionary = {}
	if state.get("ship") is Dictionary:
		out = state["ship"].duplicate()
	for key: String in ["air_density", "height", "speed"]:
		if state.has(key):
			out[key] = state[key]
	var pose: Variant = state.get("pose")
	var vel: Variant = state.get("vel")
	if pose is Dictionary and vel is Dictionary and pose.has("rot") and vel.has("linear"):
		var r: Variant = pose["rot"]
		var v: Variant = vel["linear"]
		var turn: Quaternion = r if r is Quaternion else Quaternion(r[0], r[1], r[2], r[3])
		out["velocity"] = turn.normalized().inverse() * (v if v is Vector3 else Vector3(v[0], v[1], v[2]))
	return out
