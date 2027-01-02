class_name Scenery
extends Node3D
## The built places of the star system, always standing where data/world puts them.
## Corrin Ring and Vantry are built once, behind the title screen. Outposts are built a little each
## frame when the server first names them, tens of kilometres away, and go when it says they are gone.

const CORRIN := 5
const CORRIN_RIM := 6
const VANTRY := 7
## Farther than this nothing of them can be seen, metres.
const SIGHT := 200_000.0
## Places that are only built once someone is near enough to see them, and stay.
const RARE := ["hale_prison", "gorge_camp", "firing_range"]

var ring := CorrinRing.new()
var vantry := Place.new()
## Its ship hall and hangar pits.
var port := VantryPort.new()
var _vantry_light: MeshInstance3D
var _tram := Tram.new()
var _taxis := Taxis.new()
var _traffic := Traffic.new()
var _outposts: Dictionary[String, Place] = {}
var rare: Dictionary[String, Place] = {}
var guides := GuideLamps.new()


func _ready() -> void:
	add_child(ring)
	add_child(guides)
	vantry.place = "vantry"
	vantry.finished.connect(func() -> void:
		_vantry_light = PlaceGlow.from_space(vantry)
		if _vantry_light:
			_vantry_light.visible = false
			add_child(_vantry_light))
	add_child(vantry)
	vantry.add_child(port)
	vantry.add_child(_tram)
	vantry.add_child(_taxis)
	vantry.add_child(_traffic)
	vantry.show_group("standin_terrain", false)
	ring.turns = false
	Game.follow_body(CORRIN, ring)
	Game.follow_body(CORRIN_RIM, ring.rim)
	Game.follow_body(VANTRY, vantry)


func run_to(seconds: float, tram_seconds: float, eye: Vector3) -> void:
	ring.visible = ring.global_position.distance_to(eye) < SIGHT
	vantry.visible = vantry.global_position.distance_to(eye) < PlaceGlow.SPACE
	if _vantry_light:
		_vantry_light.visible = not vantry.visible
		_vantry_light.global_transform = vantry.global_transform
	if ring.visible:
		ring.set_time(seconds)
		ring.look_from(eye)
		for h in ring.hangars:
			h.run_to(seconds, eye)
		ring.hall.run_to(seconds, eye)
	if vantry.visible:
		_tram.run_to(tram_seconds)
		_taxis.show_all(Game.taxis(), eye, get_process_delta_time())
		_traffic.run_to(seconds)
		vantry.run_to(seconds, eye)
		port.look_from(eye)
		port.run_to(seconds, eye)


## Shows the lights that a tower told this player's ship to follow. `number` is `lamps` of Game.local_state().
func light_way(number: int, seconds: float) -> void:
	if number != guides.number:
		var way: Dictionary = Game.guide_lamps() if number != 0 else {}
		guides.change(number, way)
		if guides.hung:
			Game.follow_body(way["body"], guides.hung)
	guides.run_to(seconds, get_process_delta_time())


## Starts building an outpost. `body` is the frame it stands in; one on the ground
## of a moon does without the rough ground its builder drew for pictures.
func open(file: String, body: int, on_ground: bool) -> Place:
	if not _outposts.has(file):
		var p := Place.new()
		p.place = file
		p.slowly = true
		p.show_group("standin_terrain", not on_ground)
		add_child(p)
		Game.follow_body(body, p)
		_outposts[file] = p
	return _outposts[file]


## Takes an outpost away again. Does nothing for Corrin Ring and Vantry.
func shut(place: Place) -> void:
	if place != null and _outposts.erase(place.place):
		Place.forget(place.place)
		place.queue_free()


## The place called `file` standing nearest to `at`. Hangars of one kind share a file.
func find(file: String, at: Vector3) -> Place:
	if file in RARE and not rare.has(file):
		rare[file] = Place.new()
		rare[file].place = file
		add_child(rare[file])
	var best: Place = null
	for p in _all():
		if p.place == file and (best == null or p.global_position.distance_to(at) < best.global_position.distance_to(at)):
			best = p
	return best


func _all() -> Array[Place]:
	var all: Array[Place] = [ring.hub, ring.rim, ring.hall, vantry, port.hall]
	all.append_array(ring.hangars)
	all.append_array(port.pits)
	all.append_array(rare.values())
	all.append_array(_outposts.values())
	return all
