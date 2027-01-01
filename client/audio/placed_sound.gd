class_name PlacedSound
extends Node3D
## A sound that belongs to a spot in a place: a steam vent, a passing tram, tools in a far corner.
## Put it in the scene and set `sound`. Loops play all the time; others repeat after a random wait.

@export var sound := "vantry/steam"
@export var shortest_wait := 8.0
@export var longest_wait := 25.0
@export var extra_db := 0.0
## Starts only while its parent goes faster than PASSING, as a tram does between stops.
@export var only_moving := false

const PASSING := 5.0  ## Metres a second.

## Walls between it and the player, dB. PlaceSound sets it.
var loss := 0.0
var _left := 0.0
var _loop: LoopLayer
var _player: AudioStreamPlayer3D
var _item: Dictionary
var _was := Vector3.INF


func _ready() -> void:
	if not SoundBank.shared().has(sound):
		push_warning("no sound called " + sound)
		set_process(false)
		return
	_item = SoundBank.shared().items[sound]
	_left = randf_range(0.0, longest_wait)
	if _item["loop"]:
		_loop = LoopLayer.new(self, sound, true, 1.0, 1.0)
		return
	# Its own player, so that it goes where the spot goes.
	_player = AudioStreamPlayer3D.new()
	_player.unit_size = maxf(_item["radius"], 1.0)
	_player.max_distance = _player.unit_size * 40.0
	_player.attenuation_filter_cutoff_hz = 9000.0
	_player.bus = _item["bus"]
	_player.add_to_group(AudioDirector.PLACED)
	add_child(_player)


## Far away it does nothing. What has already started plays out.
func wake(on: bool) -> void:
	if on == is_processing() or _item.is_empty():
		return
	set_process(on)
	_was = Vector3.INF
	if _loop and not on:
		_loop.level = 0.0
		_loop.player.stop()


## Seconds into the sound now playing, or -1.
func at_second() -> float:
	return _player.get_playback_position() if _player and _player.playing else -1.0


func _process(dt: float) -> void:
	if _loop:
		_loop.to(db_to_linear(extra_db + loss) if loss > PlaceSound.SILENT else 0.0, dt)
		return
	if _player == null:
		return
	_player.volume_db = float(_item["gain"]) + extra_db + loss
	if _player.playing:
		return
	_left -= dt
	if _left > 0.0 or (only_moving and not _moves(dt)):
		return
	_left = randf_range(shortest_wait, longest_wait)
	if loss <= PlaceSound.SILENT:
		return
	_player.stream = SoundBank.shared().stream(sound)
	_player.pitch_scale = randf_range(0.96, 1.04)
	_player.play()


## In the parent's own frame, so that the drawn world may jump under it.
func _moves(dt: float) -> bool:
	var now: Vector3 = (get_parent() as Node3D).transform * position
	var gone := now.distance_to(_was)
	_was = now
	return gone > PASSING * dt and gone < 1000.0
