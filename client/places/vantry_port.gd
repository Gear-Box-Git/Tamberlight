class_name VantryPort
extends Node3D
## What Vantry has under its own town: the ship hall, and the hangar pits on the ground round it. Add it
## where the town stands, then call look_from() and run_to() every frame.

## All of the hall and its lifts, and how far off its inside can still be made out, metres.
const HALL_ROOM := AABB(Vector3(35.5, -1, -69), Vector3(43, 13, 31))
const HALL_SEEN := 300.0
## From higher than a pit's walls and no further than this, what is in it shows through its open roof.
const PIT_SEEN := 600.0
const WALLS := 9.0

var hall := Place.new()
## The pits, in the order of their numbers, which go on from the four open pads.
var pits: Array[Place] = []


func _ready() -> void:
	hall.place = "vantry_hall"
	add_child(hall)
	pits = Bays.stand(self, Place._read("vantry").spawns)


## Draws the inside of only what can be seen from `eye`: the pit you are in, or else the hall when you are
## near it, and from the air whatever pits have their roofs open.
func look_from(eye: Vector3) -> void:
	var here := Bays.holding(pits, eye)
	for h in pits:
		var at := h.to_local(eye)
		var over := at.y > WALLS and at.length() < PIT_SEEN and h.point_open("door_main_1") > 0.0
		Bays.show(h, h == here if here else over)
		Bays.light_outside(h, here == null or h == here)
	var out := hall.to_local(eye)
	var far := out.distance_to(out.clamp(HALL_ROOM.position, HALL_ROOM.end))
	Bays.show(hall, here == null and far < HALL_SEEN)


func run_to(seconds: float, eye: Vector3) -> void:
	hall.run_to(seconds, eye)
	for h in pits:
		h.run_to(seconds, eye)
