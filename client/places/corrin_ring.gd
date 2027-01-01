class_name CorrinRing
extends Node3D
## The outside of Corrin Ring: the still hub and the turning wheel. Origin at the hub centre.
## Add one, then call set_time() every frame with the shared game time so all players agree.

const TURN_SECONDS := 30.0
const BAYS := 26
## The kinds of bay, by the mark that stands each up in the hub: its model, which way daylight gets in, and all of its
## rooms with some space to spare, in its own metres.
const KINDS := {
	"hangar": ["corrin_hangar", [Vector3.FORWARD, Vector3.RIGHT], AABB(Vector3(-30, -6, -33), Vector3(68, 36, 75))],  # the main door, and the window of the flat
	"small": ["bay_small", [Vector3.FORWARD], AABB(Vector3(-15, -2, -17), Vector3(30, 14, 38))],
	"large": ["bay_large", [Vector3.FORWARD], AABB(Vector3(-38, -3, -112.5), Vector3(76, 58, 229))],
}
## Where the arrivals hall stands on the wheel, a twelfth of a turn on from a spoke. The same as in tl_sim::scene.
const HALL := Transform3D(Vector3(0, 1, 0), Vector3(-0.8660254, 0, 0.5), Vector3(0.5, 0, 0.8660254), Vector3(193.98969, -2.5, -112.0))
## All of the hall, and how far off its lit windows can still be made out, metres.
const HALL_ROOM := AABB(Vector3(-11, -1, -50), Vector3(27, 18, 100))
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
	for s: Dictionary in hub.data.spawns:
		var mark: PackedStringArray = s.name.split("_origin_")
		if mark.size() == 2 and int(mark[1]) <= homes:
			var kind: Array = KINDS[mark[0]]
			var h := Place.new()
			h.place = kind[0]
			h.openings.assign(kind[1])
			h.position = Place._v(s.at)
			h.rotation_degrees.y = s.yaw
			h.set_meta("room", kind[2])
			add_child(h)
			hangars.append(h)
			for n in range(1, BAYS + 1):  # painted with the number the tower calls it by
				h.show_group("home_%d" % n, n == int(mark[1]))


## All of a bay's rooms and some space to spare, in its own metres.
static func room_of(h: Place) -> AABB:
	return h.get_meta("room")


## Draws the rooms of only those hangars that can be seen from `eye`. A hangar is seen from inside it and from
## before its door, which has windows. Every door faces away from the hub, so no hangar can be seen from another.
func look_from(eye: Vector3) -> void:
	var home: Place = null
	for h in hangars:
		if room_of(h).has_point(h.to_local(eye)) and (home == null or h.to_local(eye).length() < home.to_local(eye).length()):
			home = h  # the nearest, because the room to spare overlaps at the corners
	var out := hall.to_local(eye)
	var in_hall := HALL_ROOM.has_point(out)  # its windows look down the axle, where no hangar is
	for h in hangars:
		h.show_inside(h == home if home else not in_hall and h.to_local(eye).z < room_of(h).position.z + 3.0)
	hall.show_inside(in_hall or (home == null and out.x < 0.0 and out.length() < HALL_SEEN))
	for p in hall._reflections:  # the wheel turns them, and each time one moves it is drawn again
		p.visible = in_hall
	hub.visible = home == null and not in_hall  # behind the back wall


## Angle is zero at time zero and grows about +Y, the same as Body 6.
func set_time(seconds: float) -> void:
	if turns:
		rim.rotation.y = fposmod(seconds, TURN_SECONDS) / TURN_SECONDS * TAU
