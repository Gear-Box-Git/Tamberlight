extends UiTest
## The radio: its box, its keys, who shows as talking and on what, and the sounds of it as far as can be
## told without ears.


class FakeGame:
	extends Node
	signal connected(you: int)
	var asked: Array = []
	var over: Array = []
	var heard := {} ## id -> what on
	var stopped := 0
	var writes := false
	var can_write := true
	func request(a: Dictionary) -> int:
		asked.append(a)
		return asked.size()
	func talk_over(near: bool, channel: String, number: int) -> void: over = [near, channel, number]
	func talk(_sound: PackedVector2Array, _rate: float) -> bool: return true
	func stop_talking() -> void: stopped += 1
	func talkers() -> PackedInt64Array: return PackedInt64Array(heard.keys())
	func heard_on(id: int) -> String: return heard.get(id, "")
	func voice_of(_id: int, many: int) -> PackedVector2Array:
		var out := PackedVector2Array()
		out.resize(many)
		return out
	func voice_level(_metres: float) -> float: return 1.0
	func write_speech(on: bool) -> void: writes = on
	func can_write_speech() -> bool: return can_write


class FakeUi:
	extends Node
	var state := UiState.new()
	var link := UiGameLink.new(state)
	var controls := UiControls.new()


class People:
	extends Node3D
	var people := {}
	func wears_helmet(_id: int) -> bool: return false


var game: FakeGame
var ui: FakeUi
var people: People
var voice: VoiceChat


func _start() -> void:
	if AudioServer.get_bus_index("Voice") < 0: # AudioDirector makes it in the game
		AudioServer.add_bus()
		AudioServer.set_bus_name(AudioServer.bus_count - 1, "Voice")
	game = FakeGame.new()
	ui = FakeUi.new()
	people = People.new()
	voice = VoiceChat.new(ui, people)
	voice.game = game
	tree.root.add_child(people)
	tree.root.add_child(voice)
	voice.set_process(false)
	ui.state.connected = true
	game.connected.emit(1)


func _end() -> void:
	for a: String in ["talk", "radio"]:
		if InputMap.has_action(a): Input.action_release(a)
	voice.free()
	people.free()
	ui.link.free()
	ui.controls.free()
	ui.free()
	game.free()


func _choose(key: String, to: Variant) -> void:
	check(UiSettings.shared().set_value(key, to), "%s can be %s" % [key, to])


func _act(action: String) -> InputEventAction:
	var e := InputEventAction.new()
	e.action = action
	e.pressed = true
	return e


func test_every_channel_has_words_and_only_those_that_reach_somebody_are_offered() -> void:
	var s := UiState.new()
	same(UiRadio.channels(s), ["Nearby"], "alone")
	same(UiRadio.chosen(s), null, "no party to talk to")
	s.take({"crew": [{"name": "Ari", "online": true}], "social": UiDemo.social()})
	_choose("radio_number", 4)
	same(UiRadio.channels(s).map(UiRadio.words), ["nearby", "party", "company", "channel 4"], "all of them")
	same(UiRadio.chosen(s), "Party", "the party first")
	_choose("radio_channel", "open")
	same(UiRadio.chosen(s), {"type": "Radio", "value": 4}, "as the server has it")
	_choose("radio_number", 0)
	same([UiRadio.chosen(s), UiRadio.why_not()], [null, "Your open channel is switched off"], "and why not")
	same([UiRadio.heard("4"), UiRadio.heard("Party"), UiRadio.words("Radio")], ["channel 4", "party", ""], "the game's own characters have no channel")


func test_text_goes_out_on_every_channel() -> void:
	var s := UiState.new()
	var l := UiGameLink.new(s)
	var sent := FakeGame.new()
	l.game = sent
	s.take({"crew": [{"name": "Ari", "online": true}], "social": UiDemo.social()})
	_choose("radio_number", 12)
	var box := UiChatBox.make(l)
	tree.root.add_child(box)
	var seen: Array = []
	for i in 4:
		box.open()
		seen.append(box._to.text)
		box.edit.text_submitted.emit("Hello")
		box.open()
		box._key(_act("ui_down"))
		box.close()
	same(seen, ["To nearby", "To party", "To company", "To channel 12"], "down goes through them")
	same(sent.asked.map(func(a: Dictionary) -> Variant: return a["channel"]), ["Nearby", "Party", "Company", {"type": "Radio", "value": 12}], "and each is sent as it says")
	box.channel = "Company"
	s.take({"social": {}})
	box.open()
	same(box._to.text, "To nearby", "a company that is gone is not written to")
	box.free()
	l.free()
	sent.free()


func test_lines_say_who_and_on_what() -> void:
	var s := UiState.new()
	var l := UiGameLink.new(s)
	var said: Array = []
	s.said.connect(func(d: Dictionary) -> void: said.append([d["who"], UiRadio.words(d["channel"]), d["kind"]]))
	l.on_event({"type": "OnAir", "who": 90, "name": "Far Away"})
	l.on_event({"type": "Said", "who": 90, "channel": {"type": "Radio", "value": 4}, "text": "Hi", "spoken": false})
	l.on_event({"type": "FirmSaid", "by": "Moss", "text": "Hi"})
	l.on_event({"type": "Said", "who": 90, "channel": "Nearby", "text": "On my way", "spoken": true})
	l.on_event({"type": "Said", "who": 90, "channel": "Party", "text": "On my way", "spoken": true})
	same(said, [["Far Away", "channel 4", "chat"], ["Moss", "company", "chat"], ["Far Away", "nearby", "speech"]], "names, channels, and what was said twice only once")
	var v := UiSpeech.make(s)
	tree.root.add_child(v)
	v.add({"who": "Ari", "text": "Hi", "channel": {"type": "Radio", "value": 4}, "kind": "chat"})
	v.add({"who": "Tower", "text": "Hi", "channel": "Radio", "kind": "speech"})
	same(Array(v.lines()), ["Ari (channel 4)  Hi", "Tower  Hi"], "on the screen")
	v.free()
	l.free()


func test_the_box_sets_the_radio() -> void:
	var s := UiState.new()
	s.take({"crew": [{"name": "Ari", "online": true}]})
	var b := UiRadioBox.make(s)
	tree.root.add_child(b)
	b.open()
	same(b.lines()[0], ["Talk to", "Your party"], "as it was")
	b._gui_input(_act("ui_right"))
	same(b.lines()[0][1], "Your company. You are not in a company", "the next, and that it does nothing")
	for c: String in "123":
		var k := key(KEY_0 + int(c))
		k.unicode = c.unicode_at(0)
		b._gui_input(k)
	same(b.lines()[1], ["Open channel", "123"], "typed")
	b._gui_input(_act("ui_left"))
	same(UiRadio.number(), 122, "one down")
	_choose("radio_number", 0)
	b._gui_input(_act("ui_left"))
	same(UiRadio.number(), 999, "round the end")
	b._gui_input(_act("ui_down"))
	b._gui_input(_act("ui_right"))
	same([b.lines()[2][1], UiSettings.shared().get_value("radio_mute")], ["On", true], "silence")
	b._gui_input(_act("ui_cancel"))
	check(not b.visible, "Esc closes")
	b.free()


func test_the_radio_key_talks_where_it_is_set_to() -> void:
	_start()
	var told: Array = []
	ui.state.notice.connect(func(words: String, _tone: String) -> void: told.append(words))
	voice._process(0.02)
	same(game.over, [false, "", 0], "silent until a key is held")
	Input.action_press("radio")
	voice._process(0.02)
	same([game.over, told.size()], [[false, "", 0], 1], "no party: nothing goes out, and it says so")
	check(told.size() == 1 and told[0].begins_with("You are not in a party"), "why: %s" % [told])
	ui.state.take({"crew": [{"name": "Ari", "online": true}]})
	voice._process(0.02)
	same(game.over, [false, "Party", 0], "to the party, and not to those beside us")
	voice.hear(PackedVector2Array([Vector2.ONE]), 48000.0)
	voice._process(0.02)
	same([ui.state.talking, ui.state.talking_on], [["You"], {"You": "party"}], "shown")
	Input.action_press("talk")
	voice._process(0.02)
	same(game.over, [true, "Party", 0], "both keys, both ways")
	Input.action_release("radio")
	voice._process(0.02)
	same(game.over, [true, "", 0], "near only")
	Input.action_release("talk")
	voice._process(0.02)
	same(game.stopped, 1, "let go")
	_choose("voice_mode", "off")
	Input.action_press("radio")
	voice._process(0.02)
	same(game.over, [false, "", 0], "no microphone, no radio")
	_end()


func test_the_server_hears_of_the_number_after_every_connection() -> void:
	_start()
	voice._process(0.02)
	same(game.asked, [], "off is how it starts")
	_choose("radio_number", 7)
	voice._process(0.02)
	voice._process(0.02)
	game.connected.emit(1)
	voice._process(0.02)
	_choose("radio_number", 0)
	voice._process(0.02)
	same(game.asked, [{"type": "Tune", "to": 7}, {"type": "Tune", "to": 7}, {"type": "Tune", "to": null}], "once for each change and connection")
	_end()


func test_voices_by_radio_come_from_nowhere_and_sound_like_it() -> void:
	_start()
	ui.link.callsigns = {90: "Far Away"}
	ui.link.names = {5: "Ari"}
	people.people[5] = Node3D.new()
	people.add_child(people.people[5])
	game.heard = {90: "4", 5: "Nearby"}
	voice._process(0.02)
	check(voice._speakers[90] is AudioStreamPlayer and voice._speakers[90].bus == VoiceChat.RADIO, "the radio has no place")
	check(voice._speakers[5] is AudioStreamPlayer3D and voice._speakers[5].bus == "Voice", "someone near does")
	check(voice._clicks.playing, "a click as it opens")
	same([ui.state.talking, ui.state.talking_on], [["Far Away", "Ari"], {"Far Away": "channel 4"}], "who, and on what")
	same(UiPartyList.rows(ui.state), [["Far Away", true, "channel 4"], ["Ari", true, ""]], "in the list")
	game.heard[5] = "Party"
	voice._process(0.02)
	check(voice._speakers[5] is AudioStreamPlayer and voice._speakers.size() == 2, "they walk off, and go on by radio, heard once")
	game.heard = {}
	voice._process(0.02)
	same([voice._speakers.size(), ui.state.talking], [0, []], "over")
	var bus := AudioServer.get_bus_index(VoiceChat.RADIO)
	same(AudioServer.get_bus_send(bus), &"Voice", "under the volume of other players")
	check(AudioServer.get_bus_effect_count(bus) == 4 and AudioServer.get_bus_effect(bus, 0) is AudioEffectHighPassFilter and AudioServer.get_bus_effect(bus, 1) is AudioEffectLowPassFilter, "a narrow sound")
	_choose("vol_radio", 0.5)
	check(absf(AudioServer.get_bus_volume_db(bus) - linear_to_db(0.5)) < 0.1 and not AudioServer.is_bus_mute(bus), "its own volume")
	_choose("radio_mute", true)
	check(AudioServer.is_bus_mute(bus), "silenced")
	_choose("vol_radio", 0.8)
	check(AudioServer.is_bus_mute(bus), "and stays so")
	_choose("radio_mute", false)
	check(not AudioServer.is_bus_mute(bus), "until it is not")
	_end()


func test_speech_is_written_down_only_when_asked() -> void:
	_start()
	check(not game.writes, "off at first")
	_choose("write_speech", true)
	check(game.writes, "on")
	_choose("write_speech", false)
	check(not game.writes, "off again")
	var told: Array = []
	ui.state.notice.connect(func(words: String, _tone: String) -> void: told.append(words))
	game.can_write = false
	_choose("write_speech", true)
	same(told.size(), 1, "says when this copy cannot")
	_end()
