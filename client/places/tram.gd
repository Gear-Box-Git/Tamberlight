class_name Tram
extends Node3D
## Draws Vantry's cable cars, their doors and the gates of the platforms. Add it as a child of the
## Vantry Place, then call run_to(seconds) each frame with the world clock that the player's own
## steps go by. Where everything is comes from crates/tl-sim/src/tram.rs, which also makes it solid.
## The models are in the canyon kit. With `own_clock` on it runs by itself, for previews.

const FILE := "res://assets/places/vantry_tram.json"
const KIT := "canyon"
const DETAIL_SEEN := 400.0  ## Doors, numbers and gates are not drawn further off than this, metres.

@export var own_clock := false
var data: Dictionary = {}
var _cars: Array[MeshInstance3D] = []
var _doors: Array[MeshInstance3D] = []
## Two for each stop: on the way out from the port, and on the way back.
var _gates: Array[MeshInstance3D] = []
var _t := 0.0


func _init() -> void:
	name = "tram"


func _ready() -> void:
	data = JSON.parse_string(FileAccess.get_file_as_string(FILE))
	set_process(own_clock)
	for i: int in data.cars.size():
		var car := _piece("cy_tram_car", data.cars[i].node, self, 0.0)
		_cars.append(car)
		_doors.append(_piece("cy_tram_door", "door", car, DETAIL_SEEN))
		_piece("cy_tram_number_%d" % (i + 1), "number", car, DETAIL_SEEN)
	for i: int in data.stops.size():
		for side: String in ["out", "back"]:
			_gates.append(_piece("cy_tram_gate", "gate_%d_%s" % [i + 1, side], self, DETAIL_SEEN))
	run_to(0.0)


func _process(delta: float) -> void:
	_t += delta
	run_to(_t)


func run_to(seconds: float) -> void:
	var cars := TramLine.cars(seconds)
	var doors := TramLine.doors(seconds)
	for i in _cars.size():
		_cars[i].transform = cars[i]
		_doors[i].position.x = data.car.doorway * 2.0 * doors[i]
	var gates := TramLine.gates(seconds)
	for i: int in data.stops.size():
		var stop: Dictionary = data.stops[i]
		var at := Transform3D(Basis(Vector3.UP, deg_to_rad(stop.yaw)), Place._v(stop.at))
		for side in 2:
			_gates[i * 2 + side].transform = at * Transform3D(Basis.IDENTITY, Vector3(data.car.gate * 1.9 * gates[i][side], 0.0, 2.03 if side == 0 else -2.03))


func _piece(piece: String, called: String, under: Node3D, seen: float) -> MeshInstance3D:
	var n := MeshInstance3D.new()
	n.name = called
	n.mesh = Place.meshes(KIT)[piece]
	n.visibility_range_end = seen
	if seen > 0.0:
		n.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	under.add_child(n)
	return n
