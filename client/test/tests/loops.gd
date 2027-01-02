extends SceneTree
## Plays the ways to play of the test menu from start to end in the running game, with the keys and
## screens a player has. Each takes some minutes, so run one per process:
##
##   XDG_DATA_HOME=$(mktemp -d) godot --headless --path client -s res://test/tests/loops.gd -- delivery
##
## `led` also saves pictures on the way, into the folder that the environment names in PICTURES, when run with
## xvfb-run in place of --headless. Add --quality=low after its name, or each takes minutes.
##
## Names are the functions below that begin with `play_`. Prints LOOP OK at the end.

var ok := true
var ui: Node ## a UiRoot. Naming it here would load it before Godot knows the name Game.
var game: Node
var boot: Node
var hold := Hold.new()
var refused: Array[String] = []
var heard: Array[String] = []
var _started := 0


## Holds the pilot's stick, after the controls and before Game.
class Hold:
	extends Node
	var game: Node
	var fields := {}

	func _init() -> void:
		process_priority = -150

	func _process(_dt: float) -> void:
		if not fields.is_empty():
			game.set_pilot(fields)


## A script error ends a loop where it stands, without a word from `say`. It must not pass for the end of it.
class Faults extends Logger:
	var any := false

	func _log_error(_function: String, _file: String, _line: int, _code: String, _why: String, _notify: bool, kind: int, _traces: Array[ScriptBacktrace]) -> void:
		any = any or kind == ERROR_TYPE_SCRIPT

var faults := Faults.new()


func _initialize() -> void:
	_run.call_deferred()


func _run() -> void:
	if DirAccess.dir_exists_absolute("user://test"):
		print("FAIL  Set XDG_DATA_HOME to an empty folder first. This one belongs to a real player.")
		quit(1)
		return
	RenderingServer.render_loop_enabled = false
	OS.add_logger(faults)
	game = root.get_node("Game")
	boot = load("res://boot/boot.tscn").instantiate()
	root.add_child(boot)
	ui = boot.ui
	hold.game = game
	root.add_child(hold)
	game.replied.connect(func(_seq: int, why: String) -> void:
		if why != "":
			refused.append(why)
			note("refused: " + why))
	ui.state.notice.connect(func(text: String, _tone: String) -> void:
		heard.append(text)
		note("notice: " + text))
	ui.state.said.connect(func(line: Dictionary) -> void: note("%s: %s" % [line["who"], line["text"]]))
	await wait(0.5)
	var plain := "ordinary" in OS.get_cmdline_user_args() # a world as players have it, with nothing handed out
	if plain:
		ui.screen.play_here.emit("Tester")
	else:
		ui.screen.test_here.emit("Tester", true)
	await until(func() -> bool: return ui.state.connected and ui.state.testing != plain, 60)
	await wait(1.0)
	for name: String in OS.get_cmdline_user_args():
		if name.begins_with("--"): # such as --quality=low, for pictures
			continue
		_started = Time.get_ticks_msec()
		print("== ", name)
		if "/" in name:
			await _story(name.get_slice("/", 0), name.get_slice("/", 1))
		else:
			await call("play_" + name)
	game.leave()
	await wait(0.5)
	ui = null
	boot.queue_free()
	await wait(0.5)
	print("LOOP OK" if ok and not faults.any else "LOOP FAILED")
	quit(0 if ok else 1)


# --- the ways to play ---

## Whether a crate lands where its carrier looks.
func play_putting() -> void:
	await start("First delivery")
	var hangar := place("corrin_hangar")
	await walk_hangar([[24.6, 18.0]])
	if not await use("Look at the job board"):
		return
	ui.screen.chosen = ui.state.offers.filter(func(j: Dictionary) -> bool: return j.get("guide", false))[0]["id"]
	ui.screen.take()
	await until(func() -> bool: return ui.state.jobs.size() == 1, 5)
	ui.close_all()
	await walk_hangar([[24.2, 14.6]])
	await use("Open the door")
	await wait(1.0)
	await walk_hangar([[20.5, 14.6], [18.4, 6.0]])
	for way: Vector3 in [Vector3(1, 0, 0), Vector3(-1, 0, 0), Vector3(0, 0, 1), Vector3(0, 0, -1)]:
		var box := crate("cold_medicine")
		await walk_to(box, 1.2)
		if not await use("Pick up the crate"):
			return
		for i in 8:
			face(way, hangar)
			await wait(0.1)
		var me_at := at(hangar)
		var looks: Vector3 = hangar.global_basis.inverse() * -boot.camera.global_basis.z
		await press("put_down")
		await wait(1.5)
		var went: Vector3 = at(hangar, box) - me_at
		say(Vector3(went.x, 0, went.z).normalized().dot(way) > 0.99, "looked %s, and it went %s" % [looks, went])


## Each story from its first talk to an ending. The test menu goes to each step; everything there is done
## with the keys. `XDG_DATA_HOME=... loops.gd -- second_place marrow`, `stories` for all six, or
## `marrow/menu` to begin at a chapter.
func play_stories() -> void:
	for id: String in ["second_place", "marrow", "lights_on", "slow_lorry", "cold_hands", "dace_orrin"]:
		print("== ", id)
		await _story(id)


func play_second_place() -> void:
	await _story("second_place")


func play_marrow() -> void:
	await _story("marrow")


func play_lights_on() -> void:
	await _story("lights_on")


func play_slow_lorry() -> void:
	await _story("slow_lorry")


func play_cold_hands() -> void:
	await _story("cold_hands")


func play_dace_orrin() -> void:
	await _story("dace_orrin")


func _story(id: String, chapter := "") -> void:
	game.request(TryList.ask(["story", id, chapter]))
	await wait(2.0)
	var chapters: Array[String] = []
	var tries := 0
	var was := ""
	var end_by := Time.get_ticks_msec() + 900_000
	while tries < 4 and Time.get_ticks_msec() < end_by and _told(id).get("state") != "ended":
		var tale: Dictionary = ui.state.tale()
		if tale.is_empty():
			say(false, "%s is not followed any more" % id)
			return
		if tale["chapter"] != (chapters.back() if not chapters.is_empty() else ""):
			chapters.append(tale["chapter"])
			note("-- %s" % tale["chapter"])
		var now := _where()
		tries = tries + 1 if now == was else 0
		was = now
		if ui.screen != null:
			await _talk_through()
		elif tale["ask"] != null:
			await _step_to()
			# Whoever asked may be out of reach by now, or on the radio.
			await press("answer")
			await until(func() -> bool: return ui.screen != null, 3)
			await _talk_through()
		else:
			await _step()
		await wait(0.6)
	var end: Dictionary = _told(id)
	say(end.get("state") == "ended", "%s, %d chapters: %s" % [id, chapters.size(), end["ending"]["title"] if end.get("ending") != null else "stuck at " + was])
	for i in 8:
		if ui.screen == null:
			break
		await _talk_through()


func _told(id: String) -> Dictionary:
	return ui.state.story["stories"].filter(func(s: Dictionary) -> bool: return s["id"] == id)[0]


## Changes with every step forward, but not with the clock of a race.
func _where() -> String:
	var steps: Array = ui.state.objective.get("steps", [])
	var now: String = steps[-1]["text"] if not steps.is_empty() else ""
	if now.ends_with(" s left"):
		now = now.left(now.rfind(","))
	var tale: Dictionary = ui.state.tale()
	return "%s, step %d: %s%s" % [tale.get("chapter"), steps.size(), now, " (asked)" if tale.get("ask") != null else ""]


func _step_to() -> void:
	refused.clear()
	game.request(TryList.ask(["foot", "story"]))
	await wait(1.6)
	if not refused.is_empty():
		say(false, "not taken to: %s" % _where())


func _step() -> void:
	var before := _where()
	await _step_to()
	if _where() != before:
		return # being there was all it took
	var marks: Array = game.local_state().get("marks", []).filter(func(m: Dictionary) -> bool: return m.get("next", false))
	var act: String = marks[0]["act"] if not marks.is_empty() else ""
	var was := _where()
	var done := func() -> bool: return _where() != was
	match act:
		"Tool":
			await tool(marks[0]["tool"])
			key("tool_use", true)
			var end := Time.get_ticks_msec() + 20_000
			while not done.call() and Time.get_ticks_msec() < end:
				# The mark moves as the world is drawn round the player.
				var here: Array = game.local_state().get("marks", [])
				if not here.is_empty():
					look_at(here[0]["position"])
				await wait(0.05)
			key("tool_use", false)
		"Look":
			for i in 20:
				look_at(game.local_state()["marks"][0]["position"])
				await wait(0.05)
			var offered: String = boot.hands.use.get("text", "")
			if boot.hands.use.get("action", {}).get("value") is String:
				await press("use")
			else:
				note("looking at it offers: \"%s\"" % offered)
			await until(done, 3)
		"Bring":
			if ui.state.prompts.any(func(p: Dictionary) -> bool: return p["action"] == "put_down"):
				await press("put_down")
				await wait(1.2)
			else:
				await _lift()
		"Fly":
			var fly: Dictionary = marks[0]
			var far: float = boot.camera.global_position.distance_to(fly["position"])
			note("%s, %.0f m ahead" % [was, far])
			hold.fields = {"translate": Vector3(0, 0, -1) if far > fly["radius"] else Vector3.ZERO}
			await until(done, 25)
			hold.fields = {}
		_:
			var on: Array = boot.story.people()
			if ui.state.context == "foot" and not on.is_empty() and await _talk_to(on):
				return
			await until(done, 12)
	if act in ["Tool", "Look", "Fly"] and not done.call():
		say(false, "%s does nothing: %s" % [act, was])


func _lift() -> void:
	await wait(1.0)
	for turn in 48:
		if boot.hands.use.get("text", "").begins_with("Pick up"):
			await press("use")
			await wait(0.8)
			return
		ui.controls.yaw += TAU / 16
		ui.controls.pitch = [-0.7, -0.4, -1.0][turn / 16]
		await wait(0.08)
	say(false, "no crate to pick up. %s" % [words()])


func _talk_to(people: Array) -> bool:
	# Others stand about too. The marker has the name of the one to talk to, and goes out within arm's reach.
	var led: Array = game.local_state().get("markers", []).filter(func(m: Dictionary) -> bool: return m.get("goal", false)).map(func(m: Dictionary) -> String: return m["name"])
	var far := func(p: Dictionary) -> float: return boot.camera.global_position.distance_to(p["at"]) + (0.0 if p["name"] in led or p.get("awaited", false) else 100.0)
	people.sort_custom(func(a: Dictionary, b: Dictionary) -> bool: return far.call(a) < far.call(b))
	for i in 25:
		look_at(people[0]["at"] + boot.camera.global_basis.y * 1.5)
		await wait(0.05)
		if boot.hands.use.get("text", "") == "Talk to " + str(people[0]["name"]):
			break
	if not boot.hands.use.get("text", "").begins_with("Talk to "):
		return false
	if far.call(people[0]) < 100.0 and boot.hands.use["text"] != "Talk to " + str(people[0]["name"]):
		return false  # somebody else is in reach, and the one to talk to is further on
	note(boot.hands.use["text"])
	await press("use")
	await until(func() -> bool: return ui.screen != null, 4)
	await _talk_through()
	return true


## Listens to everything and gives the first answer.
func _talk_through() -> void:
	for i in 60:
		if ui.screen == null or ui.screen_name != "talk":
			return
		var talk: Node = ui.screen
		if talk.waiting:
			await wait(0.1)
			continue
		var all: Array = talk.choices()
		if all.is_empty():
			await wait(0.1)
			continue
		if talk._last() and talk.asked() != null and talk.offer == null:
			note("answers: %s" % all[0].text)
		await _digit()


func _digit() -> void:
	for down: bool in [true, false]:
		var e := InputEventKey.new()
		e.physical_keycode = KEY_1
		e.pressed = down
		Input.parse_input_event(e)
		await wait(0.08)


## The same without the ten minutes in the air: the test menu takes the loaded ship to Vantry.
func play_clinic() -> void:
	await play_delivery(false)


func play_delivery(flown := true) -> void:
	await start("First delivery")
	await walk_hangar([[24.6, 18.0]])
	if not await use("Look at the job board"):
		return
	var o: Array = ui.state.offers.filter(func(j: Dictionary) -> bool: return j.get("guide", false))
	if not say(o.size() == 1, "the first delivery is on the board"):
		return
	ui.screen.chosen = o[0]["id"]
	ui.screen.take()
	await until(func() -> bool: return ui.state.jobs.size() == 1, 5)
	say(ui.state.jobs.size() == 1, "taken")
	ui.close_all()
	var money: int = ui.state.money
	await walk_hangar([[24.2, 14.6]])
	await use("Open the door")
	await wait(1.0)
	await walk_hangar([[20.5, 14.6]])
	var box := crate(ui.state.jobs[0]["good"])
	note("the crate lies at %s" % at(place("corrin_hangar"), box))
	await walk_to(box, 1.2)
	if not await use("Pick up the crate"):
		return
	await walk_hangar([[17.6, 9.0], [14.5, 15.4], [0.0, 22.3], [-12.0, 17.0], [-13.0, -9.0]])
	await walk_ship([[-9.4, -9.0]])
	await use("Open the door", 7.0)
	await walk_ship([[-4.6, -9.0], [-1.2, -9.0], [0.0, -1.8]])
	face(Vector3(1.5, 0, 0), ship())
	await wait(0.4)
	await press("strap")
	await until(func() -> bool: return goal() == "Sit", 5)
	if not say(goal() == "Sit", "crate strapped, next: " + goal()):
		return
	if not flown:
		game.request(TryList.ask(["ship", "pad/7/0"]))
		await wait(4.0)
		await carry_to_clinic(money)
		return
	await walk_ship([[-1.2, -9.0], [0.6, -9.6]])
	await ship_door("door_hold")
	await walk_ship([[0.6, -11.5], [-0.4, -13.45], [-1.7, -13.55], [-1.75, -9.6], [0.0, -9.6], [0.0, -13.6]])
	await ship_door("door_cockpit")
	await walk_ship([[0.0, -15.3], [-0.78, -16.6]])
	if not await use("Take the pilot's seat"):
		return
	await out_of_the_hangar()
	if not say(goal() == "Burn", "outside, next: " + goal()):
		return
	await burn_to("oru")
	await until(func() -> bool: return ui.state.here == "oru" or goal() != "Burn" and goal() != "Air", 60)
	await land_here()
	await until(func() -> bool: return goal() == "Deliver", 10)
	if not say(goal() == "Deliver", "down, next: " + goal()):
		return
	await carry_to_clinic(money)


func carry_to_clinic(money: int) -> void:
	var box := crate(ui.state.jobs[0]["good"])
	await carry_out(ui.state.jobs[0]["good"])
	await walk_place("vantry", [[28.0, 0.0], [46.0, 0.0], [60.0, 0.0], [69.0, 0.9]])
	if doors_open("vantry", "door_clinic") < 0.5:
		await use("Open the door", 2.0)
	await walk_place("vantry", [[69.0, 4.3], [70.5, 6.0]])
	for i in 6:
		face(Vector3(71.6, 0, 4.95) - at(place("vantry")), place("vantry"))
		await wait(0.2)
	note("at %s, offered %s, job %s" % [at(place("vantry")), words(), ui.state.jobs])
	await press("put_down")
	await wait(2.0)
	if is_instance_valid(box):
		note("put down at %s, offered %s, goal %s" % [at(place("vantry"), box), words(), goal()])
	await until(func() -> bool: return ui.state.jobs.is_empty(), 20)
	say(ui.state.jobs.is_empty() and ui.state.money > money, "paid %d" % (ui.state.money - money))


## The first delivery by somebody who knows nothing: they walk to the marker, use what is offered there, and read
## the slate. Only the flight is skipped.
func play_led() -> void:
	await start("First delivery")
	await picture("1_start")
	await _slate("Jobs", "2_slate_no_job")
	if not await _led(func() -> bool: return "Look at the job board" in words(), "the marker leads to the job board"):
		return
	await press("use")
	await until(func() -> bool: return ui.screen != null, 15)
	await wait(0.5)
	if not say(ui.screen != null, "the board opens"):
		return
	ui.screen.chosen = ui.state.offers.filter(func(j: Dictionary) -> bool: return j.get("guide", false))[0]["id"]
	ui.screen.take()
	await until(func() -> bool: return ui.state.jobs.size() == 1, 5)
	ui.close_all()
	await picture("3_job_taken")
	for page: String in ["Jobs", "Map", "Crew", "Ship"]:
		await _slate(page, "4_slate_" + page.to_lower())
	ui.open("map")
	await wait(2.5) # the trips come in a moment
	await picture("5_map")
	ui.close_all()
	if not await _led(func() -> bool: return "Pick up the crate" in words(), "then to the crate"):
		return
	await _take()
	await picture("6_to_the_ship")
	if not await _led(func() -> bool: return game.ship_of(me()) >= 0 and "Strap it down" in words() and _marker().get("distance", 9.0) < 1.5, "then into the hold"):
		return
	await picture("7_hold")
	await press("strap")
	await until(func() -> bool: return goal() == "Sit", 5)
	await _slate("Ship", "8_slate_aboard")
	if not await _led(func() -> bool: return "Take the pilot's seat" in words(), "then to the pilot's seat"):
		return
	await press("use")
	await until(func() -> bool: return ui.state.context == "pilot", 5)
	await wait(1.0)
	await picture("9_cockpit")
	for page: String in ["Ship", "Jobs"]:
		ui.open("wrist", page)
		await wait(0.6)
		await picture("10_seat_" + page.to_lower())
		ui.close_all()
	for i in 12: # The flight has its own test. Each skip ends one step of the job, and moves the ship if it has to.
		if goal() == "Deliver": break
		var was := goal()
		game.request(TryList.ask(["skip"]))
		await until(func() -> bool: return goal() != was, 5)
	await wait(3.0)
	await picture("11_landed")
	var hint: String = ui.state.objective.get("hint", "")
	say("seat" in hint, "down, it says what next: %s" % hint)
	await press("leave_seat")
	await wait(1.0)
	if not await _led(func() -> bool: return "Pick up the crate" in words(), "then back to the crate"):
		return
	await _take()
	var money: int = ui.state.money
	await _led(func() -> bool: return ui.state.place == "Vantry" and game.ship_of(me()) < 0, "then out of the ship")
	await picture("12_vantry")
	if not await _led(func() -> bool: return "put the crate down here" in _marker().get("note", ""), "then to the clinic"):
		return
	await picture("13_clinic")
	await press("put_down")
	await until(func() -> bool: return ui.state.jobs.is_empty(), 20)
	say(ui.state.jobs.is_empty() and ui.state.money > money, "paid %d" % (ui.state.money - money))
	await _slate("Money", "14_slate_money")


## Picks the crate up, stepping closer if the first press was at the very edge of reach.
func _take() -> void:
	for i in 3:
		await press("use")
		await until(func() -> bool: return _carrying(), 2)
		if _carrying():
			return
		key("foot_forward", true)
		await wait(0.2)
		key("foot_forward", false)
		await wait(0.3)


func _carrying() -> bool:
	return game.local_state()["person"]["carrying"] != null


func _marker() -> Dictionary:
	var all: Array = ui.state.markers.filter(func(m: Dictionary) -> bool: return m.get("goal", false))
	return all[0] if not all.is_empty() else {}


## Towards the marker, wherever it goes next, opening what is in the way.
func _led(done: Callable, what: String) -> bool:
	var end := Time.get_ticks_msec() + 150_000
	var last := Vector3.INF
	var stood := 0.0
	var told := 0
	while not done.call() and Time.get_ticks_msec() < end:
		var m := _marker()
		var feet: Vector3 = game.transform_of(me()).origin
		if m.is_empty():
			key("foot_forward", false)
		else:
			look_at(m["position"])
			key("foot_forward", true)
		await wait(0.05)
		if Time.get_ticks_msec() > told: # where they have got to, for a walk that does not arrive
			told = Time.get_ticks_msec() + 10_000
			note("at %s, marker at %s, %s m off, %s" % [feet, m.get("position"), m.get("distance"), m.get("note", "")])
		stood = stood + 0.05 if feet.distance_to(last) < 0.03 else 0.0
		last = feet
		# Doors that do not open by themselves, lifts, and the crate that lies a little lower than the eye.
		var can: String = boot.hands.use.get("text", "")
		if (stood > 0.3 or m.get("note", "").ends_with("here")) and (can == "Open the door" or can.begins_with("Call") or can.begins_with("Ride") or can.begins_with("Let down")):
			key("foot_forward", false)
			await press("use")
			await wait(6.5 if m.get("note", "").ends_with("here") else 1.5) # a ramp takes its time, and a second press would shut it
			stood = 0.0
		elif stood > 2.0:
			note("standing at %s, %s, offered %s" % [feet, m, words()])
			ui.controls.yaw += 0.5
			ui.controls.pitch = -0.5
			await wait(0.3)
			stood = 0.0
	key("foot_forward", false)
	if not done.call():
		note("at %s in the ship, aboard %s" % [at(ship()), game.ship_of(me()) >= 0])
		await picture("not_there")
	return say(done.call(), "%s. Marker %s, offered %s" % [what, _marker(), words()])


func _slate(page: String, name: String) -> void:
	ui.open("wrist", page)
	await wait(1.5)
	await picture(name)
	var apps: Control = ui.slate.apps if ui.slate != null else ui.screen.apps
	var blank: Array = apps._page.find_children("*", "Label", true, false).filter(func(l: Label) -> bool: return l.is_visible_in_tree() and l.text in ["None", "Not known"])
	say(blank.is_empty(), "the %s page knows what it says" % page)
	await press("menu")
	await wait(0.8)


## Saves what is on the screen, if the environment names a folder in PICTURES and there is a screen.
## Each frame may take a second here, and the server takes a tool out of the hand of somebody who is not heard from.
func picture(name: String, frames := 4) -> void:
	var to := OS.get_environment("PICTURES")
	if to == "" or DisplayServer.get_name() == "headless":
		return
	RenderingServer.render_loop_enabled = true
	for i in frames:
		await RenderingServer.frame_post_draw
	root.get_texture().get_image().save_png(to.path_join(name + ".png"))
	RenderingServer.render_loop_enabled = false


## From the seat to the foot of the ramp, with a crate from the hold.
func carry_out(good: String) -> bool:
	if ui.state.context == "pilot":
		await press("leave_seat")
		await wait(1.0)
	await walk_ship([[0.0, -15.3]])
	await ship_door("door_cockpit")
	await walk_ship([[0.0, -13.0], [0.0, -9.6], [-1.75, -9.6], [-1.7, -13.55], [-0.4, -13.45], [0.6, -11.7]])
	await ship_door("door_hold")
	await walk_ship([[0.6, -9.6], [0.0, -5.0]])
	var box := crate(good)
	note("the crate is at %s, I am at %s" % [at(ship(), box), at(ship())])
	await walk_to(box, 1.2)
	if not await use("Pick up the crate"):
		return false
	await walk_ship([[0.0, -9.0], [-1.4, -9.0]])
	await ship_door("door_cargo", 7.0)
	await walk_ship([[-9.9, -9.0], [-13.2, -8.0], [-13.2, 18.0]])
	return true


func play_unload() -> void:
	await play_landing()
	if await carry_out("tea_and_coffee"):
		await press("put_down")
		await wait(1.0)
		say(crates_aboard() == 1, "crates down on the pad: %d" % crates_aboard())


func play_landing() -> void:
	await start("Landing at Vantry")
	await land_here()
	say(crates_aboard() == 6, "crates still aboard: %d" % crates_aboard())


func play_outposts() -> void:
	await start("Outposts")
	var from := Time.get_ticks_msec()
	await until(func() -> bool: return place("ostrell_canyon_fort") != null, 30)
	var fort := place("ostrell_canyon_fort")
	if not say(fort != null, "the fort is there after %d ms more" % (Time.get_ticks_msec() - from)):
		return
	var way: Vector3 = (fort.global_position - boot.camera.global_position).normalized()
	say((-boot.camera.global_basis.z).dot(way) > 0.8, "and in front of us: %.2f, at %s, on foot at %s" % [(-boot.camera.global_basis.z).dot(way), at(fort), ui.state.here])
	if DisplayServer.get_name() != "headless":
		for i in 5:
			await RenderingServer.frame_post_draw
			root.get_texture().get_image().save_png("/tmp/fort_%d.png" % i)
			note("picture %d" % i)
			await wait(3.0)
	await walk_place("ostrell_canyon_fort", [[3.0, -42.6]])
	note("offered: %s" % [boot.hands.use])
	await use("Open the gate", 7.0)
	await walk_place("ostrell_canyon_fort", [[0.0, -36.0]])
	say(at(fort).z > -37.0, "walked in through the gate: %s" % at(fort))


func play_entry() -> void:
	await start("Coming down through the air")
	await land_here()


func play_storm() -> void:
	await start("Flying in a dust storm")
	await land_here()


func play_dust_on_foot() -> void:
	await start("Standing out in a dust storm")
	await until(func() -> bool: return ui.state.person.get("air", 1.0) < 0.98, 30)
	say(ui.state.person.get("air", 1.0) < 0.98, "the suit's air runs down: %s" % ui.state.person.get("air"))


func play_ice_storm() -> void:
	await start("The ice storm on Sill")
	await fly_in_storm(1)


func play_metal_storm() -> void:
	await start("The metal storm on Hale")
	await fly_in_storm(2)


## No tower answers so far from any town, so she only has to fly on in it.
func fly_in_storm(kind: int) -> void:
	await wait(15.0)
	var around: Dictionary = boot.world.surroundings
	say(around.get("storm_kind", -1) == kind and around.get("dust", 0.0) > 0.5, "in the thick of it: kind %s, dust %s" % [around.get("storm_kind"), around.get("dust")])
	say(ui.state.ship.get("hull", 0.0) > 0.99, "flying on, whole: %s m up, %s m/s" % [ui.state.ship.get("height"), ui.state.ship.get("speed")])


func play_burn() -> void:
	await start("A long burn")
	await burn_to("oru")
	say(ui.state.here == "oru", "arrived at Oru: " + ui.state.here)


func play_trading() -> void:
	await start("Trading")
	if not await use("Buy and sell"):
		return
	await until(func() -> bool: return ui.state.deals.has("shop") and not ui.screen.waiting, 8)
	var shop := func() -> Dictionary: return ui.state.deals["shop"]
	if not say(shop.call().get("crates", []).size() == 6, "the desk sees the six crates"):
		# Seen once in some eighty starts, cause unknown.
		note("ship %s from me, %s" % [ship().global_position - game.transform_of(me()).origin, ui.state.ship])
	var money: int = ui.state.money
	ui.screen._pick_group(UiTradeScreen.MINE)
	await amount(6)
	await foot("Sell ")
	await answer()
	say(ui.state.money > money, "sold for %d, %d left. %s" % [ui.state.money - money, shop.call()["crates"].size(), ui.screen.answer])
	money = ui.state.money
	ui.screen._pick_group(UiTradeScreen.ALL)
	note("shelves: %s" % [shop.call()["shelves"].map(func(r: Dictionary) -> Array: return [r["good"], r["crate_kg"], r["price"], r["buy"].slice(0, 1), r["bring"].slice(0, 1)])])
	ui.screen.chosen = "lampstone"
	ui.screen.refresh()
	if shop.call()["shelves"].filter(func(r: Dictionary) -> bool: return r["good"] == "lampstone" and not r["buy"].is_empty()).is_empty():
		note("no lampstone for sale, only %s" % [shop.call()["shelves"].filter(func(r: Dictionary) -> bool: return not r["buy"].is_empty()).map(func(r: Dictionary) -> String: return r["good"])])
	await foot("Buy ")
	await answer()
	say(ui.state.money < money, "bought for %d. %s" % [money - ui.state.money, ui.screen.answer])
	ui.open("works")
	await until(func() -> bool: return ui.state.deals.has("works") and not ui.screen.waiting, 8)
	note("furnace: %s" % [ui.state.deals.get("works", {}).get("melts", []).map(func(m: Dictionary) -> Array: return [m["key"], m["fee"], m["kg"], m["minutes"]])])
	ui.screen.chosen = "lampstone:rush"
	ui.screen.refresh()
	await foot("Melt ")
	await answer()
	var inside: Array = ui.state.deals["works"].get("batches", [])
	if say(inside.size() == 1, "in the furnace: %s %s" % [inside, ui.screen.answer]):
		var left: float = inside[0]["left"]
		await wait(minf(left * 60.0 + 65.0, 600.0))
		ui.screen._pick_group(ui.screen.INSIDE)
		ui.screen.ask("Works")
		await answer()
		await foot("Take it out")
		await answer()
		say(ui.state.deals["works"].get("batches", []).is_empty(), "and out again. %s" % ui.screen.answer)
	ui.close_all()


func play_outpost_desks() -> void:
	await start("An outpost's shop and repairs")
	await until(func() -> bool: return place("harrow_garage") != null, 30)
	await wait(6.0)
	await picture("shop_desk")
	if not await use("Buy and sell"):
		return
	await until(func() -> bool: return ui.state.deals.has("shop") and not ui.screen.waiting, 8)
	var shop := func() -> Dictionary: return ui.state.deals["shop"]
	say(shop.call().get("outpost") != null and shop.call()["crates"].size() == 6, "%s sees the six crates" % shop.call().get("outpost"))
	var money: int = ui.state.money
	ui.screen._pick_group(UiTradeScreen.MINE)
	await amount(6)
	await foot("Sell ")
	await answer()
	say(ui.state.money > money, "sold for %d. %s" % [ui.state.money - money, ui.screen.answer])
	await picture("shop_screen")
	ui.close_all()
	await wait(1.0)
	game.request(TryList.ask(["foot", "harrow_garage/term_repair"]))
	await wait(4.0)
	if await use("Repair your ship"):
		note("the desk answers: %s" % [refused])
	await picture("repair_desk")


func play_contracts() -> void:
	await start("Contracts")
	if not await use("Look at the job board"):
		return
	await wait(1.0)
	note("offers: %s" % [ui.state.offers.map(func(o: Dictionary) -> Array: return [o["title"], o.get("can_take"), o.get("why_not", ""), o.get("pay")])])
	ui.open("trade")
	await until(func() -> bool: return ui.state.deals.has("shop") and not ui.screen.waiting, 8)
	ui.screen._pick_group(UiTradeScreen.ALL)
	ui.screen.aboard = false
	ui.screen.refresh()
	await foot("Buy ")
	await answer()
	note(ui.screen.answer)
	ui.open("contract")
	await answer()
	ui.screen.group = ui.screen.SEND
	ui.screen.refresh()
	var money: int = ui.state.money
	await foot("Post it")
	await answer()
	var mine: Array = ui.screen.contracts().get("open", []).filter(func(c: Dictionary) -> bool: return c["mine"])
	say(mine.size() == 1 and ui.state.money < money, "posted: %s %s" % [mine.map(func(c: Dictionary) -> String: return c["title"]), ui.screen.answer])
	ui.screen.group = ui.screen.YOURS
	ui.screen.refresh()
	await foot("Take it down")
	await answer()
	say(ui.state.money == money, "taken down and the pay is back: %d of %d. %s" % [ui.state.money, money, ui.screen.answer])
	ui.close_all()


func play_mining() -> void:
	await start("Mining")
	var rock: Node3D = boot.entities.seams.values().reduce(func(a: Node3D, b: Node3D) -> Node3D: return a if a.global_position.distance_to(boot.camera.global_position) < b.global_position.distance_to(boot.camera.global_position) else b)
	note("rock %s m off: %s" % [rock.global_position.distance_to(boot.camera.global_position), rock.state])
	for i in 60:
		look_at(rock.global_position)
		await wait(0.03)
	# Pictures of one frame: where drawing is slow the server hears nothing meanwhile and puts the tool away.
	# The gauge says what to do. First too early, for an ordinary crack, and then clean.
	var advice := func() -> String: return boot.tool_news.panel.gauge.now.get("say", [""])[0]
	await tool("Drill")
	await work(rock, func() -> bool: return rock.state["drilled"] > 0.3, 20)
	await picture("mine_testing", 1)
	await work(rock, func() -> bool: return rock.state["tested"] != null, 20)
	if not say(rock.state["tested"] != null, "tested: %s, offered %s" % [rock.state, words()]):
		return
	await tool("Cutter")
	await work(rock, func() -> bool: return rock.state["heat"] > 0.4, 60)
	await picture("mine_warming", 1)
	await work(rock, func() -> bool: return advice.call() == "Now for a clean break" and rock.state["heat"] > 0.85, 60)
	if not say(rock.state["ready"], "warm: %s, offered %s" % [rock.state, words()]):
		return
	await tool("Drill")
	var before: int = boot.entities.crates.size()
	await picture("mine_ready", 1)
	await work(rock, func() -> bool: return rock.state["held"], 30)
	await picture("mine_clean_break", 1)
	say(rock.state["held"] and rock.state["left"] == 1, "broke clean, with one more in it: %s" % rock.state)
	await tool("Cutter")
	await work(rock, func() -> bool: return advice.call() == "Hot enough to crack", 60)
	await tool("Drill")
	await work(rock, func() -> bool: return rock.state["gone"], 30)
	await picture("mine_empty", 1)
	say(rock.state["gone"], "and is empty after the second: %s" % rock.state)
	await until(func() -> bool: return boot.entities.crates.size() > before, 5)
	if not say(boot.entities.crates.size() > before, "it gave a crate"):
		return
	await tool("")
	await walk_to(crate("lampstone"), 1.2)
	if not await use("Pick up the crate"):
		return
	say(game.local_state()["person"]["carrying"] != null, "in hand")


func play_combat() -> void:
	await start("Ship combat")
	ui.controls.throttle = 1.0
	ui.controls.flight_mode = "Work"
	var news := {}
	game.combat.connect(func(e: Dictionary) -> void:
		var what: String = e["type"] + ("" if not e.has("ship") else " ours" if e["ship"] == ui.state.combat.get("ship") else " theirs")
		news[what] = news.get(what, 0) + 1
		if e["type"] == "Happened":
			note("combat: " + e["text"]))
	var gunner := Gunner.new()
	gunner.loops = self
	root.add_child(gunner)
	var end := Time.get_ticks_msec() + 720_000
	var next := 0
	var fled := func() -> bool: return heard.any(func(t: String) -> bool: return "for seeing her off" in t)
	while Time.get_ticks_msec() < end and gunner.killed == 0 and not fled.call() and ui.state.combat.get("hull", 1.0) > 0.0 and ui.state.combat.get("status") != "Disabled":
		if Time.get_ticks_msec() > next:
			next = Time.get_ticks_msec() + 15_000
			var s: Dictionary = ui.state.combat
			note("hull %s shield %s, %s" % [s.get("hull"), s.get("shield"), s.get("contacts", []).map(func(c: Dictionary) -> String: return "%s %s %d m hull %s shield %s in range %s" % [c["name"], c["status"], c["far"], c.get("hull"), c.get("shield"), c["in_range"]])])
			note("target %s, guns %s, news %s" % [s.get("target"), s.get("guns", []).map(func(g: Dictionary) -> Array: return [g["rounds"], g["mine"]]), news])
		await wait(0.2)
	hold.fields = {}
	gunner.stop()
	say(gunner.killed > 0 or fled.call() or ui.state.combat.get("status") != "Working", "the fight has an end: %d beaten, seen off %s, own hull %s" % [gunner.killed, fled.call(), ui.state.combat.get("hull")])
	if gunner.killed > 0: # and now for how a lost fight ends
		await until(func() -> bool: return ui.state.combat.get("status") != "Working", 60)
	await wait(15.0)
	note("we are %s, hull %s" % [ui.state.combat.get("status"), ui.state.combat.get("hull")])
	if ui.state.combat.get("hull", 1.0) <= 0.0:
		await press("tower")
	elif ui.state.combat.get("status") == "Disabled":
		ui.open("systems")
		await wait(1.0)
		say(ui.screen._tow.visible and not ui.screen._tow.disabled, "the tow is offered: %s. %s" % [ui.screen._tow.text, ui.screen._why.text])
		ui.screen._tow.pressed.emit()
	else:
		return
	await until(func() -> bool: return ui.state.combat.get("status") == "Working", 30)
	await wait(3.0)
	ui.close_all()
	say(ui.state.combat.get("status") == "Working" and ui.state.ship.get("hull", 0.0) > 0.4, "towed home: hull %s at %s, money %s" % [ui.state.ship.get("hull"), ui.state.here, ui.state.money])
	await wait(8.0)
	say(ui.state.ship.get("speed", 9.0) < 1.0, "and it stays there: %s" % [ui.state.ship])


## Turns the nose to the lead mark and holds the trigger. Weapons are the player's own buttons.
class Gunner:
	extends Node
	var loops: SceneTree
	var killed := 0
	var _down := false
	var _mark := 0.0

	func _process(dt: float) -> void:
		var s: Dictionary = loops.ui.state.combat
		if s.is_empty():
			return
		killed = maxi(killed, s["contacts"].filter(func(c: Dictionary) -> bool: return c["status"].to_lower() in ["wrecked", "disabled", "beaten", "wreck", "destroyed", "gave up"]).size())
		var c := {}
		for each: Dictionary in s["contacts"]:
			if each["id"] == s["target"]:
				c = each
		_mark -= dt
		if c.is_empty():
			if _mark < 0.0:
				_mark = 1.0
				loops.press("next_target")
			return
		if c["lead"] == null:
			return
		var way: Vector3 = (loops.game.transform_of(s["ship"]).affine_inverse() * (c["lead"] as Vector3)).normalized()
		var axis := Vector3.FORWARD.cross(way)
		var turn := (axis.normalized() * Vector3.FORWARD.angle_to(way) * 2.0).limit_length(1.0) if axis.length() > 0.0001 else Vector3.ZERO
		loops.hold.fields = {"rotate": turn, "aim": way}
		loops.ui.controls.throttle = 1.0 if c["far"] > 700.0 else 0.2
		var fire: bool = c["in_range"] and Vector3.FORWARD.angle_to(way) < 0.2
		if fire != _down:
			_down = fire
			loops.key("fire", fire)

	func stop() -> void:
		set_process(false)
		loops.key("fire", false)


func play_crafting() -> void:
	await start("Crafting")
	if not await use("Look at the job board"):
		return
	await wait(0.5)
	ui.open("bench")
	await until(func() -> bool: return not ui.screen.craft.is_empty(), 8)
	note("bench level %s" % ui.screen.craft.get("bench"))
	var book: Dictionary = BaseBook.all().designs
	note("plans to be had with no trust yet: %s" % [book.keys().filter(func(k: String) -> bool: return book[k].trust <= 0).size()])
	ui.open("trade")
	await until(func() -> bool: return ui.state.deals.has("shop") and not ui.screen.waiting, 8)
	ui.screen.ask({"type": "Buy", "good": "ondra_gas", "crates": 1, "at_most": 1000, "aboard": true})
	await answer()
	ui.open("stores")
	await wait(2.0)
	ui.screen._pick_group(StoresScreen.CRATES)
	await foot("Empty all")
	await answer()
	note("in the store: %s. %s" % [ui.state.making["bench"]["goods"], ui.screen.answer])
	ui.open("bench")
	await wait(2.0)
	ui.screen.group = "Materials"
	ui.screen.refresh()
	ui.screen._choose("resin")
	note("resin: %s" % ui.screen.why_not("resin"))
	ui.screen._press()
	await wait(2.0)
	var orders: Array = ui.screen.craft.get("orders", [])
	if not say(orders.size() == 1, "on the bench: %s %s" % [orders, ui.screen.answer]):
		return
	await until(func() -> bool: return ui.screen.craft["orders"].is_empty() or ui.screen.craft["orders"][0].left <= 0, 900)
	note("ready: %s" % [ui.screen.craft["orders"]])
	ui.screen.asked.emit({"type": "Collect", "order": orders[0]["id"]})
	await wait(2.0)
	say(ui.screen.craft["orders"].is_empty() and ui.screen.craft["stock"].get("resin", {}).get("kg", 0) > 0, "made and picked up: %s. %s" % [ui.screen.craft["stock"], ui.screen.answer])
	ui.close_all()


## Seals a suit and a hull, then carries a crate about in the beam and scans it.
func play_hand_tool() -> void:
	await start("Hand tool")
	await until(func() -> bool: return ui.state.person.get("suit_leak", false) and boot.fight.state.get("rooms", []).any(func(r: Dictionary) -> bool: return r["breach"]), 8)
	var model := ship()
	say(words().has("Take out the sealer"), "a torn suit asks for the sealer: %s" % [words()])
	await tool("Patch")
	for i in 20: # away from the walls and up, where there is nothing else to seal
		look_at(boot.camera.global_position + model.global_basis * Vector3(0, 0.1, -4))
		await wait(0.03)
	await hold_on(func() -> Vector3: return boot.camera.global_position + model.global_basis * Vector3(0, 0.1, -4), func() -> bool: return not ui.state.person.get("suit_leak", true), 16, "sealing_suit")
	say(not ui.state.person.get("suit_leak", true), "the suit is sealed")
	var rooms: Array = boot.fight.state["rooms"]
	var n: int = range(rooms.size()).filter(func(i: int) -> bool: return rooms[i]["breach"])[0]
	var spot: Vector3 = boot.fight.wounds.hole_of(n, rooms[n])["at"]
	await walk_ship([[spot.x - signf(spot.x) * 1.2, spot.z]])
	await hold_on(func() -> Vector3: return model.global_transform * spot, func() -> bool: return not boot.fight.state["rooms"][n]["breach"], 20, "sealing_hull")
	say(not boot.fight.state["rooms"][n]["breach"], "the hole is shut")
	await tool("")
	var box := crate("cold_medicine")
	await walk_to(box, 1.0)
	if not await use("Pick up the crate"):
		return
	await walk_ship([[0.0, -3.0]])
	for i in 8:
		face(Vector3(0, 0, -1), model)
		await wait(0.1)
	await press("put_down")
	await wait(1.5)
	box = crate("cold_medicine")
	var middle := func() -> Vector3: return box.global_position + box.global_basis.y * box.edge * 0.5
	for i in 20:
		look_at(middle.call())
		await wait(0.03)
	say(words().any(func(w: String) -> bool: return w == "Take out the beam"), "a loose crate asks for the beam: %s" % [words()])
	await tool("Beam")
	await until(func() -> bool: return boot.tool_news.aim.get("on") != null, 3)
	await picture("beam_ready", 1)
	var low: float = at(model, box).y
	key("tool_use", true)
	await wait(0.6)
	for i in 50: # to the left and up
		look_at(boot.camera.global_position + model.global_basis * Vector3(-0.3, -0.25, -2.0))
		await wait(0.05)
	say(at(model, box).y > low + 0.4, "the crate came up %.2f m, told %s, offered %s" % [at(model, box).y - low, boot.tool_news.beams, words()])
	await picture("beam_holding", 1)
	key("tool_use", false)
	await wait(1.0)
	say(absf(at(model, box).y - low) < 0.05 and boot.tool_news.beams.is_empty(), "and went down again")
	# The second button goes on to the scanner.
	await press("gun_mode")
	await press("gun_mode")
	say(boot.tools.head == "Scan", "turned to %s" % boot.tools.head)
	var read := func() -> bool: return boot.tool_news.panel._card.visible
	await hold_on(middle, read, 6, "")
	say(read.call() and boot.tool_news.panel._name.text == "Cold medicine", "read: %s" % boot.tool_news.panel._name.text)
	await picture("scanned_crate")
	await wait(0.5)
	var wall := func() -> Vector3: return model.global_transform * Vector3(4.0, -0.6, -3.0)
	await hold_on(wall, func() -> bool: return boot.tool_news.panel._name.text != "Cold medicine", 6, "")
	say(boot.tool_news.panel._name.text != "Cold medicine", "read: %s" % boot.tool_news.panel._name.text)
	await picture("scanned_ship")


## Holds the trigger with the eyes on something until it is done. Takes a picture half way.
func play_heat() -> void:
	await start("Heat on Oru")
	await until(func() -> bool: return ui.state.needs.get("felt") != null, 8)
	var n: Dictionary = ui.state.needs
	say(n.get("on", false) and n["felt"] > 55 and n["felt"] <= n["hottest"], "midday on the rim, and the first suit stands it: %s" % [n])
	await picture("heat", 2)
	await _slate("Health", "heat_wrist")


func play_meal() -> void:
	await start("A hot meal")
	await until(func() -> bool: return ui.state.needs.get("food", 100) <= 10, 8)
	await press("leave_seat")
	await wait(1.0)
	var warned: Array = load("res://ui/hud/warnings.gd").of(ui.state).map(func(w: Dictionary) -> String: return w["text"])
	say(warned.any(func(w: String) -> bool: return w.begins_with("Thirsty")), "told to find something to eat: %s" % [warned])
	await walk_ship([[0.0, -15.3]])
	await ship_door("door_cockpit")
	await walk_ship([[0.0, -13.0], [0.0, -9.6], [-1.15, -8.3]])
	await ship_door("door_bunks")
	await walk_ship([[-1.15, -5.1]])
	await ship_door("door_galley")
	await walk_ship([[-1.15, -3.75], [1.35, -3.75], [1.45, -3.1]])
	face(Vector3(1.0, 0, 0), ship())
	await wait(0.4)
	await picture("stove", 2)
	if not await use("Cook and eat", 6.5):
		return
	var n: Dictionary = ui.state.needs
	say(n["food"] > 90 and n["water"] > 90 and n["fed"] > 40, "fed: %s" % [n])


func hold_on(where: Callable, done: Callable, seconds: float, shot: String) -> void:
	for i in 12:
		look_at(where.call())
		await wait(0.03)
	key("tool_use", true)
	var end := Time.get_ticks_msec() + seconds * 1000.0
	var taken := shot == ""
	while not done.call() and Time.get_ticks_msec() < end:
		look_at(where.call())
		await wait(0.05)
		if not taken and boot.tool_news.job > 0.5:
			taken = true
			var began := Time.get_ticks_msec()
			await picture(shot, 1)
			end += (Time.get_ticks_msec() - began) * 2.0 + seconds * 500.0 # drawing is slow here, and the trigger may have slipped
	note("%s %s %s" % [boot.tools.head, boot.tool_news.aim, words()])
	key("tool_use", false)
	await wait(0.3)


func play_gear() -> void:
	await start("Guns and armour")
	if not await use("Look at the guns"):
		return
	await until(func() -> bool: return not ui.state.shelf.get("rows", []).is_empty(), 10)
	await buy_one("gun")
	await buy_one("ammo")
	ui.close_all()
	var to: Array = place("vantry").points().filter(func(q: Dictionary) -> bool: return q["name"] == "term_outfitter")[0]["at"]
	if not await walk_place("vantry", [[to[0], to[2]]]) or not await use("Look at the clothes"):
		return
	ui.screen.find_children("*", "Button", true, false).filter(func(b: Button) -> bool: return b.text == "Suits and armour")[0].pressed.emit()
	await wait(1.5)
	await buy_one("armour")
	ui.close_all()
	note("kit now %s" % [ui.state.fight.get("kit")])


## Tries clothes on at the outfitter, buys them, and walks away in them. The suit comes back with the helmet.
func play_clothes() -> void:
	await start("Clothes")
	game.request({"type": "Helmet", "on": false})
	if not await use("Look at the clothes"):
		return
	await until(func() -> bool: return not ui.state.wardrobe.get("rows", []).is_empty(), 10)
	var had: int = ui.state.money
	var screen: UiScreen = ui.screen
	for piece: Array in [["outerwear", "long_coat", 1], ["headgear", "head_wrap", 0], ["patch", "patch_vantry_tram", 0]]:
		screen.open_kind(piece[0])
		screen.pick(piece[1])
		screen.dye(piece[2])
	var cost: int = screen.cost()
	await picture("trying_on")
	screen.wear_it()
	await until(func() -> bool: return ui.state.outfit.get("on", false) and ui.state.money == had - cost, 10)
	say(ui.state.outfit.get("worn", {}).get("outerwear", {}).get("id", "") == "long_coat" and ui.state.money == had - cost, "bought and wearing three pieces for %d: %s" % [had - ui.state.money, ui.state.outfit])
	ui.close_all()
	var shown := func() -> bool: return boot.entities.in_clothes(me()) and boot.entities.people[me()].get_skeleton().get_children().any(
		func(m: Node) -> bool: return m.get_meta(&"clothes", "") == "long_coat" and m.mesh.get_surface_count() > 0)
	await until(shown, 5)
	say(shown.call(), "they show")
	await wait(1.0)
	await picture("in_clothes")
	game.request({"type": "Helmet", "on": true})
	await until(func() -> bool: return not shown.call(), 5)
	say(not shown.call(), "the suit shows with the helmet on")


## Two scars from injuries are seen on the face, and the clinic takes them away for a price.
func play_scars() -> void:
	await start("Scars and the clinic")
	game.request({"type": "Look", "value": PersonLook.plain("body_m")}) # the creator was left out
	game.request({"type": "Helmet", "on": false})
	var seen := func() -> Vector3:
		var skins: Array = boot.entities.people[me()].get_skeleton().find_children("skin_head", "MeshInstance3D", true, false)
		return skins[0].get_active_material(0).get_shader_parameter("scars_much") if not skins.is_empty() and skins[0].get_active_material(0) is ShaderMaterial else Vector3.ZERO
	var many := func() -> int: return boot.entities.scars.get(me(), [0, 0, 0]).filter(func(s: float) -> bool: return s > 0).size()
	await until(func() -> bool: return many.call() == 2 and seen.call() != Vector3.ZERO, 5)
	say(many.call() == 2 and seen.call() != Vector3.ZERO, "%d scars, on the face: %s" % [many.call(), seen.call()])
	if not await use("Buy medical supplies"):
		return
	await until(func() -> bool: return ui.state.shelf.get("rows", []).any(func(r: Dictionary) -> bool: return r["id"] == "scars"), 10)
	await picture("clinic")
	var had: int = ui.state.money
	ui.screen._ask({"type": "Buy", "id": "scars", "count": 1})
	await until(func() -> bool: return many.call() == 0 and ui.state.money < had, 5)
	say(many.call() == 0 and seen.call() == Vector3.ZERO and ui.state.money == had - 300, "the clinic removed them for %d" % [had - ui.state.money])
	await wait(0.5)
	say(not ui.state.shelf["rows"].any(func(r: Dictionary) -> bool: return r["id"] == "scars"), "and sells it no more")
	ui.close_all()


## The cheapest of this kind that is on show.
func buy_one(kind: String) -> void:
	var rows: Array = ui.state.shelf.get("rows", []).filter(func(r: Dictionary) -> bool: return r["kind"] == kind)
	if not say(not rows.is_empty(), "%d of kind %s for sale" % [rows.size(), kind]):
		return
	rows.sort_custom(func(a: Dictionary, b: Dictionary) -> bool: return a["price"] < b["price"])
	var had: int = ui.state.money
	ui.screen._ask({"type": "Buy", "id": rows[0]["id"], "count": 1})
	await until(func() -> bool: return ui.state.money < had, 5)
	say(ui.state.money < had, "bought %s for %d" % [rows[0]["id"], had - ui.state.money])


## Every kind of animal is met and read with a scanner until its card is full, on foot and from the ship.
func play_animals() -> void:
	var notes := {}
	game.event.connect(func(e: Dictionary) -> void:
		if e["type"] == "Animal" and e["value"]["type"] == "Notes":
			notes[e["value"]["kind"]] = e["value"])
	for row: Dictionary in TryList.ALL.filter(func(r: Dictionary) -> bool: return r.get("needs") == "animals"):
		var title: String = row["title"]
		var kind: String = row["asks"].filter(func(a: Array) -> bool: return a[1].begins_with("animal/") if a.size() > 1 and a[1] is String else false)[0][1].trim_prefix("animal/")
		await start(title)
		await until(func() -> bool: return not _wild(kind).is_empty(), 15)
		if not say(not _wild(kind).is_empty(), "%s: there are some" % title):
			continue
		var flying: bool = ui.state.context == "pilot"
		if not flying:
			await tool("Scan")
			key("tool_use", true)
		var end := Time.get_ticks_msec() + 90_000
		var told := 0
		while Time.get_ticks_msec() < end and notes.get(kind, {}).get("scanned", 0.0) < 1.0:
			var all := _wild(kind)
			if not all.is_empty():
				var a: Animal = all[0]
				var up: Vector3 = game.transform_of(me()).basis.y
				var to := a.global_position + up * a.size * 0.3
				if flying:
					var way: Vector3 = (game.transform_of(game.ship_of(me())).affine_inverse() * to).normalized()
					var axis := Vector3.FORWARD.cross(way)
					hold.fields = {"rotate": (axis.normalized() * Vector3.FORWARD.angle_to(way) * 2.0).limit_length(1.0) if axis.length() > 0.0001 else Vector3.ZERO}
				else:
					look_at(to)
				if Time.get_ticks_msec() > told:
					told = Time.get_ticks_msec() + 10_000
					note("%d near, the nearest %.0f m off and %s, read %s, offered %s" % [all.size(), boot.camera.global_position.distance_to(to), a._act, notes.get(kind, {}).get("scanned", 0.0), words()])
			await wait(0.05)
		hold.fields = {}
		if not flying:
			key("tool_use", false)
		say(notes.get(kind, {}).get("scanned", 0.0) >= 1.0, "%s: read to the end, %s" % [title, notes.get(kind, {}).get("lines", [])])
		say(ui.state.context != "dead", "%s: lived through it" % title)


## Those of a kind, the nearest first.
func _wild(kind: String) -> Array:
	var all: Array = boot.animals.animals.values().filter(func(a: Animal) -> bool: return a.kind == kind)
	all.sort_custom(func(a: Animal, b: Animal) -> bool: return boot.camera.global_position.distance_to(a.global_position) < boot.camera.global_position.distance_to(b.global_position))
	return all


func play_mentors() -> void:
	await start("Mentors")
	ui.open("people")
	await wait(1.5)
	ui.screen._pick_group(ui.screen.LESSONS)
	ui.screen._pick("own")
	ui.screen.refresh()
	await wait(0.5)
	button("Ask for a mentor")
	await until(func() -> bool: return ui.screen.lessons().get("asking", false), 5)
	say(ui.screen.lessons().get("asking", false), "waits for a mentor")
	await wait(0.5)
	button("Stop waiting for a mentor")
	await until(func() -> bool: return not ui.screen.lessons().get("asking", false), 5)
	say(not ui.screen.lessons().get("asking", false), "waits no more")
	ui.close_all()


func play_base() -> void:
	await start("Building a base")
	await wait(4.0)
	await first_base()


## Claims the ground underfoot, fills the store from the ship standing by and puts up a tent.
func first_base(stay := true) -> void:
	ui.open("bases")
	await until(func() -> bool: return ui.state.making.has("mine"), 10)
	ui.screen._pick_group(HomesScreen.GROUND)
	await until(func() -> bool: return ui.state.making.has("survey") and not ui.screen.waiting, 10)
	note("the ground: %s" % [ui.state.making.get("survey")])
	if not say(ui.state.making.get("survey", {}).get("fit", false), "it can be claimed"):
		return
	button("Claim it")
	await until(func() -> bool: return not ui.state.making["mine"].is_empty(), 10)
	if not say(ui.state.making["mine"].size() == 1, "claimed"):
		return
	await until(func() -> bool: return ui.screen_name == "base", 5)
	say(ui.screen_name == "base", "and the new base comes up by itself")
	ui.close_all()
	await wait(2.0)
	say(boot.entities.bases.size() == 1, "it stands in the world")
	ui.open("base_stores")
	await until(func() -> bool: return ui.state.making.has("bench") and not ui.screen.waiting, 10)
	ui.screen._pick_group(StoresScreen.CRATES)
	var crates: Array = ui.screen.rows_of(StoresScreen.CRATES)
	say(crates.size() == 6, "crates that can be brought from the ship: %s" % [crates.map(func(c: Dictionary) -> String: return "%s %d kg" % [c["good"], c["kg"]])])
	for c: Dictionary in crates:
		ui.screen._pick(StoresScreen._key(c))
		ui.screen.refresh()
		button("Empty it into the store")
		await wait(0.5)
		await until(func() -> bool: return not ui.screen.waiting, 5)
	note("in the store %s, in the yard %s. %s" % [ui.state.making["base"].get("goods"), ui.state.making["base"].get("yard"), ui.screen.answer])
	ui.close_all()
	ui.open("base")
	await until(func() -> bool: return not ui.screen.base.is_empty() and not ui.screen.base["depths"].is_empty(), 10)
	var had: Array = ui.screen.base["modules"].map(func(m: Dictionary) -> String: return "%s level %s" % [m["kind"], m["level"]])
	note("on the plot: %s" % [had])
	for what: String in ["tent"]:
		ui.screen.pick(what)
		var placed := false
		for y in range(2, 16, 6):
			for x in range(2, 16, 6):
				if placed:
					break
				ui.screen.plan.move_to(Vector2i(x, y))
				if ui.screen.plan.why == "":
					var n: int = ui.screen.base["modules"].size()
					ui.screen._on_plan(Vector2i(x, y))
					await until(func() -> bool: return ui.screen.base["modules"].size() > n, 5)
					placed = ui.screen.base["modules"].size() > n
					note("%s at %d, %d: %s" % [what, x, y, ui.screen._say.text])
		say(placed, "%s is planned. %s" % [what, ui.screen.plan.why])
	if not stay:
		ui.close_all()
		return
	var next := 0
	var end := Time.get_ticks_msec() + 900_000
	while Time.get_ticks_msec() < end and not ui.state.making["base"]["queue"].is_empty():
		if Time.get_ticks_msec() > next:
			next = Time.get_ticks_msec() + 60_000
			note("being built: %s" % [ui.state.making["base"]["queue"]])
		await wait(0.5)
	say(ui.state.making["base"]["queue"].is_empty(), "all built: %s, power %s" % [ui.state.making["base"]["modules"], ui.state.making["base"].get("power")])


## The whole way to a first base: loaded at the port, flown to Oru and set down on open ground.
func play_homestead() -> void:
	await start("First delivery")
	game.request(TryList.ask(["money", 6000]))
	await wait(1.0)
	await press("menu")
	ui.open("bases")
	await until(func() -> bool: return ui.screen.supply.ready_here(), 10)
	await wait(0.5)
	button("Load it into your ship")
	await until(func() -> bool: return not ui.screen.supply.busy, 20)
	note("loaded, %s credits left. %s" % [ui.state.money, ui.screen.answer])
	ui.close_all()
	await to_the_seat()
	if not say(ui.state.context == "pilot", "in the seat"):
		return
	say(crates_aboard() == 6, "crates aboard: %d" % crates_aboard())
	await out_of_the_hangar()
	await burn_to("oru")
	await wait(3.0)
	await land_anywhere()
	await out_by_the_ramp()
	await first_base(false)
	# And back again on what is left of the tank that she came with.
	await in_by_the_ramp()
	await climb_away()
	await burn_to("corrin")
	say(ui.state.ship["fuel"] > 0.03, "back at the Ring with %s of the tank left" % ui.state.ship["fuel"])


## What a new player in an ordinary world is told about a first base. 
func play_ordinary() -> void:
	# The character creator would come first, but not where nobody sits at the screen.
	await until(func() -> bool: return ui.screen != null and ui.screen_name == "begin", 10)
	if say(ui.screen != null and ui.screen_name == "begin", "somebody new chooses a first job"):
		note("to choose from: %s" % [ui.state.begin.map(func(e: Dictionary) -> String: return "%s, %s" % [e.get("title"), e.get("ship")])])
		ui.screen._start.pressed.emit()
		await until(func() -> bool: return ui.screen == null, 10)
	say(ui.screen == null, "and goes in")
	await wait(3.0)
	await press("menu")
	await wait(0.5)
	say(ui.screen.find_children("*", "Button", true, false).any(func(b: Button) -> bool: return b.text == "Your bases"), "the menu has Your bases")
	ui.open("bases")
	await until(func() -> bool: return ui.state.making.has("mine") and ui.screen.supply.ready_here(), 10)
	await wait(1.0)
	var lines: Array = ui.screen._detail.find_children("*", "Label", true, false).map(func(l: Label) -> String: return l.text)
	note("with %s credits: %s, buttons %s" % [ui.state.money, lines, ui.screen._foot.get_children().map(func(b: Node) -> String: return b.text if b is Button else "")])
	say(lines.any(func(t: String) -> bool: return "credits short of a base" in t), "and it says what is still to be earned")
	ui.close_all()


## Home to a base from another port, and away again on what is left in the tank.
func play_fly_home() -> void:
	await start("Building a base")
	await wait(4.0)
	await first_base(false)
	var base: Dictionary = ui.state.making["mine"][0]
	game.request(TryList.ask(["ship", "flight/near"]))
	await wait(5.0)
	ui.open("bases")
	await wait(1.0)
	button("Fly there")
	await until(func() -> bool: return not ui.state.burn.is_empty() and not ui.screen.waiting, 5)
	say(ui.screen.answer == HomesScreen.COURSE, "the screen says so: %s" % ui.screen.answer)
	ui.close_all()
	await fly_the_burn()
	await wait(3.0)
	say(ui.state.landing.get("base", "") == base["name"] and ui.state.markers.any(func(m: Dictionary) -> bool: return m["name"] == base["name"]), "the base is marked, and is where it lands: %s" % ui.state.landing)
	await land_anywhere()
	await out_by_the_ramp()
	ui.open("bases")
	await wait(3.0)
	say(ui.screen._here(base), "near enough to run the base: %s" % [ui.state.making.get("base", {}).get("card")])
	ui.close_all()
	await in_by_the_ramp()
	await climb_away()
	await burn_to("corrin")
	say(ui.state.ship["fuel"] > 0.1, "back at the Ring with %s of the tank left" % ui.state.ship["fuel"])


## Off the ground and up out of the air, where the long drive lights: straight up a little, then nose high on
## the main engines.
func climb_away() -> void:
	ui.controls.flight_mode = "Air"
	hold.fields = {"lift_engines": true, "translate": Vector3(0, 1, 0)}
	await until(func() -> bool: return float(ui.state.ship.get("height", 0.0)) > 60.0, 30)
	ui.controls.gear_down = false
	ui.controls.throttle = 1.0
	var next := 0
	var end := Time.get_ticks_msec() + 400_000
	while float(ui.state.ship.get("height", 0.0)) < 94_000.0 and Time.get_ticks_msec() < end:
		if Time.get_ticks_msec() > next:
			next = Time.get_ticks_msec() + 15_000
			note("%s m up, %s m/s, nose %s, fuel %s" % [ui.state.ship.get("height"), ui.state.ship.get("speed"), ui.state.ship.get("pitch"), ui.state.ship.get("fuel")])
		var up := clampf((70.0 - float(ui.state.ship.get("pitch", 0.0))) * 0.04, -1.0, 1.0)
		hold.fields = {"lift_engines": float(ui.state.ship.get("speed", 0.0)) < 90.0, "rotate": Vector3(up, 0, 0)}
		await wait(0.1)
	hold.fields = {}
	say(float(ui.state.ship.get("height", 0.0)) >= 94_000.0, "climbed to %s m, fuel %s" % [ui.state.ship.get("height"), ui.state.ship.get("fuel")])


## The same from the air over Vantry, which is a great deal shorter: down on open ground and out on foot.
func play_open_ground() -> void:
	await start("Landing at Vantry")
	await wait(1.0)
	await land_anywhere()
	await out_by_the_ramp()


## From the seat to the ground beside the ship.
func out_by_the_ramp() -> void:
	await press("leave_seat")
	await wait(1.0)
	await walk_ship([[0.0, -15.3]])
	await ship_door("door_cockpit")
	await walk_ship([[0.0, -13.0], [0.0, -9.6], [-1.75, -9.6], [-1.7, -13.55], [-0.4, -13.45], [0.6, -11.7]])
	await ship_door("door_hold")
	await walk_ship([[0.6, -9.6], [0.0, -9.0], [-1.4, -9.0]])
	note("before the ramp: %s, prompts %s, goal %s" % [ui.state.person, words(), goal()])
	await ship_door("door_cargo", 7.0)
	await walk_ship([[-9.9, -9.0], [-30.0, -9.0]])
	await wait(2.0)
	var stands := at(ship())
	say(stands.x < -25.0 and stands.y < -2.0 and ui.state.person.get("health", 0.0) >= 1.0, "outside at %s from the ship, %s, tip: %s" % [stands, ui.state.place, ui.hud.tips.showing])


## And back from the ground to the seat.
func in_by_the_ramp() -> void:
	await walk_ship([[-9.9, -9.0], [-1.4, -9.0]])
	await ship_door("door_cargo", 7.0)
	await walk_ship([[0.0, -9.0], [0.6, -9.6], [0.6, -11.7]])
	await ship_door("door_hold")
	await walk_ship([[-0.4, -13.45], [-1.7, -13.55], [-1.75, -9.6], [0.0, -9.6], [0.0, -13.6]])
	await ship_door("door_cockpit")
	await walk_ship([[0.0, -15.3], [-0.78, -16.6]])
	await use("Take the pilot's seat")
	say(ui.state.context == "pilot", "back in the seat")


## Down on open ground, with the one key the prompts name.
func land_anywhere() -> void:
	var offered: Array = UiFlightHints.of(ui.state, ui.controls)
	say(offered.any(func(p: Dictionary) -> bool: return p["action"] == "autoland"), "landing is offered: %s, %s" % [offered, ui.state.ship])
	await press("autoland")
	var began := Time.get_ticks_msec()
	var next := 0
	while ui.state.landing.get("state", "") != "down" and Time.get_ticks_msec() < began + 900_000:
		if Time.get_ticks_msec() > next:
			next = Time.get_ticks_msec() + 20_000
			note("%s, on %s, %s m/s, %s m up, fuel %s, hull %s" % [ui.state.landing, ui.controls.autoland, ui.state.ship.get("speed"), ui.state.ship.get("height"), ui.state.ship.get("fuel"), ui.state.ship.get("hull")])
		await wait(0.2)
	await wait(6.0)
	say(ui.state.landing.get("state", "") == "down" and ui.state.ship.get("speed", 99.0) < 0.5 and ui.state.ship.get("hull", 0.0) > 0.99, "standing after %d s: %s" % [(Time.get_ticks_msec() - began) / 1000, ui.state.ship])


## From the flat to the pilot's seat of the ship in the hangar.
func to_the_seat() -> void:
	await walk_hangar([[24.6, 18.0], [24.2, 14.6]])
	await use("Open the door")
	await walk_hangar([[20.5, 14.6], [16.0, 12.0], [13.0, -4.0], [9.0, -15.2], [3.9, -15.9]])
	await use("Open the door", 5.0)
	await walk_ship([[6.0, -15.2], [1.0, -15.2], [0.6, -14.8]])
	await ship_door("door_airlock")
	await walk_ship([[0.6, -13.0], [-1.75, -13.5], [-1.75, -9.6], [0.0, -9.6], [0.0, -13.6]])
	await ship_door("door_cockpit")
	await walk_ship([[0.0, -15.3], [-0.78, -16.6]])
	await use("Take the pilot's seat")


func button(text: String) -> void:
	for c in ui.screen._foot.get_children():
		if c is Button and text in c.text and not c.disabled:
			c.pressed.emit()
			return
	say(false, "no button says %s" % text)


func play_wick() -> void:
	await start("The Wick drive")
	note("wick: %s" % ui.state.wick)
	ui.open("map")
	await wait(0.5)
	var places: Array = ui.state.places.keys().filter(func(k: String) -> bool: return ui.state.places[k].has("wick") and ui.state.places[k]["wick"]["trouble"] == "")
	note("can cross to %s" % [places])
	if not say(not places.is_empty(), "somewhere to cross to"):
		return
	ui.screen.crossing_chosen.emit("sill" if "sill" in places else places[0])
	ui.close_all()
	await until(func() -> bool: return ui.state.wick.has("state"), 5)
	if not say(ui.state.wick.has("state"), "crossing plotted: %s" % ui.state.wick):
		return
	var from: String = ui.state.here
	ui.controls.flight_mode = "Travel"
	ui.controls.throttle = 1.0
	var last := ""
	var end := Time.get_ticks_msec() + 400_000
	while ui.state.wick.has("state") and ui.state.wick.get("to", "") != "" and Time.get_ticks_msec() < end:
		if ui.state.wick["state"] != last:
			last = ui.state.wick["state"]
			note("wick: %s" % ui.state.wick)
		await wait(0.2)
	await until(func() -> bool: return "You are across" in heard, 5) # the words come just after
	say(last == "warming" and "You are across" in heard, "across, from %s to %s: %s" % [from, ui.state.here, ui.state.wick])


func play_law() -> void:
	await start("Foot combat and the law")
	await press("tool_head")
	await wait(1.0)
	note("in hand %s, kit %s" % [boot.guns.gun(), ui.state.fight.get("kit")])
	if not say(not boot.guns.gun().is_empty(), "a gun is out"):
		return
	var others: Array = boot.entities.people.keys().filter(func(id: int) -> bool: return id != me())
	note("%d people near" % others.size())
	if not say(not others.is_empty(), "somebody to shoot at"):
		return
	others.sort_custom(func(a: int, b: int) -> bool: return at(boot.entities.people[a]).length() < at(boot.entities.people[b]).length())
	var them: Node3D = boot.entities.people[others[0]]
	key("tool_aim", true)
	var end := Time.get_ticks_msec() + 25_000
	while Time.get_ticks_msec() < end and is_instance_valid(them) and not ui.state.fight.get("record", {}).get("wanted", false):
		look_at(them.global_position + them.global_basis.y * 1.2)
		await wait(0.1)
		key("tool_use", true)
		await wait(0.1)
		key("tool_use", false)
	key("tool_aim", false)
	note("record %s" % [ui.state.fight.get("record")])
	await until(func() -> bool: return not boot.guns.prison.is_empty(), 120)
	if not say(not boot.guns.prison.is_empty(), "taken in: %s" % [boot.guns.prison]):
		return
	end = Time.get_ticks_msec() + 1_200_000
	var next := 0
	while Time.get_ticks_msec() < end and not boot.guns.prison.is_empty():
		if Time.get_ticks_msec() > next:
			next = Time.get_ticks_msec() + 60_000
			var f: Dictionary = ui.state.fight.duplicate()
			f.erase("kit")
			f["prison"] = boot.guns.prison
			note("health %s, %s, prompts %s" % [ui.state.person.get("health"), f, words()])
		await wait(0.5)
	await wait(3.0)
	say(boot.guns.prison.is_empty(), "let out at %s, record %s" % [ui.state.here, ui.state.fight.get("record")])


## From the foot of the lift through the old workings to the loose vent, bent low. Warders may catch it, as they
## do with players, and then it begins again.
func play_escape() -> void:
	const OVER := [[49, 9], [42, 24], [36, 39.6], [33, 41], [28.5, 42.6], [24.6, 44.2], [20, 47], [10, 52.5], [-2, 50.5], [-14, 48], [-20, 50], [-27, 49.6], [-34, 44], [-47, 38]]
	const WAYS := {
		"boarded": [[[-48.4, 31], [-47, 24], [-54, 22.7], [-61, 24], [-71, 24], [-76.8, 22]],
			[[-82, 19], [-88, 15], [-94, 11.4], [-96, 7.6], [-96, 0], [-92, -11], [-85, -20], [-82, -23], [-79.5, -25.5], [-76, -29], [-66.4, -36.8], [-65.7, -37.1]]],
		"rusted": [[[-61, 38], [-60, 45], [-61, 52], [-66, 53.6], [-70, 53.4], [-75, 52.6], [-77, 54.6]],
			[[-81, 58], [-87, 62], [-94, 66.5], [-94.2, 70.5], [-93.3, 73.8], [-92, 77.2], [-82, 84], [-71, 89]]],
		"netting": [[[-61, 38], [-60, 45], [-61, 52], [-60.4, 54.4]],
			[[-59, 60], [-55, 66], [-49.5, 69], [-46, 72.6], [-37, 74], [-29, 81], [-27, 92]]]}
	var only := OS.get_environment("ESCAPE_BY")  # boarded, rusted or netting, to try that one way out
	for go in 12 if only == "" else 60:
		if not ok:
			return
		heard.clear()
		await start("Breaking out of the mine")
		if not ui.controls.get("_crouch"):
			await press("foot_down")
		await until(func() -> bool: return heard.any(func(t: String) -> bool: return "loose vent" in t), 10)
		var told: Array = heard.filter(func(t: String) -> bool: return "loose vent" in t)
		if not say(not told.is_empty(), "a test world names the vent"):
			return
		var which: String = WAYS.keys().filter(func(w: String) -> bool: return w in told[0])[0]
		if only != "" and which != only:
			await wait(1.1)  # the sentence decides, and goes by the second
			continue
		note("try %d, %s, lamps %s" % [go + 1, which, boot.guns.watch._lit])
		ui.controls.set("_crouch", false)  # quicker as far as anybody may go
		if not await _sneak(OVER.slice(0, 9)):
			continue
		await press("foot_down")
		if not await _sneak(OVER.slice(9) + WAYS[which][0]):
			continue
		if doors_open("hale_prison", {"boarded": "door_hatch_1", "rusted": "door_hatch_2", "netting": "door_hatch_3"}[which]) < 0.5:  # or it stands open from an earlier try
			await use("Open the door", 2.0)
		if not await _sneak(WAYS[which][1]):
			continue
		note("before the vent, at %s" % at(place("hale_prison")))
		await use("Work the vent loose", 1.0)
		await until(func() -> bool: return boot.guns.prison.is_empty(), 20)
		say(boot.guns.prison.is_empty(), "out, at %s" % ui.state.here)
		return
	say(false, "never got past the warders")


## Whether a warder is on the next stretch or comes this way. Whoever creeps then keeps still at the wall until they have passed.
func _watched(here: Vector3, to: Vector3) -> bool:
	var mine := place("hale_prison").global_transform.affine_inverse()
	for id: int in boot.entities.people:
		var who: Node3D = boot.entities.people[id]
		if not str(ui.link.names.get(id, "")).begins_with("Warder ") or not is_instance_valid(who):
			continue
		var at_ := (mine * who.global_position) * Vector3(1, 0, 1)
		var flat := here * Vector3(1, 0, 1)
		var away := flat.distance_to(at_)
		var looks := (mine.basis * -who.global_basis.z).dot((flat - at_).normalized())
		if away < 12.0 and looks > 0.5 or away < 20.0 and Geometry3D.get_closest_point_to_segment(at_, flat, to).distance_to(at_) < 6.0:
			return true
	return false


func _warders() -> Array:
	return boot.entities.people.keys().filter(func(id: int) -> bool: return str(ui.link.names.get(id, "")).begins_with("Warder ")).map(
		func(id: int) -> String: return "%s %s" % [ui.link.names[id], at(place("hale_prison"), boot.entities.people[id])])


## Walks the mine from spot to spot. False once a warder has brought us back.
func _sneak(spots: Array) -> bool:
	for to: Array in spots:
		key("foot_forward", true)
		var left := 60.0  # bent low it is slow going
		var was := Vector3.INF
		var still := 0
		var hid := false
		var waited := 0.0
		while true:
			if heard.any(func(t: String) -> bool: return "caught you" in t):
				key("foot_forward", false)
				note("caught on the way to %s, bent low: %s" % [to, ui.controls.get("_crouch")])
				return false
			var here := at(place("hale_prison"))
			var way := Vector3(to[0], 0, to[1]) - here * Vector3(1, 0, 1)
			if way.length() < 0.4:
				break
			if left <= 0.0:
				key("foot_forward", false)
				return say(false, "stuck on the way to %s, at %s" % [to, here])
			face(way, place("hale_prison"))
			var hold: bool = ui.controls.get("_crouch") and _watched(here, Vector3(to[0], 0, to[1]))
			key("foot_forward", not hold)
			if hold and not hid:  # out of the middle of the lane, to the wall
				key("foot_left", true)
				await wait(1.5)
				key("foot_left", false)
			hid = hold
			await wait(0.05)
			if hold:
				# Warders go round. One that stands for minutes is stuck, and so is whoever hides from it.
				waited += 0.05
				if waited > 150.0:
					return say(false, "a warder never moves on, at %s. Hiding at %s. Warders: %s" % [to, here, _warders()])
				continue
			left -= 0.05
			# Round whatever is in the way.
			still = still + 1 if here.distance_to(was) < 0.01 else 0
			was = here
			if still == 20:
				key("foot_left", true)
				await wait(0.6)
				key("foot_left", false)
				still = 0
		key("foot_forward", false)
	return true


# --- flying ---

func out_of_the_hangar() -> void:
	await press("tower")
	await until(func() -> bool: return ui.state.landing.get("state", "") in ["cleared", "leaving"], 20)
	say(ui.state.landing.get("state", "") in ["cleared", "leaving"], "cleared to leave: %s" % ui.state.landing)
	await until(func() -> bool: return ui.state.landing.get("door_s", 0.0) <= 0.0, 20)
	await wait(1.0)
	var from := at(place("corrin_hangar"), ship())
	hold.fields = {"lift_engines": true, "translate": Vector3(0, 0.3, 0)}
	await wait(3.0)
	hold.fields = {"lift_engines": true, "translate": Vector3(0, 0, -0.4)}
	await until(func() -> bool: return ui.state.here != "corrin" or goal() == "Burn", 60)
	await wait(6.0)
	hold.fields = {}
	note("left from %s, now %s, hull %s" % [from, ui.state.here, ui.state.ship.get("hull")])


func burn_to(where: String) -> void:
	ui.open("map")
	await wait(0.5)
	ui.screen.course_chosen.emit(where)
	ui.close_all()
	await until(func() -> bool: return not ui.state.burn.is_empty(), 5)
	if not say(not ui.state.burn.is_empty(), "course set"):
		return
	await fly_the_burn()


func fly_the_burn() -> void:
	ui.controls.flight_mode = "Travel"
	ui.controls.panels_open = true
	ui.controls.gear_down = false
	ui.controls.throttle = 1.0
	var last := ""
	var end := Time.get_ticks_msec() + 900_000
	while (not ui.state.burn.is_empty() or ui._next_by > 0) and Time.get_ticks_msec() < end:
		if ui.state.burn.get("state", last) != last:
			last = ui.state.burn["state"]
			note("burn: %s" % ui.state.burn)
		await wait(0.2)
	say(last == "burning" and ui.state.burn.is_empty(), "the burn ran its course. Here: %s, %s" % [ui.state.here, ui.state.ship.get("speed")])


func land_here() -> void:
	await wait(1.0)
	await press("tower")
	await until(func() -> bool: return ui.state.landing.get("state", "") == "cleared", 30)
	if not say(ui.state.landing.get("state", "") == "cleared", "cleared to land: %s" % ui.state.landing):
		return
	ui.controls.flight_mode = "Air"
	ui.controls.panels_open = false
	if not ui.controls.autoland:
		await press("autoland")
	var end := Time.get_ticks_msec() + 900_000
	var next := 0
	while ui.state.landing.get("state", "") != "landed" and ui.state.landing.get("state", "none") != "none" and Time.get_ticks_msec() < end:
		if Time.get_ticks_msec() > next:
			next = Time.get_ticks_msec() + 20_000
			note("%s, %s m/s, %s m up, hull %s" % [ui.state.landing, ui.state.ship.get("speed"), ui.state.ship.get("height"), ui.state.ship.get("hull")])
		await wait(0.2)
	await wait(8.0)
	say(ui.state.ship.get("speed", 99.0) < 0.5 and ui.state.ship.get("hull", 0.0) > 0.99, "standing on the pad: %s" % [ui.state.ship])


# --- on foot ---

func ship() -> Node3D:
	var id: int = game.ship_of(me())
	if id < 0:
		id = boot.entities.ships.keys().reduce(func(a: int, b: int) -> int: return a if at(boot.entities.nodes[a]).length() < at(boot.entities.nodes[b]).length() else b)
	return boot.entities.nodes[id]


func place(name: String) -> Node3D:
	var all: Array = boot.entities.places.values().filter(func(p: Node3D) -> bool: return p.data.get("name", "") == name)
	# Hangars stand on top of each other, and the next one up can be nearer than the far end of ours.
	var off := func(p: Node3D) -> float: return (at(p) * Vector3(1, 5, 1)).length()
	return null if all.is_empty() else all.reduce(func(a: Node3D, b: Node3D) -> Node3D: return a if off.call(a) < off.call(b) else b)


func me() -> int:
	return game.local_state()["id"]


## Where we are, or `who` is, in the axes of something drawn.
func at(of: Node3D, who: Node3D = null) -> Vector3:
	return of.global_transform.affine_inverse() * (who.global_position if who else game.transform_of(me()).origin)


func walk_hangar(spots: Array) -> bool:
	return await walk_place("corrin_hangar", spots)


func walk_place(name: String, spots: Array) -> bool:
	return await walk(func() -> Node3D: return place(name), spots)


func walk_ship(spots: Array) -> bool:
	return await walk(ship, spots)


func near(m: float) -> Array:
	var out := []
	for id: int in boot.entities.nodes:
		var n: Node3D = boot.entities.nodes[id]
		if id != me() and n.global_position.distance_to(game.transform_of(me()).origin) < m:
			out.append([id, n.name, id in boot.entities.people, id in boot.entities.crates, at(n) * -1.0])
	return out


## In straight lines, always towards where the camera looks.
func walk(of: Callable, spots: Array) -> bool:
	for to: Array in spots:
		key("foot_forward", true)
		var left := 25.0
		while true:
			var way: Vector3 = Vector3(to[0], 0, to[1]) - at(of.call()) * Vector3(1, 0, 1)
			if way.length() < 0.3:
				break
			if left <= 0.0:
				key("foot_forward", false)
				note("beside me: %s" % [near(3.0)])
				return say(false, "stuck on the way to %s, at %s" % [to, at(of.call())])
			face(way, of.call())
			await wait(0.05)
			left -= 0.05
		key("foot_forward", false)
	return true


## Up to something, as near as `gap`.
func walk_to(thing: Node3D, gap: float) -> bool:
	key("foot_forward", true)
	var left := 25.0
	while left > 0.0:
		var b: Basis = game.transform_of(me()).basis
		var way: Vector3 = (thing.global_position - game.transform_of(me()).origin).slide(b.y)
		if way.length() < gap:
			break
		var ahead: Vector3 = (-boot.camera.global_basis.z).slide(b.y)
		ui.controls.yaw += clampf(ahead.signed_angle_to(way, b.y), -0.6, 0.6)
		ui.controls.pitch = 0.0
		await wait(0.05)
		left -= 0.05
	key("foot_forward", false)
	return say(left > 0.0, "beside it") if left <= 0.0 else true


func crates_aboard() -> int:
	return boot.entities.crates.keys().filter(func(id: int) -> bool: return game.ship_of(id) == game.ship_of(me())).size()


func crate(good: String) -> Node3D:
	var ids: Array = boot.entities.crates.keys().filter(func(id: int) -> bool: return boot.entities.goods.get(id) == good)
	ids.sort_custom(func(a: int, b: int) -> bool: return at(boot.entities.nodes[a]).length() < at(boot.entities.nodes[b]).length())
	return boot.entities.nodes[ids[0]]


func face(way: Vector3, of: Node3D) -> void:
	var b := of.global_basis
	var ahead: Vector3 = (-boot.camera.global_basis.z).slide(b.y)
	ui.controls.yaw += clampf(ahead.signed_angle_to(b * way, b.y), -0.6, 0.6)
	ui.controls.pitch = 0.0


## Looks around for something that offers this, then presses the key for it.
func use(words: String, then := 1.5) -> bool:
	for turn in 48:
		if boot.hands.use.get("text", "") == words:
			await press("use")
			await wait(then)
			return true
		ui.controls.yaw += TAU / 16
		ui.controls.pitch = [0.0, -0.5, 0.5][turn / 16]
		await wait(0.08)
	return say(false, "was never offered: %s, but %s" % [words, boot.hands.use.get("text", "nothing")])


func ship_door(name: String, then := 1.5) -> void:
	if boot.entities.ships[game.ship_of(me())].group_value(name) < 0.5:
		await use("Open the door", then)


func doors_open(where: String, door: String) -> float:
	return place(where).point_open(door)


func words() -> Array:
	return ui.state.prompts.map(func(p: Dictionary) -> String: return p["text"] + (" (%s)" % p["off"] if p.get("off", "") else ""))


func look_at(where: Vector3) -> void:
	var c: Transform3D = boot.camera.global_transform
	var up: Vector3 = game.transform_of(me()).basis.y
	var to := where - c.origin
	var ahead := -c.basis.z
	ui.controls.yaw += clampf(ahead.slide(up).signed_angle_to(to.slide(up), up), -0.3, 0.3)
	ui.controls.pitch += clampf(asin(to.normalized().dot(up)) - asin(ahead.dot(up)), -0.3, 0.3)


## Goes through the tools with the player's button until this one is out.
func tool(head: String) -> void:
	for i in 6:
		if boot.tools.head == head and boot.guns.gun().is_empty():
			return
		await press("tool_head")
		await wait(0.3)
	say(false, "cannot take out %s" % head)


func work(rock: Node3D, done: Callable, seconds: float) -> void:
	key("tool_use", true)
	var was := ""
	var end := Time.get_ticks_msec() + seconds * 1000.0
	while not done.call() and Time.get_ticks_msec() < end:
		look_at(rock.global_position)
		await wait(0.05)
		var now := "%s heat %.1f drilled %.1f %s" % [boot.tools.head, rock.state["heat"], rock.state["drilled"], words()]
		if now != was:
			was = now
			note(now)
	key("tool_use", false)
	await wait(0.3)


## Presses the button at the foot of a screen that begins with this.
func foot(text: String) -> void:
	await process_frame
	var all: Array = ui.screen._foot.get_children().filter(func(c: Node) -> bool: return c is Button)
	for b: Button in all:
		if b.text.begins_with(text) and not b.disabled:
			b.pressed.emit()
			return
	say(false, "no button \"%s\", only %s. %s" % [text, all.map(func(b: Button) -> String: return b.text), ui.screen.get("answer")])


func amount(n: int) -> void:
	await process_frame
	for c: Node in ui.screen._foot.get_children():
		if c.has_method("set_to"):
			c.set_to(n)
			return


func answer() -> void:
	await wait(0.2)
	await until(func() -> bool: return not ui.screen.waiting, 8)
	await wait(0.3)


# --- the rest ---

func start(title: String) -> void:
	for a: Array in TryList.ALL.filter(func(r: Dictionary) -> bool: return r["title"] == title)[0]["asks"]:
		game.request(TryList.ask(a))
	await wait(2.0)
	refused.clear()


func goal() -> String:
	return ui.state.jobs[0].get("goal", "") if not ui.state.jobs.is_empty() else ""


func press(action: String) -> void:
	key(action, true)
	await wait(0.15)
	key(action, false)
	await wait(0.15)


func key(action: String, down: bool) -> void:
	var b: String = UiBindings.shared().get_binding(action, "keys")
	var e: InputEvent
	if b.begins_with("mouse:"):
		e = InputEventMouseButton.new()
		e.button_index = {"left": 1, "right": 2, "middle": 3}[b.trim_prefix("mouse:")]
	else:
		e = InputEventKey.new()
		e.physical_keycode = UiBindings.key_code(b.trim_prefix("key:"))
	e.pressed = down
	Input.parse_input_event(e)


func until(done: Callable, seconds: float) -> bool:
	var end := Time.get_ticks_msec() + seconds * 1000.0
	while not done.call() and Time.get_ticks_msec() < end:
		await process_frame
	return done.call()


func wait(seconds: float) -> void:
	await create_timer(seconds).timeout


func note(what: String) -> void:
	print("  %4d s  %s" % [(Time.get_ticks_msec() - _started) / 1000, what])


func say(good: bool, what: String) -> bool:
	print("ok    " if good else "FAIL  ", what)
	ok = ok and good
	return good
