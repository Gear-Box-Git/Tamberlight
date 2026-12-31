extends UiTest
## Conversations and the journal of stories.

const Menus := preload("res://ui/tests/test_menus.gd")


class FakeGame:
	extends RefCounted
	var asked: Array = []
	func request(a: Dictionary) -> int:
		asked.append(a)
		return 1
	func seek_story(id: String) -> void:
		asked.append(id)


func _menus(call: Callable) -> void:
	var m: UiTest = Menus.new()
	m.tree = tree
	await call.call(m)
	failures.append_array(m.failures)


func _open(s: UiScreen, story := UiDemo.stories()) -> void:
	await _menus(func(m: UiTest) -> void: await m._open(s))
	s.link.game = FakeGame.new()
	s.state.take({"connected": true, "context": "foot", "story": story})
	await frames(2)


func _shut(s: UiScreen) -> void:
	await _menus(func(m: UiTest) -> void: m._shut(s))


func _words(s: UiTalkScreen) -> Array:
	return s.choices().map(func(b: Button) -> String: return b.text)


func test_talk_goes_line_by_line_and_then_asks() -> void:
	var s := UiTalkScreen.new()
	await _open(s)
	s.hear({"type": "StoryTalk", "who": "Vex", "lines": [{"who": "Vex", "text": "One."}, {"who": "Fitz", "text": "Two."}], "offer": null})
	same(_words(s), ["Go on"], "the first line")
	s.choices()[0].pressed.emit()
	same(_words(s), ["1  Stop, and pull him out of the wreck", "2  Pay for a tug and fly on, 1,200 credits"], "the last line comes with the answers")
	s._input(key(KEY_2))
	same(s.link.game.asked, [{"type": "Story", "value": {"type": "Choose", "option": "pay"}}], "a number key answers")
	check(s.choices().is_empty(), "one answer at a time")
	s.link.answered.emit("NotEnoughMoney")
	same(_words(s).size(), 2, "after a refusal you can choose again")
	check(s.why != "", "and it says why")
	var closed := [false]
	s.closed.connect(func() -> void: closed[0] = true)
	s._input(key(KEY_1))
	var story := UiDemo.stories()
	story["stories"][0]["ask"] = null
	s.state.take({"story": story})
	s.hear({"type": "StoryHeard", "lines": [{"who": "Vex", "text": "You came."}]})
	s.hear({"type": "StoryEnded", "title": "Second Place", "ending": "Side by side", "text": "He waves."})
	same(s.lines[s.at]["text"], "You came.", "the reply to an answer shows first")
	s.choices()[0].pressed.emit()
	same(s.lines[s.at].get("ending"), "Second Place: Side by side", "then how it ends")
	same(_words(s), ["Leave"], "and that is all")
	s.choices()[0].pressed.emit()
	check(closed[0], "leaving closes it")
	await _shut(s)


func test_an_offer_can_be_taken_or_left() -> void:
	var s := UiTalkScreen.new()
	var story := UiDemo.stories()
	story["following"] = null
	await _open(s, story)
	s.hear({"type": "StoryTalk", "who": "Sefa", "lines": [{"who": "Sefa", "text": "Sit."}], "offer": {"id": "find_the_marrow", "title": "Find the Marrow", "summary": "A ship is late.", "begun": false}})
	same(_words(s), ["Hear them out", "Not now"], "the offer")
	s.choices()[0].pressed.emit()
	same(s.link.game.asked, [{"type": "Story", "value": {"type": "Follow", "story": "find_the_marrow"}}], "taken")
	await _shut(s)


func test_silence_after_an_answer_ends_the_talk() -> void:
	var s := UiTalkScreen.new()
	await _open(s)
	var closed := [false]
	s.closed.connect(func() -> void: closed[0] = true)
	s.choices()[0].pressed.emit()
	var story := UiDemo.stories()
	story["stories"][0]["ask"] = null
	s.state.take({"story": story})
	s.link.answered.emit("")
	check(not closed[0], "something may still come")
	s._process(1.0)
	check(closed[0], "nothing came")
	await _shut(s)


func test_journal_shows_every_story_and_follows_one() -> void:
	var s := UiStoriesScreen.new()
	await _open(s)
	s._pick_group("on")
	same(s._rows.get_child_count(), 2, "two going on")
	same(s.chosen, "second_place", "the one you follow comes first")
	s._rows.get_child(1).grab_focus()
	var foot := s._foot.get_children().filter(func(c: Node) -> bool: return c is Button)
	same(foot[0].text, "Follow this story", "another can be followed")
	foot[0].pressed.emit()
	same(s.link.game.asked[-1], {"type": "Story", "value": {"type": "Follow", "story": "cold_hands"}}, "asked for")
	s._pick_group("new")
	foot = s._foot.get_children().filter(func(c: Node) -> bool: return c is Button)
	s.waiting = false
	foot[0].pressed.emit()
	same(s.link.game.asked[-1], "find_the_marrow", "shown the way")
	s._pick_group("ended")
	same(s._rows.get_child_count(), 1, "one is over")
	await _shut(s)


func test_lines_heard_in_passing_come_one_at_a_time() -> void:
	var state := UiState.new()
	var link := UiGameLink.new(state)
	var said: Array = []
	state.said.connect(func(l: Dictionary) -> void: said.append(l["text"]))
	link.on_event({"type": "StoryHeard", "lines": [{"who": "Vex", "text": "One."}, {"who": "Vex", "text": "Two."}]})
	link._speak(0.01)
	link._speak(0.01)
	same(said, ["One."], "the second waits")
	link._speak(20.0)
	same(said, ["One.", "Two."], "until the first has been read")
	link.free()


func test_talk_keeps_out_of_the_middle() -> void:
	for scale in [1.0, 1.75]:
		UiSettings.shared().set_value("text_scale", scale)
		var s := UiTalkScreen.new()
		await _open(s)
		s.hear({"type": "StoryTalk", "who": "Vex", "lines": [{"who": "Vex", "text": "Four tenths behind him, and he's got a hundred less kilos and a much bigger mouth. I can work with that."}], "offer": null})
		await frames(3)
		check(s._panel.get_global_rect().position.y > s.size.y * (0.4 if scale < 1.35 else 0.2), "low on the screen at %s: %s" % [scale, s._panel.get_global_rect()])
		check(s.get_global_rect().encloses(s._panel.get_global_rect()), "and on it")
		await _shut(s)
