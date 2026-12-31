extends UiTest


class FakeGame:
	extends RefCounted
	signal event(e: Dictionary)
	var sent: Array = []
	var now := {}
	func request(a: Variant) -> void: sent.append(a)
	func local_state() -> Dictionary: return now


func _link() -> UiGameLink:
	var l := UiGameLink.new(UiState.new())
	l.attach(FakeGame.new())
	return l


func test_words() -> void:
	same(UiWords.number(1234567), "1,234,567", "thousands")
	same(UiWords.number(-310), "-310", "negative")
	same(UiWords.distance(6800), "6.8 km", "distance")
	same(UiWords.time_left(260), "4:20", "time")
	same(UiWords.speed(12500), ["12.5", "km/s"], "fast")
	for line in ["TooFast", "Landed", {"Cleared": {"pad": 14}}, {"type": "Queue", "place": 3}]:
		check(UiWords.tower(line) != "", "tower line %s has words" % line)


func test_every_refusal_has_words() -> void:
	for r in ["TooFar", "Busy", "NotAllowed", "NotEnoughMoney", "NoSpace", "Gone", "Invalid"]:
		check(UiWords.REFUSALS.has(r), r)


func test_ship_numbers_from_core_types() -> void:
	var l := _link()
	l.game.now = {"ship": {"name": "Tern 117"}, "ship_visible": {"mode": "Air", "gear": 1.0}, "own_ship": {"fuel": 50.0, "fuel_max": 200.0, "heat": 0.5, "stalling": true}}
	l.pull()
	same(l.state.ship["fuel"], 0.25, "fuel share")
	same(l.state.ship["mode"], "Air", "mode")
	same(l.state.ship["name"], "Tern 117", "name kept")
	l.free()


func test_events() -> void:
	var l := _link()
	var said := []
	var notes := []
	l.state.said.connect(func(x: Dictionary) -> void: said.append(x))
	l.state.notice.connect(func(t: String, _tone: String) -> void: notes.append(t))
	l.game.event.emit({"Spawn": {"id": 4, "item": null, "kind": {"Person": {"name": "Ari"}}, "pose": {}}})
	l.game.event.emit({"Event": {"Said": {"who": 4, "channel": "Nearby", "text": "Hello"}}})
	same(said[0]["who"], "Ari", "speaker name")
	l.game.event.emit({"type": "Paid", "amount": 1200, "balance": 9650})
	same(l.state.money, 9650, "balance comes from the server")
	l.game.event.emit({"Reply": {"seq": 1, "result": {"Err": "TooFar"}}})
	same(notes[-1], "You are too far away.", "refusal in words")
	l.game.event.emit({"type": "Speech", "who": "Moss", "text": "Mind the ramp."})
	same(said[-1]["who"], "Moss", "guide line")
	l.game.event.emit({"type": "Jobs", "offers": [], "active": [], "balance": 500})
	same(l.state.money, 500, "balance with the job list")
	l.game.event.emit({"SomethingNew": {}})
	l.free()


func test_wrong_types_ignored() -> void:
	var s := UiState.new()
	s.take({"markers": "oops", "heading": 90, "unknown_key": 1})
	same(s.markers, [], "bad markers ignored")
	same(s.heading, 90.0, "int accepted for float")


func test_chat_is_trimmed() -> void:
	var l := _link()
	l.say("   ")
	l.say(" hi ")
	same(l.game.sent, [{"type": "Say", "channel": "Nearby", "text": "hi"}], "only real text is sent")
	l.free()
