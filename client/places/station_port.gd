class_name StationPort
extends RefCounted
## An outpost as it stands: its own building, and the hangars on it if its file has marks for any. It is built a
## little each frame. Add `hub` to the scene, then call stand() once, and look_from() and run_to() every frame.

var hub := Place.new()
## In the order of their numbers, which go on from the open pads.
var bays: Array[Place] = []
var slowly := true
var _marks: Array
var _held: Array[Place] = []


func _init(file: String, marks: Array) -> void:
	hub.place = file
	hub.slowly = true
	_marks = marks


func stand() -> void:
	bays = Bays.stand(hub, _marks, Bays.NUMBERS, slowly)


## The piece called `file` that stands nearest to `at`: the building itself or one of its hangars.
func piece(file: String, at: Vector3) -> Place:
	if file == hub.place:
		return hub
	var best: Place = null
	for h in bays:
		if h.place == file and (best == null or h.global_position.distance_to(at) < best.global_position.distance_to(at)):
			best = h
	return best


## The same, for as long as the server keeps it in sight.
func hold(file: String, at: Vector3) -> Place:
	var p := piece(file, at)
	if p != null and p not in _held:
		_held.append(p)
	return p


## True once nobody has any piece of this in sight, and it can go.
func let_go(p: Place) -> bool:
	if p not in _held:
		return false
	_held.erase(p)
	return _held.is_empty()


## Draws the rooms of only what can be seen from `eye`. Hangar doors face away from the building, so from in one
## nothing of the others shows, nor of the halls. From far off a shut door's windows show nothing either.
func look_from(eye: Vector3) -> void:
	if bays.is_empty():
		return
	var here := Bays.holding(bays, eye)
	for h in bays:
		var at := h.to_local(eye)
		var seen := at.z < Bays.room_of(h).position.z + 3.0 and (at.length() < CorrinRing.DOOR_SEEN or h.point_open("door_main_1") > 0.0)
		if h.place.begins_with("pit_"):
			seen = Bays.seen_from_above(h, eye)
		Bays.show(h, h == here if here else seen)
		Bays.light_outside(h, here == null or h == here)
	hub.show_inside(here == null)


func run_to(seconds: float, eye: Vector3) -> void:
	hub.run_to(seconds, eye)
	for h in bays:
		h.run_to(seconds, eye)
