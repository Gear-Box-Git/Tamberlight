class_name UiContractScreen
extends UiDealScreen
## Work that players offer each other. The pay is locked when a contract is posted, so whoever
## finishes it is always paid.

const OPEN := "Open to anyone"
const YOURS := "Posted by you"
const SEND := "Have crates carried"
const GUARD := "Hire a bodyguard"

var group := OPEN
var chosen := ""
var count := 1
var to := 0
var pay := 0
var bond := 0
var hours := 24
var minutes := 30


func first_ask() -> void:
	ask("Contracts")
	link.request({"type": "Deal", "value": "Shop"}) # for the crates you could send


func explain(words: String) -> String:
	if words == UiWords.REFUSALS["NotEnoughMoney"]:
		return "You do not have enough credits. The pay, or the deposit, is set aside at once."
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
	if name == GUARD:
		return [[GUARD, {}]]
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
	for g: String in [OPEN, YOURS, SEND, GUARD]:
		group_row(g, -1 if g == GUARD else listed(g).size(), g == group, func() -> void:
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
		}[group], "Quiet"))
	if not rows.any(func(r: Array) -> bool: return r[0] == chosen):
		_pick(rows[0][0] if not rows.is_empty() else "")
	for r: Array in rows:
		if group == SEND:
			list_row(r[0], r[1][0]["name"], "%s standing here" % UiWords.crates(r[1].size()), [], r[0] == chosen, _pick.bind(r[0]))
		elif group == GUARD:
			list_row(GUARD, "Someone to look after you", "Paid for each minute they are close to you", [], true, _pick.bind(GUARD))
		else:
			var c: Dictionary = r[1]
			var line := "%s, from %s" % [UiWords.crates(c["count"], "minute"), c["from"]] if _guards(c) else "%s, %s to %s" % [_goods(c), c["from"], c["to"]]
			list_row(r[0], c["title"], line, [["pay", UiWords.number(c["pay"])]], r[0] == chosen, _pick.bind(r[0]))


## Work that is about a person and paid by the minute.
func _guards(c: Dictionary) -> bool:
	return c["kind"] == "contract_guard"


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
	if group == GUARD:
		_hire()
		return
	var c: Dictionary = found[0][1]
	_detail.add_child(UiKit.wrapped(c["title"], "Heading"))
	_detail.add_child(UiKit.wrapped(c["about"] if c["about"] != "" else c["summary"]))
	if _guards(c):
		_detail.add_child(UiKit.wrapped("Minutes count within 60 metres on foot, or 3 kilometres in flight. The minutes you serve are paid, however it ends.", "Quiet"))
	else:
		_detail.add_child(UiJobsScreen.UiRouteLine.make([{"name": c["from"]}, {"name": c["to"]}]))
	_detail.add_child(UiKit.line())
	for f: Array in [["Posted by", "You" if c["mine"] else c["poster"]], ["Minutes", str(c["count"])] if _guards(c) else ["Cargo", _goods(c)], ["Pays", "%s credits" % UiWords.number(c["pay"])]]:
		_detail.add_child(UiKit.fact(f[0], f[1]))
	if c["bond"] > 0:
		_detail.add_child(UiKit.fact("Held until done", "%s credits" % UiWords.number(c["bond"])))
	_detail.add_child(UiKit.fact("Time to finish", UiWords.crates(c["hours"], "hour")))
	if c["mine"]:
		foot_button("Take it down, and get the pay back", ask.bind({"type": "Unpost", "id": c["id"]}))
	else:
		foot_button("Sign", ask.bind({"type": "Sign", "id": c["id"]}))


func _send(pile: Array) -> void:
	var sites: Array = contracts().get("sites", [])
	_detail.add_child(UiKit.wrapped("Have %s carried" % str(pile[0]["name"]).to_lower(), "Heading"))
	_detail.add_child(UiKit.wrapped("Someone signs, loads your crates and flies them there. They are paid when the crates arrive. If they lose them, you keep their deposit."))
	if sites.is_empty():
		return
	to = posmod(to, sites.size())
	if pay <= 0:
		pay = 200
	foot_button("To: %s" % sites[to]["name"], func() -> void:
		to += 1
		_redraw())
	count = clampi(count, 1, pile.size())
	_amount("Crates", 1, mini(24, pile.size()), count, false, func(n: int) -> void: count = n)
	_amount("Pay", 50, 1_000_000, pay, true, func(n: int) -> void: pay = n)
	_amount("Deposit they leave", 0, 1_000_000, bond, true, func(n: int) -> void: bond = n)
	_amount("Hours to finish", 1, 72, hours, false, func(n: int) -> void: hours = n)
	var items := pile.slice(0, count).map(func(c: Dictionary) -> String: return c["item"])
	foot_button("Post it, and set %s credits aside" % UiWords.number(pay), func() -> void:
		ask({"type": "Post", "kind": "contract_haul", "about": "", "count": count, "from": "", "to": sites[to]["key"], "crates": items,
			"flat": pay, "share_bp": 0, "least_share": 0, "costs": 0, "bond": bond, "hours": hours}),
		state.money != null and pay > state.money)


func _hire() -> void:
	_detail.add_child(UiKit.wrapped("Hire a bodyguard", "Heading"))
	_detail.add_child(UiKit.wrapped("Someone signs and stays close to you, on foot or in their own ship. Each minute they are near is paid. If they leave or you die, you get the rest back."))
	if pay <= 0:
		pay = 300
	hours = clampi(hours, ceili(minutes / 60.0), 72)
	_amount("Minutes", 5, 240, minutes, false, func(n: int) -> void: minutes = n)
	_amount("Pay in all", 50, 1_000_000, pay, true, func(n: int) -> void: pay = n)
	_amount("Hours to finish", ceili(minutes / 60.0), 72, hours, false, func(n: int) -> void: hours = n)
	foot_button("Post it, and set %s credits aside" % UiWords.number(pay), func() -> void:
		ask({"type": "Post", "kind": "contract_guard", "about": "", "count": minutes, "from": "", "to": "", "crates": [],
			"flat": pay, "share_bp": 0, "least_share": 0, "costs": 0, "bond": 0, "hours": hours}),
		state.money != null and pay > state.money)


func _amount(words: String, least: int, most: int, now: int, money: bool, put: Callable) -> void:
	var a := UiAmount.make(words, least, most, now, money)
	a.changed.connect(func(n: int) -> void:
		put.call(n)
		_redraw())
	_foot.add_child(a)
