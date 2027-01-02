extends UiTest
## Friends, party and company.

const Menus := preload("res://ui/tests/test_menus.gd")
const GROUPS: Array[String] = [UiPeopleScreen.WAITING, UiPeopleScreen.PARTY, UiPeopleScreen.FRIENDS, UiPeopleScreen.NEAR,
	UiPeopleScreen.LESSONS, UiPeopleScreen.MET, UiPeopleScreen.COMPANY, UiPeopleScreen.HANGAR, UiPeopleScreen.RANKS, UiPeopleScreen.BLOCKED]


class FakeGame:
	extends RefCounted
	var asked: Array = []
	func request(a: Dictionary) -> int:
		asked.append(a.get("value"))
		return 1
	func mark_here(_label: String) -> int:
		asked.append("mark")
		return 1


## Keeps the whole request, to see what kind it was sent as.
class GiftGame:
	extends RefCounted
	var sent: Array
	func _init(into: Array) -> void:
		sent = into
	func request(a: Dictionary) -> int:
		sent.append(a)
		return sent.size()


func _people(facts := UiDemo.social()) -> UiPeopleScreen:
	var m: UiTest = Menus.new()
	m.tree = tree
	var s := UiPeopleScreen.new()
	await m._open(s)
	s.link.game = FakeGame.new()
	s.link.names = {11: "Sam", 12: "Ari", 14: "Teo"}
	s.link.me = 11
	s.state.take({"money": 8450, "connected": true, "social": facts})
	await frames(2)
	s.first_focus()
	await frames(1)
	return s


func _menus(call: Callable) -> void:
	var m: UiTest = Menus.new()
	m.tree = tree
	call.call(m)
	failures.append_array(m.failures)


func _shut(s: UiPeopleScreen) -> void:
	_menus(func(m: UiTest) -> void: m._shut(s))


func _go(s: UiPeopleScreen, group: String, row := "") -> void:
	s._pick_group(group)
	if row != "":
		for c in s._rows.get_children():
			if c.get_meta("key", "") == row:
				c.grab_focus() # as moving to it does


func _buttons(s: UiPeopleScreen) -> Array:
	return s._foot.get_children().filter(func(c: Node) -> bool: return c is Button).map(func(b: Button) -> String: return b.text)


func _press(s: UiPeopleScreen, words: String) -> void:
	for c in s._foot.get_children():
		if c is Button and c.text.begins_with(words) and not c.disabled:
			c.pressed.emit()
			return
	check(false, "no button '%s' in %s" % [words, _buttons(s)])


## The first such button in the page itself, not under it.
func _press_in(s: UiPeopleScreen, words: String) -> void:
	for c: Button in s._detail.find_children("*", "Button", true, false):
		if c.text == words:
			c.pressed.emit()
			return
	check(false, "no button '%s' in the page" % words)


func _asked(s: UiPeopleScreen) -> Variant:
	return s.link.game.asked[-1] if not s.link.game.asked.is_empty() else null


func test_questions_come_first_and_get_answers() -> void:
	var s := await _people()
	same(s.group, UiPeopleScreen.WAITING, "opens on what waits")
	same(s._rows.get_child_count(), 2, "a friend and a party")
	_press(s, "Say yes")
	same(_asked(s), {"type": "Befriend", "value": {"type": "Known", "value": 5}}, "the request")
	check(s.waiting, "waits for the answer")
	s.link._on_reply(1, "")
	check(not s.waiting, "a plain yes is an answer")
	_go(s, UiPeopleScreen.WAITING, "party:72")
	_press(s, "Join")
	same(_asked(s), {"type": "AnswerParty", "party": 72, "yes": true}, "joins that party")
	s.link._on_reply(2, "Gone")
	same(s.answer, "That party does not ask any more.", "a refusal shows by the button")
	_shut(s)


func test_a_friend_by_name() -> void:
	var s := await _people()
	_go(s, UiPeopleScreen.FRIENDS, "add")
	for c in s._foot.get_children():
		if c is LineEdit:
			c.text = "Juno"
			c.text_changed.emit("Juno")
	s.state.take({"social": UiDemo.social().merged({"lends": true}, true)})
	same(s._foot.get_children().filter(func(c: Node) -> bool: return c is LineEdit)[0].text, "Juno", "news does not wipe what was typed")
	_press(s, "Ask them")
	same(_asked(s), {"type": "Befriend", "value": {"type": "Named", "value": "Juno"}}, "the request")
	s.link._on_reply(1, "Gone")
	check(s.answer.begins_with("Nobody with that name is known here."), "says what was wrong: %s" % s.answer)
	_shut(s)


func test_only_what_you_may_do_is_offered() -> void:
	var s := await _people()
	_go(s, UiPeopleScreen.PARTY, "who:2")
	check("Send away" in _buttons(s) and "Make them the leader" in _buttons(s), "the leader leads")
	check(not "Ask to be friends" in _buttons(s), "friends already")
	var facts := UiDemo.social()
	facts["parties"][0]["leader"] = 2
	facts["roster"]["members"][0]["rank"] = 2
	facts["roster"]["members"][2]["rank"] = 0
	s.state.take({"social": facts})
	_go(s, UiPeopleScreen.PARTY, "who:2")
	check(not "Send away" in _buttons(s), "others do not")
	_go(s, UiPeopleScreen.NEAR, "near:14")
	check(not "Invite to your party" in _buttons(s) and not "Invite to Lamp and Line" in _buttons(s), "nor invite")
	_go(s, UiPeopleScreen.COMPANY, "who:2")
	same(_buttons(s), ["Block"], "the lowest rank does nothing to others")
	_go(s, UiPeopleScreen.COMPANY, "own")
	check("Leave the company" in _buttons(s) and not "End the company" in _buttons(s), "leaves, but cannot end it")
	_shut(s)


func _hangar(rank: int, here := true) -> UiPeopleScreen:
	var facts := UiDemo.social()
	facts["roster"]["members"][0]["rank"] = rank
	facts["roster"]["members"][2]["rank"] = 2 - rank
	facts["roster"]["ranks"][2]["may"] = ["Use"]
	facts["roster"]["here"] = here
	var s := await _people(facts)
	_go(s, UiPeopleScreen.HANGAR)
	return s


func _texts(s: UiPeopleScreen) -> String:
	return " ".join(PackedStringArray(s.find_children("*", "Label", true, false).map(func(l: Label) -> String: return l.text)))


func test_the_hangar_says_where_each_ship_is_and_who_flies_it() -> void:
	var s := await _hangar(0)
	same(s.listed(UiPeopleScreen.HANGAR).size(), 5, "three ships and two bases")
	check("Ari uses it" in _texts(s) and "In the store at Corrin Ring" in _texts(s) and "At stake in a war" in _texts(s), "a line for each: %s" % _texts(s))
	_go(s, UiPeopleScreen.HANGAR, "ship:601")
	check("At Corrin Ring" in _texts(s), "where it is")
	check(s._foot.get_children().any(func(c: Node) -> bool: return c is Button and c.text == "Take it for yourself" and c.disabled), "not while somebody flies it")
	_go(s, UiPeopleScreen.HANGAR, "ship:603")
	same(_buttons(s), [], "nobody moves one that is at stake")
	_go(s, UiPeopleScreen.HANGAR, "ship:602")
	_press(s, "Take it for yourself")
	same(_asked(s), null, "asks first")
	s._confirm.yes.pressed.emit()
	same(_asked(s), {"type": "War", "value": {"type": "TakeShip", "value": "602"}}, "now")
	s.link._on_reply(1, "Busy")
	check("Somebody uses that ship" in s.answer, "why not: %s" % s.answer)
	_shut(s)


func test_the_hangar_shows_only_the_buttons_of_your_rank() -> void:
	var s := await _hangar(2)
	_go(s, UiPeopleScreen.HANGAR, "ship:602")
	same(_buttons(s), ["Your ships"], "who may fly it may not take it")
	_go(s, UiPeopleScreen.HANGAR, "base:10")
	same(_buttons(s), ["Your bases"], "nor name a station")
	_shut(s)
	s = await _hangar(1)
	_go(s, UiPeopleScreen.HANGAR, "ship:602")
	same(_buttons(s), [], "nor fly it without the right")
	_shut(s)
	s = await _hangar(0, false)
	_go(s, UiPeopleScreen.HANGAR, "ship:602")
	same(_buttons(s), [], "nothing from another copy of the world")
	check("another copy of the world" in _texts(s), "and it says why")
	_go(s, UiPeopleScreen.HANGAR, "base:10")
	_press(s, "Call it the company's station")
	same(_asked(s), {"type": "SetStation", "value": 10}, "but naming the station works from there")
	s.link._on_reply(1, "")
	_go(s, UiPeopleScreen.HANGAR, "base:9")
	_press(s, "Do not call it the station any more")
	same(_asked(s), {"type": "SetStation", "value": null}, "and taking that back")
	_shut(s)


func test_blocking_asks_first() -> void:
	var s := await _people()
	_go(s, UiPeopleScreen.NEAR, "near:14")
	_press(s, "Block")
	same(_asked(s), null, "not yet")
	s._confirm.yes.pressed.emit()
	same(_asked(s), {"type": "Block", "who": {"type": "Near", "value": 14}, "yes": true}, "now")
	_shut(s)


func test_money_is_given_only_after_asking() -> void:
	var s := await _people()
	s.state.take({"deals": {"open": true}})
	var sent: Array = []
	s.link.game = GiftGame.new(sent)
	_go(s, UiPeopleScreen.NEAR, "near:14")
	_press(s, "Give them 100 credits")
	same(sent, [], "not before they say yes")
	s._confirm.yes.pressed.emit()
	same(sent, [{"type": "Deal", "value": {"type": "Pay", "to": 14, "amount": 100}}], "sent as trade")
	check(s.waiting, "waits for the answer")
	s.link._on_reply(1, "")
	check(not s.waiting, "a plain yes is an answer")
	for refusal: Array in [["TooFar", "Walk up to them first."], ["NotAllowed", "You cannot give them that."], ["Gone", "They are not here any more."]]:
		_press(s, "Give them")
		s._confirm.yes.pressed.emit()
		s.link._on_reply(2, refusal[0])
		check(s.answer.begins_with(refusal[1]), "%s: %s" % [refusal[0], s.answer])
	_shut(s)


func test_money_goes_only_to_someone_in_sight() -> void:
	var s := await _people()
	s.state.take({"deals": {"open": true}})
	s.link.names[102] = "Ari" # the demo's friend record has a body of its own
	var offered := func() -> bool: return _buttons(s).any(func(b: String) -> bool: return b.begins_with("Give them"))
	_go(s, UiPeopleScreen.FRIENDS, "who:2")
	check(offered.call(), "a friend in sight")
	_go(s, UiPeopleScreen.PARTY, "who:2")
	check(offered.call(), "and in the party")
	_go(s, UiPeopleScreen.PARTY, "who:1")
	check(not offered.call(), "not yourself")
	_go(s, UiPeopleScreen.FRIENDS, "who:4")
	check(not offered.call(), "not a friend who is away")
	_go(s, UiPeopleScreen.PARTY, "who:3")
	check(not offered.call(), "nor a mate out of sight")
	_shut(s)


func test_giving_needs_the_money_and_trade() -> void:
	var s := await _people()
	var give := func() -> Button:
		for c in s._foot.get_children():
			if c is Button and c.text.begins_with("Give them"):
				return c
		return null
	_go(s, UiPeopleScreen.NEAR, "near:14")
	check(give.call().disabled, "trade is off here")
	s.state.take({"deals": {"open": true}})
	_go(s, UiPeopleScreen.FRIENDS)
	_go(s, UiPeopleScreen.NEAR, "near:14")
	check(not give.call().disabled, "trade is on")
	s.state.take({"money": 50})
	await frames(2)
	check(give.call().disabled, "more than they have")
	_shut(s)


func test_a_rank_keeps_its_other_facts_when_one_changes() -> void:
	var s := await _people()
	_go(s, UiPeopleScreen.RANKS, "rank:1")
	_press(s, "Invite people: yes")
	same(_asked(s), {"type": "EditRank", "rank": 1, "to": {"name": "Officer", "may": ["Dismiss", "Ranks", "Spend"], "daily": 2000}}, "the request")
	_shut(s)


func test_marks_and_money() -> void:
	var s := await _people()
	_go(s, UiPeopleScreen.PARTY, "own")
	_press(s, "Mark where you are")
	same(_asked(s), "mark", "marks")
	check(s.waiting, "and waits")
	s.link._on_reply(1, "")
	_go(s, UiPeopleScreen.COMPANY, "own")
	_press(s, "Put 100")
	same(_asked(s), {"type": "PayIn", "value": 100}, "pays in")
	s.link._on_reply(2, "")
	s.link.on_event({"type": "CompanyChanged"})
	same(_asked(s), "ShowCompany", "looks up the bank again")
	_shut(s)


func test_someone_new_to_a_company_asks_for_its_list_once() -> void:
	var facts := UiDemo.social()
	var roster: Dictionary = facts["roster"]
	facts.erase("roster")
	var none := facts.duplicate()
	none["company"] = null
	var s := await _people(none)
	same(s.link.game.asked.count("ShowCompany"), 0, "no company, nothing to ask")
	s.state.take({"social": facts})
	s.state.take({"social": facts.merged({"lends": true}, true)})
	await frames(2)
	same(s.link.game.asked.count("ShowCompany"), 1, "asks once")
	s.state.take({"social": facts.merged({"roster": roster}, true)})
	await frames(2)
	_go(s, UiPeopleScreen.COMPANY, "own")
	check("End the company" in _buttons(s), "and shows it")
	_shut(s)


func test_whoever_bothers_you_can_be_blocked() -> void:
	var s := await _people()
	_go(s, UiPeopleScreen.WAITING, "party:72")
	_press(s, "Block")
	s._confirm.yes.pressed.emit()
	same(_asked(s), {"type": "Block", "who": {"type": "Known", "value": 7}, "yes": true}, "who sent it")
	s.link._on_reply(1, "")
	for at: Array in [[UiPeopleScreen.PARTY, "who:3"], [UiPeopleScreen.COMPANY, "who:4"]]:
		_go(s, at[0], at[1])
		check("Block" in _buttons(s), "in %s too" % at[0])
	_shut(s)


func test_shares_are_sent_once_they_are_chosen() -> void:
	var s := await _people()
	_go(s, UiPeopleScreen.PARTY, "who:3")
	for n in 3:
		for c in s._foot.get_children():
			if c is UiAmount:
				c.step(1)
	same(_asked(s), null, "not at every step")
	_press(s, "Set it to 4")
	same(_asked(s), {"type": "Split", "value": [[1, 1], [2, 2], [3, 4]]}, "all at once")
	_shut(s)


func test_controller_reaches_every_page() -> void:
	for scale: float in [1.0, 2.0]:
		UiSettings.shared().set_value("text_scale", scale)
		var s := await _people()
		for g in GROUPS:
			_go(s, g)
			await frames(2)
			s.first_focus()
			await frames(1)
			_menus(func(m: UiTest) -> void: m._walk(s, "%s at %s" % [g, scale]))
		_shut(s)
	UiSettings.shared().reset()


func test_party_chat_needs_a_party_and_far_friends_have_names() -> void:
	var s := UiState.new()
	var l := UiGameLink.new(s)
	var box := UiChatBox.make(l)
	tree.root.add_child(box)
	box.open()
	var up := InputEventAction.new()
	up.action = "ui_up"
	up.pressed = true
	box._key(up)
	same(box._to.text, "To nearby", "nobody to talk to")
	var down := InputEventAction.new()
	down.action = "ui_down"
	down.pressed = true
	s.take({"crew": [{"name": "Ari", "online": true}], "social": UiDemo.social()})
	box._key(down)
	same(box._to.text, "To party", "now there is")
	var said: Array = []
	s.said.connect(func(d: Dictionary) -> void: said.append(d["who"]))
	l.on_event({"type": "Said", "who": 13, "channel": "Party", "text": "Hello"})
	same(said, ["Juno"], "out of sight, but known")
	box.free()
	l.free()


func test_the_leader_brings_a_party_together_from_two_copies() -> void:
	var s := await _people()
	_go(s, UiPeopleScreen.PARTY, "own")
	check(s.leads(), "ours to lead")
	check(not "Bring everyone together" in _buttons(s), "nobody is away")
	var far: Dictionary = s.party()["members"].filter(func(m: Dictionary) -> bool: return m["who"] != s.me()["you"])[0]
	far["body"] = null
	s.state.take({"crew": [{"name": far["name"], "where": "", "doing": UiWords.ELSEWHERE, "online": true}]})
	s.refresh()
	check(s._place_of(far).to_lower().ends_with("another copy of the world"), "not offline: %s" % s._place_of(far))
	_go(s, UiPeopleScreen.PARTY, "own")
	_press(s, "Bring everyone together")
	same(_asked(s), "Reunite", "asks the server")
	var told: Array = []
	s.state.notice.connect(func(words: String, _tone: String) -> void: told.append(words))
	s.link.on_event({"type": "Called", "waiting": [["Ari", "Fighting"]]})
	s.link.on_event({"type": "Called", "waiting": []})
	same(told, ["Not everyone can come yet. Ari has been in a fight", "Your party is together in one copy of the world"], "who, and why")
	var said: Array = []
	s.state.said.connect(func(d: Dictionary) -> void: said.append([d["who"], d["channel"], d["text"]]))
	s.link.on_event({"type": "CrewSaid", "by": "Ari", "text": "Coming"})
	same(said, [["Ari", "Party", "Coming"]], "party chat crosses over")
	_shut(s)


func test_a_mentor_is_asked_for_found_and_rated() -> void:
	var s := await _people()
	_go(s, UiPeopleScreen.LESSONS, "own")
	_press(s, "Stop teaching")
	same(_asked(s), {"type": "Teach", "value": false}, "no more students")
	s.link._on_reply(1, "")
	_press_in(s, "Take off")
	same(_asked(s), {"type": "WearLook", "value": {"look": "patch_first_lesson", "on": false}}, "one is on")
	s.link._on_reply(1, "")
	_press_in(s, "Put on")
	same(_asked(s), {"type": "WearLook", "value": {"look": "paint_training_stripes", "on": true}}, "the first of the others")
	s.link._on_reply(1, "")
	_go(s, UiPeopleScreen.LESSONS, "taught:3")
	_press(s, "5, very good")
	same(_asked(s), {"type": "Rate", "who": 3, "stars": 5}, "rates")
	s.link._on_reply(1, "")
	# Someone new, in a lesson.
	var facts := UiDemo.social()
	facts["lessons"] = {"asking": false, "teaches": false, "may_teach": false, "paused": false, "now": {"with": {"who": 6, "name": "Pip"}, "teaching": false, "counts": false}, "waiting": [], "mentors": [], "students": 0, "stayed": 0, "stars": null, "looks": []}
	s.state.take({"social": facts})
	_go(s, UiPeopleScreen.LESSONS, "own")
	same(_buttons(s), ["End the lesson"], "nothing else to do in one")
	_press(s, "End the lesson")
	same(_asked(s), "EndLesson", "ends")
	s.link._on_reply(1, "")
	facts["lessons"]["now"] = null
	facts = facts.duplicate(true)
	s.state.take({"social": facts})
	_go(s, UiPeopleScreen.LESSONS, "own")
	_press(s, "Ask for a mentor")
	same(_asked(s), {"type": "AskMentor", "value": true}, "asks")
	s.link._on_reply(1, "")
	var offer: Array = s._foot.get_children().filter(func(c: Node) -> bool: return c is Button and c.text == "Offer to teach")
	check(offer.size() == 1 and offer[0].disabled, "not before ten jobs")
	await _shut(s)


func test_lesson_news_has_words() -> void:
	for teaching in [true, false]:
		for n: Dictionary in [{"type": "Began", "minutes": 20}, {"type": "NotYet"}, {"type": "Counts"}, {"type": "Over", "counted": true}, {"type": "Over", "counted": false}]:
			var words: String = UiWords.lesson(n.merged({"with": "Ann", "teaching": teaching}))[0]
			check(words.contains("Ann"), words)
	var rules := FileAccess.get_file_as_string("res://../data/social/social.ron")
	for look: String in UiWords.LOOKS:
		check(rules.contains('"%s"' % look), look)
		check(EarnedLooks.one([look], look.get_slice("_", 0)) == look, look + " can be worn")
	same(UiWords.lesson({"type": "Earned", "look": "jacket_instructor"})[0], "You earned something for teaching: Instructor's jacket", "named")


func test_a_refusal_shows_even_when_news_came_first() -> void:
	var s := await _people()
	_go(s, UiPeopleScreen.NEAR, "near:14")
	_press(s, "Invite to your party")
	s.state.take({"social": UiDemo.social().merged({"lends": true}, true)})
	check(s.waiting, "news is not the answer")
	s.link._on_reply(1, "NoSpace")
	same(s.answer, "Your party is full, counting those who have not answered yet.", "says why")
	# Without a connection nothing is sent, and it says so at once.
	s.state.retrying = true
	_press(s, "Invite to your party")
	same(s.link.game.asked.size(), 1, "not sent")
	check(not s.waiting and s.answer.begins_with("The connection is lost"), "and not waited for: %s" % s.answer)
	s.state.retrying = false
	_shut(s)


func test_what_cannot_be_done_says_why() -> void:
	var facts := UiDemo.social()
	facts["company"] = null
	facts.erase("roster")
	facts["lessons"]["may_teach"] = false
	var s := await _people(facts)
	var words := func() -> String: return " ".join(PackedStringArray(s._detail.find_children("*", "Label", true, false).map(func(l: Label) -> String: return l.text)))
	var start := func() -> Button: return s._foot.get_children().filter(func(c: Node) -> bool: return c is Button)[0]
	_go(s, UiPeopleScreen.COMPANY, "new")
	check(start.call().disabled and "ten jobs" in words.call(), "too new: %s" % words.call())
	facts = facts.duplicate(true)
	facts["lessons"]["may_teach"] = true
	s.state.take({"social": facts, "money": 4999})
	_go(s, UiPeopleScreen.COMPANY, "new")
	check(start.call().disabled and "enough credits" in s._foot.find_children("*", "Label", true, false).map(func(l: Label) -> String: return l.text).reduce(func(a: String, b: String) -> String: return a + " " + b, ""), "too poor")
	s.state.take({"money": 5000})
	check(not start.call().disabled, "and now it can be done")
	# Somebody away, and a party that somebody else leads.
	facts = facts.duplicate(true)
	for f: Dictionary in facts["friends"]:
		f["online"] = false
		f["body"] = null
	facts["parties"] = []
	s.state.take({"social": facts})
	_go(s, UiPeopleScreen.FRIENDS, "who:%d" % facts["friends"][0]["who"])
	check("They are away" in words.call() and not "Invite to your party" in _buttons(s), "away: %s" % words.call())
	facts = UiDemo.social()
	facts["parties"][0]["leader"] = 2
	s.state.take({"social": facts})
	_go(s, UiPeopleScreen.NEAR, "near:14")
	check("Only the leader" in words.call(), "not the leader: %s" % words.call())
	# A rank that may take money, but none yet.
	facts = UiDemo.social()
	facts["roster"]["members"][0]["rank"] = 1
	facts["roster"]["members"][1]["rank"] = 0
	facts["roster"]["ranks"][1]["daily"] = 50
	s.state.take({"social": facts})
	_go(s, UiPeopleScreen.COMPANY, "own")
	var out: Array = s._foot.get_children().filter(func(c: Node) -> bool: return c is Button and c.text == "Take 100 credits out")
	check(out.size() == 1 and out[0].disabled and "each day" in words.call(), "more than a day's worth: %s" % words.call())
	_shut(s)


func test_no_screen_offers_what_the_server_has_not() -> void:
	var s := await _people()
	for g in GROUPS:
		_go(s, g)
		for key: String in s._rows.get_children().map(func(c: Node) -> String: return c.get_meta("key", "")):
			_go(s, g, key)
			var all := " ".join(PackedStringArray(s._detail.find_children("*", "Label", true, false).map(func(l: Label) -> String: return l.text) + _buttons(s))).to_lower()
			for word in ["declare", "company paint", "paint the company"]:
				check(not word in all, "%s, %s offers \"%s\"" % [g, key, word])
	_shut(s)


func test_alone_there_is_no_friends_page() -> void:
	for solo in [true, false]:
		var state := UiState.new()
		state.solo = solo
		state.social = {"open": not solo}
		var link := UiGameLink.new(state)
		var w := UiWristApps.make(state, link)
		tree.root.add_child(w)
		await frames(1)
		same(w._tabs["Friends"].visible, not solo, "the tab, alone: %s" % solo)
		same("Friends" in w.pages(), not solo, "a page to step to, alone: %s" % solo)
		w.free()
		link.free()


func test_loans_have_words() -> void:
	check("Land within 10 minutes" in UiWords.loan({"type": "Over", "owner": "Ann", "minutes": 10})[0], "over")
	check("Ann's ship" in UiWords.loan({"type": "Towed", "owner": "Ann", "yours": false})[0] and "Your ship" in UiWords.loan({"type": "Towed", "owner": "Ann", "yours": true})[0], "towed")


func test_the_company_list_is_not_waited_for_for_ever() -> void:
	var facts := UiDemo.social()
	facts.erase("roster")
	var s := await _people(facts)
	_go(s, UiPeopleScreen.COMPANY, "own")
	var before: int = s.link.game.asked.count("ShowCompany")
	s._process(UiDealScreen.WAIT_S + 1.0)
	same(s.link.game.asked.count("ShowCompany"), before + 1, "asks once more")
	s._process(UiDealScreen.WAIT_S + 1.0)
	s._process(UiDealScreen.WAIT_S + 1.0)
	same(s.link.game.asked.count("ShowCompany"), before + 1, "and no more by itself")
	check("Ask again" in _buttons(s), "then says so")
	_press(s, "Ask again")
	same(s.link.game.asked.count("ShowCompany"), before + 2, "when asked to")
	_shut(s)


func test_buttons_that_are_off_say_why() -> void:
	var said := func(s: UiPeopleScreen) -> String: return " ".join(s._foot.find_children("*", "Label", true, false).map(func(l: Label) -> String: return l.text))
	var s := await _people()
	_go(s, UiPeopleScreen.WAITING)
	var facts := UiDemo.social()
	facts["offers"] = [{"id": 90, "name": "Other", "tag": "OTH", "by": 5}]
	s.state.take({"social": facts})
	_go(s, UiPeopleScreen.WAITING, "company:90")
	check("company already" in said.call(s), "why Join is off: %s" % said.call(s))
	facts = UiDemo.social()
	facts["company"] = null
	s.state.take({"money": 1, "social": facts})
	_go(s, UiPeopleScreen.COMPANY, "new")
	check("enough credits" in said.call(s), "why Start is off: %s" % said.call(s))
	_shut(s)
