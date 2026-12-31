class_name CorrinRing
extends Node3D
## The outside of Corrin Ring: the still hub and the turning wheel. Origin at the hub centre.
## Add one, then call set_time() every frame with the shared game time so all players agree.

const TURN_SECONDS := 30.0
## All of a hangar with its flat, lift and gallery, and some room to spare, in its own metres.
const HANGAR := AABB(Vector3(-30, -6, -33), Vector3(68, 36, 75))
const DOOR := -30.0  ## A hangar's own z, just inside its main door.

var hub := Place.new()
var rim := Place.new()
## The home hangars, 1 to 4, in order. Set `homes` before adding the node to draw fewer.
var homes := 4
var hangars: Array[Place] = []


func _ready() -> void:
	hub.place = "corrin_hub"
	rim.place = "corrin_rim"
	add_child(hub)
	add_child(rim)
	for g: GeometryInstance3D in rim.find_children("*", "GeometryInstance3D", true, false):
		g.layers = Place.HULL_LAYER  # and nothing else, or the lamps of every hangar draw the wheel into their shadows
	for s: Dictionary in hub.data.spawns:
		if s.name.begins_with("hangar_origin_") and int(s.name.get_slice("_", 2)) <= homes:
			var h := Place.new()
			h.place = "corrin_hangar"
			h.openings = [Vector3.FORWARD, Vector3.RIGHT]  # the main door, and the window of the flat
			h.position = Place._v(s.at)
			h.rotation_degrees.y = s.yaw
			add_child(h)
			hangars.append(h)


## Draws the rooms of only those hangars that can be seen from `eye`. A hangar is seen from inside it and from
## before its door, which has windows. All four doors face away from the hub, so no hangar can be seen from another.
func look_from(eye: Vector3) -> void:
	var home: Place = null
	for h in hangars:
		if HANGAR.has_point(h.to_local(eye)) and (home == null or h.to_local(eye).length() < home.to_local(eye).length()):
			home = h  # the nearest, because the room to spare overlaps at the corners
	for h in hangars:
		h.show_inside(h == home if home else h.to_local(eye).z < DOOR)
	hub.visible = home == null  # behind the back wall


## Angle is zero at time zero and grows about +Y, the same as Body 6.
func set_time(seconds: float) -> void:
	rim.rotation.y = fposmod(seconds, TURN_SECONDS) / TURN_SECONDS * TAU
