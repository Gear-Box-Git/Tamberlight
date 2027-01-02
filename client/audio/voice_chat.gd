class_name VoiceChat
extends Node
## Talking to people near you. The microphone is open only while you talk, and for a short while
## after, because opening it takes long enough to lose the first word.

const RATE := 48000.0
const MOUTH := Vector3(0, 1.6, 0)
## Seconds the microphone stays open after the talk key is let go. Nothing it hears then is used.
const LINGER := 20.0
const MICROPHONE := "Microphone"
## Someone in a helmet, or heard from inside one.
const HELMET := "Voice_helmet"

var ui: Node
var entities: Node3D
var _mic: AudioStreamPlayer
var _capture: AudioEffectCapture
var _idle := 0.0
var _talking := false
var _shown := 0.0 # seconds your own mark stays up
var _speakers: Dictionary[int, AudioStreamPlayer3D] = {}
## Seconds of sound handed over in advance. Grows on computers where that runs out between frames.
var _ahead := 0.05


func _init(from: Node, all: Node3D) -> void:
	ui = from
	entities = all


func _ready() -> void:
	process_mode = Node.PROCESS_MODE_ALWAYS
	var i := _bus(MICROPHONE, "Master")
	AudioServer.set_bus_mute(i, true)
	_capture = AudioEffectCapture.new()
	AudioServer.add_bus_effect(i, _capture)
	i = _bus(HELMET, "Voice")
	var low := AudioEffectHighPassFilter.new()
	low.cutoff_hz = 450.0
	AudioServer.add_bus_effect(i, low)
	var high := AudioEffectLowPassFilter.new()
	high.cutoff_hz = 2800.0
	AudioServer.add_bus_effect(i, high)


func _process(dt: float) -> void:
	_listen(dt)
	_play()
	var names: Array = []
	if _shown > 0.0:
		names.append("You")
	for id in _speakers:
		names.append(ui.link.names.get(id, "Someone"))
		if ui.link.names.has(id):
			ui.link.heard[id] = ui.link.names[id]
	ui.state.talking = names


func _listen(dt: float) -> void:
	_shown = maxf(_shown - dt, 0.0)
	var mode: String = UiSettings.shared().get_value("voice_mode")
	var here: bool = ui.state.connected and mode != "off"
	var want: bool = here and (mode == "open" or Input.is_action_pressed("talk"))
	if want and _mic == null:
		_mic = AudioStreamPlayer.new()
		_mic.stream = AudioStreamMicrophone.new()
		_mic.bus = MICROPHONE
		add_child(_mic)
		_mic.play()
	if _mic == null:
		return
	if want:
		_idle = 0.0
		if not _talking:
			_capture.clear_buffer()
		hear(_capture.get_buffer(_capture.get_frames_available()), AudioServer.get_mix_rate())
	else:
		_idle += dt
		if _talking:
			Game.stop_talking()
		_capture.clear_buffer()
		if _idle > LINGER or not here:
			_mic.queue_free()
			_mic = null
	_talking = want


## What the microphone heard while the player talks.
func hear(sound: PackedVector2Array, rate: float) -> void:
	if not sound.is_empty() and Game.talk(sound, rate):
		_shown = 0.3


func _play() -> void:
	var talkers := Game.talkers()
	for id in talkers:
		if not _speakers.has(id):
			_speakers[id] = _speaker()
	var ears := get_viewport().get_camera_3d()
	for id: int in _speakers.keys():
		if not id in talkers or not entities.people.has(id):
			_speakers[id].queue_free()
			_speakers.erase(id)
			continue
		var s := _speakers[id]
		var rig: Node3D = entities.people[id]
		s.global_position = rig.global_transform * MOUTH
		if ears:
			s.volume_db = linear_to_db(maxf(Game.voice_level(s.global_position.distance_to(ears.global_position)), 0.0001))
		var helmets: bool = entities.wears_helmet(id) or AudioDirector.current and AudioDirector.current.helmet
		s.bus = HELMET if helmets else "Voice"
		if not s.playing:
			s.play()
		var out: AudioStreamGeneratorPlayback = s.get_stream_playback()
		if out.get_skips() > 20 and _ahead < 0.2:
			_ahead *= 1.5
			s.queue_free()
			_speakers.erase(id)
			continue
		out.push_buffer(Game.voice_of(id, out.get_frames_available()))


func _speaker() -> AudioStreamPlayer3D:
	var sound := AudioStreamGenerator.new()
	sound.mix_rate = RATE
	sound.buffer_length = _ahead
	var s := AudioStreamPlayer3D.new()
	s.stream = sound
	s.attenuation_model = AudioStreamPlayer3D.ATTENUATION_DISABLED
	s.attenuation_filter_db = 0.0
	s.add_to_group(AudioDirector.PLACED)
	add_child(s)
	return s


func _bus(called: String, to: String) -> int:
	var i := AudioServer.get_bus_index(called)
	if i < 0:
		AudioServer.add_bus()
		i = AudioServer.bus_count - 1
		AudioServer.set_bus_name(i, called)
	while AudioServer.get_bus_effect_count(i) > 0:
		AudioServer.remove_bus_effect(i, 0)
	AudioServer.set_bus_send(i, to)
	return i
