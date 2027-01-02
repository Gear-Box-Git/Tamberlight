extends SceneTree
## Buys and sells through the real screens, on a real server with trade switched on. About 10 seconds.
##
##   XDG_DATA_HOME=$(mktemp -d) godot --headless --path client -s res://ui/tests/live_trade.gd
##
## Needs both programs in client/bin, like live.gd.

const PORT := 28312

var ui: CanvasLayer ## a UiRoot, but naming it here would load it before the Game node is known
var ok := true
var server := -1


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
	var exe := ProjectSettings.globalize_path("res://bin/tamberlight-server" + (".exe" if OS.has_feature("windows") else ""))
	server = OS.create_process(exe, ["--port", str(PORT), "--bind", "127.0.0.1", "--test", "--start", "seat",
		"--save", OS.get_user_data_dir().path_join("server_trade"), "--data", ProjectSettings.globalize_path("res://../data")])
	await create_timer(1.5).timeout
	root.get_node("Game").connect_to("127.0.0.1:%d" % PORT, "Sam")
	await _until(func() -> bool: return ui.state.connected and ui.state.money != null and ui.state.deals.get("open", false))
	_say(ui.state.deals.get("open", false), "the server says trade is open")
	var money: int = ui.state.money

	ui.open("jobs")
	var way: Array = ui.screen.find_children("*", "UiFillButton", true, false).filter(func(b: Button) -> bool: return b.get_meta("key") == "go:trade")
	_say(way.size() == 1, "the job board leads to the shop")
	way[0].pressed.emit()
	var shop := func() -> Dictionary: return ui.state.deals.get("shop", {})
	await _until(func() -> bool: return not shop.call().is_empty() and not ui.screen.waiting)
	_say(shop.call().get("place", "") == "Corrin Ring" and shop.call()["shelves"].size() > 5, "%d goods at %s" % [shop.call()["shelves"].size(), shop.call()["place"]])
	var screen: UiTradeScreen = ui.screen
	var good: Dictionary = shop.call()["shelves"].filter(func(s: Dictionary) -> bool: return s["good"] == "tea_and_coffee")[0]
	screen.chosen = good["good"]
	screen.refresh()
	for c in screen._foot.get_children():
		if c is UiAmount:
			c.set_to(3)
	_press("Buy 3 crates for %s" % UiWords.credits(good["buy"][2]))
	await _until(func() -> bool: return not screen.waiting)
	_say(shop.call()["crates"].size() == 3 and shop.call()["crates"].all(func(c: Dictionary) -> bool: return c["aboard"]), "three crates in the ship. %s" % screen.answer)
	_say(ui.state.money == money - good["buy"][2], "cost %d" % (money - ui.state.money))

	screen._pick_group(UiTradeScreen.MINE)
	_press("Put 3 crates on the dock")
	await _until(func() -> bool: return not screen.waiting)
	_say(shop.call()["crates"].all(func(c: Dictionary) -> bool: return not c["aboard"]), "and out again. %s" % screen.answer)
	for c in screen._foot.get_children():
		if c is UiAmount:
			c.set_to(3)
	money = ui.state.money
	var brings: int = shop.call()["shelves"].filter(func(s: Dictionary) -> bool: return s["good"] == good["good"])[0]["bring"][2]
	_press("Sell 3 crates for %s" % UiWords.credits(brings))
	await _until(func() -> bool: return not screen.waiting)
	_say(shop.call()["crates"].is_empty() and ui.state.money == money + brings, "sold for %d. %s" % [ui.state.money - money, screen.answer])

	ui.open("contract")
	await _until(func() -> bool: return not ui.screen.waiting)
	_say(ui.state.deals.get("contracts", {}).get("sites", []).size() == 1, "contracts: %s" % ui.state.deals.get("contracts"))

	# A bodyguard is hired, and then not needed after all.
	await _first_job()
	var purse: int = ui.state.money
	ui.screen.group = ui.screen.GUARD
	ui.screen._pick("")
	ui.screen.refresh()
	_press("Post it, and set 300 credits aside")
	await _until(func() -> bool: return not ui.screen.waiting)
	var mine: Array = ui.state.deals["contracts"]["open"]
	_say(mine.size() == 1 and mine[0]["count"] == 30 and ui.state.money == purse - 300, "posted: %s %s" % [mine, ui.screen.answer])
	ui.screen.group = ui.screen.YOURS
	ui.screen.refresh()
	_press("Take it down, and get the pay back")
	await _until(func() -> bool: return not ui.screen.waiting)
	_say(ui.state.deals["contracts"]["open"].is_empty() and ui.state.money == purse, "taken down, with %d back" % (ui.state.money - purse + 300))

	# A job at another port: that port is marked until you are there.
	var offers: Array = ui.state.offers.filter(func(o: Dictionary) -> bool: return o["title"] == "What is in the wall")
	_say(offers.size() == 1, "the survey is on the board")
	if offers.size() == 1:
		var game := root.get_node("Game")
		game.request({"type": "AcceptJob", "offer": offers[0]["id"]})
		var first := func() -> Dictionary: return game.local_state()["markers"][0] if game.local_state()["markers"].size() > 0 else {}
		await _until(func() -> bool: return first.call().get("name", "") == "Vantry")
		_say(first.call().get("name", "") == "Vantry" and first.call()["distance"] > 1.0e6, "a marker leads there: %s" % first.call())
		_say(game.local_state()["marks"].is_empty(), "and nothing is drawn so far away")
	OS.kill(server)
	print("LIVE TRADE OK" if ok else "LIVE TRADE FAILED")
	quit(0 if ok else 1)


## Nobody hires anybody before they finished a job, so this skips through a short one, as the test menu would.
func _first_job() -> void:
	var game := root.get_node("Game")
	game.request(TryList.ask(["job", "repair_sparks_in_the_street"]))
	await _until(func() -> bool: return ui.state.jobs.size() == 1)
	for i in 20:
		if ui.state.jobs.is_empty():
			break
		game.request({"type": "Test", "value": "Skip"})
		await create_timer(0.3).timeout
	_say(ui.state.jobs.is_empty(), "a first job is done")


func _press(words: String) -> void:
	for c in ui.screen._foot.get_children():
		if c is Button and c.text == words and not c.disabled:
			c.pressed.emit()
			return
	_say(false, "no button says \"%s\", only %s" % [words, ui.screen._foot.get_children().filter(func(c: Node) -> bool: return c is Button).map(func(b: Button) -> String: return b.text)])


func _until(what: Callable) -> void:
	var end := Time.get_ticks_msec() + 10000
	while not what.call() and Time.get_ticks_msec() < end:
		await process_frame


func _say(good: bool, what: String) -> void:
	print("ok    " if good else "FAIL  ", what)
	ok = ok and good
