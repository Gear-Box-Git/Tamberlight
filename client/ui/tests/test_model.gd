extends UiTest


class FakeGame:
	extends RefCounted
	signal event(e: Dictionary)
	var sent: Array = []
	var now := {}
	func request(a: Variant) -> int:
		sent.append(a)
		return sent.size()
	func local_state() -> Dictionary: return now
	func ship_of(_id: int) -> int: return 3
	func trips() -> Dictionary: return {"oru": {"trip_min": 3.6, "fuel": 0.2}, "sill": {"blocked": true, "weather": "No storms", "crew": ["Moss"], "wick": {"cost": 30.0, "trouble": ""}}}


func _link() -> UiGameLink:
	var l := UiGameLink.new(UiState.new())
	l.attach(FakeGame.new())
	return l


func test_words() -> void:
	same(UiWords.number(1234567), "1,234,567", "thousands")
	same(UiWords.number(-310), "-310", "negative")
	same(UiWords.distance(6800), "6.8 km", "distance")
	same(UiWords.time_left(260), "4:20", "time")
	same(UiWords.speed(12500), ["12.5", "km/s"], "fast")
	same(UiWords.tower(7, {"type": "Cleared", "pad": 13}), "You're clear for pad 14. Follow the lights, and mind the wind.", "Vantry")
	same(UiWords.tower(5, {"Queue": {"place": 3}}), "All pads are full. You are number 3 in the queue. Please hold where you are.", "Corrin")


func test_docking_is_not_landing() -> void:
	var l := _link()
	l.state.context = "pilot"
	var c := UiControls.new()
	var dock := {"station": "Picket 9", "pad": 0, "state": "cleared", "distance": 80.0, "dock": true, "leaving": false}
	l.state.landing = l._landing(dock)
	same(UiFlightHints.of(l.state, c)[0]["text"], "Dock for me", "coming in, though near")
	dock["leaving"] = true
	l.state.landing = l._landing(dock)
	same(UiFlightHints.of(l.state, c)[0]["text"], "Push away", "going out")


func test_tower_words_match_the_voices() -> void:
	var path := ProjectSettings.globalize_path("res://").path_join("../data/dialogue/tower.ron")
	var file := FileAccess.get_file_as_string(path)
	check(file != "", "found %s" % path)
	var find := RegEx.create_from_string('id: "tower_([a-z]+)_([a-z_]+)".*text: "([^"]*)"')
	var n := 0
	for m in find.search_all(file):
		same(UiWords.TOWER[m.get_string(1)].get(m.get_string(2).to_pascal_case()), m.get_string(3), m.get_string(1) + " " + m.get_string(2))
		n += 1
	same(n, UiWords.TOWER["corrin"].size() + UiWords.TOWER["vantry"].size() + UiWords.TOWER["port"].size(), "every line compared")


func test_every_refusal_has_words() -> void:
	for r in ["TooFar", "Busy", "NotAllowed", "NotEnoughMoney", "NoSpace", "Gone", "Invalid"]:
		check(UiWords.REFUSALS.has(r), r)


func test_ship_numbers_from_core_types() -> void:
	var l := _link()
	l._on_spawned(3, {"kind": {"type": "Ship", "model": "tern"}})
	# On the equator of a body, belly down, nose north, climbing east.
	var there := Quaternion(Basis(Vector3(0, 0, -1), Vector3.RIGHT, Vector3(0, -1, 0)))
	l._on_state(3, {"pose": {"frame": {"type": "Body", "value": 2}, "pos": [200000.0, 0.0, 0.0], "rot": [there.x, there.y, there.z, there.w]},
		"vel": {"linear": [5.0, 0.0, -50.0]}, "speed": 50.2, "height": 900.0, "air_density": 1.0, "ship": {"mode": "Air", "gear": 1.0}})
	l.game.now = {"connected": true, "id": 9, "pose": {"frame": {"type": "Interior", "value": 3}}, "person": {"stance": "Seated", "helmet_on": false}, "ship": null,
		"own_ship": {"fuel": 50.0, "fuel_max": 200.0, "heat": 0.5, "stalling": true}}
	l.pull()
	same(l.state.context, "pilot", "seated means flying")
	same(snappedf(l.state.heading, 0.1), 0.0, "nose north")
	same(snappedf(l.state.ship["pitch"], 0.1), 0.0, "level")
	same(snappedf(l.state.ship["roll"], 0.1), 0.0, "wings level")
	check(l.state.ship["path"].x > 80.0, "moving to the right of the nose: %s" % l.state.ship["path"])
	same(snappedf(l.state.ship["climb"], 0.1), 5.0, "climbing")
	same(l.state.ship["fuel"], 0.25, "fuel share")
	same(l.state.ship["mode"], "Air", "mode")
	same(l.state.ship["name"], "Tern", "name")
	l.game.now["person"]["stance"] = "Stand"
	l.pull()
	same(l.state.context, "foot", "standing means walking")
	l._on_state(3, {"pose": {"frame": "System", "pos": [1e9, 0.0, 0.0], "rot": [0.0, 0.0, 0.0, 1.0]}, "speed": 10.0, "height": 0.0, "air_density": 0.0})
	l.game.now["person"]["stance"] = "Seated"
	l.pull()
	check(not l.state.heading_known, "no north in open space")
	check(not l.state.ship.has("height"), "no made-up height")
	l.free()


func test_events() -> void:
	var l := _link()
	var said := []
	var notes := []
	l.state.said.connect(func(x: Dictionary) -> void: said.append(x))
	l.state.notice.connect(func(t: String, _tone: String) -> void: notes.append(t))
	l.game.event.emit({"Spawn": {"id": 4, "item": null, "kind": {"Person": {"name": "Ari"}}, "pose": {}}})
	l.game.event.emit({"Event": {"Said": {"who": 4, "channel": "Nearby", "text": "Hello"}}})
	same(said[0]["who"], "Ari", "speaker name")
	l.game.event.emit({"type": "Paid", "amount": 1200, "balance": 9650})
	same(l.state.money, 9650, "balance comes from the server")
	for i in 5:
		l.game.event.emit({"type": "Paid", "amount": 1, "balance": 9651 + i})
	l.game.event.emit({"type": "Paid", "amount": -1, "balance": 9654})
	notes.clear()
	l._process(1.0)
	same(notes, ["1,205 credits paid to you", "1 credit taken"], "payments that come together are one notice")
	l._process(1.0)
	same(notes.size(), 2, "told once")
	l.game.event.emit({"Reply": {"seq": 1, "result": {"Err": "TooFar"}}})
	same(notes[-1], "You are too far away.", "refusal in words")
	l.game.event.emit({"type": "Speech", "who": "Moss", "text": "Mind the ramp."})
	same(said[-1]["who"], "Moss", "guide line")
	l.game.event.emit({"type": "Jobs", "offers": [], "active": [], "balance": 500})
	same(l.state.money, 500, "balance with the job list")
	l.game.event.emit({"SomethingNew": {}})
	l.free()


func test_ship_facts_stated_in_our_keys_win() -> void:
	var l := _link()
	l._on_spawned(3, {"kind": {"type": "Ship", "model": "tern"}})
	l._on_state(3, {"speed": 10.0, "ship": {"mode": "Work"}})
	l.game.now = {"connected": true, "context": "pilot", "id": 9, "ship": {"speed": 200.0, "hull": 0.8},
		"ship_visible": {"mode": "Air"}, "own_ship": {"fuel": 1.0, "fuel_max": 2.0}, "burn": {"to": "Oru", "state": "align"}}
	l.pull()
	same(l.state.ship["speed"], 200.0, "speed as stated")
	same(l.state.ship["mode"], "Air", "newest mode")
	same(l.state.ship["fuel"], 0.5, "fuel share")
	same(l.state.burn["to"], "Oru", "burn passes through")
	l.free()


func test_a_job_just_taken_shows_up() -> void:
	var l := _link()
	l.on_event({"type": "JobChanged", "job": 5, "stage": 0, "done": false})
	same(l.game.sent, [{"type": "ListJobs"}], "asks for the details of a job we do not know")
	var job := {"id": 5, "title": "Medicine for Vantry", "hint": "Take the lift from your flat."}
	l.game.now = {"connected": true, "context": "foot", "jobs": [job], "objective": {"title": "Medicine for Vantry", "steps": []}}
	l.pull()
	same(l.state.objective.get("hint"), "Take the lift from your flat.", "the hint reaches the HUD")
	l.on_event({"type": "JobChanged", "job": 5, "stage": 1, "done": false})
	same(l.game.sent.size(), 1, "a step of a known job needs no asking")
	l.on_event({"type": "JobChanged", "job": 5, "stage": 9, "done": true})
	same(l.game.sent.size(), 2, "a finished job opens new offers")
	l.free()


func test_a_new_player_is_told_to_find_work() -> void:
	var l := _link()
	l.game.now = {"connected": true, "context": "foot", "jobs": [], "objective": {}, "offers": [{"id": 1, "guide": true}]}
	l.pull()
	same(l.state.objective.get("title"), "Find work", "the first job waits")
	check("arrivals hall" in l.state.objective.get("hint", ""), "and the board is where a new player wakes")
	l.game.now["here"] = "oru"
	l.pull()
	same(l.state.objective, {}, "their flat is not on Oru")
	l.game.now = {"connected": true, "context": "foot", "jobs": [], "objective": {}, "offers": [{"id": 2, "guide": false}]}
	l.pull()
	same(l.state.objective, {}, "later on, no nagging")
	l.free()


func test_own_body() -> void:
	var l := _link()
	l.game.now = {"connected": true, "id": 9, "pose": {"frame": {"type": "Interior", "value": 3}}, "person": {"stance": "Stand", "helmet_on": true},
		"own_person": {"limbs": [0.9, 0.6, 1.0, 1.0, 0.2, 1.0], "air": 0.5, "outside": "Thin", "suit_leak": true, "temperature": 280.0}}
	l.pull()
	same([l.state.person["health"], l.state.person["limbs"]["left_leg"], l.state.person["outside"], l.state.person["air"]], [0.6, 0.2, "thin", 0.5], "health, limb, air")
	check(l.state.person["helmet"], "and what everyone sees is still there")
	l.free()


func test_leaving_and_landing_are_told_apart() -> void:
	var l := _link()
	var at := func(d: float, state := "cleared") -> Dictionary:
		l.game.now = {"connected": true, "context": "pilot", "landing": {"station": "Vantry", "pad": 0, "state": state, "distance": d}}
		l.pull()
		return l.state.landing
	same(at.call(4.0)["leaving"], true, "cleared on the pad is to leave")
	same(UiTripPanel.content(l.state)["rows"], [["text", "Cleared to leave", "good"]], "and says so")
	l.game.now["landing"].merge({"station": "Corrin Ring", "distance": 4.0, "side": -3.0, "state": "leaving", "opening": true}, true)
	l.pull()
	var rows: Array = UiTripPanel.content(l.state)["rows"]
	check("Wait for the door" in rows[0][1] and "3 m left of centre" in rows[1][1], "how to get out: %s" % [rows])
	l.on_event({"type": "Tower", "station": 5, "line": {"type": "Cleared", "pad": 0}})
	l.game.now["landing"].erase("opening")
	l.pull()
	same(UiTripPanel.content(l.state)["rows"][0][1], "The door is open", "the tower speaks once it is")
	l.on_event({"type": "Tower", "station": 7, "line": {"type": "Cleared", "pad": 0}})
	at.call(4.0)
	same(at.call(2000.0)["leaving"], true, "still leaving on the way out")
	same(at.call(3500.0), {}, "then it is over")
	l.game.now["landing"] = {"station": "Vantry", "pad": 0, "state": "leaving"}
	l.pull()
	same([l.state.landing["state"], l.state.landing["leaving"]], ["cleared", true], "or the game says so itself")
	l.on_event({"type": "Tower", "station": 7, "line": {"type": "Cleared", "pad": 0}})
	same([at.call(3500.0)["leaving"], l.state.landing["pad"]], [false, 1], "a new clearance from afar is to land, on the pad signed 1")
	same(at.call(10.0)["leaving"], false, "and stays so all the way down")
	l.free()


func test_the_course_and_trips_reach_the_map() -> void:
	var l := _link()
	l.game.now = {"connected": true, "context": "pilot", "burn": {"to": "Corrin Ring", "state": "align"}}
	l.pull()
	same(l.state.route, "corrin", "the plotted burn is the course")
	l.look_up_trips()
	same(l.state.places["oru"]["trip_min"], 3.6, "minutes to a place")
	check(str(l.state.places["sill"]["note"]) != "", "and why there is no way")
	same(l.state.places["sill"]["wick"]["cost"], 30.0, "a crossing may still go there")
	same([l.state.places["sill"]["weather"], l.state.places["sill"]["crew"]], ["No storms", ["Moss"]], "and the rest is known of it all the same")
	l.game.now = {"connected": true, "context": "pilot", "burn": {}, "wick": {"to": "Oru", "state": "align"}}
	l.pull()
	same(l.state.route, "oru", "a crossing is a course too")
	l.game.now = {"connected": true, "context": "pilot", "burn": {}}
	l.pull()
	same([l.state.route, l.state.wick], ["", {}], "a ship without the drive")
	var said := []
	l.state.notice.connect(func(t: String, _k: String) -> void: said.append(t))
	l.on_event({"type": "Wick", "ship": 7, "news": "Damped"})
	l.on_event({"type": "Damping", "on": 7, "far": 9000.0, "grip": 0.5})
	l.on_event({"type": "Damping", "on": null, "far": 0.0, "grip": 0.0})
	l.on_event({"type": "Wick", "ship": 7, "news": "Damped"})
	l.on_event({"type": "EmberRead", "ember": 9, "to": 2})
	same(said, ["Her Wick is out. She is not going anywhere", "This ember leads to Oru"], "what became of a ship we damped, and an ember read")
	l.free()


func test_attitude_signs() -> void:
	# On the equator at +X, up is +X, north is +Y, east is -Z.
	var level := Basis(Vector3(0, 0, -1), Vector3.RIGHT, Vector3(0, -1, 0))
	var pose := func(b: Basis) -> Dictionary:
		var q := b.get_rotation_quaternion()
		return {"frame": {"type": "Body", "value": 1}, "pos": [2e5, 0.0, 0.0], "rot": [q.x, q.y, q.z, q.w]}
	var up: Dictionary = UiGameLink.attitude(pose.call(level * Basis(Vector3.RIGHT, 0.2)))
	check(up["pitch"] > 10.0, "turning about +X lifts the nose: %s" % up)
	var left: Dictionary = UiGameLink.attitude(pose.call(level * Basis(Vector3.BACK, 0.2)))
	check(left["roll"] > 10.0, "turning about +Z rolls left, which is positive: %s" % left)
	var yaw: Dictionary = UiGameLink.attitude(pose.call(level * Basis(Vector3.UP, -PI / 2)))
	same(snappedf(yaw["heading"], 0.1), 90.0, "turning right from north faces east")


## The body stays put for a while when somebody looks round, and the compass named the way it faced.
func test_the_compass_goes_by_the_eyes() -> void:
	var l := _link()
	l.game.now = {"connected": true, "context": "foot", "pose": {"frame": {"type": "Body", "value": 7}, "pos": [0.0, 0.0, 0.0], "rot": [0.0, 0.0, 0.0, 1.0]},
		"person": {"look_yaw": PI / 3, "look_pitch": 0.0}}
	l.pull()
	same(snappedf(l.state.heading, 0.1), 120.0, "south, and the head turned left to the south-east")
	l.free()


func test_up_at_stations_and_settlements() -> void:
	var at := func(body: int) -> Dictionary:
		return {"frame": {"type": "Body", "value": body}, "pos": [40.0, 3.0, 12.0], "rot": [0.0, 0.0, 0.0, 1.0]}
	check(UiGameLink.attitude(at.call(5)) == null, "no horizon in a station's hangar")
	var v: Dictionary = UiGameLink.attitude(at.call(7))
	same([snappedf(v["pitch"], 0.1), snappedf(v["roll"], 0.1), snappedf(v["heading"], 0.1)], [0.0, 0.0, 180.0], "level at Vantry, nose south")
	var world := FileAccess.get_file_as_string("res://../data/world/system.ron")
	var sites := []
	for m in RegEx.create_from_string("id: (\\d+), name: \"[^\"]*\", kind: Site").search_all(world):
		sites.append(int(m.get_string(1)))
	same(UiGameLink.SITES, sites, "the same settlements as the world has")


func test_wrong_types_ignored() -> void:
	var s := UiState.new()
	s.take({"markers": "oops", "heading": 90, "unknown_key": 1})
	same(s.markers, [], "bad markers ignored")
	same(s.heading, 90.0, "int accepted for float")


func test_chat_is_trimmed() -> void:
	var l := _link()
	l.say("   ")
	l.say(" hi ")
	same(l.game.sent, [{"type": "Say", "channel": "Nearby", "text": "hi"}], "only real text is sent")
	l.free()


func test_a_job_says_what_a_mistake_costs() -> void:
	var was := tree.root.get_children()
	var s := UiJobsScreen.new()
	s.chosen = 11
	preload("res://ui/tests/scenes_wrist.gd")._screen(tree.root, s)
	await frames()
	var told: Array = s._offer(11)["warnings"]
	check(not told.is_empty(), "the demo job has a warning")
	var words := s._detail.find_children("*", "Label", true, false).map(func(l: Label) -> String: return l.text)
	for warning: String in told:
		check(warning in words, "shown before it is taken: " + warning)
	for c in tree.root.get_children():
		if c not in was:
			c.queue_free()


func test_a_lost_job_and_a_refused_course_say_why() -> void:
	var l := _link()
	var said := []
	l.state.notice.connect(func(t: String, _k: String) -> void: said.append(t))
	var held := func(ids: Array) -> void:
		l.game.now = {"connected": true, "context": "pilot", "jobs": ids.map(func(i: int) -> Dictionary: return {"id": i, "title": "Job %d" % i})}
		l.pull()
	held.call([5, 6, 7, 8])
	l.request({"type": "AbandonJob", "job": 6})
	l.on_event({"type": "JobLost", "job": 6, "why": "GivenUp"})
	l.on_event({"type": "JobChanged", "job": 7, "stage": 9, "done": true})
	l.on_event({"type": "JobLost", "job": 8, "why": "TimeUp"})
	l.on_event({"type": "Jobs", "offers": [], "active": []})
	same(said, ["Job finished", "Job 8 is over. The time ran out", "Job over without pay: Job 5"], "those that nobody gave up, and why where it is known")
	l._courses = {1: "set_course", 2: "set_crossing"}
	l._on_reply(1, "NotAllowed")
	l._on_reply(2, "NotAllowed")
	l._on_reply(3, "NotAllowed")
	same(said.slice(3), [UiWords.COURSE["set_course"]["NotAllowed"], "Not enough lampglass to get there", UiWords.REFUSALS["NotAllowed"]], "each in its own words")
	said.clear()
	l._why = {4: UiWords.BACK}
	l._on_reply(4, "Busy")
	l.on_event({"type": "Back", "value": {"type": "Wait", "seconds": 10}})
	l.on_event({"type": "Back", "value": "Stopped"})
	l.on_event({"type": "Back", "value": {"type": "Done", "fee": 0}})
	l.on_event({"type": "Back", "value": {"type": "Done", "fee": 150}})
	same(said, [UiWords.BACK["Busy"], "Stand still for 10 seconds and you will be brought back",
		"You moved or were disturbed, so you were not brought back", "You are back",
		"You were too far out, so you were fetched home. It cost 150 credits"], "being brought back")
	l.free()


func test_too_many_job_requests_is_not_someone_else() -> void:
	var l := _link()
	var said := []
	l.state.notice.connect(func(t: String, _k: String) -> void: said.append(t))
	for type in ["AcceptJob", "AbandonJob"]:
		l._why = {}
		l.request({"type": type, "offer": 1, "job": 1})
		same(l._why.values(), [UiWords.JOB_ASKS], type)
	l._on_reply(l._why.keys()[0], "Busy")
	same(said, [UiWords.JOB_ASKS["Busy"]], "the limit is named")
	same([UiWords.crates(1, "patch"), UiWords.crates(2, "patch"), UiWords.crates(2, "box"), UiWords.crates(3)], ["1 patch", "2 patches", "2 boxes", "3 crates"], "more than one")
	l.free()


func test_friends_coming_and_going() -> void:
	var l := _link()
	var said := []
	l.state.notice.connect(func(t: String, _k: String) -> void: said.append(t))
	l._on_connected(9)
	var both := [{"name": "Sam", "hangar": 0}, {"name": "Ari", "hangar": 1}]
	l.on_event({"type": "Here", "about": 9, "name": "Sam", "change": "Joined", "players": both.slice(0, 1)})
	same(said, [], "nobody needs to hear that they came themselves")
	same(l.state.player_name, "Sam", "but the slate knows which of those playing is them")
	l.on_event({"type": "Here", "about": 11, "name": "Ari", "change": "Joined", "players": both})
	same(UiWords.who_is_here(l.state.playing), "Playing now: Sam (hangar 1), Ari (hangar 2)", "the menu")
	same(l.state.player_name, "Sam", "and is not muddled by who comes next")
	l.on_event({"type": "Here", "about": 11, "name": "Ari", "change": "Lost", "players": [both[0]]})
	l.on_event({"type": "Here", "about": 11, "name": "Ari", "change": "Joined", "players": [both[0], {"name": "Ari", "hangar": null}]})
	l.on_event({"type": "Here", "about": 11, "name": "Ari", "change": "Left", "players": [both[0]]})
	same(said, ["Ari joined. Their ship is in hangar 2 at Corrin Ring", "Ari lost the connection", "Ari joined", "Ari left"], "in plain words")
	l.free()


func test_a_landing_fine_and_a_full_tank_say_so() -> void:
	var l := _link()
	var said := []
	l.state.notice.connect(func(t: String, _k: String) -> void: said.append(t))
	var rules := FileAccess.get_file_as_string(ProjectSettings.globalize_path("res://").path_join("../data/jobs/new_player.ron"))
	check(rules.contains("landing_fine: %d," % UiGameLink.LANDING_FINE), "the same fine as the server takes")
	l.state.context = "pilot"
	l.on_event({"type": "Paid", "amount": -250, "balance": 750})
	l.on_event({"type": "Paid", "amount": -30, "balance": 720})
	l._tell_sums(1.0) # payments that come together are told of together, a moment later
	check(said[0].contains("fine for landing without asking"), "the fine is named")
	same(said[1], "30 credits taken", "other costs as before")
	l.state.context = "foot"
	l.state.prompts = [{"action": "use", "text": "Fill the ship's tank, up to 200 credits"}]
	l._on_reply(9, "NoSpace")
	same(said[2], "The tank is full already", "at a pump")
	l.free()


func test_a_hold_full_of_damaged_crates_is_one_notice() -> void:
	var l := _link()
	var said := []
	l.state.notice.connect(func(t: String, k: String) -> void: said.append([t, k]))
	for i in 12:
		l.on_event({"type": "CrateDamaged", "id": i, "condition": 0.9})
		l.on_event({"type": "CrateDamaged", "id": i, "condition": 0.8 - i * 0.05})
	l._tell_of_crates(0.5)
	same(said, [], "still counting")
	l._tell_of_crates(0.6)
	l._tell_of_crates(2.0)
	same(said, [["12 crates are damaged, the worst has 25% left", "danger"]], "once for all of them")
	l.on_event({"type": "CrateDamaged", "id": 3, "condition": 0.8})
	l._tell_of_crates(1.0)
	same(said[-1], ["A crate is damaged, 80% left", "attention"], "one alone as before")


func test_refusals_in_the_words_of_the_asker() -> void:
	var l := _link()
	var told: Array = []
	l.state.notice.connect(func(text: String, _tone: String) -> void: told.append(text))
	l.request({"type": "Interact"}, {"NotAllowed": "Land first."})
	l._on_reply(1, "NotAllowed")
	l._on_reply(1, "NotAllowed")
	same(told, ["Land first.", UiWords.refusal("NotAllowed")], "for that request only")
	l.request({"type": "HailTower", "station": 7})
	l._on_reply(2, "NoSpace")
	same(told[2], UiWords.TOO_BIG["vantry"], "a ship too big for Vantry hears where to land")
	l.free()
