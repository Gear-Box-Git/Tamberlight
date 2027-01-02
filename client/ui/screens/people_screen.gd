class_name UiPeopleScreen
extends UiDealScreen
## Friends, the party and the company. The server decides who may do what; buttons it would always
## refuse are left out.

const WAITING := "Waiting for you"
const PARTY := "Party"
const FRIENDS := "Friends"
const NEAR := "Nearby"
const MET := "Played with"
const COMPANY := "Company"
const HANGAR := "Company hangar"
const RANKS := "Company ranks"
const BLOCKED := "Blocked"
const LESSONS := "Mentors"
## Why the server says no to a request, where the usual words would not tell.
const BLOCKED_THEM := "You have blocked them. Stop blocking them first."
const NO := {
	"Befriend": {"NotAllowed": BLOCKED_THEM, "NoSpace": "One of you has no room for more friends, or they have too many questions waiting."},
	"Invite": {"NotAllowed": BLOCKED_THEM, "Gone": "They are not here just now, so they cannot be asked.", "NoSpace": "Your party is full, counting those who have not answered yet."},
	"AnswerParty": {"NoSpace": "That party is full now.", "Gone": "That party does not ask any more.", "NotAllowed": "You have blocked somebody in that party."},
	"Link": {"NotAllowed": BLOCKED_THEM, "Gone": "They are not in a party that can be asked now.", "Invalid": "Their party is yours already, or others follow it."},
	"AnswerLink": {"NoSpace": "The two parties are too many people together."},
	"Found": {"NotAllowed": "You can start a company once you have finished ten jobs.", "Invalid": "Give it a name of 3 to 32 letters and a tag of 2 to 5 capital letters or digits. Neither may be in use, or look like one that is."},
	"Recruit": {"NotAllowed": "You have blocked them, or your rank may not invite people.", "NoSpace": "The company is full.", "Invalid": "They are in the company already."},
	"AnswerCompany": {"NotAllowed": "Somebody in that company teaches you or learns from you. You can join a week after the last lesson.", "NoSpace": "The company is full.", "Gone": "That company does not ask any more."},
	"EditRank": {"Invalid": "A rank needs a name of 2 to 24 letters.", "NoSpace": "A company cannot have any more ranks."},
	"PayIn": {"NotAllowed": "A new account can give away only a little each day. Ten finished jobs change that. Nobody can pay into a company that their mentor is in."},
	"PayOut": {"NotAllowed": "That is more than your rank may take out in a day, or one of you teaches somebody in the company.", "NotEnoughMoney": "There is not that much in the bank."},
	"Disband": {"NotAllowed": "Only the head can end the company, and not while they teach somebody in it.", "Busy": "First take out its ships, give up its bases and end its wars."},
	"SetStation": {"Gone": "The company does not have that base any more."},
	"War": {"Busy": "Somebody uses that ship, or it is at stake in a war. It can be taken once it is empty and at a port.", "NoSpace": "You cannot own more ships.", "TooFar": "The company's ships are in another copy of the world than you."},
	"AskMentor": {"NotAllowed": "Mentors are for those who have finished fewer than ten jobs."},
	"Pay": {"TooFar": "Walk up to them first. Money can be given only from a few steps away.", "Gone": "They are not here any more.",
		"NotAllowed": "You cannot give them that. A new account has to finish a job first, and until it has finished ten it can give away only a little each day. Nothing passes from a student to their mentor, during the lessons or the week after."},
}
## What a rank allows, for those that do something already. `Paint` waits for paint that ships can wear.
const RIGHTS := {"Invite": "Invite people", "Dismiss": "Send people away", "Ranks": "Change ranks", "Spend": "Take money from the bank", "Use": "Fly its ships and work in its bases", "Remove": "Take out its ships and goods", "Station": "Claim and build its bases", "War": "Agree to wars"}

var group := ""
var chosen := "" ## key of the row
var typed := {} ## what is in each text field, kept while the screen is drawn again
var amount := 100
var named := false # the last request picked someone by name
var _last := "" # what the last request was
var _near_seen := 0
var _asked_for := 0 # the company whose list we asked for when we had none
var _list_waited := 0.0 # how long that list has not come
var _list_asks := 0
var _confirm: UiPauseScreen.Confirm


func _init() -> void:
	verb = "Social"
	part_shown = "social"


func build() -> void:
	if not link.answered.is_connected(_on_answer):
		link.answered.connect(_on_answer)
		link.company_changed.connect(_ask_company)
	super()


func first_ask() -> void:
	_ask_company()


func _ask_company() -> void:
	if me().get("company") != null:
		link.request({"type": "Social", "value": "ShowCompany"})


## Not every change shows here, so the server's yes is enough.
func _on_answer(refusal: String) -> void:
	if not waiting:
		return
	waiting = false
	if refusal == "":
		typed.clear()
	else:
		answer = explain(UiWords.refusal(refusal))
	refresh()


## News can come between a request and its answer, and is not that answer.
func _on_changed(part: String) -> void:
	if part == part_shown:
		refresh()
	else:
		super(part)


## Nothing can be sent without a connection, so nothing is waited for.
func _cut_off() -> bool:
	if state.retrying:
		answer = "The connection is lost. Wait until it is back, then try again."
		refresh()
	return state.retrying


func _do(what: Variant, by_name := false) -> void:
	if waiting or _cut_off():
		return
	named = by_name
	_last = str(what["type"]) if what is Dictionary else str(what)
	verb = "Deal" if _last == "Pay" else "Social" # money passes hand to hand as trade
	ask(what)
	verb = "Social"


## The server tells only those who have seen the list that it changed, so someone new to the company asks.
func refresh() -> void:
	if me().get("company") == null:
		_asked_for = 0
	elif roster().is_empty() and _asked_for != int(me()["company"]["id"]):
		_asked_for = int(me()["company"]["id"])
		_list_waited = 0.0
		_list_asks = 1
		_ask_company()
	super()


func explain(words: String) -> String:
	var why: Variant = UiWords.REFUSALS.find_key(words)
	if NO.get(_last, {}).has(why):
		return NO[_last][why]
	match why:
		"Gone": return "Nobody with that name is known here. Somebody who played here long ago has to come back once first." if named else "They cannot be asked now, or that is not on offer any more."
		"Invalid" when named: return "More than one person has that name, or it is your own. Walk up to them and choose Nearby."
		"NotAllowed": return "You are not allowed to do that. It may have changed since you looked."
		"NoSpace": return "There is no room for more."
		"Busy": return "Not right now. Wait a minute and try again."
	return words


func back() -> bool:
	return UiPauseScreen.Confirm.dismiss(_confirm) or super()


func me() -> Dictionary:
	return state.social


## Each party has the fields of `PartyCard`. Ours is the first.
func party() -> Dictionary:
	var all: Array = me().get("parties", [])
	return all[0] if not all.is_empty() else {}


## The fields of `Lessons`.
func lessons() -> Dictionary:
	return me().get("lessons", {})


func leads() -> bool:
	return party().get("leader") == me().get("you") and not party().is_empty()


func roster() -> Dictionary:
	return me().get("roster", {})


func my_rank() -> int:
	for m: Dictionary in roster().get("members", []):
		if m["who"] == me()["you"]:
			return int(m["rank"])
	return 255


func may(right: String) -> bool:
	var rank := my_rank()
	return rank == 0 or (rank < roster().get("ranks", []).size() and right in roster()["ranks"][rank]["may"])


## [key, kind, record] for every question that waits for an answer.
static func waiting_for(s: UiState) -> Array:
	var out: Array = []
	for f: Dictionary in s.social.get("asking", []):
		out.append(["ask:%d" % f["who"], "Friend", f])
	for p: Dictionary in s.social.get("invites", []):
		out.append(["party:%d" % p["id"], "Party", p])
	if s.social.get("link") != null:
		out.append(["link", "Link", s.social["link"]])
	for c: Dictionary in s.social.get("offers", []):
		out.append(["company:%d" % c["id"], "Company", c])
	for w: Dictionary in s.social.get("war", {}).get("wars", []):
		if str(w["part"]) == "Asked":
			out.append(["war:%d" % w["id"], "War", w["you"]])
	return out


## [key, record] for the rows of a group.
func listed(name: String) -> Array:
	var by_who := func(from: Array) -> Array: return from.map(func(p: Dictionary) -> Array: return ["who:%d" % p["who"], p])
	match name:
		WAITING: return waiting_for(state).map(func(w: Array) -> Array: return [w[0], w])
		FRIENDS:
			var all: Array = me().get("friends", []).duplicate()
			all.sort_custom(func(a: Dictionary, b: Dictionary) -> bool:
				return a["online"] if a["online"] != b["online"] else str(a["name"]).naturalnocasecmp_to(b["name"]) < 0)
			return by_who.call(all)
		MET: return by_who.call(me().get("played_with", []))
		BLOCKED: return by_who.call(me().get("blocked", []))
		LESSONS:
			var waits: Array = lessons().get("waiting", []).map(func(p: Dictionary) -> Array: return ["who:%d" % p["who"], p])
			return waits + lessons().get("mentors", []).map(func(p: Dictionary) -> Array: return ["taught:%d" % p["who"], p])
		NEAR:
			var out: Array = []
			for id: int in link.names:
				if id != my_body():
					out.append(["near:%d" % id, {"body": id, "name": link.names[id]}])
			return out
		PARTY:
			var out: Array = []
			for p: Dictionary in me().get("parties", []):
				out.append_array(by_who.call(p["members"]))
			return out
		COMPANY:
			var out: Array = by_who.call(roster().get("members", []))
			out.sort_custom(func(a: Array, b: Array) -> bool: return a[1]["rank"] < b[1]["rank"])
			return out
		HANGAR:
			return roster().get("ships", []).map(func(s: Dictionary) -> Array: return ["ship:%s" % s["ship"], s]) + roster().get("bases", []).map(func(b: Dictionary) -> Array: return ["base:%d" % b["id"], b])
		RANKS:
			var ranks: Array = roster().get("ranks", [])
			return range(ranks.size()).map(func(i: int) -> Array: return ["rank:%d" % i, ranks[i]])
	return []


func my_body() -> int:
	for m: Dictionary in party().get("members", []):
		if m["who"] == me()["you"] and m.get("body") != null:
			return int(m["body"])
	return link.me


func fill_lists() -> void:
	_title.text = "Friends and party"
	if not me().get("open", false):
		_sub.text = ""
		_side.add_child(UiKit.button("Back to game", close))
		_rows.add_child(UiKit.wrapped("This server does not have friends and parties yet.", "Quiet"))
		return
	_sub.text = _summary()
	if group == "":
		group = WAITING if not listed(WAITING).is_empty() else PARTY if not party().is_empty() else FRIENDS
	if group in [WAITING, MET, BLOCKED, RANKS] and listed(group).is_empty():
		group = FRIENDS
	for g: String in [WAITING, PARTY, FRIENDS, NEAR, LESSONS, MET, COMPANY, HANGAR, RANKS, BLOCKED]:
		var n := listed(g).size()
		if n > 0 or g in [PARTY, FRIENDS, NEAR, LESSONS, COMPANY] or (g == HANGAR and not roster().is_empty()):
			group_row(g, n, g == group, _pick_group.bind(g))
	if me().get("company") != null or not me().get("war", {}).get("wars", []).is_empty():
		group_row("Company wars", -1, false, func() -> void: go.emit("war"))
	var rows := listed(group)
	# Things to do that belong to no one person come first.
	var own: Array = {
		FRIENDS: ["add", "Add a friend by name", "Type their name, even when they are away"],
		PARTY: ["own", "Your place in the party", ""] if not party().is_empty() else [],
		LESSONS: ["own", "Learning and teaching", _lesson_line()],
		COMPANY: ["own", me()["company"]["name"], "Short name: %s" % me()["company"]["tag"]] if me().get("company") != null else ["new", "Start a company", "For %s credits" % UiWords.number(me()["founding_fee"])],
	}.get(group, [])
	var keys: Array = rows.map(func(r: Array) -> String: return r[0])
	if not own.is_empty():
		keys.append(own[0])
	if chosen not in keys:
		_pick(rows[0][0] if group == FRIENDS and not rows.is_empty() else own[0] if not own.is_empty() else keys[0] if not keys.is_empty() else "")
	if not own.is_empty():
		list_row(own[0], own[1], own[2], [], chosen == own[0], _pick.bind(own[0]))
	for r: Array in rows:
		_row(r[0], r[1])
	if rows.is_empty() and group in [PARTY, FRIENDS, NEAR, HANGAR]:
		_rows.add_child(UiKit.wrapped({PARTY: "You are not in a party. Choose someone under Friends or Nearby and invite them.",
			FRIENDS: "No friends here yet.", HANGAR: "The company has no ships or bases. Anyone in it can give it a ship, under Company wars. Whoever may claim a base for it does that on a moon, under Bases.", NEAR: "Nobody else is in sight."}[group], "Quiet"))


func _summary() -> String:
	var friends: Array = me().get("friends", [])
	var line := "%s online" % UiWords.crates(friends.filter(func(f: Dictionary) -> bool: return f["online"]).size(), "friend")
	# Not always the name they chose: somebody else may have it.
	var mine := str(link.names.get(link.me, ""))
	return line if mine == "" else "%s. Others know you as %s" % [line, mine]


func _row(key: String, r: Variant) -> void:
	var title := ""
	var line := ""
	match group:
		WAITING:
			title = r[2]["name"]
			line = {"Friend": "Would like to be friends", "Party": "Asks you to join their party", "Link": "Asks your party to join up with theirs", "Company": "Asks you to join the company", "War": "Asks you to fight for them"}[r[1]]
		PARTY:
			title = r["name"]
			line = _place_of(r)
		COMPANY:
			title = r["name"]
			line = "%s, %s" % [roster()["ranks"][int(r["rank"])]["name"], "online" if r["online"] else "offline"]
		RANKS:
			title = r["name"]
			line = "May do everything" if key == "rank:0" else _rights(r)
		HANGAR when key.begins_with("ship:"):
			title = UiShipsScreen.title_of(r["model"])
			line = _ship_line(r)
		HANGAR:
			title = r["name"]
			line = "%s on %s" % ["The company's station" if r["station"] else "Base", UiGameLink.BODIES.get(int(r["body"]), "a moon")]
		LESSONS:
			title = r["name"]
			line = "Would like a mentor" if key.begins_with("who:") else "Taught you" + (", %d of 5" % r["stars"] if r["stars"] != null else ". Not rated yet")
		_:
			title = r["name"]
			if group == FRIENDS:
				line = "Online" if r["online"] else "Offline"
	list_row(key, title, line, [], key == chosen, _pick.bind(key))


func _rights(rank: Dictionary) -> String:
	var words: Array = RIGHTS.keys().filter(func(k: String) -> bool: return k in rank["may"]).map(func(k: String) -> String: return str(RIGHTS[k]).to_lower())
	var line := UiWords.list(words)
	return line.left(1).to_upper() + line.substr(1) if line != "" else "No extra rights"


func _place_of(mate: Dictionary) -> String:
	var parts: Array = []
	if mate["who"] == me()["you"]: parts.append("you")
	for p: Dictionary in me()["parties"]:
		if p["leader"] == mate["who"]: parts.append("leader")
		if p != party() and p["members"].has(mate): parts.append("linked party")
	if mate.get("body") == null and elsewhere(mate):
		parts.append(_lower(UiWords.ELSEWHERE))
	elif mate.get("body") == null:
		parts.append("offline")
	else:
		for c: Dictionary in state.crew:
			if c["name"] == mate["name"]:
				if str(c.get("doing", "")) != "": parts.append(_lower(c["doing"]))
				if str(c.get("where", "")) != "": parts.append(str(c["where"]))
				break
	var line := ", ".join(PackedStringArray(parts))
	return line.left(1).to_upper() + line.substr(1)


## Online, but in another copy of the world, where we cannot meet them.
func elsewhere(mate: Dictionary) -> bool:
	return state.crew.any(func(c: Dictionary) -> bool: return c["name"] == mate["name"] and str(c.get("doing", "")) == UiWords.ELSEWHERE)


static func _lower(words: String) -> String:
	return words.left(1).to_lower() + words.substr(1)


func _pick_group(name: String) -> void:
	group = name
	chosen = ""
	answer = ""
	refresh()


func _pick(key: String) -> void:
	chosen = key
	typed.clear()


func fill_detail() -> void:
	if not me().get("open", false):
		return
	match chosen:
		"add":
			_head("Add a friend", "They are asked, and you are friends once they say yes. Friends see when the other is online.")
			_field("name", "Their name", 32)
			foot_button("Ask them", func() -> void: _do({"type": "Befriend", "value": {"type": "Named", "value": typed.get("name", "")}}, true))
			return
		"new":
			_new_company()
			return
		"own":
			if group == PARTY: _own_party()
			elif group == LESSONS: _own_lessons()
			else: _own_company()
			return
	var found := listed(group).filter(func(r: Array) -> bool: return r[0] == chosen)
	if found.is_empty():
		return
	var r: Variant = found[0][1]
	match group:
		WAITING: _question(r[1], r[2])
		PARTY: _mate(r)
		COMPANY: _colleague(r)
		HANGAR when chosen.begins_with("ship:"): _company_ship(r)
		HANGAR: _company_base(r)
		RANKS: _rank(int(chosen.trim_prefix("rank:")), r)
		LESSONS: _lesson(r)
		NEAR: _person(r["name"], {"type": "Near", "value": r["body"]}, r)
		BLOCKED:
			_head(r["name"], "You do not hear each other, and neither can invite the other.")
			foot_button("Stop blocking", _do.bind({"type": "Block", "who": _known(r), "yes": false}))
		_: _person(r["name"], _known(r), r)


## Whoever sent an invitation.
static func _by(p: Dictionary) -> Dictionary:
	return {"type": "Known", "value": p["by"]}


static func _known(p: Dictionary) -> Dictionary:
	return {"type": "Known", "value": p["who"]}


func _head(title: String, words: String) -> void:
	_detail.add_child(UiKit.wrapped(title, "Heading"))
	if words != "":
		_detail.add_child(UiKit.wrapped(words))


func _field(key: String, hint_text: String, longest: int) -> void:
	var e := LineEdit.new()
	e.text = typed.get(key, "")
	e.placeholder_text = hint_text
	e.max_length = longest
	e.context_menu_enabled = false
	e.set_meta("key", "field:" + key)
	e.caret_column = e.text.length()
	e.text_changed.connect(func(t: String) -> void: typed[key] = t)
	_foot.add_child(e)


func _ask_first(title: String, words: String, yes: String, what: Variant) -> void:
	_confirm = UiPauseScreen.Confirm.ask(self, title, words, yes, _do.bind(what))


func _question(kind: String, r: Dictionary) -> void:
	match kind:
		"Friend":
			_head(r["name"], "Would like to be friends. Friends see when the other is online.")
			foot_button("Say yes", _do.bind({"type": "Befriend", "value": _known(r)}))
			foot_button("Say no", _do.bind({"type": "Unfriend", "value": r["who"]}))
			_block_button(r["name"], _known(r))
		"Party":
			_head("%s's party" % r["name"], "People in a party see where the others are, talk from anywhere, and share the pay of jobs they sign with clients from now on." + (" You leave the party you are in." if not party().is_empty() else ""))
			foot_button("Join", _do.bind({"type": "AnswerParty", "party": r["id"], "yes": true}))
			foot_button("Say no", _do.bind({"type": "AnswerParty", "party": r["id"], "yes": false}))
			_block_button(r["name"], _by(r))
		"Link":
			_head("Join up with %s" % r["name"], "Both parties see and hear each other, and each keeps its own pay.")
			foot_button("Join up", _do.bind({"type": "AnswerLink", "value": true}))
			foot_button("Say no", _do.bind({"type": "AnswerLink", "value": false}))
			_block_button(r["name"], _by(r))
		"Company":
			_head(r["name"], "Members share a bank, as far as their rank allows. You can be in one company at a time." + (" Leave yours before you join this one." if me().get("company") != null else ""))
			foot_button("Join", _do.bind({"type": "AnswerCompany", "company": r["id"], "yes": true}), me().get("company") != null)
			if me().get("company") != null:
				_foot.add_child(UiKit.wrapped("You are in a company already.", "Quiet"))
			foot_button("Say no", _do.bind({"type": "AnswerCompany", "company": r["id"], "yes": false}))
			_block_button("whoever asked", _by(r))
		"War":
			_head(r["name"], "Asks you to fight for them in a war with another company.")
			foot_button("Read what it is about", func() -> void: go.emit("war"))


## Someone under Friends, Nearby or Played with. `whom` is a `Whom`.
func _person(name: String, whom: Dictionary, r: Dictionary) -> void:
	_head(name, "")
	var here: bool = r.get("online", true)
	var friend := group == FRIENDS
	var who: Variant = r.get("who", _who_is(r.get("body")))
	if who != null and me()["friends"].any(func(f: Dictionary) -> bool: return f["who"] == who):
		friend = true
	var with_us: bool = who != null and party().get("members", []).any(func(m: Dictionary) -> bool: return m["who"] == who)
	if with_us:
		_detail.add_child(UiKit.wrapped("In your party."))
	elif not here:
		_detail.add_child(UiKit.wrapped("They are away. You can invite them to your party when they are back." if group == FRIENDS else "Someone who is not a friend can be invited to your party when you see them under Nearby.", "Quiet"))
	elif not party().is_empty() and not leads():
		_detail.add_child(UiKit.wrapped("Only the leader of your party can invite them.", "Quiet"))
	else:
		foot_button("Invite to your party", _do.bind({"type": "Invite", "value": whom}))
		if not party().is_empty() and not party()["follows"]:
			foot_button("Ask their party to join up", _do.bind({"type": "Link", "value": whom}))
	if me().get("company") != null and may("Invite") and not (who != null and roster().get("members", []).any(func(m: Dictionary) -> bool: return m["who"] == who)):
		foot_button("Invite to %s" % me()["company"]["name"], _do.bind({"type": "Recruit", "value": whom}))
	if friend and who != null:
		foot_button("Stop being friends", _ask_first.bind("Stop being friends?", "%s is not told, but no longer sees when you are online." % name, "Stop being friends", {"type": "Unfriend", "value": who}))
	elif not friend:
		foot_button("Ask to be friends", _do.bind({"type": "Befriend", "value": whom}))
	if group == NEAR or friend or with_us:
		_gift(name, r.get("body"))
	_block_button(name, whom)


## Credits for someone in sight. The server decides whether they are near enough.
func _gift(name: String, body: Variant) -> void:
	if body == null or int(body) == my_body() or not link.names.has(int(body)):
		return
	var trade: bool = state.deals.get("open", false)
	_amount("Credits")
	var what := {"type": "Pay", "to": int(body), "amount": amount}
	var sum := UiWords.credits(amount)
	foot_button("Give them %s" % sum, _ask_first.bind("Give %s %s?" % [name, sum], "Money you give is gone. Only they could give it back.", "Give it", what),
		not trade or (state.money != null and amount > int(state.money)))
	if not trade:
		_foot.add_child(UiKit.wrapped("This server does not have trade yet.", "Quiet"))


## The party and our friends tell us which body is whose.
func _who_is(body: Variant) -> Variant:
	for p: Dictionary in me().get("parties", []):
		for m: Dictionary in p["members"]:
			if body != null and m.get("body") == body:
				return m["who"]
	for f: Dictionary in me().get("friends", []):
		if body != null and f.get("body") == body:
			return f["who"]
	return null


func _block_button(name: String, whom: Dictionary) -> void:
	foot_button("Block", _ask_first.bind("Block %s?" % name, "You do not hear each other any more, and neither can invite the other. It ends a friendship, and one of you leaves the party you share. They are not told.", "Block", {"type": "Block", "who": whom, "yes": true}))


func _own_party() -> void:
	_head("Your place in the party", "")
	var mine: Dictionary = party()["members"].filter(func(m: Dictionary) -> bool: return m["who"] == me()["you"])[0]
	_detail.add_child(UiKit.fact("Your part of the pay", _part(mine)))
	_detail.add_child(UiKit.fact("Your ships", "The party may fly them" if me()["lends"] else "Only you may fly them"))
	foot_button("Stop lending your ships" if me()["lends"] else "Let the party fly your ships", _do.bind({"type": "Lend", "value": not me()["lends"]}))
	_detail.add_child(UiKit.wrapped("If somebody leaves your ship far from you, type /tow in chat. It is towed to a port for 150 credits, and the fuel it needs.", "Quiet"))
	foot_button("Mark where you are", func() -> void:
		if not waiting and not _cut_off() and link.mark_here():
			waiting = true
			_last = "Mark"
			named = false
			_waited = 0.0
			answer = ""
			refresh())
	foot_button("Take away your mark", _do.bind({"type": "Mark", "value": null}))
	if leads() and party()["follows"]:
		foot_button("Leave the linked parties", _do.bind({"type": "Unlink", "value": null}))
	var apart := 0
	for p: Dictionary in me()["parties"]:
		apart += p["members"].filter(elsewhere).size()
	if apart > 0:
		_detail.add_child(UiKit.wrapped("Some of you are in another copy of the world. " + ("You can bring everyone together in one. Those who fly have to land first, and nobody leaves a fight or the law this way." if leads() else "Your leader can bring everyone together.")))
		if leads():
			foot_button("Bring everyone together", _do.bind("Reunite"))
	foot_button("Leave the party", _do.bind("LeaveParty"))


func _lesson_line() -> String:
	var l := lessons()
	if l.get("now") != null:
		return ("Teaching %s" if l["now"]["teaching"] else "Learning from %s") % l["now"]["with"]["name"]
	return "Waiting for a mentor" if l.get("asking", false) else "You offer to teach" if l.get("teaches", false) else ""


func _own_lessons() -> void:
	var l := lessons()
	_head("Learning and teaching", "A mentor sits in your ship's spare seat and shows you round. They can take no money, cargo or ships from you, then or in the week after.")
	if l.get("now") != null:
		var now: Dictionary = l["now"]
		_detail.add_child(UiKit.fact("Your student" if now["teaching"] else "Your mentor", now["with"]["name"]))
		_detail.add_child(UiKit.wrapped("Long enough to count." if now["counts"] else "Not long enough to count yet."))
		foot_button("End the lesson", _do.bind("EndLesson"))
		return
	if l.get("asking", false):
		_detail.add_child(UiKit.wrapped("Players who teach can see that you wait. One of them may ask you to join their party. The lesson begins when they sit down in your ship with you aboard."))
	if l.get("asking", false):
		foot_button("Stop waiting for a mentor", _do.bind({"type": "AskMentor", "value": false}))
	elif not l.get("may_teach", false):
		foot_button("Ask for a mentor", _do.bind({"type": "AskMentor", "value": true}))
	if l.get("paused", false):
		_detail.add_child(UiKit.wrapped("Students were not happy with their lessons, so you cannot start new ones for two weeks.", "Quiet"))
	if l.get("teaches", false):
		_detail.add_child(UiKit.wrapped("You offer to teach. Those who wait are listed here. Invite one to your party, go to them and sit down in the spare seat of their ship."))
		foot_button("Stop teaching", _do.bind({"type": "Teach", "value": false}))
	else:
		foot_button("Offer to teach", _do.bind({"type": "Teach", "value": true}), not l.get("may_teach", false))
		if not l.get("may_teach", false):
			_detail.add_child(UiKit.wrapped("You can teach once you have finished ten jobs.", "Quiet"))
	if int(l.get("students", 0)) > 0:
		_detail.add_child(UiKit.fact("Students", UiWords.number(l["students"])))
		_detail.add_child(UiKit.fact("Still here after a month", UiWords.number(l["stayed"])))
		_detail.add_child(UiKit.fact("What they thought", "%.1f of 5" % l["stars"] if l["stars"] != null else "Shown once five have said"))
	if not l.get("looks", []).is_empty():
		_detail.add_child(UiKit.label("Earned", "Heading"))
		_detail.add_child(UiKit.wrapped("Everyone sees what you put on: one patch, one paint and one jacket at a time. They change nothing but how you look.", "Quiet"))
		for look: String in l["looks"]:
			var worn: bool = look in l.get("wears", [])
			var row := UiKit.hbox()
			var name_of := UiKit.label(UiWords.LOOKS.get(look, look))
			name_of.size_flags_horizontal = Control.SIZE_EXPAND_FILL
			name_of.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
			row.add_child(name_of)
			row.add_child(UiKit.button("Take off" if worn else "Put on", _do.bind({"type": "WearLook", "value": {"look": look, "on": not worn}})))
			_detail.add_child(row)
		if l.get("wears", []).any(func(k: String) -> bool: return k.begins_with("jacket_")):
			_detail.add_child(UiKit.wrapped("Armour on your chest or arms goes over the jacket and hides it.", "Quiet"))


## Someone who waits for a mentor, or who taught us.
func _lesson(r: Dictionary) -> void:
	if chosen.begins_with("taught:"):
		_head(r["name"], "How was it? They only ever see an average, and not who said what.")
		for n in range(5, 0, -1):
			foot_button("%d, %s" % [n, ["bad", "poor", "all right", "good", "very good"][n - 1]], _do.bind({"type": "Rate", "who": r["who"], "stars": n}), r["stars"] == n)
		_block_button(r["name"], _known(r))
		return
	_head(r["name"], "Would like a mentor. In a party you see where they are. The lesson begins when you sit down in the spare seat of their ship, with them aboard.")
	if not party().is_empty() and party()["members"].any(func(m: Dictionary) -> bool: return m["who"] == r["who"]):
		_detail.add_child(UiKit.wrapped("In your party."))
	elif party().is_empty() or leads():
		foot_button("Invite to your party", _do.bind({"type": "Invite", "value": _known(r)}))
	else:
		_detail.add_child(UiKit.wrapped("Only the leader of your party can invite them. You can also leave it and invite them to one of your own.", "Quiet"))
	_block_button(r["name"], _known(r))


func _part(m: Dictionary) -> String:
	var all := 0
	for x: Dictionary in party()["members"]:
		all += int(x["share"])
	return UiWords.percent(float(m["share"]) / maxi(all, 1))


func _mate(m: Dictionary) -> void:
	_head(m["name"], _place_of(m))
	var ours: bool = party()["members"].has(m)
	if ours:
		_detail.add_child(UiKit.fact("Part of the pay", _part(m)))
	if m["lends"] and m["who"] != me()["you"] and ours:
		_detail.add_child(UiKit.wrapped("Lets you fly their ships."))
	if ours and leads():
		var a := UiAmount.make("Shares of the pay", 1, 10, int(typed.get("share", m["share"])))
		a.changed.connect(func(n: int) -> void:
			typed["share"] = n
			_redraw())
		_foot.add_child(a)
		if typed.get("share", int(m["share"])) != int(m["share"]):
			var parts: Array = party()["members"].map(func(x: Dictionary) -> Array: return [x["who"], typed["share"] if x["who"] == m["who"] else int(x["share"])])
			foot_button("Set it to %d" % typed["share"], _do.bind({"type": "Split", "value": parts}))
	if m["who"] == me()["you"]:
		return
	if ours and leads():
		foot_button("Make them the leader", _do.bind({"type": "Lead", "value": m["who"]}))
		foot_button("Send away", _do.bind({"type": "Kick", "value": m["who"]}))
	elif not ours and leads() and not party()["follows"]:
		for p: Dictionary in me()["parties"]:
			if p["members"].has(m) and p["follows"]:
				foot_button("Send their party its own way", _do.bind({"type": "Unlink", "value": p["id"]}))
	if not me()["friends"].any(func(f: Dictionary) -> bool: return f["who"] == m["who"]):
		foot_button("Ask to be friends", _do.bind({"type": "Befriend", "value": _known(m)}))
	_gift(m["name"], m.get("body"))
	_block_button(m["name"], _known(m))


func _new_company() -> void:
	var fee := int(me()["founding_fee"])
	_head("Start a company", "Friends work under one name and share a bank. The %s credits it costs are the first money in that bank." % UiWords.number(fee))
	if me().get("offers", []).size() > 0:
		_detail.add_child(UiKit.wrapped("You have also been asked to join one."))
	var new_here: bool = not lessons().get("may_teach", false)
	var poor: bool = state.money != null and int(state.money) < fee
	if new_here:
		_detail.add_child(UiKit.wrapped("You can start one once you have finished ten jobs. You can join one that asks you at any time.", "Quiet"))
	_field("company", "Its name", 32)
	_field("tag", "A tag of 2 to 5 letters", 5)
	foot_button("Start it for %s" % UiWords.credits(fee), func() -> void:
		_do({"type": "Found", "name": str(typed.get("company", "")).strip_edges(), "tag": str(typed.get("tag", "")).strip_edges().to_upper()}),
		new_here or poor)
	if poor and not new_here:
		_foot.add_child(UiKit.wrapped("You do not have enough credits to start one.", "Quiet"))


func _own_company() -> void:
	var c: Dictionary = me()["company"]
	_head(c["name"], "")
	if roster().is_empty():
		if _list_asks > 2:
			_detail.add_child(UiKit.wrapped("The company list has not arrived.", "Quiet"))
			foot_button("Ask again", func() -> void:
				_list_asks = 1
				_list_waited = 0.0
				_ask_company()
				refresh())
		else:
			_detail.add_child(UiKit.wrapped("Asking for the list.", "Quiet"))
		return
	_detail.add_child(UiKit.fact("In the bank", "%s credits" % UiWords.number(roster()["bank"])))
	_detail.add_child(UiKit.fact("Your rank", roster()["ranks"][my_rank()]["name"] if my_rank() < roster()["ranks"].size() else ""))
	var daily := INF if my_rank() == 0 else float(roster()["ranks"][my_rank()]["daily"]) if my_rank() < roster()["ranks"].size() else 0.0
	if may("Spend") and my_rank() != 0:
		_detail.add_child(UiKit.fact("You may take out each day", UiWords.number(daily)))
	_amount("Credits")
	foot_button("Put %s in the bank" % UiWords.credits(amount), _do.bind({"type": "PayIn", "value": amount}), state.money != null and amount > int(state.money))
	if may("Spend"):
		foot_button("Take %s out" % UiWords.credits(amount), _do.bind({"type": "PayOut", "to": me()["you"], "amount": amount}), amount > minf(daily, roster()["bank"]))
	if my_rank() == 0:
		foot_button("End the company", _ask_first.bind("End %s?" % c["name"], "Everyone in it is on their own again. What is in the bank goes to you. This cannot be undone.", "End it", "Disband"))
	else:
		foot_button("Leave the company", _ask_first.bind("Leave %s?" % c["name"], "What you put in the bank stays there.", "Leave", "LeaveCompany"))


## Who uses a ship of the company, or where it is.
static func _ship_line(s: Dictionary) -> String:
	if s["at"] == null:
		return "At stake in a war"
	return _user(s) if s["used"] else UiShipsScreen.where(s["at"])


static func _user(s: Dictionary) -> String:
	return "%s uses it" % s["user"] if s["user"] != null else "Somebody uses it"


func _company_ship(s: Dictionary) -> void:
	_head(UiShipsScreen.title_of(s["model"]), "")
	if s["at"] == null:
		_detail.add_child(UiKit.wrapped("It is at stake in a war. Nobody can fly it until the war is over."))
		return
	_detail.add_child(UiKit.fact("Where", UiShipsScreen.where(s["at"])))
	_detail.add_child(UiKit.fact("Now", _user(s) if s["used"] else "Free"))
	_detail.add_child(UiKit.fact("Hull", UiWords.percent(s["hull"])))
	_detail.add_child(UiKit.fact("Fuel", UiWords.percent(s["fuel"])))
	if not _company_here():
		return
	if may("Use"):
		_detail.add_child(UiKit.wrapped("You can call it at any port, under Your ships. Whoever flies it pays for fuel, repairs and having it brought.", "Quiet"))
		foot_button("Your ships", func() -> void: go.emit("ships"))
	if may("Remove"):
		foot_button("Take it for yourself", _ask_first.bind("Take the %s?" % UiShipsScreen.title_of(s["model"]), "It is yours alone after that, in your own store at the ship seller's.", "Take it", {"type": "War", "value": {"type": "TakeShip", "value": s["ship"]}}), s["used"])


func _company_base(b: Dictionary) -> void:
	_head(b["name"], "The company's station, on %s." % UiGameLink.BODIES.get(int(b["body"]), "a moon") if b["station"] else "On %s." % UiGameLink.BODIES.get(int(b["body"]), "a moon"))
	_detail.add_child(UiKit.wrapped("Everyone in the company can go in and sleep there. Working in it, taking goods out and building each need a rank that allows it.", "Quiet"))
	if may("Station"):
		foot_button("Do not call it the station any more" if b["station"] else "Call it the company's station", _do.bind({"type": "SetStation", "value": null if b["station"] else b["id"]}))
	if _company_here():
		foot_button("Your bases", func() -> void: go.emit("bases"))


func _company_here() -> bool:
	if not roster().get("here", true):
		_detail.add_child(UiKit.wrapped("The company's ships and bases are in another copy of the world than you are. Here you can only look at them.", "Quiet"))
	return roster().get("here", true)


func _amount(words: String) -> void:
	var a := UiAmount.make(words, 1, 1_000_000, amount, true)
	a.changed.connect(func(n: int) -> void:
		amount = n
		_redraw())
	_foot.add_child(a)


func _colleague(m: Dictionary) -> void:
	var ranks: Array = roster()["ranks"]
	var rank := int(m["rank"])
	_head(m["name"], "%s, %s" % [ranks[rank]["name"], "online" if m["online"] else "offline"])
	if m["who"] == me()["you"]:
		return
	if may("Spend"):
		_amount("Credits")
		foot_button("Pay them %s from the bank" % UiWords.credits(amount), _do.bind({"type": "PayOut", "to": m["who"], "amount": amount}), amount > int(roster()["bank"]))
	if rank <= my_rank():
		_block_button(m["name"], _known(m))
		return # nobody can act on their equals
	if may("Ranks"):
		if rank - 1 > my_rank():
			foot_button("Raise to %s" % ranks[rank - 1]["name"], _do.bind({"type": "SetRank", "who": m["who"], "rank": rank - 1}))
		elif my_rank() == 0:
			foot_button("Hand the company over", _ask_first.bind("Hand it over to %s?" % m["name"], "They become the head and can do everything, also end the company. You move one rank down.", "Hand it over", {"type": "SetRank", "who": m["who"], "rank": 0}))
		if rank + 1 < ranks.size():
			foot_button("Lower to %s" % ranks[rank + 1]["name"], _do.bind({"type": "SetRank", "who": m["who"], "rank": rank + 1}))
	if may("Dismiss"):
		foot_button("Send away", _ask_first.bind("Send %s away?" % m["name"], "They leave the company at once.", "Send away", {"type": "Dismiss", "value": m["who"]}))
	_block_button(m["name"], _known(m))


## A lost or refused request for the list must not leave the page waiting for ever: ask once more, then say so.
func _wait_for_list(dt: float) -> void:
	if me().get("company") == null or not roster().is_empty() or _list_asks > 2:
		return
	_list_waited += dt
	if _list_waited <= WAIT_S:
		return
	_list_waited = 0.0
	_list_asks += 1
	if _list_asks == 2:
		_ask_company()
	else:
		refresh()


func _rank(at: int, r: Dictionary) -> void:
	_head(r["name"], "May do everything, and is the only one who can end the company." if at == 0 else "")
	if at == 0 or not may("Ranks") or at <= my_rank():
		if at > 0:
			_detail.add_child(UiKit.wrapped(_rights(r)))
			if "Spend" in r["may"]:
				_detail.add_child(UiKit.fact("From the bank each day", UiWords.number(r["daily"])))
		return
	var change := func(to: Dictionary) -> void: _do({"type": "EditRank", "rank": at, "to": r.merged(to, true)})
	_detail.add_child(UiKit.wrapped("What people of this rank may do."))
	for k: String in RIGHTS:
		var on: bool = k in r["may"]
		var with: Array = r["may"].filter(func(x: String) -> bool: return x != k) if on else r["may"] + [k]
		foot_button("%s: %s" % [RIGHTS[k], "yes" if on else "no"], change.bind({"may": with}), not may(k))
	if "Spend" in r["may"]:
		if int(r["daily"]) == 0:
			_detail.add_child(UiKit.wrapped("They can take nothing from the bank until you set how much they may have each day.", "Quiet"))
		var a := UiAmount.make("Credits a day", 0, 1_000_000, int(typed.get("daily", r["daily"])), true)
		a.changed.connect(func(n: int) -> void:
			typed["daily"] = n
			_redraw())
		_foot.add_child(a)
		if typed.has("daily"):
			foot_button("Set the limit to %s" % UiWords.credits(typed["daily"]), change.bind({"daily": typed["daily"]}))
	_field("rank", "New name for this rank", 24)
	foot_button("Rename it", func() -> void: change.call({"name": str(typed.get("rank", "")).strip_edges()}))
	foot_button("Add a rank like it", func() -> void:
		_do({"type": "EditRank", "rank": null, "to": r.merged({"name": "New rank"}, true)}))


func _process(dt: float) -> void:
	super(dt)
	_wait_for_list(dt)
	var now := hash(link.names)
	if group in [NEAR, FRIENDS, PARTY] and now != _near_seen:
		refresh()
	_near_seen = now
