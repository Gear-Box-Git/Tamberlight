class_name CorrinRing
extends Node3D
## The outside of Corrin Ring: the still hub and the turning wheel. Origin at the hub centre.
## Add one, then call set_time() every frame with the shared game time so all players agree.

const TURN_SECONDS := 30.0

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
	for s: Dictionary in hub.data.spawns:
		if s.name.begins_with("hangar_origin_") and int(s.name.get_slice("_", 2)) <= homes:
			var h := Place.new()
			h.place = "corrin_hangar"
			h.position = Place._v(s.at)
			h.rotation_degrees.y = s.yaw
			add_child(h)
			hangars.append(h)


## Angle is zero at time zero and grows about +Y, the same as Body 6.
func set_time(seconds: float) -> void:
	rim.rotation.y = fposmod(seconds, TURN_SECONDS) / TURN_SECONDS * TAU
