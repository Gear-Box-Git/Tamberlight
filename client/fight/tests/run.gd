extends "res://fight/tests/play.gd"
## Starts the server beside the client, and plays the first half of play.gd on it: the gun, the
## lockers, and something thrown. build.py --smoke runs this.
##   godot --headless --path client -s res://fight/tests/run.gd

var _server := {}


func _initialize() -> void:
	for a in OS.get_cmdline_user_args():
		if a.begins_with("--part="):
			part = a.trim_prefix("--part=") # "law" alone, for working on it
	var exe := ProjectSettings.globalize_path("res://bin/tamberlight-server") + (".exe" if OS.get_name() == "Windows" else "")
	var save := OS.get_user_data_dir().path_join("fight_test_%d" % OS.get_process_id())
	var data := ProjectSettings.globalize_path("res://").path_join("../data")
	_server = OS.execute_with_pipe(exe, ["--port", "0", "--bind", "127.0.0.1", "--save", save, "--start", "lodgings", "--preview", "fight", "--data", data, "--with-parent"])
	var said: String = _server["stdio"].get_line() if not _server.is_empty() else ""
	if not said.begins_with("LISTENING port="):
		printerr("FAIL the server did not start: ", said)
		quit(1)
		return
	address = "127.0.0.1:" + said.get_slice("port=", 1).get_slice(" ", 0)
	_run.call_deferred()


func _done() -> void:
	OS.kill(_server["pid"])


## Takes what is asked of the server instead of it, so that it can be read.
class Asked:
	extends RefCounted
	var all: Array = []
	func request(a: Dictionary) -> int:
		all.append(a)
		return all.size()


## The law's side of the screens. No server makes a marshal stop a lone player, so the news is made up here
## and handed to the script that hears it.
func _more() -> void:
	if part not in ["", "law"]:
		return
	var ui: Node = boot.get("ui")
	await _wrist_down()
	var link: Node = ui.get("link")
	var real: Object = link.get("game")
	var asked := Asked.new()
	link.set("game", asked)
	await _stops(asked)
	await _marshals()
	await _wanted()
	_seated()
	link.set("game", real)


## Whatever screen is up, and the slate on the arm, which takes a moment to come down.
func _wrist_down() -> void:
	var ui: Node = boot.get("ui")
	ui.call("close_all")
	if ui.get("slate") != null and ui.get("slate").raised():
		ui.get("slate").close()
		await until(func() -> bool: return not ui.get("slate").raised(), 10.0)
	await wait(0.5)


func hear(news: Dictionary) -> void:
	fight.call("_on_event", {"type": "Fight", "value": news})


func stop(why: String, fine := 1500) -> void:
	hear({"type": "Stopped", "by": 999, "why": why, "seconds": 20.0, "fine": fine})
	await wait(0.15)


func rows() -> Array:
	return fight.get("hud").get("_stop_rows").get_children().map(func(k: Node) -> String: return k.shown())


## One press of a key, and what it asked for.
func press(code: Key, asked: Asked) -> Array:
	asked.all.clear()
	fight.get("stopped")["sent"] = 0.0
	await tap(code)
	return asked.all.duplicate()


func answered(how: String) -> Array:
	return [{"type": "Fight", "value": {"type": "Answer", "how": how}}]


func _stops(asked: Asked) -> void:
	var hud: Node = fight.get("hud")
	await tap(KEY_T)
	await until(func() -> bool: return fight.get("hands")["raised"] > 0.95, 4.0)
	boot.get("ui").state.take({"money": 50000}) # the counters before this have left little
	await stop("Goods")
	var panel: Control = hud.get("_stop")
	check(panel.is_visible_in_tree() and not hud.get("_gun").get("size") == Vector2.ZERO, "being stopped opens a panel")
	check(hud.get("_stop_why").text == FightWords.WHY["Goods"] and "stopped you" in hud.get("_stop_by").text, "which says who and why")
	check(rows().size() == 4 and "1 Pay the 1,500 fine and lose the goods" in rows(), "with the ways to answer and their keys: %s" % [rows()])
	asked.all.clear()
	fight.get("stopped")["sent"] = 0.6 # as it is when the panel opens
	await tap(KEY_1)
	check(asked.all.is_empty(), "whoever was just drawing a gun has not paid: %s" % [asked.all])
	for want: Array in [[KEY_1, "Pay"], [KEY_2, "Talk"], [KEY_3, "Hide"], [KEY_4, "Run"]]:
		var got := await press(want[0], asked)
		check(got == answered(want[1]), "%s is asked with its key: %s" % [want[1], got])

	# The controller: RB held with a face button, which must not strap or reload as well.
	asked.all.clear()
	fight.get("stopped")["sent"] = 0.0
	for down: Array in [[JOY_BUTTON_RIGHT_SHOULDER, true], [JOY_BUTTON_B, true], [JOY_BUTTON_B, false], [JOY_BUTTON_RIGHT_SHOULDER, false]]:
		var e := InputEventJoypadButton.new()
		e.button_index = down[0]
		e.pressed = down[1]
		e.set_meta("pad", true)
		Input.parse_input_event(e)
		await wait(0.1)
	check(asked.all == answered("Talk"), "and from the controller, with nothing else: %s" % [asked.all])

	var before: int = fight.call("loaded")
	var had: int = fight.call("in_hand")
	asked.all.clear()
	click(MOUSE_BUTTON_LEFT, true)
	await wait(0.2)
	for code: Key in [KEY_G, KEY_T, KEY_R, KEY_N, KEY_C]:
		await tap(code)
	check(fight.call("loaded") == before and fight.call("in_hand") == had and asked.all.is_empty(), "no shot, throw or change of gun meanwhile: %s" % [asked.all])
	var left: Array = fight.call("prompts", [{"action": "put_down", "text": "Put down"}, {"action": "strap", "text": "Strap it down"}, {"action": "use", "text": "Open the door"}])
	check(left.map(func(p: Dictionary) -> String: return p["action"]) == ["use"], "and the crate's keys are not offered: %s" % [left])
	# Carrying a crate.
	fight.get("stopped")["sent"] = 0.0
	Input.action_press("stop_run")
	fight.call("_keys", {"person": {"carrying": 5}}, 0.0)
	Input.action_release("stop_run")
	check(asked.all == answered("Run"), "someone carrying a crate can answer: %s" % [asked.all])
	var time: float = fight.get("stopped")["left"]
	await wait(0.5)
	check(fight.get("stopped")["left"] < time and hud.get("_stop_bar").value < 1.0, "the time runs down")

	hear({"type": "StopOver", "how": "Caught"})
	await wait(0.15)
	check(not panel.visible and not fight.call("is_stopped"), "the panel closes when it is over")
	asked.all.clear()
	check(fight.call("loaded") == before, "a trigger still held does not fire")
	click(MOUSE_BUTTON_LEFT, false)
	await wait(0.2)
	await tap(KEY_1)
	check(not asked.all.any(func(a: Dictionary) -> bool: return a["value"]["type"] == "Answer") and asked.all.size() == 1, "and the key is the gun's again: %s" % [asked.all])

	await stop("Wanted", 10200)
	boot.get("ui").state.take({"money": 50000})
	await wait(0.1)
	check(rows() == ["1 Pay the 10,200 you owe", "2 Give yourself up", "4 Run"], "someone wanted has other answers: %s" % [rows()])
	var got := await press(KEY_2, asked)
	check(got == [{"type": "Fight", "value": {"type": "GiveUp"}}], "and gives up with the request there always was: %s" % [got])
	got = await press(KEY_1, asked)
	check(got == answered("Pay"), "or pays what is owed: %s" % [got])
	check((await press(KEY_3, asked)).is_empty(), "there is nothing to hide from them")
	boot.get("ui").state.take({"money": 10})
	await wait(0.1)
	check((await press(KEY_1, asked)).is_empty() and not rows().is_empty() and "not enough money" in rows()[0], "without the money it cannot be paid: %s" % [rows()])
	hear({"type": "Died", "by": null, "wakes_in": 30.0})
	check(not fight.call("is_stopped"), "death ends it")
	fight.set("wakes_in", -1.0)
	await stop("Report")
	hear({"type": "Prison", "left": 300, "block": 0, "dug": [0, 0, 0, 0], "ore": 0})
	check(not fight.call("is_stopped"), "so does prison")
	hear({"type": "Prison", "left": null, "block": 0, "dug": [], "ore": 0})
	# A patrol ship is answered from the pilot's seat, which a guard is not.
	var ui: Node = boot.get("ui")
	ui.state.combat["contacts"] = [{"id": 999, "name": "Fair Warning"}]
	hear({"type": "Stopped", "by": 999, "why": "Checkpoint", "seconds": 30.0, "fine": 0})
	ui.state.combat.erase("contacts")
	ui.state.context = "pilot"
	check(fight.call("can_answer"), "whoever is flying can answer a patrol ship")
	await wait(0.15)
	check("Fair Warning has stopped you" in hud.get("_stop_by").text.replace("\n", " ") and "alongside" in hud.get("_stop_note").text, "which is named, and says to hold still: %s" % [hud.get("_stop_note").text])
	hear({"type": "StopOver", "how": "Waved"})
	await stop("Checkpoint")
	ui.state.context = "pilot"
	check(not fight.call("can_answer"), "a guard has to wait until they stand up")
	await wait(0.1)
	root.get_node("/root/Game").emit_signal("connection_lost")
	check(not fight.call("is_stopped"), "and a lost connection")
	var said: Array = []
	boot.get("ui").state.notice.connect(func(words: String, _tone: String) -> void: said.append(words))
	hear({"type": "Freed", "place": "the arrivals hall at Corrin"})
	await wait(0.7)
	check(said == ["Time served. You are back in the arrivals hall at Corrin, and your record is clean."], "time served says where you are: %s" % [said])


func _marshals() -> void:
	var entities: Node = boot.get("entities")
	var offers := func() -> Array:
		var body := PersonRig.new()
		entities.people[999] = body
		var at: Vector3 = game.call("transform_of", 999).origin
		var out: Array = fight.call("things", at).filter(func(t: Dictionary) -> bool: return t["action"].get("value", {}).get("who") == 999)
		entities.people.erase(999)
		body.free()
		return out.map(func(t: Dictionary) -> String: return t["action"]["value"]["type"])
	var record := {"type": "Record", "wanted": false, "crimes": [], "fines": 0, "bounty": 0, "sentence": 0, "rank": "Deputy", "on_shift": true}
	hear(record)
	check(offers.call().is_empty() or offers.call() == [], "nothing to do to somebody nobody suspects")
	hear({"type": "Suspect", "who": 999, "why": "Goods"})
	check(offers.call() == ["Stop"], "a suspect can be stopped: %s" % [offers.call()])
	# Goods are searched for. Nobody is taken in for them.
	fight.get("people").set_how(999, "Down")
	check(offers.call() == ["Treat"], "someone down who has only goods on them is helped: %s" % [offers.call()])
	hear({"type": "Suspect", "who": 999, "why": "Wanted"})
	for how: String in ["Down", "GivenUp"]:
		fight.get("people").set_how(999, how)
		check(offers.call() == ["Arrest"], "and brought in when %s: %s" % [how, offers.call()])
	fight.get("people").set_how(999, "Up")
	hear({"type": "Suspect", "who": 999, "why": null})
	check(offers.call().is_empty(), "until they may not be")
	hear({"type": "Suspect", "who": 999, "why": "Report"})
	root.get_node("/root/Game").emit_signal("despawned", 999)
	check(offers.call().is_empty(), "or have gone")

	# Between inmates: some of the time one has worked off, for the other.
	var given := func() -> Array:
		var body := PersonRig.new()
		entities.people[999] = body
		var out: Array = fight.call("things", game.call("transform_of", 999).origin).filter(func(t: Dictionary) -> bool: return t["action"].get("value", {}).get("to") == 999)
		entities.people.erase(999)
		body.free()
		return out.map(func(t: Dictionary) -> String: return t["text"])
	var names: Dictionary = boot.get("ui").link.names
	names[999] = "Sam"
	check(given.call().is_empty(), "nobody outside gives their time away")
	hear({"type": "Prison", "left": 300, "block": 0, "dug": [0, 0, 0, 0], "ore": 0})
	check(given.call() == ["Give Sam a minute of the time you worked off"], "an inmate can do another a favour: %s" % [given.call()])
	names[999] = "Warder Holt"
	check(given.call().is_empty(), "but not a warder")
	names.erase(999)
	hear({"type": "Prison", "left": null, "block": 0, "dug": [], "ore": 0})

	hear({"type": "Call", "id": 7, "crime": "Assault", "by": "Sam", "area": "Vantry", "at": {}, "seconds": 300.0})
	var places := [{"id": 7, "kind": "call", "place": Vector3(0, 0, -30)}]
	var marks: Array = fight.call("calls_marked", Vector3.ZERO, Basis.IDENTITY, places)
	check(marks.size() == 1 and marks[0]["name"] == "Assault call" and is_equal_approx(marks[0]["distance"], 30.0), "a call is marked: %s" % [marks])
	hear({"type": "Answered", "id": 7})
	check(fight.call("calls_marked", Vector3.ZERO, Basis.IDENTITY, places).is_empty(), "until it is answered")
	hear({"type": "Call", "id": 8, "crime": "Murder", "by": "Sam", "area": "Vantry", "at": {}, "seconds": 0.3})
	await wait(0.6)
	check(not fight.get("calls").has(8), "or its time is up")
	record["on_shift"] = false
	hear(record)
	# A friend's flare is marked like a call, and stays when a shift ends.
	hear({"type": "Flare", "id": 9, "by": "Bob", "at": {}, "seconds": 90.0})
	hear(record)
	var flare := [{"id": 9, "kind": "call", "place": Vector3(0, 0, -20)}]
	var seen: Array = fight.call("calls_marked", Vector3.ZERO, Basis.IDENTITY, flare)
	check(seen.size() == 1 and seen[0]["name"] == "Bob's flare", "a flare is marked: %s" % [seen])


## In a seat the body is not drawn, so the screen has to show that it is hurt. Pilots used to die without a sign.
func _seated() -> void:
	var hud: Node = fight.get("hud")
	var state: Object = boot.get("ui").state
	var hurt: Dictionary = fight.get("hurt")
	var was := [state.context, hurt["blood"]]
	for seat: String in ["pilot", "gunner"]:
		state.context = seat
		hurt["blood"] = 1.0
		hud._process(0.0)
		check(not hud.get("_hurt").visible and not hud.get("_cross").visible and not hud.get("_down").visible, "%s, unhurt, sees nothing of it" % seat)
		hurt["blood"] = 0.5
		hud._process(0.0)
		check(hud.get("visible") and hud.get("_hurt").visible and not hud.get("_gun").visible, "%s sees that blood is lost" % seat)
	state.context = was[0]
	hurt["blood"] = was[1]
	hud._process(0.0)


func _wanted() -> void:
	var ui: Node = boot.get("ui")
	var said := func(words: String) -> bool:
		return root.find_children("*", "Label", true, false).any(func(l: Label) -> bool: return words in l.text)
	var clean := {"type": "Record", "wanted": false, "fines": 0, "bounty": 0, "sentence": 0, "rank": null, "on_shift": false, "crimes": []}
	var hit := clean.merged({"fines": 1200, "crimes": [{"id": 1, "crime": "Assault", "area": "Corrin", "fine": 1200}]}, true)
	var killed := clean.merged({"wanted": true, "fines": 9000, "bounty": 1500, "crimes": [{"id": 2, "crime": "Murder", "area": "Corrin", "fine": 9000}]}, true)
	check(FightWords.record_news(clean, hit)[0] == "Reported for assault. You owe 1,200 in fines", "a crime is told at once")
	check(FightWords.record_news(hit, killed) == ["Reported for murder. You are wanted, 1,500 on your head", "danger"], "and so is being wanted")
	check(FightWords.record_news(killed, killed)[0] == "" and FightWords.record_news(killed, clean)[0] == "", "but only once")
	check(FightWords.record_news({}, killed)[0].begins_with("You are wanted"), "and so is a first crime, or someone who comes back")
	var law := {"type": "Record", "wanted": true, "fines": 2700, "bounty": 1500, "sentence": 1200, "rank": null, "on_shift": false,
		"crimes": [{"id": 1, "crime": "Smuggling", "area": "Vantry", "fine": 1500}, {"id": 2, "crime": "Assault", "area": "Corrin", "fine": 1200}]}
	hear(law)
	# A marshal on shift borrows a ship from the same page.
	hear(clean.merged({"rank": "Cadet", "on_shift": true, "ships": ["stoat"]}, true))
	ui.call("open", "wrist", "Law")
	await wait(0.6)
	var borrow := root.find_children("*", "Button", true, false).filter(func(b: Button) -> bool: return b.text == "Borrow a Stoat, one seat" and b.is_visible_in_tree())
	check(borrow.size() == 1, "a marshal on shift is offered a ship")
	await _wrist_down()
	hear(law)
	hear({"type": "Area", "name": "Vantry", "threat": "Crackdown", "tax_bp": 700})
	hear({"type": "WantedList", "value": []})
	ui.call("open", "wrist", "Law")
	await wait(0.6)
	check(said.call("Nobody is wanted just now."), "an empty list says so")
	check(said.call("Smuggling, Vantry") and said.call("fine 1,500"), "a crime says where and what it costs")
	check(said.call("Trade tax 7%"), "the level says what it means")
	var list := range(30).map(func(i: int) -> Dictionary:
		return {"name": "Outlaw %d" % i, "bounty": 100 * (i + 1), "crime": "FleeingAStop", "area": "Corrin", "minutes": i})
	hear({"type": "WantedList", "value": list})
	await wait(0.6)
	check(said.call("Outlaw 29") and said.call("3,000") and not said.call("Outlaw 23"), "the list shows the dearest")
	check(said.call("And 24 more") and said.call("Fleeing a stop, Corrin, 29 min ago"), "and says how many more")
	await _wrist_down()
