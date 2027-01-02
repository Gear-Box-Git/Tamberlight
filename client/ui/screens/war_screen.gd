class_name UiWarScreen
extends UiDealScreen
## Wars that two companies agree to: offers, terms, how it stands, and the company's own ships. The server
## keeps the rules and the score; this shows them and asks.

const WARS := "Wars"
const CHALLENGE := "Challenge"
const SHIPS := "Company ships"
const LOOK_S := 30.0 ## how often to ask again, so that the times and scores stay true
const MOST_STAKED := 1_000_000

var group := WARS
var chosen := "" ## key of the row
var draft := {} ## the terms being written, as in `WarTerms`
var draft_for := "" ## the row they are for
var find := ""
var _last := ""
var _since := 0.0
var _confirm: UiPauseScreen.Confirm


func _init() -> void:
	verb = "Social"
	part_shown = "social"


func first_ask() -> void:
	_list()


func _list() -> void:
	_since = 0.0
	link.request({"type": "Social", "value": {"type": "War", "value": {"type": "List", "find": find}}})


func _process(dt: float) -> void:
	super(dt)
	_since += dt
	if _since > LOOK_S and not waiting:
		_list()


func _do(what: Dictionary) -> void:
	_last = what["type"]
	ask({"type": "War", "value": what})


func back() -> bool:
	if UiPauseScreen.Confirm.dismiss(_confirm):
		return true
	return super()


func explain(words: String) -> String:
	match UiWords.REFUSALS.find_key(words):
		"Gone": return "That is not on offer any more, or the other company cannot put up what it promised." if _last == "Sign" else "That is not on offer any more."
		"Invalid": return "These terms cannot be used, or they have just changed. Read them again."
		"NotAllowed":
			if _last == "GiveShip": return "You cannot give that ship away. Your first ship stays yours, and new players finish ten jobs before they give ships."
			return "Your rank does not allow that. Only the head of a company can risk what it owns, and nothing may go from a student to their mentor."
		"NotEnoughMoney": return "Your company's bank does not hold that much."
		"NoSpace": return "You cannot own more ships." if _last == "TakeShip" else "The company cannot own more ships." if _last == "GiveShip" else "Your side has as many allies as was agreed."
		"TooFar": return "Your ships are in another copy of the world than your company's store, so they cannot be moved between the two from here."
		"Busy":
			if _last in ["GiveShip", "TakeShip"]: return "Put her away first, with nothing aboard. A ship that is at stake cannot be moved."
			return "Not right now. There may be a war or an offer between your two companies already."
	return words


func board() -> Dictionary:
	return state.social.get("war", {})


func wars() -> Array:
	return board().get("wars", [])


func _place(key: String) -> String:
	for s: Dictionary in board().get("sites", []):
		if s["key"] == key:
			return s["name"]
	return "the place"


func fill_lists() -> void:
	_title.text = "Company wars"
	_sub.text = "Two companies can agree to fight, for a goal and for stakes"
	var groups: Array = [[WARS, wars().size()]]
	if board().get("may", false):
		groups.append([CHALLENGE, -1])
	if state.social.get("company") != null:
		groups.append([SHIPS, board().get("hold", []).size()])
	if not groups.any(func(g: Array) -> bool: return g[0] == group):
		group = WARS
	for g: Array in groups:
		group_row(g[0], g[1], g[0] == group, _pick_group.bind(g[0]))
	var gap := Control.new()
	gap.custom_minimum_size.y = 20
	_side.add_child(gap)
	group_row("Friends and party", -1, false, func() -> void: go.emit("people"))
	if group == CHALLENGE:
		_find_line()
	var rows := listed()
	if not rows.any(func(r: Array) -> bool: return r[0] == chosen):
		chosen = rows[0][0] if not rows.is_empty() else ""
	for r: Array in rows:
		list_row(r[0], r[1], r[2], r[3], r[0] == chosen, func() -> void: chosen = r[0])
	if rows.is_empty():
		_rows.add_child(UiKit.wrapped(_nothing(), "Quiet"))


func _pick_group(name: String) -> void:
	group = name
	chosen = ""
	answer = ""
	refresh()


func _nothing() -> String:
	if board().is_empty():
		return "Asking."
	match group:
		CHALLENGE: return "No other company has that in its name." if find != "" else "There is no other company yet."
		SHIPS: return "The company has no ships, and you have none in store that you could give it."
	if state.social.get("company") == null:
		return "Only companies go to war. Start one, or join one, under Friends and party. A company can also hire you to fight for it."
	return "Your company is not at war. " + ("Choose Challenge to offer another company one." if board()["may"] else "Your rank does not allow you to offer one.")


## [key, title, line, facts] of every row.
func listed() -> Array:
	match group:
		WARS: return wars().map(func(w: Dictionary) -> Array:
			var going: bool = w["phase"]["type"] != "Offered" and UiWarWords.kind(w["terms"]["goal"]) != "TakeStation"
			return ["war:%d" % w["id"], "%s against %s" % [w["you"]["name"], w["them"]["name"]], UiWarWords.phase(w), [["you", UiWords.number(w["score"][0])], ["they", UiWords.number(w["score"][1])]] if going else []])
		CHALLENGE: return state.social.get("rivals", []).map(func(c: Dictionary) -> Array: return ["firm:%d" % c["id"], c["name"], c["tag"], []])
		SHIPS:
			var row := func(s: Dictionary, line: String) -> Array: return ["ship:%s" % s["ship"], UiShipsScreen.title_of(s["model"]), line, []]
			return board().get("hold", []).map(row.bind("Belongs to the company")) + board().get("own", []).map(row.bind("Yours, in store"))
	return []


func _find_line() -> void:
	var e := LineEdit.new()
	e.text = find
	e.placeholder_text = "Find a company by name"
	e.max_length = 24
	e.context_menu_enabled = false
	e.set_meta("key", "field:find")
	e.caret_column = find.length()
	e.text_changed.connect(func(t: String) -> void: find = t)
	e.text_submitted.connect(func(_t: String) -> void: _list())
	_rows.add_child(e)


func fill_detail() -> void:
	match chosen.get_slice(":", 0):
		"war":
			for w: Dictionary in wars():
				if "war:%d" % w["id"] == chosen:
					if draft_for == chosen:
						_terms(w["them"]["name"], int(w["id"]))
					else:
						_war(w)
		"firm":
			for c: Dictionary in state.social.get("rivals", []):
				if "firm:%d" % c["id"] == chosen:
					if draft_for != chosen:
						draft_for = chosen
						draft = {"goal": "SinkCargo", "hours": clampi(48, board()["limits"]["shortest_hours"], board()["limits"]["longest_hours"]), "allies": 0,
							"yours": {"credits": 0, "ships": []}, "theirs": {"credits": 0, "ships": []}}
					_terms(c["name"], 0)
		"ship": _ship(chosen.trim_prefix("ship:"))


func _head(title: String, words: String) -> void:
	_detail.add_child(UiKit.wrapped(title, "Heading"))
	if words != "":
		_detail.add_child(UiKit.wrapped(words))


func _ask_first(title: String, words: String, yes: String, what: Dictionary) -> void:
	_confirm = UiPauseScreen.Confirm.ask(self, title, words, yes, _do.bind(what))


# One war

func _war(w: Dictionary) -> void:
	var t: Dictionary = w["terms"]
	var phase: Dictionary = w["phase"]
	var them: String = w["them"]["name"]
	var id := int(w["id"])
	var place := _place(t["goal"]["site"]) if t["goal"] is Dictionary else ""
	_head("War with %s" % them, UiWarWords.phase(w) + ".")
	_detail.add_child(UiKit.wrapped(UiWarWords.goal_name(t["goal"]), "Strong"))
	_detail.add_child(UiKit.wrapped(UiWarWords.goal_about(t["goal"], place)))
	if w["holder"] != null and phase["type"] == "On":
		var held := UiWarWords.span(w["holder"]["seconds"])
		_detail.add_child(UiKit.fact("%s now" % ("Yours" if w["holder"]["yours"] else "Theirs"), "%s, for %s" % [place, held] if UiWarWords.kind(t["goal"]) == "TakeStation" else place))
	_detail.add_child(UiKit.fact("You stake", UiWarWords.stake(t["yours"], w["ships"])))
	_detail.add_child(UiKit.fact("They stake", UiWarWords.stake(t["theirs"], w["ships"])))
	_detail.add_child(UiKit.wrapped("The winner gets both stakes. After a draw each side has its own back.", "Quiet"))
	if phase["type"] == "Offered":
		_detail.add_child(UiKit.fact("Lasts", UiWords.crates(int(t["hours"]), "hour")))
	_detail.add_child(UiKit.fact("Allies for each side", "Up to %d" % t["allies"] if int(t["allies"]) > 0 else "None"))
	_rules(w)
	for side in 2:
		_others(w["others"][side], "On your side" if side == 0 else "On theirs")
	var part: String = w["part"]["type"] if w["part"] is Dictionary else w["part"]
	if part == "Asked":
		_detail.add_child(UiKit.wrapped("%s asks you to fight for them as an ally. You get none of the stakes. Agree on your pay in a contract first." % w["you"]["name"]))
		foot_button("Fight for %s" % w["you"]["name"], _ask_first.bind("Fight for %s?" % w["you"]["name"], "Everyone on the side of %s can fire on you while the war goes on, and you on them." % them, "Join the war", {"type": "Join", "war": id, "company": w["you"]["id"]}))
		foot_button("Say no", _do.bind({"type": "Leave", "war": id}))
	elif part == "Ally":
		foot_button("Leave the war", _ask_first.bind("Leave the war?", "Once it has begun, they can still fire on you for %s." % UiWords.crates(int(board()["limits"]["quitter_hours"]), "hour"), "Leave", {"type": "Leave", "war": id}))
	elif part == "Member" and w["speaks"]:
		if phase["type"] == "Offered":
			_offer(w)
		else:
			_allies(w)
			foot_button("Give up the war", _ask_first.bind("Give up the war with %s?" % them, "They win at once and get everything that was staked.", "Give up", {"type": "GiveUp", "war": id}), not w["may_risk"])


func _rules(w: Dictionary) -> void:
	var part: Variant = w["part"]
	if part is Dictionary:
		_detail.add_child(UiKit.wrapped("You left. They can still fire on you for %s." % UiWarWords.span(part["seconds"]), "Strong"))
		return
	_detail.add_child(UiKit.wrapped("Only the two companies and their allies may fire on each other. Hitting anyone else is still a crime. Whoever leaves can be fired on for %s more. Enemies in sight have a red mark." % UiWords.crates(int(board()["limits"]["quitter_hours"]), "hour"), "Quiet"))


func _others(all: Array, title: String) -> void:
	for p: Dictionary in all:
		_detail.add_child(UiKit.fact(title, "%s, ally" % p["name"] if p["left"] == null else "%s left, can be fired on for %s" % [p["name"], UiWarWords.span(p["left"])]))


func _offer(w: Dictionary) -> void:
	var id := int(w["id"])
	if not w["phase"]["yours"]:
		foot_button("Take the offer back", _do.bind({"type": "Refuse", "war": id}))
		return
	foot_button("Sign these terms", _ask_first.bind("Go to war with %s?" % w["them"]["name"], "Your stake is %s, and it leaves the company's bank and store now. The first shot is allowed in %s. Everyone in your company can then be fired on by theirs." % [UiWarWords.stake(w["terms"]["yours"], w["ships"]).to_lower(), UiWords.crates(int(board()["limits"]["notice_minutes"]), "minute")], "Sign", {"type": "Sign", "war": id, "terms": w["terms"]}), not w["may_risk"])
	if not w["may_risk"]:
		_foot.add_child(UiKit.wrapped("Only the head of your company can sign for what it owns.", "Quiet"))
	foot_button("Ask for other terms", func() -> void:
		draft = w["terms"].duplicate(true)
		draft_for = chosen
		refresh())
	foot_button("Say no", _do.bind({"type": "Refuse", "war": id}))


func _allies(w: Dictionary) -> void:
	for p: Dictionary in w["asked"]:
		_detail.add_child(UiKit.fact("Asked to help", p["name"]))
	if int(w["terms"]["allies"]) == 0 or w["others"][0].size() >= int(w["terms"]["allies"]):
		return
	for f: Dictionary in state.social.get("friends", []):
		if f["online"] and not _knows(w, f["who"]):
			foot_button("Ask %s to fight for you" % f["name"], _do.bind({"type": "AskAlly", "war": w["id"], "whom": {"type": "Known", "value": f["who"]}}))
	for id: int in link.names:
		if id != link.me and not state.social.get("friends", []).any(func(f: Dictionary) -> bool: return f.get("body") == id):
			foot_button("Ask %s, who is nearby" % link.names[id], _do.bind({"type": "AskAlly", "war": w["id"], "whom": {"type": "Near", "value": id}}))


## Someone who has a part in it already.
func _knows(w: Dictionary, who: Variant) -> bool:
	var all: Array = w["asked"] + w["others"][0] + w["others"][1] + state.social.get("roster", {}).get("members", [])
	return all.any(func(p: Dictionary) -> bool: return p["who"] == who)


# Terms

func _terms(them: String, war: int) -> void:
	var limits: Dictionary = board()["limits"]
	_head("Challenge %s" % them if war == 0 else "Other terms for %s" % them, "Nothing happens unless they sign. They can also ask for other terms.")
	var goal: Variant = draft["goal"]
	var site: String = goal["site"] if goal is Dictionary else ""
	_detail.add_child(UiKit.wrapped(UiWarWords.goal_name(goal), "Strong"))
	_detail.add_child(UiKit.wrapped(UiWarWords.goal_about(goal, _place(site))))
	var sites: Array = board()["sites"]
	if sites.size() > 0:
		foot_button("Goal: %s" % UiWarWords.goal_name(goal).to_lower(), _next_goal)
	if site != "":
		foot_button("Place: %s" % _place(site), func() -> void:
			var at := 0
			for i in sites.size():
				if sites[i]["key"] == site: at = i
			draft["goal"]["site"] = sites[(at + 1) % sites.size()]["key"]
			_redraw())
	if UiWarWords.kind(goal) == "TakeStation":
		_amount("Hours to keep it", 1, int(draft["hours"]) - 1, int(goal["hours"]), func(n: int) -> void: draft["goal"]["hours"] = n)
	_amount("Hours it lasts", int(limits["shortest_hours"]), int(limits["longest_hours"]), int(draft["hours"]), func(n: int) -> void:
		draft["hours"] = n
		if draft["goal"] is Dictionary and draft["goal"].has("hours"): draft["goal"]["hours"] = mini(draft["goal"]["hours"], n - 1))
	_amount("Allies for each side", 0, int(limits["most_allies"]), int(draft["allies"]), func(n: int) -> void: draft["allies"] = n)
	var head: bool = board()["stakes"]
	if head:
		_amount("Credits you stake", 0, MOST_STAKED, int(draft["yours"]["credits"]), func(n: int) -> void: draft["yours"]["credits"] = n, true)
		for s: Dictionary in board()["hold"]:
			var on: bool = draft["yours"]["ships"].any(func(x: Variant) -> bool: return str(x) == str(s["ship"]))
			foot_button("Stake the %s: %s" % [UiShipsScreen.title_of(s["model"]), "yes" if on else "no"], func() -> void:
				if on: draft["yours"]["ships"] = draft["yours"]["ships"].filter(func(x: Variant) -> bool: return str(x) != str(s["ship"]))
				else: draft["yours"]["ships"].append(s["ship"])
				_redraw())
	else:
		_detail.add_child(UiKit.wrapped("Only the head of your company can put up a stake.", "Quiet"))
	_amount("Credits they stake", 0, MOST_STAKED, int(draft["theirs"]["credits"]), func(n: int) -> void: draft["theirs"]["credits"] = n, true)
	if not draft["theirs"]["ships"].is_empty():
		_detail.add_child(UiKit.fact("They stake ships", UiWords.crates(draft["theirs"]["ships"].size(), "ship")))
	_detail.add_child(UiKit.wrapped("Once both have signed, %s pass before anyone may fire." % UiWords.crates(int(limits["notice_minutes"]), "minute"), "Quiet"))
	foot_button("Send the offer", func() -> void:
		_do({"type": "Offer", "against": int(chosen.trim_prefix("firm:")), "terms": draft} if war == 0 else {"type": "Change", "war": war, "terms": draft})
		draft_for = "")
	if war != 0:
		foot_button("Keep the terms as they were", func() -> void:
			draft_for = ""
			refresh())


func _next_goal() -> void:
	var site: String = draft["goal"]["site"] if draft["goal"] is Dictionary else board()["sites"][0]["key"]
	match UiWarWords.kind(draft["goal"]):
		"SinkCargo": draft["goal"] = {"type": "HoldPlace", "site": site}
		"HoldPlace": draft["goal"] = {"type": "TakeStation", "site": site, "hours": 1}
		_: draft["goal"] = "SinkCargo"
	_redraw()


func _amount(words: String, least: int, most: int, now: int, set_to: Callable, money := false) -> void:
	var a := UiAmount.make(words, least, most, now, money)
	a.changed.connect(func(n: int) -> void:
		set_to.call(n)
		_redraw())
	_foot.add_child(a)


# Ships

func _ship(id: String) -> void:
	for s: Dictionary in board()["hold"]:
		if str(s["ship"]) == id:
			_head(UiShipsScreen.title_of(s["model"]), "Belongs to the company. Those whose rank allows it can call her at a port, and the head can stake her in a war. Who uses her now is under Friends and party, in the company's hangar.")
			foot_button("Take her for yourself", _ask_first.bind("Take the %s?" % UiShipsScreen.title_of(s["model"]), "She is yours alone after that, in your own store at the ship seller's.", "Take her", {"type": "TakeShip", "value": s["ship"]}), not board()["may_take"])
			if not board()["may_take"]:
				_foot.add_child(UiKit.wrapped("Your rank does not allow you to take ships.", "Quiet"))
	for s: Dictionary in board()["own"]:
		if str(s["ship"]) == id:
			_head(UiShipsScreen.title_of(s["model"]), "Yours, in store at the ship seller's. Given to the company, she can be flown by all whose rank allows it, and staked in a war.")
			foot_button("Give her to the company", _ask_first.bind("Give the %s away?" % UiShipsScreen.title_of(s["model"]), "She belongs to the company then. Whoever has the rank for it can take her.", "Give her", {"type": "GiveShip", "value": s["ship"]}))
