class_name CorrinRing
extends Node3D
## The outside of Corrin Ring: the still hub and the turning wheel. Origin at the hub centre.
## Add one, then call set_time() every frame with the shared game time so all players agree.

const TURN_SECONDS := 30.0
const BAYS := 26
## Where the arrivals hall stands on the wheel, a twelfth of a turn on from a spoke. The same as in tl_sim::scene.
const HALL := Transform3D(Vector3(0, 1, 0), Vector3(-0.8660254, 0, 0.5), Vector3(0.5, 0, 0.8660254), Vector3(193.98969, -2.5, -112.0))
## All of the hall, and how far off its lit windows can still be made out, metres.
const HALL_ROOM := AABB(Vector3(-11, -1, -50), Vector3(27, 18, 100))
const DOOR_SEEN := 320.0  ## Metres. Further off than this nobody can tell what is behind the windows of a bay's door.
const HALL_SEEN := 400.0

var hub := Place.new()
var rim := Place.new()
## The bays, 1 to 26, in order. Set `homes` before adding the node to draw fewer.
var homes := BAYS
## False where something else keeps the wheel at Body 6, as the game does.
var turns := true
## The arrivals hall, in the wheel.
var hall := Place.new()
var hangars: Array[Place] = []


func _ready() -> void:
	hub.place = "corrin_hub"
	rim.place = "corrin_rim"
	add_child(hub)
	add_child(rim)
	for g: GeometryInstance3D in rim.find_children("*", "GeometryInstance3D", true, false):
		g.layers = Place.HULL_LAYER  # and nothing else, or the lamps of every hangar draw the wheel into their shadows
	hall.place = "corrin_hall"
	hall.openings = [Vector3.ZERO]  # sunlight would come round with every turn, so its windows are lit by lamps
	hall.transform = HALL
	rim.add_child(hall)
	hangars = Bays.stand(self, hub.data.spawns, homes)


## All of a bay's rooms and some space to spare, in its own metres.
static func room_of(h: Place) -> AABB:
	return Bays.room_of(h)


## Draws the rooms of only those hangars that can be seen from `eye`. A hangar is seen from inside it and from
## before its door, which has windows. From further than DOOR_SEEN they show nothing, so its door must be open. Every door faces away from the hub, so no hangar can be seen from another.
func look_from(eye: Vector3) -> void:
	var home := Bays.holding(hangars, eye)
	var out := hall.to_local(eye)
	var in_hall := HALL_ROOM.has_point(out)  # its windows look down the axle, where no hangar is
	for h in hangars:
		h.visible = not in_hall
		var at := h.to_local(eye)
		var ahead := not in_hall and at.z < room_of(h).position.z + 3.0
		Bays.show(h, h == home if home else ahead and (at.length() < DOOR_SEEN or h.point_open("door_main_1") > 0.0))
		Bays.light_outside(h, h == home or (home == null and not in_hall))
	hall.show_inside(in_hall or (home == null and out.x < 0.0 and out.length() < HALL_SEEN))
	for p in hall._reflections:  # the wheel turns them, and each time one moves it is drawn again
		p.visible = in_hall
	hub.visible = home == null and not in_hall  # behind the back wall


## Angle is zero at time zero and grows about +Y, the same as Body 6.
func set_time(seconds: float) -> void:
	if turns:
		rim.rotation.y = fposmod(seconds, TURN_SECONDS) / TURN_SECONDS * TAU
