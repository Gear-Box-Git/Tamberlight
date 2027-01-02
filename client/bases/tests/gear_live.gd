extends "res://fight/tests/play.gd"
## Guns and armour a player made, through the real screens on a real server: taken from the rack, fired, put
## away, worn and sold.
##
##   export XDG_DATA_HOME=$(mktemp -d)
##   godot --headless --path client -s res://bases/tests/gear_live.gd
##   cargo run -p tl-server --example show_gear -- $XDG_DATA_HOME/godot/app_userdata/Tamberlight/server_gear
##   godot --headless --path client -s res://bases/tests/gear_live.gd -- made [--shots=<folder>, with a display]
##
## The first run only makes a new player for the example to give things to.

var _server := -1


func _initialize() -> void:
	var made := "made" in OS.get_cmdline_user_args()
	if FileAccess.file_exists("user://identity.txt") and not made:
		printerr("FAIL  Set XDG_DATA_HOME to an empty folder first. This one belongs to a real player.")
		quit(1)
		return
	part = "made" if made else "none"
	var exe := ProjectSettings.globalize_path("res://bin/tamberlight-server") + (".exe" if OS.get_name() == "Windows" else "")
	_server = OS.create_process(exe, ["--port", "28317", "--bind", "127.0.0.1", "--save", OS.get_user_data_dir().path_join("server_gear"), "--start", "lodgings",
		"--preview", "fight", "--preview", "trade", "--preview", "craft", "--data", ProjectSettings.globalize_path("res://../data")])
	address = "127.0.0.1:28317"
	for a in OS.get_cmdline_user_args():
		if a.begins_with("--shots="):
			shots = a.trim_prefix("--shots=")
	await create_timer(2.0).timeout
	_run.call_deferred()


func _done() -> void:
	OS.kill(_server)


func _more() -> void:
	if part != "made":
		return
	var ui: Node = boot.get("ui")
	await open_counter("term_guns", "shelf")
	press_row("take:%d" % _stored("ostrell_p9"))
	await wait(0.6)
	var guns: Array = fight.get("kit")["guns"]
	check(guns.size() == 2 and guns[1]["made"] != null and guns[1]["made"]["by"] == "Pilot", "the gun you made is on you: %s" % [guns[-1]])
	check(ui.state.shelf["stored"].all(func(s: Dictionary) -> bool: return s["id"] != "ostrell_p9"), "and no longer on the rack")
	await picture("made_rack")
	press_row("workbench")
	await wait(0.4)
	press_row("slot:gun")
	await wait(0.3)
	press_row("gun:Carried:1")
	await wait(0.3)
	check("Made by Pilot, excellent" in ui.screen.note.text, "the bench says who made it: %s" % ui.screen.note.text)
	await picture("made_bench")
	ui.close_all()

	await open_counter("term_wardrobe", "suit_locker")
	press_row("slot:chest")
	await wait(0.3)
	await picture("made_wardrobe")
	press_row("take:%d" % _stored("dray_medium_chest"))
	await wait(0.6)
	var chest: Array = fight.get("kit")["worn"].filter(func(p: Dictionary) -> bool: return p["id"] == "dray_medium_chest")
	check(chest.size() == 1 and chest[0]["made"] != null, "the plate you made is worn: %s" % [chest])
	ui.close_all()

	# What is worn cannot be sold; what is put away can.
	ui.open("trade")
	await until(func() -> bool: return ui.state.deals.has("stalls"), 4.0)
	var gear := func() -> Array: return ui.state.deals["stalls"]["gear"].map(func(g: Dictionary) -> String: return g["design"])
	check(not "gun.ostrell_p9" in gear.call() and "suit.dray.pressure" in gear.call(), "the shop offers to sell only what is put away: %s" % [gear.call()])
	ui.close_all()
	await open_counter("term_guns", "shelf")
	press_row("store:1")
	await wait(0.6)
	check(fight.get("kit")["guns"].size() == 1, "the gun goes back")
	ui.close_all()
	ui.open("trade")
	await wait(1.0)
	check("gun.ostrell_p9" in gear.call(), "and can be sold now")
	ui.screen._pick_group(ui.screen.GEAR)
	for g: Dictionary in ui.state.deals["stalls"]["gear"]:
		if g["design"] == "gun.ostrell_p9":
			ui.screen._pick(g["item"])
	ui.screen.refresh()
	await picture("made_sell")
	_foot("Sell it to players")
	_foot("Put it up")
	await until(func() -> bool: return ui.state.deals["stalls"]["listings"].size() == 1, 3.0)
	var l: Array = ui.state.deals["stalls"]["listings"]
	check(l.size() == 1 and l[0]["gear"]["maker"] == "Pilot" and not "gun.ostrell_p9" in gear.call(), "it is on the stall under your name: %s %s" % [l, ui.screen.answer])
	ui.screen._pick_group(ui.screen.STALLS)
	await picture("made_stall")
	ui.close_all()


func _foot(starts: String) -> void:
	for c: Node in boot.get("ui").screen._foot.get_children():
		if c is Button and c.text.begins_with(starts):
			c.pressed.emit()
			return
	check(false, "no button that starts with " + starts)
