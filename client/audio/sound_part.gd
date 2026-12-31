class_name SoundPart
extends Node3D
## One subject the director listens for, such as doors or feet. The director adds these by itself.

var director: AudioDirector


## Every tl_core GameEvent, as a dictionary.
func on_event(_e: Dictionary) -> void:
	pass


## Every frame. `me` is Game.local_state(), empty before joining.
func hear(_dt: float, _me: Dictionary) -> void:
	pass


## The player left the world. Drop everything that belongs to it.
func forget() -> void:
	pass
