class_name CorrinRing
extends Node3D
## The outside of Corrin Ring: the still hub and the turning wheel. Origin at the hub centre.
## Add one, then call set_time() every frame with the shared game time so all players agree.

const TURN_SECONDS := 30.0

var hub := Place.new()
var rim := Place.new()


func _ready() -> void:
	hub.place = "corrin_hub"
	rim.place = "corrin_rim"
	add_child(hub)
	add_child(rim)


## Angle is zero at time zero and grows about +Y, the same as Body 6.
func set_time(seconds: float) -> void:
	rim.rotation.y = fposmod(seconds, TURN_SECONDS) / TURN_SECONDS * TAU
