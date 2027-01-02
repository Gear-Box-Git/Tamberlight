class_name VoiceChat
extends Node
## Talking to people near you, and to those far off by radio. The microphone is open only while you talk, and for a short while
## after, because opening it takes long enough to lose the first word.

const RATE := 48000.0
const MOUTH := Vector3(0, 1.6, 0)
## Seconds the microphone stays open after the talk key is let go. Nothing it hears then is used.
const LINGER := 20.0
const MICROPHONE := "Microphone"
## Someone in a helmet, or heard from inside one.
const HELMET := "Voice_helmet"
## Everyone heard by radio. AudioDirector makes this bus for the volume setting, and here it gets its sound.
const RADIO := "Radio"
## Seconds of the click at each end of somebody's words, and how loud it is.
const CLICK := 0.035
const CLICK_LEVEL := 0.12

var ui: Node
var entities: Node3D
var _mic: AudioStreamPlayer
var _capture: AudioEffectCapture
var _idle := 0.0
var _talking := false
var _shown := 0.0 # seconds your own mark stays up
## Each person who talks: an AudioStreamPlayer3D at their head, or an AudioStreamPlayer for the radio.
var _speakers: Dictionary[int, Node] = {}
var _clicks: AudioStreamPlayer
var _by_radio := false # whether our own words go out by radio now
var _tuned := -1 # the open channel the server was last told of
## The Game autoload, or something that stands in for it in a test.
var game: Object
## Seconds of sound handed over in advance. Grows on computers where that runs out between frames.
var _ahead := 0.05


func _init(from: Node, all: Node3D) -> void:
	ui = from
	entities = all
	game = Game


func _ready() -> void:
	process_mode = Node.PROCESS_MODE_ALWAYS
	var i := _bus(MICROPHONE, "Master")
	AudioServer.set_bus_mute(i, true)
	_capture = AudioEffectCapture.new()
	AudioServer.add_bus_effect(i, _capture)
	i = _bus(HELMET, "Voice")
	_narrow(i, 450.0, 2800.0)
	i = _bus(RADIO, "Voice")
	# Narrower than a helmet, pressed to one loudness and a little rough, as a small set sounds.
	_narrow(i, 500.0, 2600.0)
	var press := AudioEffectCompressor.new()
	press.threshold = -24.0
	press.ratio = 6.0
	press.gain = 6.0
	AudioServer.add_bus_effect(i, press)
	var rough := AudioEffectDistortion.new()
	rough.mode = AudioEffectDistortion.MODE_OVERDRIVE
	rough.drive = 0.15
	rough.post_gain = -2.0
	AudioServer.add_bus_effect(i, rough)
	_clicks = AudioStreamPlayer.new()
	_clicks.stream = _click()
	_clicks.bus = RADIO
	_clicks.max_polyphony = 4
	add_child(_clicks)
	UiSettings.shared().changed.connect(_setting)
	for key: String in ["vol_radio", "write_speech"]:
		_setting(key)
	game.connected.connect(func(_you: int) -> void: _tuned = 0) # a server knows of no channel until it is told


func _setting(key: String) -> void:
	var s := UiSettings.shared()
	match key:
		"vol_radio", "radio_mute":
			var v: float = s.get_value("vol_radio")
			var i := AudioServer.get_bus_index(RADIO)
			AudioServer.set_bus_volume_db(i, linear_to_db(maxf(v, 0.0001)))
			AudioServer.set_bus_mute(i, v <= 0.0 or s.get_value("radio_mute"))
		"write_speech":
			var on: bool = s.get_value("write_speech")
			game.write_speech(on)
			if on and not game.can_write_speech():
				ui.state.notice.emit("This download cannot write down speech: a file is missing", "attention")


func _process(dt: float) -> void:
	_tune()
	_listen(dt)
	_play()
	var names: Array = []
	var on := {}
	if _shown > 0.0:
		names.append("You")
		if _by_radio:
			on["You"] = UiRadio.words(UiRadio.chosen(ui.state))
	for id in _speakers:
		var who: String = ui.link.name_of(id)
		names.append(who)
		if _is_radio(_speakers[id]):
			on[who] = UiRadio.heard(game.heard_on(id))
		if ui.link.names.has(id) or ui.link.callsigns.has(id):
			ui.link.heard[id] = who
	ui.state.talking = names
	ui.state.talking_on = on


## Tells the server which open channel we are on, once we are in and whenever that changes.
func _tune() -> void:
	var to := UiRadio.number()
	if not ui.state.connected or _tuned == to or _tuned < 0:
		return
	_tuned = to
	game.request({"type": "Tune", "to": to if to > 0 else null})


func _listen(dt: float) -> void:
	_shown = maxf(_shown - dt, 0.0)
	var mode: String = UiSettings.shared().get_value("voice_mode")
	var here: bool = ui.state.connected and mode != "off"
	var near: bool = here and (mode == "open" or Input.is_action_pressed("talk"))
	var channel: Variant = UiRadio.chosen(ui.state) if here and Input.is_action_pressed("radio") else null
	if here and channel == null and Input.is_action_just_pressed("radio"):
		var key := UiBindings.shared().glyph("radio_pick", ui.controls.device)
		ui.state.notice.emit("%s. Set the radio with %s" % [UiRadio.why_not(), key], "attention")
	_go_over(near, channel)
	var want: bool = near or channel != null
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
			game.stop_talking()
		_capture.clear_buffer()
		if _idle > LINGER or not here:
			_mic.queue_free()
			_mic = null
	_talking = want


## Our words go to people near, by radio, or both.
func _go_over(near: bool, channel: Variant) -> void:
	var read := UiGameLink.variant(channel) if channel != null else ["", {}]
	game.talk_over(near, read[0], int(read[1].get("value", 0)))
	if (channel != null) != _by_radio:
		_by_radio = channel != null
		_clicks.play()


## What the microphone heard while the player talks.
func hear(sound: PackedVector2Array, rate: float) -> void:
	if not sound.is_empty() and game.talk(sound, rate):
		_shown = 0.3


func _play() -> void:
	var talkers: PackedInt64Array = game.talkers()
	for id in talkers:
		var radio: bool = not game.heard_on(id) in ["", "Nearby"]
		if _speakers.has(id) and _is_radio(_speakers[id]) != radio:
			_drop(id)
		if not _speakers.has(id):
			_speakers[id] = _speaker(radio)
			if radio:
				_clicks.play()
	var ears := get_viewport().get_camera_3d()
	for id: int in _speakers.keys():
		var s := _speakers[id]
		if not id in talkers or not (_is_radio(s) or entities.people.has(id)):
			_drop(id)
			continue
		if not _is_radio(s):
			var rig: Node3D = entities.people[id]
			s.global_position = rig.global_transform * MOUTH
			if ears:
				s.volume_db = linear_to_db(maxf(game.voice_level(s.global_position.distance_to(ears.global_position)), 0.0001))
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
		out.push_buffer(game.voice_of(id, out.get_frames_available()))


func _is_radio(speaker: Node) -> bool:
	return speaker is AudioStreamPlayer


func _drop(id: int) -> void:
	if _is_radio(_speakers[id]):
		_clicks.play()
	_speakers[id].queue_free()
	_speakers.erase(id)


func _speaker(radio: bool) -> Node:
	var sound := AudioStreamGenerator.new()
	sound.mix_rate = RATE
	sound.buffer_length = _ahead
	if radio:
		var flat := AudioStreamPlayer.new()
		flat.stream = sound
		flat.bus = RADIO
		add_child(flat)
		return flat
	var s := AudioStreamPlayer3D.new()
	s.stream = sound
	s.attenuation_model = AudioStreamPlayer3D.ATTENUATION_DISABLED
	s.attenuation_filter_db = 0.0
	s.add_to_group(AudioDirector.PLACED)
	add_child(s)
	return s


## A soft burst of noise that dies away, as a set makes when it opens and shuts.
static func _click() -> AudioStreamWAV:
	var chance := RandomNumberGenerator.new()
	chance.seed = 7
	var data := PackedByteArray()
	var many := int(RATE * CLICK)
	data.resize(many * 2)
	for i in many:
		var left := 1.0 - float(i) / many
		data.encode_s16(i * 2, int(chance.randf_range(-1.0, 1.0) * left * left * minf(i / 48.0, 1.0) * CLICK_LEVEL * 32767.0))
	var w := AudioStreamWAV.new()
	w.format = AudioStreamWAV.FORMAT_16_BITS
	w.mix_rate = int(RATE)
	w.data = data
	return w


## Lets only these heights of sound through.
func _narrow(bus: int, from: float, to: float) -> void:
	var low := AudioEffectHighPassFilter.new()
	low.cutoff_hz = from
	AudioServer.add_bus_effect(bus, low)
	var high := AudioEffectLowPassFilter.new()
	high.cutoff_hz = to
	AudioServer.add_bus_effect(bus, high)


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
