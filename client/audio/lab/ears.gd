class_name Ears
extends Node
## Listens to the running game for a check: what starts, what is playing, and the mix itself.
## Make one, add it to the tree, then `open()` and `shut()` round each moment.

var heard: Dictionary[String, int] = {}
var _tap := AudioEffectCapture.new()
var _pcm := PackedVector2Array()


func _ready() -> void:
	_tap.buffer_length = 2.0
	AudioServer.add_bus_effect(0, _tap)
	AudioDirector.current.played.connect(func(id: String, _at: Variant) -> void: heard[id] = heard.get(id, 0) + 1)


func _exit_tree() -> void:
	for i in AudioServer.get_bus_effect_count(0):
		if AudioServer.get_bus_effect(0, i) == _tap:
			AudioServer.remove_bus_effect(0, i)
			return


func _process(_dt: float) -> void:
	_pcm.append_array(_tap.get_buffer(_tap.get_frames_available()))


func open() -> void:
	heard.clear()
	_tap.clear_buffer()
	_pcm.clear()


## What was heard since `open`. With `wav`, also saves the mix there, to be measured.
func shut(wav := "") -> Dictionary:
	if wav != "":
		var s := AudioStreamWAV.new()
		var bytes := PackedByteArray()
		bytes.resize(_pcm.size() * 4)
		for i in _pcm.size():
			bytes.encode_s16(i * 4, int(clampf(_pcm[i].x, -1.0, 1.0) * 32767.0))
			bytes.encode_s16(i * 4 + 2, int(clampf(_pcm[i].y, -1.0, 1.0) * 32767.0))
		s.format = AudioStreamWAV.FORMAT_16_BITS
		s.stereo = true
		s.mix_rate = int(AudioServer.get_mix_rate())
		s.data = bytes
		s.save_to_wav(wav)
	return {"seconds": _pcm.size() / AudioServer.get_mix_rate(), "heard": heard.duplicate(), "playing": playing(get_tree().root)}


## Every player under a node that is making sound now: its file, decibels and where it hangs.
static func playing(under: Node) -> Array[String]:
	var out: Array[String] = []
	for kind: String in ["AudioStreamPlayer", "AudioStreamPlayer3D", "AudioStreamPlayer2D"]:
		for p: Node in under.find_children("*", kind, true, false):
			if p.get("playing"):
				out.append("%s %.0f dB (%s)" % [p.stream.resource_path.trim_prefix("res://assets/audio/") if p.stream else "?", p.volume_db, p.get_parent().get_class() if p.get_parent().get_script() == null else p.get_parent().get_script().get_global_name()])
	return out


## For the end of a check: waits until the mixer has let go of every sound, which can take a busy machine
## a while. Godot calls whatever it still holds when it closes an error.
static func let_go(tree: SceneTree) -> void:
	SoundBank._shared = null
	var files: Array[String] = []
	for item: Dictionary in SoundBank.new().items.values():
		for f: String in item["files"]:
			files.append(SoundBank.FOLDER + f)
	var end := Time.get_ticks_msec() + 10000
	while files.any(ResourceLoader.has_cached) and Time.get_ticks_msec() < end:
		await tree.process_frame
