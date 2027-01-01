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


func test_no_answer_is_said_and_not_taken_for_yes() -> void:
	var s := UiTalkScreen.new()
	await _open(s)
	var closed := [false]
	s.closed.connect(func() -> void: closed[0] = true)
	s.choices()[0].pressed.emit()
	s._process(9.0)
	check(not closed[0], "it stays open")
	check(_says(s, "No answer yet. You can try again."), "and says so")
	same(s.choices().size(), 2, "to try again")
	await _shut(s)


func test_a_price_you_cannot_meet_is_said_under_its_answer() -> void:
	var s := UiTalkScreen.new()
	await _open(s)
	s.state.take({"money": 100})
	await frames(1)
	var pay: Button = s.choices()[1]
	check(pay.disabled and not s.choices()[0].disabled, "only the one that costs")
	var next := s._words.get_child(pay.get_index() + 1) as Label
	check(next != null and "enough credits" in next.text, "with the reason under it")
	s._input(key(KEY_2))
	check(s.link.game.asked.is_empty(), "its number does nothing")
	s.state.take({"money": 5000})
	await frames(1)
	check(not s.choices()[1].disabled and not _says(s, "enough credits"), "gone once you can")
	# A refusal from the server stands by the answer it was about.
	s.choices()[1].pressed.emit()
	s.link.answered.emit("NotEnoughMoney")
	await frames(1)
	check((s._words.get_child(s.choices()[1].get_index() + 1) as Label).text.contains("enough credits"), "beside the one chosen")
	await _shut(s)


func test_a_talk_with_nothing_in_it_says_so() -> void:
	var s := UiTalkScreen.new()
	await _open(s, {})
	check(_says(s, "nothing to talk about"), "not a blank box")
	await _shut(s)


func test_large_text_keeps_the_speaker_and_the_story_button_in_view() -> void:
	UiSettings.shared().set_value("text_scale", 2.0)
	var story := UiDemo.stories()
	var t := UiTalkScreen.new()
	await _open(t, story)
	var long := "Four tenths behind him, and a much bigger mouth. ".repeat(30)
	t.hear({"type": "StoryTalk", "who": "Vex", "lines": [{"who": "Vex", "text": long}], "offer": null})
	await frames(4)
	check(t._name.is_visible_in_tree() and t._panel.get_global_rect().encloses(t._name.get_global_rect()) and not t._scroll.is_ancestor_of(t._name), "the name stays")
	await _shut(t)
	var s := UiStoriesScreen.new()
	story["stories"][0]["summary"] = long
	await _open(s, story)
	s._pick_group("on")
	await frames(4)
	var foot: Array = s._foot.get_children().filter(func(c: Node) -> bool: return c is Button)
	check(not foot.is_empty() and s.get_global_rect().encloses(foot[0].get_global_rect()), "the button is on the screen")
	var p: Node = foot[0].get_parent()
	while p != s:
		if p is ScrollContainer:
			check(p.get_global_rect().grow(1).encloses(foot[0].get_global_rect()), "and is not scrolled out of sight")
		p = p.get_parent()
	await _shut(s)


func _says(under: Node, words: String) -> bool:
	return under.find_children("*", "Label", true, false).any(func(l: Label) -> bool: return words in l.text)
