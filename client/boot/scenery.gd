class_name Scenery
extends Node3D
## The built places of the star system, always standing where data/world puts them.
## They are built once, behind the title screen, because building takes too long to do in flight.

const CORRIN := 5
const VANTRY := 7
## Farther than this nothing of them can be seen, metres.
const SIGHT := 200_000.0

var ring := CorrinRing.new()
var vantry := Place.new()
var _tram := Tram.new()


func _ready() -> void:
	add_child(ring)
	vantry.place = "vantry"
	add_child(vantry)
	vantry.add_child(_tram)
	vantry.show_group("standin_terrain", false)
	Game.follow_body(CORRIN, ring)
	Game.follow_body(VANTRY, vantry)


func run_to(seconds: float, eye: Vector3) -> void:
	ring.visible = ring.global_position.distance_to(eye) < SIGHT
	vantry.visible = vantry.global_position.distance_to(eye) < SIGHT
	if ring.visible:
		ring.set_time(seconds)
	if vantry.visible:
		_tram.run_to(seconds)


## True inside a closed room of any place that is near enough to matter.
func is_indoors(eye: Vector3) -> bool:
	return _all().any(func(p: Place) -> bool: return p.is_visible_in_tree() and p.is_indoors(eye))


## The place called `file` standing nearest to `at`. Home hangars all share one file.
func find(file: String, at: Vector3) -> Place:
	var best: Place = null
	for p in _all():
		if p.place == file and (best == null or p.global_position.distance_to(at) < best.global_position.distance_to(at)):
			best = p
	return best


func _all() -> Array[Place]:
	var all: Array[Place] = [ring.hub, ring.rim, vantry]
	all.append_array(ring.hangars)
	return all
