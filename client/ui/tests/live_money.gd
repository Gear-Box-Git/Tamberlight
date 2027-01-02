extends SceneTree
## Two players on a real test server, through the real screens: one sends the other money, then has a crate
## carried for a share of what it sells for, and the share is paid. Also mutes a voice. About a minute.
##
##   XDG_DATA_HOME=$(mktemp -d) godot --headless --path client -s res://ui/tests/live_money.gd
##
## Needs both programs in client/bin, like live.gd. It starts itself again as the second player. Linux only.

const PORT := 28314
const GOOD := "tea_and_coffee"
const PERCENT := 50

var ui: CanvasLayer ## a UiRoot, but naming it here would load it before the Game node is known
var ok := true
var second := "bob" in OS.get_cmdline_user_args()
var shared := "" ## a folder in which the two leave each other notes
var sent: Array = [] ## what `money_answered` said


func _initialize() -> void:
	_run.call_deferred()


func _run() -> void:
	if FileAccess.file_exists("user://identity.txt"):
		print("FAIL  Set XDG_DATA_HOME to an empty folder first. This one belongs to a real player.")
		quit(1)
		return
	UiSettings.shared().path = "user://test_settings.cfg"
	UiBindings.shared().path = "user://test_settings.cfg"
	ui = load("res://ui/ui_root.tscn").instantiate()
	root.add_child(ui)
	ui.link.money_answered.connect(func(n: String, sum: int, why: String) -> void: sent.append([n, sum, why]))
	var pids: Array = []
	shared = OS.get_cmdline_user_args()[1] if second else OS.get_user_data_dir()
	if not second:
		var exe := ProjectSettings.globalize_path("res://bin/tamberlight-server" + (".exe" if OS.has_feature("windows") else ""))
		pids.append(OS.create_process(exe, ["--port", str(PORT), "--bind", "127.0.0.1", "--test", "--players", "2", "--start", "seat",
			"--save", shared.path_join("server_money"), "--data", ProjectSettings.globalize_path("res://../data")]))
		await create_timer(1.5).timeout
		var home := shared.path_join("bob")
		DirAccess.make_dir_recursive_absolute(home)
		# Not OS.set_environment: a child does not get what that sets.
		pids.append(OS.create_process("env", ["XDG_DATA_HOME=" + home, OS.get_executable_path(), "--headless", "--path", ProjectSettings.globalize_path("res://"), "-s", "res://ui/tests/live_money.gd", "--", "bob", shared]))
	root.get_node("Game").connect_to("127.0.0.1:%d" % PORT, "Bob" if second else "Ann")
	await _until(func() -> bool: return ui.state.connected and ui.state.money != null and ui.state.deals.get("open", false))
	_say(ui.state.deals.get("open", false), "on the server, with %s credits" % ui.state.money)
	if ok:
		if second:
			await _bob()
		else:
			await _ann()
	if not second:
		await _note("bob_done")
		_say(FileAccess.get_file_as_string(shared.path_join("bob_done")) == "ok", "the other player says it went well")
	for p: int in pids:
		OS.kill(p)
	if second:
		_leave("bob_done", "ok" if ok else "failed")
	print("LIVE MONEY OK" if ok else "LIVE MONEY FAILED", " (Bob)" if second else "")
	quit(0 if ok else 1)


func _ann() -> void:
	# Ten finished jobs, before which nobody may offer a share.
	for i in 10:
		await _job()
	# Out of the ships, to one spot, close enough to talk.
	_test({"type": "Go", "to": "corrin_hall/hall", "ship": false})
	await _note("bob_in")
	var purse: int = ui.state.money
	ui.open("nearby")
	await _until(func() -> bool: return "Bob" in ui.link.names.values())
	await _until(func() -> bool: return ui.screen.people().size() == 1)
	_say(ui.screen.people().size() == 1 and ui.screen.people()[0][0] == "Bob", "Bob is listed, with friends off: %s" % [ui.screen.people()])
	ui.screen.refresh()
	_press("Mute their voice")
	_say(ui.state.muted == ["Bob"], "Bob is muted")
	_press("Unmute their voice")
	_say(ui.state.muted == [], "and heard again")
	_press("Send money")
	_amount("Credits to send", 120)
	_press("Send 120 credits to Bob")
	_say(ui.state.money == purse, "nothing goes before yes")
	var yes: Button = ui.screen._confirm.yes
	yes.pressed.emit()
	yes.pressed.emit()
	await _until(func() -> bool: return not sent.is_empty() and ui.state.money != purse)
	await create_timer(1.0).timeout
	_say(sent == [["Bob", 120, ""]] and ui.state.money == purse - 120, "sent once: %s, %d less. %s" % [sent, purse - ui.state.money, ui.screen.answer])
	_leave("paid", "120")

	# A crate left on the dock, to be carried to Vantry for half of what it sells for.
	_ask({"type": "Buy", "good": GOOD, "crates": 1, "at_most": 100000, "aboard": false})
	var crates := func() -> Array: return ui.state.deals.get("shop", {}).get("crates", [])
	await _until(func() -> bool: return crates.call().size() == 1)
	ui.open("contract")
	await _until(func() -> bool: return not ui.screen.waiting and ui.screen.listed(ui.screen.SEND).size() == 1)
	ui.screen.group = ui.screen.SEND
	ui.screen._pick("")
	ui.screen.refresh()
	_press("Paid by: Fixed pay")
	_amount("Share out of 100", PERCENT)
	_amount("Share at least, in credits", 50)
	_amount("Your costs, in credits", 5)
	purse = ui.state.money
	_press("Post it, and set 50 credits aside")
	await _until(func() -> bool: return not ui.screen.waiting and ui.state.money != purse)
	_say(ui.state.money == purse - 50, "posted, with the least set aside. %s" % ui.screen.answer)
	_leave("posted", "")

	await _note("delivered")
	_test({"type": "Go", "to": "vantry/term_port", "ship": false})
	await create_timer(1.0).timeout
	ui.open("trade")
	await _until(func() -> bool: return not ui.screen.waiting)
	var kept := func() -> Array: return ui.state.deals.get("stalls", {}).get("stored", [])
	_ask("Stalls")
	await _until(func() -> bool: return kept.call().size() == 1)
	_say(kept.call().size() == 1, "the crate is kept for Ann at Vantry: %s" % [kept.call()])
	if kept.call().is_empty():
		return
	_ask({"type": "Fetch", "item": kept.call()[0]["item"]})
	await _until(func() -> bool: return ui.state.deals.get("shop", {}).get("place", "") == "Vantry" and crates.call().size() == 1)
	var shelf: Array = ui.state.deals["shop"]["shelves"].filter(func(s: Dictionary) -> bool: return s["good"] == GOOD)
	var brings: int = shelf[0]["bring"][0]
	purse = ui.state.money
	ui.screen._pick_group(UiTradeScreen.MINE)
	ui.screen.chosen = GOOD
	ui.screen.refresh()
	_press("Sell 1 crate for %s" % UiWords.credits(brings))
	await _until(func() -> bool: return ui.state.money != purse)
	await create_timer(0.5).timeout
	var kept_money: int = ui.state.money - purse
	_say(crates.call().is_empty() and kept_money > 0, "sold for %d, of which Ann keeps %d" % [brings, kept_money])
	_leave("sold", "%d %d" % [brings, brings - kept_money])


func _bob() -> void:
	# One job's worth of standing and money to give, as the test menu grants it.
	_test({"type": "Money", "amount": 2000})
	_test({"type": "Go", "to": "corrin_hall/hall", "ship": false})
	await create_timer(0.5).timeout
	var purse: int = ui.state.money
	_leave("bob_in", "")
	await _note("paid")
	await _until(func() -> bool: return ui.state.money != purse)
	_say(ui.state.money == purse + 120, "got %d" % (ui.state.money - purse))

	ui.open("nearby")
	await _until(func() -> bool: return ui.screen.people().size() == 1)
	ui.screen.refresh()
	_press("Send money")
	_amount("Credits to send", 1500)
	_press("Send 1,500 credits to Ann")
	ui.screen._confirm.yes.pressed.emit()
	await _until(func() -> bool: return not sent.is_empty())
	_say(ui.screen.answer == UiWords.PAY["NotAllowed"], "a new player cannot give 1,500: %s" % ui.screen.answer)

	await _note("posted")
	ui.open("contract")
	await _until(func() -> bool: return not ui.screen.waiting and ui.screen.contracts().get("open", []).size() == 1)
	var c: Dictionary = ui.screen.contracts()["open"][0]
	_say(c["share"] == PERCENT / 100.0 and c["least_share"] == 50 and c["costs"] == 5 and c["pay"] == 0, "the terms arrive: %s" % c)
	ui.screen._pick(str(c["id"]))
	ui.screen.refresh()
	_press("Sign")
	await _until(func() -> bool: return not ui.state.jobs.is_empty())
	_say(not ui.state.jobs.is_empty(), "signed. %s" % ui.screen.answer)
	_ask("Shop")
	var cargo := func() -> Array: return ui.state.deals.get("shop", {}).get("cargo", [])
	await _until(func() -> bool: return cargo.call().size() == 1)
	if cargo.call().is_empty():
		_say(false, "no crate to load: %s" % [ui.state.deals.get("shop")])
		return
	var item: Variant = cargo.call()[0]["item"]
	ui.state.notice.connect(func(t: String, _tone: String) -> void: print("       Bob is told: ", t))
	# Bob's ship stands on a Corrin pad, takes the crate, and then stands at Vantry.
	_test({"type": "Go", "to": "pad/5/0", "ship": true})
	await create_timer(2.0).timeout
	_ask({"type": "Shift", "items": [item], "aboard": true})
	await create_timer(1.0).timeout
	_test({"type": "Go", "to": "pad/7/0", "ship": true})
	await create_timer(2.0).timeout
	purse = ui.state.money
	_ask({"type": "Shift", "items": [item], "aboard": false})
	await _until(func() -> bool: return ui.state.jobs.is_empty())
	await create_timer(0.5).timeout
	if not ui.state.jobs.is_empty():
		_ask("Shop")
		await create_timer(1.0).timeout
		print("       Bob holds ", ui.state.jobs, " cargo ", cargo.call(), " at ", ui.state.deals.get("shop", {}).get("place"))
	_say(ui.state.jobs.is_empty() and ui.state.money == purse, "delivered, and nothing paid yet for arriving")
	_leave("delivered", "")

	await _note("sold")
	var sale := FileAccess.get_file_as_string(shared.path_join("sold")).split(" ")
	var brings := int(sale[0])
	await _until(func() -> bool: return ui.state.money != purse)
	var got: int = ui.state.money - purse
	# Half of what came in less 5 of costs, where a crate counts for at least its usual price.
	var least := (brings - 5) * PERCENT / 100
	_say(got >= least and got > 0 and got == int(sale[1]), "the share is paid: %d of a sale of %d, and that much less for Ann" % [got, brings])


func _job() -> void:
	var game := root.get_node("Game")
	game.request(TryList.ask(["job", "repair_sparks_in_the_street"]))
	await _until(func() -> bool: return ui.state.jobs.size() == 1)
	for i in 20:
		if ui.state.jobs.is_empty():
			break
		_test("Skip")
		await create_timer(0.3).timeout
	_say(ui.state.jobs.is_empty(), "a job is done")


func _test(what: Variant) -> void:
	root.get_node("Game").request({"type": "Test", "value": what})


func _ask(what: Variant) -> void:
	ui.link.request({"type": "Deal", "value": what})


func _leave(name: String, words: String) -> void:
	var f := FileAccess.open(shared.path_join(name), FileAccess.WRITE)
	f.store_string(words)


func _note(name: String) -> void:
	await _until(func() -> bool: return FileAccess.file_exists(shared.path_join(name)), 60.0)
	await create_timer(0.3).timeout
	_say(FileAccess.file_exists(shared.path_join(name)), "heard that " + name.replace("_", " "))


func _amount(words: String, to: int) -> void:
	for c in ui.screen._foot.get_children():
		if c is UiAmount and c.get_meta("key") == "amount:" + words:
			c.set_to(to)
			return
	_say(false, "no amount called " + words)


func _press(words: String) -> void:
	for c in ui.screen._foot.get_children():
		if c is Button and c.text == words and not c.disabled:
			c.pressed.emit()
			return
	_say(false, "no button says \"%s\", only %s" % [words, ui.screen._foot.get_children().filter(func(c: Node) -> bool: return c is Button).map(func(b: Button) -> String: return b.text)])


func _until(what: Callable, seconds := 10.0) -> void:
	var end := Time.get_ticks_msec() + seconds * 1000
	while not what.call() and Time.get_ticks_msec() < end:
		await process_frame


func _say(good: bool, what: String) -> void:
	print("ok    " if good else "FAIL  ", "Bob: " if second else "Ann: ", what)
	ok = ok and good
