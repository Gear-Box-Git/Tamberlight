class_name UiSound
extends RefCounted
## Menu sounds and sound descriptions, through the AudioDirector in client/audio.
## Everything here is silent, and safe, when there is no director.

const DIRECTOR := "res://audio/audio_director.gd"

var state: UiState
var director: Object ## tests put a stand-in here
var _script: Script
var _seen: Object


func _init(s: UiState) -> void:
	state = s
	if ResourceLoader.exists(DIRECTOR):
		_script = load(DIRECTOR)
	s.notice.connect(func(_text: String, tone: String) -> void:
		if tone in ["attention", "danger"]:
			play("refuse"))


## Finds the director, which may arrive after us, and listens to its warnings.
func look() -> void:
	if _script != null:
		director = _script.get("current")
	if director == _seen:
		return
	_seen = director
	if is_instance_valid(director) and director.has_signal("captioned"):
		director.connect("captioned", _caption)


## "move", "ok", "back" or "refuse".
func play(what: String) -> void:
	if is_instance_valid(director):
		director.call("play", "ui/" + what)


func _caption(text: String) -> void:
	state.said.emit({"who": "", "text": text, "channel": "", "kind": "sound"})
