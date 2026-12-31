class_name SoundBank
extends RefCounted
## Finds sounds by id, such as "step/dust_walk". The lists are written by art/audio.

const FOLDER := "res://assets/audio/"
const LISTS := ["ship", "world", "music", "voice", "more", "combat", "fight"]

static var _shared: SoundBank

var items: Dictionary[String, Dictionary] = {}
var _streams: Dictionary[String, AudioStream] = {}
var _last: Dictionary[String, int] = {}


static func shared() -> SoundBank:
	if _shared == null:
		_shared = SoundBank.new()
	return _shared


func _init() -> void:
	for list: String in LISTS:
		var data: Variant = JSON.parse_string(FileAccess.get_file_as_string(FOLDER + list + ".json"))
		if data is Dictionary:
			for id: String in data:
				items[id] = data[id]
		else:
			push_error("sound list %s.json is missing or broken" % list)


func has(id: String) -> bool:
	return items.has(id)


## One take of a sound, never the same take twice running. Null if there is no such sound.
func stream(id: String) -> AudioStream:
	if not items.has(id):
		push_warning("no sound called " + id)
		return null
	var files: Array = items[id]["files"]
	var pick := 0
	if files.size() > 1:
		pick = randi() % (files.size() - 1)
		if pick >= _last.get(id, files.size()):
			pick += 1
		_last[id] = pick
	return _load(files[pick], items[id]["loop"])


func _load(file: String, loop: bool) -> AudioStream:
	if not _streams.has(file):
		var s: AudioStream = load(FOLDER + file)
		if s is AudioStreamOggVorbis:
			s.loop = loop
		_streams[file] = s
	return _streams[file]
