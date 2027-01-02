class_name BaseSite
extends Node3D
## Someone's base as it stands in the world, with doors that open. `boot/entities.gd` makes one for each
## that the server tells us about. What is solid is worked out in crates/tl-sim/src/base.rs.

const SLIDE := 1.3  ## As in base.rs, with the time it takes.
const SLIDE_S := 0.8
const ROLL_S := 2.0

var title := ""
var model := BaseModel.new()
var _open: Dictionary = {}  # module id -> [how far open, where it is going]
var _points: Array = []


## `depth` gives the metres from the floor down to the ground at x, z.
static func create(name_: String, depth: Callable) -> BaseSite:
	var s := BaseSite.new()
	s.title = name_
	s.model.ground = depth
	s.add_child(s.model)
	return s


## `modules` as the server sends them.
func show_modules(modules: Array) -> void:
	model.build(Making.looks(modules))
	_points.clear()
	for id: int in model.leaves:
		var at: Transform3D = model.leaves[id].transform
		if _rolls(id):
			at.origin.y -= BaseModel.SHUTTER
		_points.append({"name": "door_%d" % id, "kind": "door", "at": _a(at.origin), "radius": 2.6 if _rolls(id) else 1.8})
		_points.append({"name": "term_base", "kind": "terminal", "at": _a(_under(model.panels[id], at.origin.y)), "radius": 1.4})
	for m: Dictionary in modules:
		if m["kind"] == "workshop" and m["level"] > 0:
			for p: Dictionary in BaseModel.load_spec().modules["workshop"].fixed:
				if p.piece == "in_bench" and m["level"] >= p.from:
					var here := BaseModel.where(Making.looks([m])[0])
					_points.append({"name": "term_bench", "kind": "terminal", "at": _a(here * Vector3(p.at[0], 0, p.at[2])), "radius": 2.2})
	for id: int in _open.keys():
		if not model.leaves.has(id):
			_open.erase(id)
	_slide()


## Whether a door is a roller shutter.
func _rolls(id: int) -> bool:
	return model.leaves[id].mesh == BaseModel.piece("shutter_leaf")


## The floor below something on a wall: what can be used is measured from people's feet.
static func _under(v: Vector3, floor_y: float) -> Vector3:
	return Vector3(v.x, floor_y, v.z)


static func _a(v: Vector3) -> Array:
	return [v.x, v.y, v.z]


func points() -> Array:
	return _points


func set_point(point: String, open: float, seconds := -1.0) -> void:
	var id := point.trim_prefix("door_").to_int()
	var now: Array = _open.get(id, [0.0, 0.0])
	_open[id] = [open if seconds == 0.0 else now[0], open]
	_slide()


func point_open(point: String) -> float:
	return _open.get(point.trim_prefix("door_").to_int(), [0.0, 0.0])[0]


func _process(dt: float) -> void:
	var moved := false
	for id: int in _open:
		var d: Array = _open[id]
		if d[0] != d[1]:
			d[0] = move_toward(d[0], d[1], dt / (ROLL_S if model.leaves.has(id) and _rolls(id) else SLIDE_S))
			moved = true
	if moved:
		_slide()


func _slide() -> void:
	for id: int in model.leaves:
		var leaf: Node3D = model.leaves[id]
		if not leaf.has_meta("shut"):
			leaf.set_meta("shut", leaf.transform)
		var open := smoothstep(0.0, 1.0, _open.get(id, [0.0])[0])  # eased, as the doors of places are
		var move := Transform3D(Basis.IDENTITY, Vector3(SLIDE * open, 0, 0))
		if _rolls(id):  # up on to its drum
			move = Transform3D(Basis.from_scale(Vector3(1, 1.0 - 0.94 * open, 1)), Vector3.ZERO)
		leaf.transform = (leaf.get_meta("shut") as Transform3D) * move
