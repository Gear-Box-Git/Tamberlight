class_name Taxis
extends Node3D
## Draws Vantry's taxis, their doors and the gates of their stands, and makes them heard. Add it as a child of
## the Vantry Place, then call show_all(Game.taxis(), ...) each frame. Where they are comes from
## crates/tl-sim/src/taxi.rs, which also makes them solid. The models are in the canyon kit.

const FILE := "res://assets/places/vantry_taxi.json"
const KIT := "canyon"
const DETAIL_SEEN := 400.0  ## Doors and gates are not drawn further off than this, metres.
const HEARD := 500.0
const HUM := "vantry/taxi"
const DOOR := "door/ship_close"
const INSIDE := 1.9  ## Metres from the middle of the cab to the eyes of whoever is in it.
const MUFFLED := 0.45

var data: Dictionary = {}
var _cabs: Array[MeshInstance3D] = []
var _doors: Array[MeshInstance3D] = []
var _glows: Array[MeshInstance3D] = []
var _hums: Array[LoopLayer] = []
var _gates: Array[MeshInstance3D] = []
var _was_open: Array[float] = []


func _init() -> void:
	name = "taxis"


func _ready() -> void:
	data = JSON.parse_string(FileAccess.get_file_as_string(FILE))
	for i: int in data.home.size():
		var cab := _piece("cy_taxi_cab", "cab_%d" % (i + 1), self, 0.0)
		_cabs.append(cab)
		_doors.append(_piece("cy_taxi_door", "door", cab, DETAIL_SEEN))
		var glow := _piece("cy_taxi_glow", "glow", cab, DETAIL_SEEN)
		glow.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		glow.visible = false
		_glows.append(glow)
		if SoundBank.shared().has(HUM):
			_hums.append(LoopLayer.new(cab, HUM, true, 1.2, 1.6))
		_was_open.append(-1.0)
	for b: Dictionary in data.bays:
		_gates.append(_piece("cy_tram_gate", "gate_%d" % (_gates.size() + 1), self, DETAIL_SEEN))


## `all` is Game.taxis().
func show_all(all: Dictionary, eye: Vector3, dt: float) -> void:
	for i in _cabs.size():
		var c: Dictionary = all.cabs[i]
		_cabs[i].transform = c["at"]
		var open: float = c["door"]
		_doors[i].position.x = -data.size.doorway * 2.0 * open
		_glows[i].visible = c["flies"]
		_glows[i].scale.y = 1.0 + 0.12 * sin(Time.get_ticks_msec() * 0.021 + i)
		var away := _cabs[i].global_position.distance_to(eye)
		if i < _hums.size():
			var level := 0.0 if not c["flies"] or away > HEARD else MUFFLED if away < INSIDE else 1.0
			_hums[i].to(level, dt)
		# One sound as the door begins to shut and one as it begins to open.
		var was := _was_open[i]
		if was >= 0.0 and AudioDirector.current and away < HEARD * 0.1 and ((was >= 1.0 and open < 1.0) or (was <= 0.0 and open > 0.0)):
			AudioDirector.current.play_at(DOOR if open < was else "door/ship_open", _doors[i].global_position, -6.0)
		_was_open[i] = open
	for i in _gates.size():
		var b: Dictionary = data.bays[i]
		var at := Transform3D(Basis(Vector3.UP, deg_to_rad(b.yaw)), Place._v(b.gate))
		_gates[i].transform = at * Transform3D(Basis.IDENTITY, Vector3(-data.size.gate * 1.9 * all.gates[i], 0.0, -0.05))


func _piece(piece: String, called: String, under: Node3D, seen: float) -> MeshInstance3D:
	var n := MeshInstance3D.new()
	n.name = called
	n.mesh = Place.meshes(KIT)[piece]
	n.visibility_range_end = seen
	if seen > 0.0:
		n.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	under.add_child(n)
	return n
