class_name LoopLayer
extends RefCounted
## One looping sound whose level glides. It stops, and costs nothing, once it has faded out.

const SILENT := 0.002

var level := 0.0
var player: Node
var _id: String
var _rise: float
var _fall: float
var _gain: float


## `player` is an AudioStreamPlayer or AudioStreamPlayer3D. Times are seconds from nothing to full.
func _init(parent: Node, id: String, placed := false, rise := 0.25, fall := 0.4) -> void:
	var item := SoundBank.shared().items[id]
	_id = id
	_rise = rise
	_fall = fall
	_gain = item["gain"]
	if placed:
		var p := AudioStreamPlayer3D.new()
		p.unit_size = maxf(item["radius"], 1.0)
		p.max_distance = p.unit_size * 60.0
		p.attenuation_filter_cutoff_hz = 9000.0
		p.add_to_group(AudioDirector.PLACED)
		player = p
	else:
		player = AudioStreamPlayer.new()
	player.name = id.replace("/", "_")
	player.stream = SoundBank.shared().stream(id)
	player.bus = item["bus"]
	parent.add_child(player)


func to(target: float, dt: float, pitch := 1.0) -> void:
	level = move_toward(level, target, dt / (_rise if target > level else _fall))
	if is_nan(level):
		level = 0.0 # or it would never be a number again
	if level <= SILENT or (player is AudioStreamPlayer3D and not player.global_transform.is_finite()):
		if player.playing:
			player.stop()
		return
	if not player.playing:
		# A random start stops two ships, or two layers, from ever lining up.
		player.play(randf() * player.stream.get_length())
	player.volume_db = AudioMix.to_db(level) + _gain
	player.pitch_scale = maxf(pitch, 0.05)
	if AudioDirector.current:
		var at: Variant = (player as AudioStreamPlayer3D).global_position if player is AudioStreamPlayer3D else null
		AudioDirector.current.describe(_id, at, player.volume_db)
