extends UiTest
## Wars between companies.

const Menus := preload("res://ui/tests/test_menus.gd")
const People := preload("res://ui/tests/test_people.gd")


func _war(facts := UiDemo.war()) -> UiWarScreen:
	var m: UiTest = Menus.new()
	m.tree = tree
	var s := UiWarScreen.new()
	await m._open(s)
	s.link.game = People.FakeGame.new()
	s.link.names = {11: "Sam", 12: "Ari", 14: "Teo"}
	s.link.me = 11
	s.state.take({"money": 8450, "connected": true, "social": facts})
	await frames(2)
	s.first_focus()
	await frames(1)
	return s


func _shut(s: UiScreen) -> void:
	var m: UiTest = Menus.new()
	m.tree = tree
	m._shut(s)
	failures.append_array(m.failures)


func _pick(s: UiDealScreen, row: String) -> void:
	for c in s._rows.get_children():
		if c.get_meta("key", "") == row:
			c.grab_focus()
			return
	check(false, "no row %s" % row)


func _buttons(s: UiDealScreen) -> Array:
	return s._foot.get_children().filter(func(c: Node) -> bool: return c is Button).map(func(b: Button) -> String: return b.text)


func _press(s: UiDealScreen, words: String) -> void:
	for c in s._foot.get_children():
		if c is Button and c.text.begins_with(words) and not c.disabled:
			c.pressed.emit()
			return
	check(false, "no button '%s' in %s" % [words, _buttons(s)])


func _words(s: UiDealScreen) -> String:
	return " ".join(PackedStringArray(s._detail.find_children("*", "Label", true, false).map(func(l: Label) -> String: return l.text)))


## The last request about wars, without what is round it.
func _asked(s: UiDealScreen) -> Dictionary:
	var all: Array = s.link.game.asked.filter(func(a: Variant) -> bool: return a is Dictionary and a.get("type") == "War")
	return all[-1]["value"] if not all.is_empty() else {}


func _dial(s: UiDealScreen, words: String, to: int) -> void:
	for c in s._foot.get_children():
		if c is UiAmount and c.get_meta("key") == "amount:" + words:
			c.changed.emit(to)
			return
	check(false, "no amount '%s'" % words)


func test_a_war_says_how_it_stands_and_whom_one_may_fire_on() -> void:
	var s := await _war()
	var said := _words(s)
	for w: String in ["War with Night Freight", "Be at Rimwatch while nobody from the other side is there", "4,000 credits", "2,500 credits and a Wren", "Hitting anyone else is still a crime", "Juno, ally", "Rook left, can be fired on for 14 hours"]:
		check(w in said, "says '%s' in: %s" % [w, said])
	_press(s, "Give up")
	check(_asked(s).is_empty() or _asked(s)["type"] == "List", "asks first")
	s._confirm.yes.pressed.emit()
	same(_asked(s), {"type": "GiveUp", "war": 301}, "then gives up")
	_shut(s)


func test_an_offer_is_signed_as_it_was_read_or_sent_back() -> void:
	var s := await _war()
	_pick(s, "war:302")
	_press(s, "Sign these terms")
	s._confirm.yes.pressed.emit()
	same(_asked(s), {"type": "Sign", "war": 302, "terms": UiDemo.war()["war"]["wars"][1]["terms"]}, "the very terms")
	s.link._on_reply(1, "Invalid")
	check("Read them again" in s.answer, "says what was wrong: " + s.answer)
	_press(s, "Ask for other terms")
	_dial(s, "Credits they stake", 3000)
	_dial(s, "Hours it lasts", 24)
	s.state.take({"social": UiDemo.war().merged({"lends": true}, true)})
	_press(s, "Send the offer")
	var sent := _asked(s)
	same([sent["type"], sent["war"], sent["terms"]["theirs"]["credits"], sent["terms"]["hours"]], ["Change", 302, 3000, 24], "other terms, kept while news came")
	_shut(s)


func test_a_challenge_is_put_together() -> void:
	var s := await _war()
	s._pick_group(UiWarScreen.CHALLENGE)
	_pick(s, "firm:92")
	_press(s, "Goal:")
	_press(s, "Goal:")
	_press(s, "Place:")
	_dial(s, "Hours to keep it", 3)
	_dial(s, "Credits you stake", 500)
	_press(s, "Stake the Stray")
	_press(s, "Send the offer")
	same(_asked(s), {"type": "Offer", "against": 92, "terms": {"goal": {"type": "TakeStation", "site": "ostrell_canyon_fort", "hours": 3}, "hours": 48, "allies": 0,
		"yours": {"credits": 500, "ships": ["502"]}, "theirs": {"credits": 0, "ships": []}}}, "the whole offer")
	_shut(s)


func test_only_what_ones_rank_allows_is_offered() -> void:
	var facts := UiDemo.war()
	facts["war"].merge({"may": false, "stakes": false, "may_take": false}, true)
	for w: Dictionary in facts["war"]["wars"]:
		w.merge({"speaks": false, "may_risk": false}, true)
	var s := await _war(facts)
	same(_buttons(s), [], "a member only reads")
	check(not s._side.get_children().any(func(c: Node) -> bool: return c.get_meta("key", "") == "group:Challenge"), "and challenges nobody")
	s._pick_group(UiWarScreen.SHIPS)
	check(s._foot.get_children().filter(func(c: Node) -> bool: return c is Button)[0].disabled, "nor takes ships")
	_pick(s, "ship:503")
	_press(s, "Give her")
	s._confirm.yes.pressed.emit()
	same(_asked(s), {"type": "GiveShip", "value": "503"}, "but may give one")
	_shut(s)


func test_an_outsider_is_asked_and_says_yes() -> void:
	var facts := UiDemo.war()
	facts["company"] = null
	facts.erase("roster")
	facts["war"]["wars"] = [facts["war"]["wars"][0].merged({"part": "Asked", "speaks": false}, true)]
	var s := await _war(facts)
	_press(s, "Fight for Lamp and Line")
	s._confirm.yes.pressed.emit()
	same(_asked(s), {"type": "Join", "war": 301, "company": 81}, "joins their side")
	same(UiPeopleScreen.waiting_for(s.state).filter(func(w: Array) -> bool: return w[1] == "War").size(), 1, "it waits under Friends and party too")
	_shut(s)


func test_the_server_without_wars_and_every_piece_of_news() -> void:
	var s := await _war({})
	check(s._rows.get_child_count() > 0, "says something while nothing has come")
	_shut(s)
	for what: Variant in ["Offered", "Changed", "Refused", {"type": "Signed", "starts_in": 1800}, {"type": "StartsIn", "seconds": 300}, "Begun", {"type": "EndsIn", "seconds": 600}, {"type": "Joined", "who": "Cat", "yours": false}, "Runs", "Won", "Lost", "Draw"]:
		check("Night" in UiWarWords.told({"them": "Night", "what": what})[0], "words for %s" % [what])
	same(UiWarWords.told({"them": "Night", "what": {"type": "Signed", "starts_in": 1800}})[0], "War with Night is agreed. Nobody may fire for another 30 minutes", "with the time")


func test_enemy_ships_look_like_enemies() -> void:
	var c := {"raider": false, "status": "Working", "foe": true}
	check(CombatHud.is_foe(c) and not CombatHud.is_foe({"raider": false}), "a ship at war with us counts as hostile")
	same(CombatHud.hostile({"contacts": [c, {"raider": false, "status": "Working"}]}), [c], "and only she")
