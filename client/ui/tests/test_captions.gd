extends UiTest
## Described sounds in the list of speech: no repeats, no more than three, and speech comes first.


func _list() -> UiSpeech:
	UiSettings.shared().set_value("sound_captions", true)
	var v := UiSpeech.make(UiState.new())
	tree.root.add_child(v)
	v.size = Vector2(400, 0)
	return v


func _sound(v: UiSpeech, text: String) -> void:
	v.state.said.emit({"who": "", "text": text, "channel": "", "kind": "sound"})


func _speech(v: UiSpeech, text: String) -> void:
	v.state.said.emit({"who": "Ari", "text": text, "kind": "speech"})


func test_a_sound_is_told_once_and_its_direction_kept_up() -> void:
	var v := _list()
	_sound(v, "Gunshots, behind left")
	for i in 20:
		v.tick(0.15)
		_sound(v, "Gunshots, behind left")
	same(v.lines(), PackedStringArray(["[Gunshots, behind left]"]), "one line, however many shots")
	v.tick(3.5)
	_sound(v, "Gunshots, ahead")
	same(v.lines(), PackedStringArray(["[Gunshots, ahead]"]), "the same line, turned")
	v.tick(3.9)
	same(v.lines().size(), 1, "still there within four seconds")
	v.tick(8.0)
	same(v.lines().size(), 0, "and gone after")
	v.free()


func test_no_more_than_three_sounds_and_speech_wins() -> void:
	var v := _list()
	for text: String in ["Gunshots", "Explosion", "Footsteps", "Air is leaking", "Door opens"]:
		_sound(v, text)
		v.tick(0.1)
	same(v.lines(), PackedStringArray(["[Footsteps]", "[Air is leaking]", "[Door opens]"]), "the three latest")
	for i in 4:
		_speech(v, "line %d" % i)
	same(v.lines().size(), UiSpeech.MOST, "full")
	same(Array(v.lines()).filter(func(l: String) -> bool: return l.begins_with("Ari")).size(), 4, "sounds made way")
	_speech(v, "line 4")
	same(v.lines()[0], "Ari  line 0", "no speech lost to a sound")
	_sound(v, "Explosion")
	same(Array(v.lines()).filter(func(l: String) -> bool: return l.begins_with("Ari")).size(), 5, "a sound does not push speech out")
	same(v.lines().size(), 5, "so it is left out")
	v.free()


func test_speech_shows_before_a_newer_sound_when_there_is_no_room() -> void:
	var v := _list()
	_speech(v, "Hold still")
	_sound(v, "Gunshots")
	v.fit(1.0)
	same(v.lines(), PackedStringArray(["Ari  Hold still"]), "the speech is the one that stays")
	v.free()


func test_off_means_none() -> void:
	var v := _list()
	UiSettings.shared().set_value("sound_captions", false)
	_sound(v, "Gunshots, behind")
	_sound(v, "Stall warning")
	same(v.lines().size(), 0, "nothing")
	v.free()
