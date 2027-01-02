class_name RoverSound
extends Node3D
## Every sound one ground rover makes. Add one as a child of the rover's node and call `run` every frame,
## and `knock` when the body or springs take a blow.
##
## Your own rover (you are in it, at the wheel or beside) is felt through the seat, as your steps are
## through your boots: it is on the Foot bus, which only dulls it where there is no air. Anybody else's
## is placed, quieter and duller, and on the World bus, so it needs air to reach you.

## The fastest a rover goes, m/s.
const TOP := 17.0
## Slower than this it stands still, and is silent.
const STILL := 0.1
## The motor never sounds higher than this, as a share of the recording.
const TOP_PITCH := 1.15
## A blow softer than this, m/s, is not heard.
const KNOCK_FROM := 0.6
## Seconds between one knock and the next, so that rough ground does not rattle.
const KNOCK_GAP := 0.2
## Somebody else's rover beside your own, decibels, and how much of its top end is left.
const OTHERS_DB := -6.0
const OTHERS_CUTOFF := 2200.0

var _own := false
var _hum: LoopLayer
var _roll: LoopLayer
var _knocks: Array[Node] = []
var _next := 0
var _wait := 0.0


## `speed` in m/s, less than 0 backwards. `on_ground` 0 to 1. `own`: the player is in this rover.
func run(dt: float, speed: float, on_ground: float, own: bool) -> void:
	var director := AudioDirector.current
	if director == null:
		return
	if own != _own:
		_drop()
		_own = own
	_wait = maxf(_wait - dt, 0.0)
	var fast := absf(speed) if is_finite(speed) else 0.0
	var ground := clampf(on_ground, 0.0, 1.0) if is_finite(on_ground) else 0.0
	var share := minf(fast / TOP, 1.0)
	var heard := 1.0 if own else _carry(director)
	var hum := smoothstep(STILL, 3.0, fast) * lerpf(0.5, 1.0, share) * heard
	var roll := smoothstep(STILL, 2.0, fast) * sqrt(share * ground) * heard
	if _hum == null:
		if hum <= LoopLayer.SILENT:
			return
		_hum = _layer("rover/hum", 0.4, 0.6)
		_roll = _layer("rover/roll", 0.2, 0.3)
	_hum.to(hum, dt, lerpf(0.85, TOP_PITCH, share))
	_roll.to(roll, dt, lerpf(0.9, 1.08, share))


## The body or the springs met something at `hard` m/s.
func knock(hard: float) -> void:
	var director := AudioDirector.current
	if director == null or not is_finite(hard) or hard < KNOCK_FROM or _wait > 0.0:
		return
	var heard := 1.0 if _own else _carry(director)
	if heard <= 0.0 or (not _own and not global_transform.is_finite()):
		return
	_wait = KNOCK_GAP
	if _knocks.size() < 2:
		_knocks.append(_player("rover/knock"))
	_next = (_next + 1) % _knocks.size()
	var p := _knocks[_next]
	var item := SoundBank.shared().items["rover/knock"]
	p.set("stream", SoundBank.shared().stream("rover/knock"))
	p.set("volume_db", float(item["gain"]) + lerpf(-14.0, 0.0, clampf((hard - KNOCK_FROM) / 4.0, 0.0, 1.0)) + AudioMix.to_db(heard))
	p.set("pitch_scale", randf_range(0.95, 1.05))
	p.call("play")
	director.played.emit("rover/knock", null if _own else global_position)


## How much of somebody else's rover reaches the player: nothing through a hull or through space.
func _carry(director: AudioDirector) -> float:
	if director.aboard >= 0 or AudioMix.air_gain(director.air_here) <= 0.0:
		return 0.0
	return db_to_linear(OTHERS_DB)


func _layer(id: String, rise: float, fall: float) -> LoopLayer:
	var layer := LoopLayer.new(self, id, not _own, rise, fall)
	_route(layer.player)
	return layer


func _player(id: String) -> Node:
	var p: Node
	if _own:
		p = AudioStreamPlayer.new()
	else:
		var placed := AudioStreamPlayer3D.new()
		placed.unit_size = maxf(SoundBank.shared().items[id]["radius"], 1.0)
		placed.max_distance = placed.unit_size * AudioDirector.REACH
		placed.add_to_group(AudioDirector.PLACED)
		p = placed
	add_child(p)
	_route(p)
	return p


func _route(p: Node) -> void:
	p.set("bus", &"Foot" if _own else &"World")
	if p is AudioStreamPlayer3D:
		(p as AudioStreamPlayer3D).attenuation_filter_cutoff_hz = OTHERS_CUTOFF


## Somebody got in or out: what played for the one will not do for the other.
func _drop() -> void:
	for layer: LoopLayer in [_hum, _roll]:
		if layer:
			layer.player.queue_free()
	for p in _knocks:
		p.queue_free()
	_knocks.clear()
	_hum = null
	_roll = null
