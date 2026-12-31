class_name PlacedSound
extends Node3D
## A sound that belongs to a spot in a place: a steam vent, a passing tram, tools in a far corner.
## Put it in the scene and set `sound`. Loops play all the time; others repeat after a random wait.

@export var sound := "vantry/steam"
@export var shortest_wait := 8.0
@export var longest_wait := 25.0
@export var extra_db := 0.0

var _left := 0.0
var _loop: LoopLayer


func _ready() -> void:
	if not SoundBank.shared().has(sound):
		push_warning("no sound called " + sound)
		set_process(false)
		return
	_left = randf_range(0.0, longest_wait)
	if SoundBank.shared().items[sound]["loop"]:
		_loop = LoopLayer.new(self, sound, true, 1.0, 1.0)


func _process(dt: float) -> void:
	if _loop:
		_loop.to(db_to_linear(extra_db), dt)
		return
	_left -= dt
	if _left <= 0.0 and AudioDirector.current:
		_left = randf_range(shortest_wait, longest_wait)
		AudioDirector.current.play_at(sound, global_position, extra_db)
