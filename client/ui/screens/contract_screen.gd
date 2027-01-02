class_name UiContractScreen
extends UiDealScreen
## Work that players offer each other. The pay is locked when a contract is posted, so whoever
## finishes it is always paid.

const OPEN := "Open to anyone"
const YOURS := "Posted by you"
const SEND := "Have crates carried"
const GUARD := "Hire a bodyguard"
const ESCORT := "Hire an escort"
const GUNNER := "Hire a gunner"
const BOUNTY := "Post a bounty"
## How crates carried can be paid. Only they have something to sell afterwards, so only they can share it.
const WAYS: Array[String] = ["Fixed pay", "Share of the profit", "Both"]
const FIXED := 0
const SHARE := 1
const BOTH := 2
const SHARE_DAYS := 14 ## as in crates/tl-jobs/src/contracts.rs
## People you can hire: the contract, what the row says, and what they do for the pay.
const HIRES := {
	GUARD: ["contract_guard", "Someone to look after you", "Paid for each minute they are close to you",
		"Someone signs and stays close to you, on foot or in their own ship. Each minute they are near is paid. If they leave or you die, you get the rest back."],
	ESCORT: ["contract_escort", "Someone to fly beside you", "Paid when you arrive with them near",
		"Someone signs and flies with you in their own ship. They are paid when you land with them within 3 kilometres. You get a tenth back for each minute they leave you alone. If you die on the way, you get it all back."],
	GUNNER: ["contract_gunner", "Someone to man a turret", "Paid for each minute at the turret in flight",
		"Someone signs, boards your ship and sits at a turret. Each minute they are at it while you fly is paid. You get the rest back."],
}

var group := OPEN
var chosen := ""
var count := 1
var to := 0
var pay := 0
var bond := 0
var hours := 24
var minutes := 30
var way := FIXED
var percent := 25
var least := 100
var costs := 0


## People the law wants, whom a bounty can name.
func wanted() -> Array:
	return contracts().get("wanted", [])


func first_ask() -> void:
	ask("Contracts")
	link.request({"type": "Deal", "value": "Shop"}) # for the crates you could send


func explain(words: String) -> String:
	if words == UiWords.REFUSALS["NotEnoughMoney"]:
		return "You do not have enough credits. The pay, or the deposit, is set aside at once."
	if group == SEND and way != FIXED and words == UiWords.REFUSALS["NotAllowed"]:
		return "You can offer a share once you have finished ten jobs. Crates that already owe a share cannot owe another."
	if group == GUNNER and words == UiWords.REFUSALS["NotAllowed"]:
		return "None of your ships here has a turret."
	if words == UiWords.REFUSALS["Gone"] and (group == BOUNTY or _bounty(_shown())):
		return "The law does not want them any more."
	if group == OPEN and words == UiWords.REFUSALS["TooFar"]:
		return "They have already left. An escort has to sign before the trip starts."
	return super(words)


func contracts() -> Dictionary:
	return state.deals.get("contracts", {})


## Your crates standing at this port, by kind: [kind, crates].
func piles() -> Array:
	var by := {}
	for c: Dictionary in state.deals.get("shop", {}).get("crates", []):
		if not c["aboard"]:
			by.get_or_add(c["kind"], []).append(c)
	return by.keys().map(func(k: String) -> Array: return [k, by[k]])


func listed(name: String) -> Array:
	if name == SEND:
		return piles()
	if name == BOUNTY:
		return wanted().map(func(w: Dictionary) -> Array: return [w["key"], w])
	if HIRES.has(name):
		return [[name, {}]]
	return contracts().get("open", []).filter(func(c: Dictionary) -> bool: return c["mine"] == (name == YOURS)) \
		.map(func(c: Dictionary) -> Array: return [str(c["id"]), c])


func _pick(key: String) -> void:
	chosen = key
	count = 1
	pay = 0
	bond = 0


func fill_lists() -> void:
	_title.text = "Player contracts"
	_sub.text = "Paid from money that is already set aside"
	for g: String in [OPEN, YOURS, SEND] + HIRES.keys() + [BOUNTY]:
		group_row(g, -1 if HIRES.has(g) else listed(g).size(), g == group, func() -> void:
			group = g
			_pick("")
			answer = ""
			refresh())
	var gap := Control.new()
	gap.custom_minimum_size.y = 20
	_side.add_child(gap)
	group_row("Buy and sell", -1, false, func() -> void: go.emit("trade"))
	group_row("Job board", -1, false, func() -> void: go.emit("jobs"))

	var rows := listed(group)
	if rows.is_empty():
		_rows.add_child(UiKit.wrapped("Asking for the list." if waiting else {
			OPEN: "Nobody is hiring right now.",
			YOURS: "You have not posted any contracts.",
			SEND: "You have no crates standing at this port. Buy some, or unload them from your ship, and others can carry them for pay.",
			BOUNTY: "The law wants nobody right now.",
		}[group], "Quiet"))
	if not rows.any(func(r: Array) -> bool: return r[0] == chosen):
		_pick(rows[0][0] if not rows.is_empty() else "")
	for r: Array in rows:
		if group == SEND:
			list_row(r[0], r[1][0]["name"], "%s standing here" % UiWords.crates(r[1].size()), [], r[0] == chosen, _pick.bind(r[0]))
		elif group == BOUNTY:
			list_row(r[0], r[1]["name"], "The law pays %s credits for them" % UiWords.number(r[1]["bounty"]), [], r[0] == chosen, _pick.bind(r[0]))
		elif HIRES.has(group):
			list_row(group, HIRES[group][1], HIRES[group][2], [], true, _pick.bind(group))
		else:
			var c: Dictionary = r[1]
			var line := "%s, from %s" % [UiWords.crates(c["count"], "minute"), c["from"]] if _by_minute(c) else "%s to %s, with %s" % [c["from"], c["to"], c["poster"]] if _escorts(c) else "Bring in %s alive" % c["about"] if _bounty(c) else "%s, %s to %s" % [_goods(c), c["from"], c["to"]]
			var facts := [["pay", UiWords.number(c["pay"])]] if c["pay"] > 0 else []
			if c.get("share", 0.0) > 0.0:
				facts.append(["share", UiWords.percent(c["share"])])
			list_row(r[0], c["title"], line, facts, r[0] == chosen, _pick.bind(r[0]))


## Work that is about a person and paid by the minute.
func _by_minute(c: Dictionary) -> bool:
	return c["kind"] in ["contract_guard", "contract_gunner"]


func _escorts(c: Dictionary) -> bool:
	return c["kind"] == "contract_escort"


func _bounty(c: Dictionary) -> bool:
	return c.get("kind", "") == "contract_bounty"


## The contract that is open on the right, if one is.
func _shown() -> Dictionary:
	var found: Array = contracts().get("open", []).filter(func(c: Dictionary) -> bool: return str(c["id"]) == chosen)
	return found[0] if not found.is_empty() else {}


func _goods(c: Dictionary) -> String:
	var parts: Array = c["goods"].map(func(g: Dictionary) -> String: return "%s of %s" % [UiWords.crates(g["count"]), g["name"].to_lower()])
	return UiWords.list(parts) if not parts.is_empty() else c["summary"]


func fill_detail() -> void:
	var found := listed(group).filter(func(r: Array) -> bool: return r[0] == chosen)
	if found.is_empty():
		return
	if group == SEND:
		_send(found[0][1])
		return
	if group == BOUNTY:
		_price(found[0][1])
		return
	if HIRES.has(group):
		_hire()
		return
	var c: Dictionary = found[0][1]
	_detail.add_child(UiKit.wrapped(c["title"], "Heading"))
	_detail.add_child(UiKit.wrapped(c["about"] if c["about"] != "" and not _bounty(c) else c["summary"]))
	if c["kind"] == "contract_guard":
		_detail.add_child(UiKit.wrapped("Minutes count within 60 metres on foot, or 3 kilometres in flight. The minutes you serve are paid, however it ends.", "Quiet"))
	elif c["kind"] == "contract_gunner":
		_detail.add_child(UiKit.wrapped("Minutes count while you sit at a turret of their ship and it flies. The minutes you serve are paid, however it ends.", "Quiet"))
	elif _bounty(c):
		_detail.add_child(UiKit.wrapped("Knock them down or make them give up, then arrest them. If someone else brings them in, or they pay their fines, you are not paid. The law's own bounty comes on top.", "Quiet"))
	else:
		_detail.add_child(UiJobsScreen.UiRouteLine.make([{"name": c["from"]}, {"name": c["to"]}]))
	if _escorts(c):
		_detail.add_child(UiKit.wrapped("Fly within 3 kilometres of them. You are paid when they land with you near. Each minute you leave them alone costs a tenth, and if they die you are not paid.", "Quiet"))
	_detail.add_child(UiKit.line())
	var facts := [["Posted by", "You" if c["mine"] else c["poster"]]]
	if _by_minute(c):
		facts.append(["Minutes", str(c["count"])])
	elif _bounty(c):
		facts.append(["Wanted", c["about"]])
	elif not _escorts(c):
		facts.append(["Cargo", _goods(c)])
	var shares: bool = c.get("share", 0.0) > 0.0
	facts.append(["Pays", "No fixed pay" if shares and c["pay"] == 0 else "%s credits" % UiWords.number(c["pay"])])
	if shares:
		facts.append(["Share of the profit", UiWords.percent(c["share"])])
		facts.append(["At least", UiWords.credits(c["least_share"])])
		facts.append(["Costs taken off first", UiWords.credits(c["costs"])])
	for f: Array in facts:
		_detail.add_child(UiKit.fact(f[0], f[1]))
	if c["bond"] > 0:
		_detail.add_child(UiKit.fact("Deposit they leave" if c["mine"] else "Deposit you leave", "%s credits" % UiWords.number(c["bond"])))
	_detail.add_child(UiKit.fact("Time to finish", UiWords.crates(c["hours"], "hour")))
	if shares:
		_share_terms(c["mine"], c["pay"], roundi(c["share"] * 100), c["least_share"], c["costs"])
	if c["mine"]:
		foot_button("Take it down, and get the pay back", ask.bind({"type": "Unpost", "id": c["id"]}))
	else:
		foot_button("Sign", ask.bind({"type": "Sign", "id": c["id"]}))


func _send(pile: Array) -> void:
	var sites: Array = contracts().get("sites", [])
	_detail.add_child(UiKit.wrapped("Have %s carried" % str(pile[0]["name"]).to_lower(), "Heading"))
	_detail.add_child(UiKit.wrapped(["Someone signs, loads your crates and flies them there. They are paid when the crates arrive. If they lose them, you keep their deposit.",
		"Someone signs and flies your crates there. Nothing is paid for arriving. They get part of what you sell the crates for.",
		"Someone signs and flies your crates there. They are paid when the crates arrive, and get part of what you sell them for."][way]))
	if way != FIXED:
		_share_terms(true, pay if way == BOTH else 0, percent, least, costs, true)
	if sites.is_empty():
		return
	to = posmod(to, sites.size())
	if pay <= 0:
		pay = 200
	foot_button("To: %s" % sites[to]["name"], func() -> void:
		to += 1
		_redraw())
	foot_button("Paid by: %s" % WAYS[way], func() -> void:
		way = (way + 1) % WAYS.size()
		_redraw())
	count = clampi(count, 1, pile.size())
	_amount("Crates", 1, mini(24, pile.size()), count, false, func(n: int) -> void: count = n)
	if way != SHARE:
		_amount("Pay in credits", 50, 1_000_000, pay, true, func(n: int) -> void: pay = n)
	if way != FIXED:
		_amount("Share out of 100", 1, 90, percent, false, func(n: int) -> void: percent = n)
		_amount("Share at least, in credits", 50, 1_000_000, least, true, func(n: int) -> void: least = n)
		_amount("Your costs, in credits", 0, 1_000_000, costs, true, func(n: int) -> void: costs = n)
	_amount("Deposit in credits", 0, 1_000_000, bond, true, func(n: int) -> void: bond = n)
	_amount("Hours to finish", 1, 72, hours, false, func(n: int) -> void: hours = n)
	var items := pile.slice(0, count).map(func(c: Dictionary) -> String: return c["item"])
	_post_button({"type": "Post", "kind": "contract_haul", "about": "", "count": count, "from": "", "to": sites[to]["key"], "crates": items,
		"flat": pay if way != SHARE else 0, "share_bp": percent * 100 if way != FIXED else 0, "least_share": least if way != FIXED else 0,
		"costs": costs if way != FIXED else 0, "bond": bond, "hours": hours})


## The same words for the one who posts and the one who signs: an example in credits first, then the rules.
func _share_terms(mine: bool, flat: int, part: int, at_least: int, off: int, posting := false) -> void:
	var seller := "you sell" if mine else "the poster sells"
	var worker := "they get" if mine else "you get"
	var sale := 1000 + off
	var cut := (sale - off) * part / 100
	var words := "Example: the crates sell for %s. Less %s of costs, %d%% is %s." % [UiWords.credits(sale), UiWords.credits(off), part, UiWords.credits(cut)]
	words += (" That is under the least, so %s %s" if cut < at_least else " So %s %s") % [worker, UiWords.credits(maxi(cut, at_least))]
	words += ", and %s for arriving." % UiWords.credits(flat) if flat > 0 else "."
	_detail.add_child(UiKit.wrapped(words))
	_detail.add_child(UiKit.wrapped("The share is paid as %s. Only sales within %d days of the work ending count. The share comes to at least %s, paid by the end of those days. If only some crates arrive, that least shrinks to match." \
		% [seller, SHARE_DAYS, UiWords.credits(at_least)], "Quiet"))
	_detail.add_child(UiKit.wrapped("Profit here is what the crates sell for after the port's cut, less the agreed costs. Each crate counts for at least its usual price, even if it is sold cheaply or given away.", "Quiet"))
	if posting:
		_detail.add_child(UiKit.wrapped("The least is set aside now. What your sales have already paid of it comes back to you after those days.", "Quiet"))


func _hire() -> void:
	var hire: Array = HIRES[group]
	var trip := group == ESCORT
	var sites: Array = contracts().get("sites", [])
	_detail.add_child(UiKit.wrapped(group, "Heading"))
	_detail.add_child(UiKit.wrapped(hire[3]))
	if trip and sites.is_empty():
		return
	if pay <= 0:
		pay = 300
	var least := 1 if trip else ceili(minutes / 60.0)
	hours = clampi(hours, least, 72)
	if trip:
		to = posmod(to, sites.size())
		foot_button("To: %s" % sites[to]["name"], func() -> void:
			to += 1
			_redraw())
	else:
		_amount("Minutes", 5, 240, minutes, false, func(n: int) -> void: minutes = n)
	_amount("Credits in all", 50, 1_000_000, pay, true, func(n: int) -> void: pay = n)
	_amount("Hours to finish", least, 72, hours, false, func(n: int) -> void: hours = n)
	_post_button({"type": "Post", "kind": hire[0], "about": "", "count": 1 if trip else minutes, "from": "", "to": sites[to]["key"] if trip else "", "crates": [],
		"flat": pay, "share_bp": 0, "least_share": 0, "costs": 0, "bond": 0, "hours": hours})


func _price(w: Dictionary) -> void:
	_detail.add_child(UiKit.wrapped("Post a bounty on %s" % w["name"], "Heading"))
	_detail.add_child(UiKit.wrapped("Someone signs, and is paid when they bring %s in alive. The law's own bounty comes on top. If someone else gets there first, or the fines are paid, you get the pay back." % w["name"]))
	if pay <= 0:
		pay = 500
	_amount("Pay in credits", 50, 1_000_000, pay, true, func(n: int) -> void: pay = n)
	_amount("Hours to finish", 1, 72, hours, false, func(n: int) -> void: hours = n)
	_post_button({"type": "Post", "kind": "contract_bounty", "about": w["key"], "count": 1, "from": "", "to": "", "crates": [],
		"flat": pay, "share_bp": 0, "least_share": 0, "costs": 0, "bond": 0, "hours": hours})


## The pay is set aside at once, so without it the button is off and says why.
func _post_button(post: Dictionary) -> void:
	var held: int = post["flat"] + post["least_share"]
	var short: bool = state.money != null and held > state.money
	foot_button("Post it, and set %s aside" % UiWords.credits(held), ask.bind(post), short)
	if short:
		_foot.add_child(UiKit.wrapped("You do not have enough credits for that pay.", "Quiet"))


func _amount(words: String, least: int, most: int, now: int, money: bool, put: Callable) -> void:
	var a := UiAmount.make(words, least, most, now, money)
	a.changed.connect(func(n: int) -> void:
		put.call(n)
		_redraw())
	_foot.add_child(a)
