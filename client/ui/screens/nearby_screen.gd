class_name UiNearbyScreen
extends UiDealScreen
## The players you can see or have heard, with or without friends switched on: turn a voice off and on,
## and give somebody close by money.

## Set before the screen opens, to have that person chosen.
static var start_with := ""

var chosen := "" ## a name
var sending := false ## the form for money is open
var amount := 50
var sent := "" ## what last went through
var _confirm: Variant = null
var _seen := 0
var _shown_late := false


func _init() -> void:
	part_shown = "muted"


func build() -> void:
	if not link.money_answered.is_connected(_on_money):
		link.money_answered.connect(_on_money)
	if start_with != "":
		chosen = start_with
		start_with = ""
	super()


## [name, {"id": their body while in sight or -1, "heard"}], those talking first.
func people() -> Array:
	var all := {}
	for id: int in link.names:
		if id != link.me and not link.others.has(id):
			all[link.names[id]] = {"id": id}
	for name: String in link.heard.values() + link.muted.keys() + state.crew.filter(func(c: Dictionary) -> bool: return not c.get("you", false) and c.get("online", false)).map(func(c: Dictionary) -> String: return c["name"]):
		if not all.has(name):
			all[name] = {"id": -1}
	all.erase(state.player_name)
	for name: String in all:
		all[name]["heard"] = name in link.heard.values()
	var names: Array = all.keys()
	names.sort_custom(func(a: String, b: String) -> bool:
		var x: bool = a in state.talking
		return x if x != (b in state.talking) else a.naturalnocasecmp_to(b) < 0)
	return names.map(func(n: String) -> Array: return [n, all[n]])


func _status(name: String, r: Dictionary) -> String:
	var parts: Array = []
	if link.muted.has(name):
		parts.append("Muted")
	elif name in state.talking:
		parts.append("Talking now")
	elif r["heard"]:
		parts.append("Heard on voice")
	if r["id"] < 0:
		parts.append("not in sight" if not parts.is_empty() else "Not in sight")
	return ", ".join(PackedStringArray(parts))


func fill_lists() -> void:
	_title.text = "People near you"
	_sub.text = "Voices and money"
	var home := UiKit.button("Back to game", close)
	home.set_meta("key", "close") # so that drawing again keeps the focus on it
	_side.add_child(home)
	var rows := people()
	if rows.is_empty():
		_rows.add_child(UiKit.wrapped("Nobody else is in sight, and you have heard nobody.", "Quiet"))
	if not rows.any(func(r: Array) -> bool: return r[0] == chosen):
		_pick(rows[0][0] if not rows.is_empty() else "")
	for r: Array in rows:
		list_row(r[0], r[0], _status(r[0], r[1]), [], r[0] == chosen, _pick.bind(r[0]))


func _pick(name: String) -> void:
	if name != chosen:
		sending = false
		sent = ""
	chosen = name


func fill_detail() -> void:
	_waiting_words()
	var found := people().filter(func(r: Array) -> bool: return r[0] == chosen)
	if found.is_empty():
		return
	var r: Dictionary = found[0][1]
	_detail.add_child(UiKit.wrapped(chosen, "Heading"))
	if sending and r["id"] >= 0:
		_money_form(r["id"])
		return
	var off: bool = link.muted.has(chosen)
	_detail.add_child(UiKit.wrapped("Muted. You do not hear them until you unmute them here or leave the game." if off \
		else "Muting stops you hearing them until you leave the game. They are not told."))
	if sent != "":
		_detail.add_child(UiKit.wrapped(sent))
	foot_button("Unmute their voice" if off else "Mute their voice", func() -> void:
		link.mute(chosen, not link.muted.has(chosen))
		refresh())
	if r["id"] >= 0:
		foot_button("Send money", func() -> void:
			sending = true
			sent = ""
			answer = ""
			_focus_foot = true
			refresh(), not link.paying.is_empty() or (state.money != null and int(state.money) < 1))


func _money_form(id: int) -> void:
	_detail.add_child(UiKit.wrapped("Money you send is a gift. You have to be close enough to talk, and it cannot be taken back. There is no fee."))
	var most := maxi(1, int(state.money)) if state.money != null else 1_000_000
	var a := UiAmount.make("Credits to send", 1, most, amount, true)
	amount = a.value
	a.changed.connect(func(n: int) -> void:
		amount = n
		_redraw())
	_foot.add_child(a)
	foot_button("Send %s to %s" % [UiWords.credits(amount), chosen], _ask_send.bind(id, chosen), not link.paying.is_empty())
	foot_button("Do not send", func() -> void:
		back())


func _waiting_words() -> void:
	if link.paying.is_empty():
		return
	var words := "Sending %s to %s." % [UiWords.credits(link.paying["amount"]), link.paying["name"]]
	if _late():
		words = "No answer yet about %s to %s. It may still go through, so you cannot send more until the server answers." % [UiWords.credits(link.paying["amount"]), link.paying["name"]]
	_detail.add_child(UiKit.wrapped(words, "Strong"))


func _late() -> bool:
	return not link.paying.is_empty() and Time.get_ticks_msec() - int(link.paying["since"]) > WAIT_S * 1000


func _ask_send(id: int, name: String) -> void:
	var left := "" if state.money == null else " You will have %s left." % UiWords.credits(int(state.money) - amount)
	_confirm = UiPauseScreen.Confirm.ask(self, "Send %s to %s?" % [UiWords.credits(amount), name],
		"It cannot be taken back.%s" % left, "Send %s" % UiWords.credits(amount), _send.bind(id, name, amount))


func _send(id: int, name: String, sum: int) -> void:
	sending = false
	answer = ""
	sent = ""
	if link.names.get(id, "") != name:
		answer = UiWords.PAY["Gone"]
	else:
		link.send_money(id, sum)
	_focus_foot = true
	refresh()


func _on_money(name: String, sum: int, refusal: String) -> void:
	if refusal == "":
		sent = "Sent %s to %s." % [UiWords.credits(sum), name]
		answer = ""
	else:
		answer = UiWords.PAY.get(refusal, UiWords.refusal(refusal))
	if not _asking():
		refresh()


func _asking() -> bool:
	return is_instance_valid(_confirm) and not _confirm.is_queued_for_deletion()


func back() -> bool:
	if UiPauseScreen.Confirm.dismiss(_confirm):
		return true
	if sending:
		sending = false
		answer = ""
		_focus_foot = true
		refresh()
		return true
	return super()


## Drawing again would take the buttons from under a question.
func _on_changed(part: String) -> void:
	if not _asking():
		super(part)


func _process(dt: float) -> void:
	super(dt)
	var now := hash([link.names, link.heard, state.talking, state.crew.map(func(c: Dictionary) -> Array: return [c.get("name"), c.get("online")]), _late()])
	if now != _seen and not _asking():
		_seen = now
		refresh()
