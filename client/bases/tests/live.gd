extends SceneTree
## Workshops and bases through the real screens, on a real server with both switched on.
##
##   export XDG_DATA_HOME=$(mktemp -d)
##   godot --headless --path client -s res://bases/tests/live.gd
##   cargo run -p tl-server --example show_base -- $XDG_DATA_HOME/godot/app_userdata/Tamberlight/server_bases   (from the repository; the first run prints it)
##   godot --headless --path client -s res://bases/tests/live.gd -- base [pictures=<folder>, with a display]
##
## The first run uses the workshop at Corrin Ring. The second stands in front of the base that the example made.
## Needs both programs in client/bin.

const PORT := 28313

var boot: Node
var ui: Node  ## A UiRoot. Naming the type here would load it before the game is there.
var ok := true
var server := -1
var pictures := ""


func _initialize() -> void:
	_run.call_deferred()


func _run() -> void:
	if FileAccess.file_exists("user://identity.txt") and not "base" in OS.get_cmdline_user_args():
		print("FAIL  Set XDG_DATA_HOME to an empty folder first. This one belongs to a real player.")
		quit(1)
		return
	UiSettings.shared().path = "user://test_settings.cfg"
	UiBindings.shared().path = "user://test_settings.cfg"
	for a in OS.get_cmdline_user_args():
		if a.begins_with("pictures="):
			pictures = a.trim_prefix("pictures=")
	var exe := ProjectSettings.globalize_path("res://bin/tamberlight-server" + (".exe" if OS.has_feature("windows") else ""))
	var save := OS.get_user_data_dir().path_join("server_bases")
	print("save at ", save)
	server = OS.create_process(exe, ["--port", str(PORT), "--bind", "127.0.0.1", "--preview", "trade", "--preview", "bases", "--start", "seat",
		"--save", save, "--data", ProjectSettings.globalize_path("res://../data")])
	await create_timer(2.0).timeout
	boot = load("res://boot/boot.tscn").instantiate()
	root.add_child(boot)
	ui = boot.ui
	root.get_node("Game").connect_to("127.0.0.1:%d" % PORT, "Sam")
	await _until(func() -> bool: return ui.state.connected and ui.state.money != null and ui.state.making.get("open", false))
	_say(ui.state.making.get("bases", false), "the server says workshops and bases are open")
	if "base" in OS.get_cmdline_user_args():
		await _at_the_base()
	else:
		await _at_the_port()
	OS.kill(server)
	print("LIVE BASES OK" if ok else "LIVE BASES FAILED")
	quit(0 if ok else 1)


func _at_the_port() -> void:
	ui.open("trade")
	await _until(func() -> bool: return ui.state.deals.has("shop") and not ui.screen.waiting)
	ui.screen.ask({"type": "Buy", "good": "tea_and_coffee", "crates": 2, "at_most": 10000, "aboard": true})
	await _until(func() -> bool: return ui.state.deals["shop"]["crates"].size() == 2)
	_say(ui.state.deals["shop"]["crates"].size() == 2, "bought two crates. %s" % ui.screen.answer)
	ui.close_all()
	ui.open("jobs")
	_go("go:bench")
	await _until(func() -> bool: return not ui.screen.craft.is_empty())
	_say(ui.screen_name == "bench" and ui.screen.craft.get("bench") == 2, "a level 2 bench at Corrin Ring")
	_say(ui.screen.listed().size() > 5, "%d guns to look at" % ui.screen.listed().size())
	_go("go:stores")
	await _until(func() -> bool: return not ui.screen.waiting and ui.state.making["bench"]["crates"].size() == 2)
	ui.screen._pick_group(StoresScreen.CRATES)
	_press("Empty all 2 that fit")
	await _until(func() -> bool: return not ui.screen.waiting and ui.state.making["bench"]["goods"].size() == 1)
	var goods: Array = ui.state.making["bench"]["goods"]
	_say(goods.size() == 1 and ui.state.making["bench"]["crates"].is_empty(), "emptied into the store: %s %s" % [goods, ui.screen.answer])
	var kg: int = goods[0]["kg"]
	ui.screen._pick_group(StoresScreen.STORE)
	_press("into your ship")
	await _until(func() -> bool: return not ui.screen.waiting and (ui.state.making["bench"]["goods"].is_empty() or ui.state.making["bench"]["goods"][0]["kg"] < kg))
	goods = ui.state.making["bench"]["goods"]
	_say(goods.is_empty() or goods[0]["kg"] < kg, "and a crate of it back in the ship. %s" % ui.screen.answer)
	ui.close_all()
	ui.open("bases")
	await create_timer(1.0).timeout
	_say(ui.state.making.has("mine") and ui.state.making["mine"].is_empty() and not ui.state.making.has("survey"), "no bases yet, and nothing to claim on a station")


func _at_the_base() -> void:
	var all: Dictionary = boot.entities.bases
	await _until(func() -> bool: return not all.is_empty())
	_say(all.size() == 1, "a base stands here")
	if all.is_empty():
		return
	var id: int = all.keys()[0]
	var site: BaseSite = all[id]
	_say(site.model.leaves.size() > 2 and site.points().size() > 4, "%d front doors" % site.model.leaves.size())
	if pictures != "":
		await create_timer(12.0).timeout
	await _picture("outside")
	# Straight to a door, as if walked: the server decides whether it is near enough.
	ui.open("bases")
	await _until(func() -> bool: return ui.state.making.has("mine") and ui.state.making.has("survey"))
	_say(ui.state.making["mine"].size() == 1, "listed as yours: %s" % ui.state.making["mine"][0]["name"])
	await _picture("bases")
	ui.screen._pick_group(HomesScreen.GROUND)
	await create_timer(0.5).timeout
	_say(ui.state.making["survey"]["fit"] == false, "somebody lives here already")
	await _picture("ground")
	ui.close_all()
	ui.open("base")
	await _until(func() -> bool: return not ui.screen.base.is_empty() and not ui.screen.base["depths"].is_empty())
	_say(ui.screen.base["modules"].size() == 12 and ui.screen.base["depths"].size() >= 256, "the plan shows 12 modules on real ground")
	await _picture("base")
	ui.screen.pick("tent")
	ui.screen.plan.move_to(Vector2i(14, 14))
	await _picture("build")
	ui.screen._on_plan(Vector2i(14, 14))
	await _until(func() -> bool: return ui.screen.base["modules"].size() == 13)
	_say(ui.screen.base["modules"].size() == 13, "sent the drones to put up a tent. %s" % ui.screen._say.text)
	await create_timer(0.5).timeout
	_say(site.model.laid.size() > 0 and ui.state.making["base"]["queue"].size() == 1, "they are at work")
	ui.open("base_stores")
	await _until(func() -> bool: return not ui.screen.rows_of(StoresScreen.STORE).is_empty())
	_say(ui.screen.rows_of(StoresScreen.STORE).size() > 3, "goods in the store")
	await _picture("stores")
	_go("go:bench", "Make things")
	await _until(func() -> bool: return not ui.screen.craft.is_empty())
	_say(ui.screen.craft.get("bench") == 1, "a bench of your own: level %s. %s" % [ui.screen.craft.get("bench"), ui.state.making["base"]["power"] if ui.state.making["base"].has("power") else ui.state.making["base"].keys()])
	await _picture("bench")
	ui.close_all()


## Presses the row that leads to another screen.
func _go(key: String, words := "") -> void:
	for b: Node in ui.screen.find_children("*", "UiFillButton", true, false):
		if b.get_meta("key") == key or (words != "" and b.get_meta("key") == "group:" + words):
			b.pressed.emit()
			return
	_say(false, "no row leads to " + key)


func _press(words: String) -> void:
	for c in ui.screen._foot.get_children():
		if c is Button and words in c.text and not c.disabled:
			c.pressed.emit()
			return
	_say(false, "no button says \"%s\", only %s" % [words, ui.screen._foot.get_children().filter(func(c: Node) -> bool: return c is Button).map(func(b: Button) -> String: return b.text)])


func _answer() -> void:
	await _until(func() -> bool: return not ui.screen.waiting)


func _picture(name: String) -> void:
	if pictures == "":
		return
	for i in 5:
		await process_frame
	await RenderingServer.frame_post_draw
	root.get_texture().get_image().save_png(pictures.path_join(name + ".png"))


func _until(what: Callable) -> void:
	var end := Time.get_ticks_msec() + (60000 if pictures != "" else 12000)
	while not what.call() and Time.get_ticks_msec() < end:
		await process_frame


func _say(good: bool, what: String) -> void:
	print("ok    " if good else "FAIL  ", what)
	ok = ok and good
