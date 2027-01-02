extends UiTest

const Scenes := preload("res://ui/tests/scenes_hud.gd")


## A HUD of a given size with demo data. Free the returned holder when done.
func _hud(scene: String, dims := Vector2(1440, 810)) -> Array:
	var box := SubViewport.new()
	box.size = Vector2i(dims)
	tree.root.add_child(box)
	var h: UiHud = (Scenes as GDScript).call(scene, box)
	return [box, h]


func _empty(context: String) -> Array:
	var made := _hud("hud_foot")
	var h: UiHud = made[1]
	var blank := UiState.new()
	for k in ["objective", "prompts", "markers", "person", "ship", "burn", "landing", "crew", "connected"]:
		h.state.set(k, blank.get(k))
	h.state.context = context
	return made


func test_nothing_overlaps_at_any_text_size_or_shape() -> void:
	for dims: Vector2 in [Vector2(1440, 810), Vector2(1890, 810), Vector2(1440, 1080)]:
		for text: float in [0.8, 1.0, 2.0]:
			UiSettings.shared().set_value("text_scale", text)
			for scene in ["hud_foot", "hud_air", "hud_space", "hud_busy", "hud_wick", "hud_shell", "hud_flame", "hud_damped", "hud_damper", "hud_tip", "hud_tip_ship"]:
				var made := _hud(scene, dims)
				await frames(4)
				var h: UiHud = made[1]
				var where := "%s %s text %s" % [scene, dims, text]
				var all := h.blocks()
				check(all.size() >= 5, where + " shows its blocks")
				check(h.tips.visible or not scene.begins_with("hud_tip") or text > 1.0, where + " shows its tip")
				for i in all.size():
					check(Rect2(Vector2.ZERO, dims).encloses(all[i]), "%s: %s leaves the screen" % [where, all[i]])
					for j in i:
						check(not all[i].grow(-1).intersects(all[j].grow(-1)), "%s: %s covers %s" % [where, all[i], all[j]])
				made[0].free()


func test_a_stick_is_one_word_and_not_four() -> void:
	var walk := ["foot_forward", "foot_left", "foot_back", "foot_right"]
	same(UiTips.four(walk, "keys"), "W A S D", "keys")
	same(UiTips.four(walk, "pad"), "the left stick", "controller")
	same(UiTips.four(walk, "stick"), "the stick", "flight stick")
	var slide := ["push_forward", "push_left", "push_back", "push_right"]
	same(UiTips.four(slide, "pad"), "LB and the left stick", "with a button held")
	same(UiTips.four(slide, "stick"), "Button 2 and the hat switch", "a hat")
	UiBindings.shared().bind("foot_forward", "pad", "pad:up")
	check("D-pad" in UiTips.four(walk, "pad"), "a player's own mix is spelled out: %s" % UiTips.four(walk, "pad"))


## Each set of status colours, as those it is for would see it. The matrices are Machado and others, 2009, severity 1.
func test_status_colours_stay_apart_for_those_they_are_for() -> void:
	var red := [Basis(Vector3(0.152286, 1.052583, -0.204868), Vector3(0.114503, 0.786281, 0.099216), Vector3(-0.003882, -0.048116, 1.051998)),
		Basis(Vector3(0.367322, 0.860646, -0.227968), Vector3(0.280085, 0.672501, 0.047413), Vector3(-0.011820, 0.042940, 0.968881))]
	var blue := [Basis(Vector3(1.255528, -0.076749, -0.178779), Vector3(-0.078411, 0.930809, 0.147602), Vector3(0.004733, 0.691367, 0.303900))]
	for pair: Array in [["red_green", red], ["blue_yellow", blue]]:
		for eye: Basis in pair[1]:
			var seen: Array = UiStyle.PALETTES[pair[0]].map(func(c: Color) -> Vector3:
				var l := c.srgb_to_linear()
				var r := Vector3(l.r, l.g, l.b)
				return _oklab(Vector3(eye.x.dot(r), eye.y.dot(r), eye.z.dot(r)).clamp(Vector3.ZERO, Vector3.ONE)))
			for i in 4:
				for j in i:
					check(seen[i].distance_to(seen[j]) > 0.11, "%s: colours %d and %d look alike, %.2f" % [pair[0], j, i, seen[i].distance_to(seen[j])])


static func _oklab(c: Vector3) -> Vector3:
	var l := pow(0.4122214708 * c.x + 0.5363325363 * c.y + 0.0514459929 * c.z, 1.0 / 3.0)
	var m := pow(0.2119034982 * c.x + 0.6806995451 * c.y + 0.1073969566 * c.z, 1.0 / 3.0)
	var s := pow(0.0883024619 * c.x + 0.2817188376 * c.y + 0.6299787005 * c.z, 1.0 / 3.0)
	return Vector3(0.2104542553 * l + 0.793617785 * m - 0.0040720468 * s, 1.9779984951 * l - 2.428592205 * m + 0.4505937099 * s, 0.0259040371 * l + 0.7827717662 * m - 0.808675766 * s)


func test_missing_facts_show_nothing() -> void:
	for context in ["foot", "pilot"]:
		var made := _empty(context)
		await frames(3)
		var h: UiHud = made[1]
		for part: Control in [h.objective, h.status, h.speed, h.height, h.space_speed, h.trip]:
			check(not part.visible, "%s hides %s" % [context, part.get_script().get_global_name()])
		same(UiWarnings.of(h.state), [], "%s has no warnings" % context)
		h.state.ship = {"mode": "Air"}
		h.state.landing = {"state": "cleared"}
		h.state.burn = {"to": "Oru"}
		h.state.markers = [{"name": "Somewhere"}]
		await frames(2)
		h.state.ship = {"mode": "Work"}
		await frames(2)
		made[0].free()


func test_menu_shows_nothing_and_quiet_keeps_speech() -> void:
	var made := _hud("hud_foot")
	var h: UiHud = made[1]
	h.quiet = true
	await frames()
	check(not h.status.is_visible_in_tree(), "bars hidden behind a menu")
	check(h.speech.is_visible_in_tree() and h.speech.lines().size() == 1, "speech still shows")
	h.state.context = "menu"
	await frames()
	check(not h.visible, "nothing on the title screen")
	made[0].free()


func test_air_and_space_readouts() -> void:
	var made := _hud("hud_air")
	var h: UiHud = made[1]
	await frames()
	same(h.speed.words(), "215 m/s", "speed in air")
	same(h.height.words(), "1,240 m above ground", "height")
	check(h.ladder.on, "ladder in air")
	check(not h.space_speed.visible, "no centre speed in air")
	h.state.ship["mode"] = "Work"
	await frames()
	check(not h.ladder.on and not h.speed.visible and h.space_speed.visible, "space set")
	made[0].free()


## The seats of a rover are open to the sky, so it is your own air that counts and not your ship's hull.
func test_a_driver_sees_their_own_air_and_the_battery() -> void:
	var made := _hud("hud_drive")
	var h: UiHud = made[1]
	await frames()
	check(h.space_speed.visible, "speed shows")
	for id: String in ["health", "air", "hull", "shield", "fuel"]:
		same(h.status._bars[id].visible, id in ["health", "air"], id)
	h.state.take({"person": h.state.person.merged({"air": 0.05, "outside": "none", "helmet": true}, true)})
	same(UiWarnings.of(h.state).map(func(w: Dictionary) -> String: return w["text"]), ["Air nearly gone, 5%"], "air warning")
	made[0].free()


func test_subtitle_settings() -> void:
	var speech := {"text": "Hi", "kind": "speech"}
	var sound := {"text": "Alarm", "kind": "sound"}
	check(UiSpeech.wanted(speech) and not UiSpeech.wanted(sound), "defaults")
	UiSettings.shared().set_value("subtitles", false)
	UiSettings.shared().set_value("sound_captions", true)
	check(not UiSpeech.wanted(speech) and UiSpeech.wanted(sound), "switched over")
	check(UiSpeech.wanted({"text": "Hi", "kind": "chat"}), "typed messages always show")
	check(UiSpeech.reading_time("word ".repeat(20)) > UiSpeech.reading_time("word"), "long lines stay longer")


func test_speech_text_is_plain_and_times_out() -> void:
	var s := UiState.new()
	var v := UiSpeech.make(s)
	tree.root.add_child(v)
	s.said.emit({"who": "Ari", "text": "[b]not bold[/b]", "kind": "speech"})
	same(v.lines()[0], "Ari  [b]not bold[/b]", "players cannot inject formatting")
	v.tick(20.0)
	same(v.get_child_count(), 0, "gone after reading time")
	for i in 9:
		s.said.emit({"who": "Ari", "text": "Line %d" % i, "kind": "speech"})
	same(v.get_child_count(), UiSpeech.MOST, "old lines make room")
	v.free()


func test_warnings_in_words() -> void:
	var s := UiState.new()
	s.context = "pilot"
	s.ship = {"mode": "Air", "stalling": true, "fuel": 0.1, "panels": 1.0}
	var got := UiWarnings.of(s).map(func(w: Dictionary) -> String: return w["text"])
	same(got, ["Stalling. Put the nose down", "Shut the heat panels", "Fuel low, 10%"], "worst first")
	s.ship = {"mode": "Air", "stalling": false, "stall_near": 0.9, "tiles_lost": 0.3}
	got = UiWarnings.of(s).map(func(w: Dictionary) -> String: return w["text"])
	same(got, ["Close to stalling", "Heat tiles missing, 30%. Go down slowly"], "before it is too late")
	var c := UiControls.new()
	for left in [[30.0, []], [7.2, ["Engines dead. Lift engines on in 8 s"]], [0.0, ["Lift engines on now"]]]:
		s.ship = {"mode": "Air", "burn_in": left[0]}
		same(UiWarnings.of(s).map(func(w: Dictionary) -> String: return w["text"]), left[1], "the emergency burn in %s" % left[0])
		same(UiFlightHints.of(s, c).map(func(p: Dictionary) -> String: return p["action"]), ["lift_engines"], "and its key")
	c.free()
	s.ship = {"mode": "Air", "gear": 0.0, "height": 120.0, "climb": -30.0}
	s.landing = {"state": "cleared"}
	got = UiWarnings.of(s).map(func(w: Dictionary) -> String: return w["text"])
	same(got, ["Pull up", "Gear is up"], "near the ground")
	s.landing_itself = true
	check(not "Pull up" in UiWarnings.of(s).map(func(w: Dictionary) -> String: return w["text"]), "the landing computer brakes late, and knows it")
	s.landing_itself = false
	s.context = "foot"
	s.person = {"outside": "none", "helmet": false, "air": 0.05}
	same(UiWarnings.of(s).size(), 2, "helmet and air")
	s.person = {"outside": "safe", "helmet": false, "air": 0.05}
	same(UiWarnings.of(s), [], "neither matters in good air")
	# In a seat the body is not drawn, and a pilot once bled to death without a word.
	for seat in ["pilot", "gunner"]:
		s.context = seat
		s.ship = {}
		s.fight = {"bleeding": 1}
		s.person = {"outside": "safe", "helmet": false, "air": 1.0, "health": 0.9}
		same(UiWarnings.of(s).map(func(w: Dictionary) -> String: return w["text"]), ["You are bleeding. Leave the seat and dress the wound"], "%s bleeds" % seat)
		s.fight = {}
		same(UiWarnings.of(s), [], "%s is well" % seat)
		s.person = {"outside": "none", "helmet": false, "air": 1.0, "health": 0.2}
		same(UiWarnings.of(s).map(func(w: Dictionary) -> String: return w["text"]),
			["No good air here. Leave the seat and put your helmet on", "Badly hurt. Find a medical bed"], "%s has no air" % seat)
		s.person = {"outside": "none", "helmet": true, "air": 1.0, "health": 0.9}
		same(UiWarnings.of(s), [], "%s wears a helmet" % seat)


func test_trip_panel() -> void:
	var s := UiState.new()
	UiDemo.fill(s, "space")
	var c := UiTripPanel.content(s)
	same(c["rows"][0], ["todo", "Line up, 3.2° off", "attention"], "line up")
	same(c["right"], "4:20", "burn length")
	s.ship["fuel"] = 0.05
	check("Not enough fuel" in UiTripPanel.content(s)["rows"][2][1], "fuel short")
	s.burn = {"to": "Oru", "state": "burning", "total_s": 200.0, "left_s": 50.0}
	same(UiTripPanel.content(s)["bar"], 0.75, "progress")
	same(UiTripPanel.side_words(-35.0), "35 m left of centre", "side")


func test_a_crossing_says_what_to_do() -> void:
	var s := UiState.new()
	UiDemo.fill(s, "space")
	s.burn = {}
	s.wick = UiDemo.wick()
	var rows := func() -> Array: return UiTripPanel.content(s)["rows"].map(func(r: Array) -> String: return r[1])
	same([UiTripPanel.content(s)["title"], UiTripPanel.content(s)["right"], UiTripPanel.content(s)["bar"]], ["Crossing to Oru", "1:00", null], "before")
	same(rows.call(), ["Line up, 14.0° off", "Lampglass for the crossing, 28 kg of 92 kg"], "what is left to do")
	s.wick = UiDemo.wick(0.5)
	same([UiTripPanel.content(s)["right"], UiTripPanel.content(s)["bar"]], ["30 s", 0.5], "half way")
	var c := UiControls.new()
	c.flight_mode = "Work"
	c.panels_open = true
	same(UiFlightHints.of(s, c).map(func(p: Dictionary) -> String: return p["action"]), ["flight_mode"], "the next key")
	for why: String in UiWords.WICK:
		s.wick = UiDemo.wick(0.5, why)
		same(rows.call()[0], UiWords.wick_trouble(s.wick), "%s comes first" % why)
		if why in ["too_heavy", "strayed"]:
			same(UiFlightHints.of(s, c).map(func(p: Dictionary) -> String: return p["action"]), ["wrist"], "%s says where to plot" % why)
		elif why != "too_fast": same(UiFlightHints.of(s, c), [], "and before any key")
	s.wick = UiDemo.wick(0.0, "too_fast")
	var next := func() -> String: return UiFlightHints.of(s, c)[0]["action"]
	same(next.call(), "flight_mode", "too fast, and travel mode does the braking")
	s.ship["mode"] = "Travel"
	c.flight_mode = "Travel"
	c.throttle = 0.0
	same(rows.call()[0], "Slowing down to light the Wick", "which it says")
	same(next.call(), "throttle_up", "then the engines")
	s.wick = {}
	s.burn = {"to": "Oru", "state": "align", "off_line": 90.0, "no_room": true}
	same([rows.call()[0], next.call()], ["No room to turn here, fly clear first", "push_forward"], "beside a station the ship will not turn itself")
	c.free()
	s.wick = {"dark_s": 7.2, "glass": 64.0}
	same(rows.call(), ["Engines back in 8 s"], "dark after it")


func test_a_burn_with_a_friend_says_who_and_when() -> void:
	var s := UiState.new()
	UiDemo.fill(s, "space")
	s.wick = {}
	s.combat = {}
	s.landing = {}
	s.burn = {}
	s.shell = {"with": [], "leads": false, "offers": [{"ship": 7, "name": "Ann", "to": "Vantry"}]}
	var rows := func() -> Array: return UiTripPanel.content(s)["rows"].map(func(r: Array) -> String: return r[1])
	same([UiTripPanel.content(s)["title"], rows.call()], ["Ann is leaving for Vantry", ["To fly along, choose it on the full map"]], "somebody to go along with")
	s.shell = {"with": ["Ann"], "leads": false, "offers": []}
	s.burn = {"to": "Oru", "state": "align", "off_line": 4.0, "waits": true}
	same(rows.call().slice(0, 2), ["Flying along with Ann", "Line up, 4.0° off"], "before")
	s.burn["state"] = "ready"
	same(rows.call(), ["Flying along with Ann", "Ready. You go when Ann goes"], "waiting")
	var c := UiControls.new()
	c.flight_mode = "Travel"
	c.panels_open = true
	c.throttle = 0.0
	same(UiFlightHints.of(s, c), [], "and no key that would do nothing")
	c.flight_mode = "Work"
	same(UiFlightHints.of(s, c)[0]["action"], "flight_mode", "but travel mode is needed")
	c.free()
	s.burn = {"to": "Oru", "state": "burning", "left_s": 60.0, "total_s": 240.0, "waits": true}
	same(rows.call(), ["Flying along with Ann"], "under way")
	s.shell = {"with": ["Bob", "Cat"], "leads": true, "offers": []}
	s.burn = {"to": "Oru", "state": "ready"}
	same(rows.call(), ["Flying with you: Bob, Cat", "Ready to burn"], "the one that leads")
	same(UiWords.shell(["Now", {}]), [], "nothing to read out")
	for why: String in UiWords.SHELL_END:
		check(UiWords.shell(["Left", {"who": null, "why": why}])[0].length() > 20, "%s has words" % why)
	same(UiWords.shell(["Left", {"who": "Bob", "why": "Fuel"}])[0], "Bob was left behind, short of fuel", "and a name")


func test_the_flame_says_how_it_goes() -> void:
	var s := UiState.new()
	UiDemo.fill(s, "space")
	s.burn = {}
	var texts := func() -> Array: return UiTripPanel.content(s)["rows"].map(func(r: Array) -> String: return r[1])
	for temper: String in UiWords.TEMPER:
		s.wick = UiDemo.flame(Vector2(0.1, 0.0), temper)
		check(UiWords.TEMPER[temper] in texts.call(), "%s says how it burns" % temper)
	check("Tending it saves 12% of the glass" in texts.call(), "and what it is worth: %s" % [texts.call()])
	s.wick["flame"]["in_hand"] = false
	check("Steer to tend it and save glass" in texts.call(), "left alone")
	s.wick = UiDemo.flame(Vector2(0.1, 0.0), "Kicks", 0.8)
	check("Steer to hold it in the ring" in texts.call(), "damped")
	s.wick = UiDemo.flame(Vector2(0.7, 0.0), "Kicks", 0.3)
	same(texts.call(), ["It is slipping, steer it back", "A damper is pulling at the flame", "Hold on the crossing 30%"], "and losing")
	var c := UiControls.new()
	c.device = "keys"
	same(UiFlightHints.of(s, c).map(func(p: Dictionary) -> String: return p["action"]), ["pitch_up", "pitch_down", "yaw_left", "yaw_right"], "the keys for it")
	c.device = "pad"
	c.flight_mode = "Travel"
	c.throttle = 1.0
	same(UiFlightHints.of(s, c), [], "a stick needs no telling")
	c.free()


func test_a_damper_says_how_to_use_it() -> void:
	var s := UiState.new()
	UiDemo.fill(s, "space")
	s.burn = {}
	s.combat = {}
	s.damper = UiDemo.damper(34.0)
	var c := UiControls.new()
	var rows := func() -> Array: return UiTripPanel.content(s)["rows"].map(func(r: Array) -> Array: return r.slice(0, 2))
	same(UiTripPanel.content(s)["title"], "A ship is lighting a Wick", "somebody near")
	same(rows.call(), [["done", "Within reach of your damper"], ["todo", "Nose on her, 34° off"]], "what is left to do")
	same(UiFlightHints.of(s, c), [], "no key until it would work")
	s.damper = UiDemo.damper(4.0)
	same(UiFlightHints.of(s, c)[0]["action"], "damper", "then the key")
	s.damper["prey"]["far"] = 31000.0
	same(rows.call()[0], ["todo", "Your damper reaches 24 km"], "too far")
	s.damper = UiDemo.damper(4.0, 0.4)
	same([UiTripPanel.content(s)["title"], UiTripPanel.content(s)["bar"]], ["Damping a ship", 0.4], "holding her")
	s.damper["holds"] = null
	s.damper["prey"] = null
	same(UiTripPanel.content(s)["title"], "Damper on", "and holding nobody")
	s.damper = {"on": false, "range": 24000.0}
	same(UiTripPanel.content(s), {}, "nothing to say")
	c.free()


func test_a_wreck_says_so() -> void:
	var c := UiControls.new()
	var s := UiState.new()
	var warned := func() -> Array: return UiWarnings.of(s).map(func(w: Dictionary) -> String: return w["text"])
	s.context = "pilot"
	s.here = "corrin"
	s.ship = {"hull": 0.8}
	same(warned.call(), [], "a scratch is no warning")
	s.ship = {"hull": 0.4}
	same(warned.call(), ["Hull badly damaged, 40%"], "low")
	s.ship = {"hull": 0.1}
	same(warned.call(), ["Hull nearly gone, 10%. Slow down"], "very low")
	s.ship = {"hull": 0.0}
	s.landing = {"station": "Corrin Ring", "state": "cleared", "distance": 34.0, "leaving": false}
	same(warned.call(), ["Ship wrecked. Engines dead"], "gone")
	same(UiTripPanel.content(s)["title"], "Ship wrecked", "not the landing panel")
	same(UiFlightHints.of(s, c), [{"action": "tower", "text": "Call for a tow"}], "and what to do")
	same(UiStatusBlock.ship_notes(s.ship)[1], ["Wrecked", "danger"], "by the hull bar too")
	same(UiStatusBlock.ship_notes(s.ship)[2], ["", ""], "no shield to speak of")
	s.ship = {"shield": 0.0, "shield_note": {"text": "Shield not charging: no power is set for it", "tone": "danger"}}
	same(UiStatusBlock.ship_notes(s.ship)[2], ["Shield not charging: no power is set for it", "danger"], "why the shield stays down")
	c.free()


func test_other_worlds_only_when_setting_off() -> void:
	var s := UiState.new()
	var oru := {"name": "Oru", "distance": 1.4e7}
	s.context = "pilot"
	s.here = "corrin"
	s.ship = {"mode": "Work"}
	check(not UiMarkers.wanted(oru, s), "not in the hangar")
	check(UiMarkers.wanted(oru.merged({"goal": true}), s), "but always where the job or the course goes")
	check(UiMarkers.wanted({"name": "Pad", "distance": 900.0}, s), "near things always")
	s.ship = {"mode": "Travel"}
	check(UiMarkers.wanted(oru, s), "in travel mode")
	s.ship = {"mode": "Work"}
	s.burn = {"to": "Oru"}
	check(UiMarkers.wanted(oru, s), "with a course set")


func test_the_next_step_after_a_long_burn() -> void:
	var s := UiState.new()
	var c := UiControls.new()
	s.take({"context": "pilot", "here": "oru", "destination": {"body": 7, "name": "Vantry", "at": "oru"}, "prompts": [{"action": "tower", "text": "Call the tower"}]})
	c.panels_open = true
	c.flight_mode = "Travel"
	var said := func() -> Array: return UiFlightHints.of(s, c).map(func(h: Dictionary) -> String: return h["text"])
	same(said.call(), ["Call the tower for a pad", "Shut the heat panels", "Air mode"], "above the moon")
	s.here = "corrin"
	same(said.call(), [], "not elsewhere")
	s.take({"here": "oru", "destination": {}, "job_to": {"body": 7, "name": "Vantry", "at": "oru"}})
	same(said.call().size(), 3, "a job is enough")
	s.landing = {"state": "asked"}
	same(said.call(), [], "the tower has been called")
	c.free()


func test_the_trip_panel_says_when_the_job_is_elsewhere() -> void:
	var s := UiState.new()
	s.take({"context": "pilot", "burn": {"to": "Hale", "state": "ready"}, "job_to": {"body": 7, "name": "Vantry", "at": "oru"}})
	var rows := func() -> Array: return UiTripPanel.content(s)["rows"].map(func(r: Array) -> String: return r[1])
	same(rows.call(), ["Your job goes to Vantry", "Ready to burn"], "before the burn")
	s.burn = {"to": "Vantry", "state": "ready"}
	same(rows.call(), ["Ready to burn"], "the right way")


func test_horizon_directions() -> void:
	var l := UiLadder.make()
	l.size = Vector2(1440, 810)
	l.pitch = 5.0
	check(l.rung(0, 0).y > 405.0, "nose up puts the horizon below the middle")
	l.pitch = 0.0
	l.roll = 20.0
	check(l.rung(0, 100).y > l.rung(0, -100).y, "rolling left drops the right end of the horizon")
	l.path = Vector2(3, -4)
	check(l.path_point().x > 720.0 and l.path_point().y > 405.0, "path right and down")
	l.free()


func test_markers() -> void:
	var made := _hud("hud_foot")
	var h: UiHud = made[1]
	await frames(3)
	var m := h.markers
	same(m.place({"name": "No place"}), {}, "unknown place is not drawn")
	check(m.place({"bearing": h.state.heading + 10.0})["at"].x > 720.0, "10 degrees right is right")
	var behind := m.place({"bearing": h.state.heading + 170.0})
	check(not behind["seen"] and m.ring.grow(1).has_point(behind["at"]), "behind sits on the edge")
	check(behind["way"].x > 0.0, "and points the short way round")
	var cam := Camera3D.new()
	made[0].add_child(cam)
	cam.current = true
	await frames(3)
	var ahead := m.place({"position": Vector3(1, 0, -10)})
	check(ahead["seen"] and ahead["at"].x > 720.0, "ahead and right: %s" % ahead)
	var back := m.place({"position": Vector3(5, 0, 10)})
	check(not back["seen"] and back["way"].x > 0.0, "behind and right points right: %s" % back)
	same(h.compass.offset_of(h.state.heading - 10.0), -82.5, "compass offset")
	m.way = PackedVector3Array([Vector3(0, -5, 10), Vector3(0, -5, -20), Vector3(0, -8, -60), Vector3(0, -10, -90)])
	var line := m.stretches()
	same(line.size(), 4, "the line down is drawn only in front of the eye")
	check(line[0].y > line[3].y and line[3].y > h.size.y / 2.0, "from near to far, below the middle: %s" % line)
	made[0].free()


func test_the_line_down_is_for_who_is_landing() -> void:
	var s := UiState.new()
	s.context = "pilot"
	s.ship = {"mode": "Air"}
	s.landing = {"state": "cleared", "way": [Vector3.ZERO, Vector3.ONE], "verdict": "steep"}
	var says := func() -> Array: return UiWarnings.of(s).map(func(w: Dictionary) -> String: return w["text"])
	same([UiMarkers.way_down(s).size(), says.call()], [2, ["Coming in too steep. Raise the nose"]], "on the way in")
	s.landing.merge({"height": 3000.0, "side": 2500.0, "off_line": 2172.0})
	var facts: Dictionary = UiTripPanel.content(s)
	same([facts["side"], facts["rows"].map(func(r: Array) -> String: return r[1])], [null, ["Cleared to land", "2.2 km above the line down", "3,000 m above the pad"]], "the panel leads to the line")
	same([UiTripPanel.line_words(-40.0), UiTripPanel.line_words(-450.0)], ["On the line down", "450 m below the line down"], "near it and under it")
	s.landing["verdict"] = "shallow"
	same(says.call(), ["Coming in too shallow. Lower the nose"], "the other way")
	s.landing_itself = true
	same([UiMarkers.way_down(s).size(), says.call()], [2, []], "the computer needs no telling")
	s.landing_itself = false
	s.landing["leaving"] = true
	same([UiMarkers.way_down(s).size(), says.call()], [0, []], "nor does somebody leaving")


func test_hints_follow_state() -> void:
	same(UiHintList.words({"text": "Pick up", "off": "too heavy"}), "Pick up: too heavy", "says why not")
	same(UiHintList.words({"text": "Scan", "hold": true}), "Scan (hold)", "hold")
	var made := _hud("hud_foot")
	var h: UiHud = made[1]
	await frames()
	check(h.markers.dot, "dot when something can be used")
	h.state.prompts = [{"action": "use", "text": "Pick up", "off": "too heavy"}, {"action": "bogus", "text": "?"}]
	await frames()
	check(not h.markers.dot, "no dot when it cannot")
	same(h.hints.find_children("*", "HBoxContainer", true, false).size(), 1, "unknown actions left out")
	made[0].free()


func test_flying_shows_the_next_key() -> void:
	var c := UiControls.new()
	var s := UiState.new()
	var next := func() -> Array: return UiFlightHints.of(s, c).map(func(p: Dictionary) -> String: return p["action"])
	s.context = "pilot"
	same(next.call(), [], "nothing to do, nothing said")
	s.landing = {"state": "cleared", "leaving": true, "distance": 4.0}
	same(next.call(), ["lift_engines"], "first the lift engines")
	c.lift_engines = true
	same(next.call(), ["push_up", "push_forward"], "then up and out")
	s.landing["distance"] = 90.0
	same(next.call(), ["gear"], "then the gear")
	s.landing = {}
	s.burn = {"to": "Oru", "state": "align"}
	s.ship = {"panels": 0.0}
	same(next.call(), ["panels", "flight_mode"], "getting ready to burn")
	c.panels_open = true
	c.flight_mode = "Travel"
	same(next.call(), ["throttle_up"], "and going")
	s.burn = {}
	c.gear_down = false
	s.landing = {"state": "cleared", "leaving": false, "distance": 9000.0}
	same(next.call(), ["panels", "flight_mode", "gear"], "coming down")
	c.flight_mode = "Air"
	same(next.call(), ["panels", "autoland", "gear"], "the ship can land itself once in air mode")
	c.autoland = true
	same(next.call(), ["autoland", "panels", "gear"], "and says so while it does")
	s.ship["gear_lost"] = true
	same(next.call(), ["autoland", "panels"], "no asking for legs that are gone")
	s.landing = {"state": "open"}
	same(next.call(), ["autoland"], "landing on open ground")
	c.autoland = false
	same(next.call(), ["autoland"], "over a moon with no pad")
	same(UiFlightHints.of(s, c)[0]["text"], "Land on open ground", "anywhere")
	s.landing["base"] = "Dust & Tea"
	same(UiFlightHints.of(s, c)[0]["text"], "Land at Dust & Tea", "or at a base of your own")
	s.landing.erase("base")
	s.ship["climb"] = 40.0
	same(next.call(), [], "not on the way up")
	for id in ["lift_engines", "push_up", "push_forward", "gear", "panels", "flight_mode", "throttle_up", "autoland"]:
		check(UiActions.ALL.has(id), "%s is a real action" % id)
	c.free()


func test_dampeners_show_in_ship_and_suit() -> void:
	var s := UiState.new()
	var line := func() -> Array: return UiFlightHints.dampeners(s).map(func(p: Dictionary) -> String: return p["text"])
	s.context = "foot"
	same(line.call(), [], "nothing while walking")
	s.person = {"stance": "Float"}
	same(line.call(), ["Inertial dampeners on"], "floating")
	s.context = "pilot"
	s.dampeners = false
	same(line.call(), ["Inertial dampeners off"], "flying")
	check(UiWarnings.of(s).any(func(w: Dictionary) -> bool: return w["text"] == "Inertial dampeners off"), "and a reminder while they are off")


func test_chat() -> void:
	var made := _hud("hud_foot")
	var h: UiHud = made[1]
	var said := []
	var game := FakeGame.new()
	h.link.game = game
	h.chat_open.connect(func(on: bool) -> void: said.append(on))
	h.chat.open()
	check(h.controls.blocked, "keys go to the box")
	h.chat.edit.text_submitted.emit("On my way")
	same(game.sent, [{"type": "Say", "channel": "Nearby", "text": "On my way"}], "sent")
	check(not h.chat.visible and not h.controls.blocked, "closed after sending")
	h.chat.open()
	var esc := InputEventAction.new()
	esc.action = "ui_cancel"
	esc.pressed = true
	h.chat.edit.gui_input.emit(esc)
	check(not h.chat.visible, "Esc closes")
	same(h.chat_closed_frame, Engine.get_process_frames(), "and says so, so the menu stays shut")
	same(said, [true, false, true, false], "signals")
	same(game.sent.size(), 1, "Esc sends nothing")
	h.link.game = null
	made[0].free()


func test_party_and_voice() -> void:
	var s := UiState.new()
	UiDemo.fill(s)
	s.talking = ["Stranger"]
	s.mic_live = true
	same(UiPartyList.rows(s).map(func(r: Array) -> String: return r[0]), ["You", "Ari", "Stranger", "Juno"], "talkers first, offline and self left out")
	same(UiPartyList.rows(s, false).size(), 3, "only talkers behind a menu")


func test_hurt_parts_are_named() -> void:
	same(UiStatusBlock.person_notes({"limbs": {"left_leg": 0.2}})[0], ["Left leg badly hurt", "danger"], "one")
	same(UiStatusBlock.person_notes({"limbs": {"left_leg": 0.8, "chest": 0.7}})[0][0], "Chest and left leg hurt", "two")
	same(UiStatusBlock.person_notes({}), [["", ""], ["", ""], ["", ""]], "none")


func test_a_hurt_ship_part_says_what_is_wrong() -> void:
	same(UiStatusBlock.ship_notes({"parts": [{"name": "Left flap", "state": 0.55, "note": "Stiff"}]})[0][0], "Left flap 55%, stiff", "what the ship says")
	same(UiStatusBlock.ship_notes({"parts": [{"name": "Reactor", "state": 0.2, "note": ""}]})[0][0], "Reactor 20%, failing", "or how far gone")


func test_a_needed_key_that_is_not_set_says_where_to_set_it_once() -> void:
	var made := _hud("hud_foot")
	var h: UiHud = made[1]
	for id in ["use", "lamp"]:
		UiBindings.shared().bind(id, "keys", "")
	h.state.prompts = [{"action": "use", "text": "Open the door"}, {"action": "lamp", "text": "Suit lamp"}]
	await frames(2)
	var shown := h.hints.get_children().filter(func(c: Node) -> bool: return c is UiKeyHint).map(func(k: UiKeyHint) -> String: return k.shown())
	same(shown, ["Not set Open the door (set it in Settings)", "Not set Suit lamp"], "said once")
	UiBindings.shared().bind("use", "keys", "key:F")
	await frames(2)
	same((h.hints.get_child(h.hints.get_child_count() - 1) as UiKeyHint).shown(), "Not set Suit lamp (set it in Settings)", "and it moves on when one is set")
	UiBindings.shared().reset("keys")
	made[0].free()


func test_numbers_and_times_say_what_they_are() -> void:
	var gun := {"model": "Pike Single", "rounds": 212, "hot": false}
	same(CombatHud.gun_words(gun), "Pike Single  212 rounds", "rounds")
	gun.merge({"rounds": 1, "hot": true}, true)
	same(CombatHud.gun_words(gun), "Pike Single  1 round  too hot", "one, and hot")
	gun["rounds"] = 0
	same(CombatHud.gun_words(gun), "Pike Single  empty", "none")
	same([FightWords.minutes(33.0), FightWords.minutes(260.0)], ["33 s", "4:20"], "as the trip panel writes them")


func test_a_landing_asked_for_has_a_heading() -> void:
	var s := UiState.new()
	s.context = "pilot"
	s.landing = {"state": "asked"}
	same(UiTripPanel.content(s)["title"], "Landing", "no blank band")


class FakeGame:
	extends RefCounted
	var sent: Array = []
	func request(a: Dictionary) -> void: sent.append(a)


func test_every_ship_fault_has_a_warning() -> void:
	var s := UiState.new()
	s.context = "pilot"
	for f: Array in [["too_hot", "Hull too hot"], ["too_fast_for_gear", "Too fast for the landing gear"], ["sinking_fast", "Coming down too fast"],
			["gear_lost", "Landing gear torn off"], ["panels_lost", "Heat panels torn off"], ["flap_jammed", "A flap is jammed"]]:
		s.ship = {f[0]: true, "gear": 0.0, "panels": 0.0}
		same(UiWarnings.of(s).map(func(w: Dictionary) -> bool: return w["text"].begins_with(f[1])), [true], f[0])


func test_a_burn_that_leaves_too_little_fuel_warns() -> void:
	var s := UiState.new()
	s.context = "pilot"
	s.ship = {"fuel": 0.4}
	s.burn = {"to": "Oru", "state": "ready", "fuel": 0.2, "fuel_after": 0.2, "enough_to_land": false}
	var rows: Array = UiTripPanel.content(s)["rows"]
	same(rows[-1], ["todo", "Only 20% left on arrival, too little to land. Fill the tank first", "danger"], "before it is lit")
	s.burn["enough_to_land"] = true
	same(UiTripPanel.content(s)["rows"].size(), 1, "and only then")
	s.burn["round"] = "Oru"
	same(UiTripPanel.content(s)["rows"][0][1], "First round Oru, then on by itself", "a course in two burns")
	s.burn = {}
	s.wick = UiDemo.wick()
	var before: int = UiTripPanel.content(s)["rows"].size()
	s.wick.merge({"fuel_after": 0.1, "enough_to_land": false})
	rows = UiTripPanel.content(s)["rows"]
	same([rows.size(), rows.any(func(r: Array) -> bool: return r[1].begins_with("Only 10% left on arrival"))], [before + 1, true], "a crossing too")


func test_the_ladder_stays_round_the_nose() -> void:
	var l := UiLadder.make()
	l.size = Vector2(1600, 900)
	var mid := Vector2(800, 450)
	check(l.seen(Vector2(900, 300)).is_equal_approx(Vector2(900, 300)), "nothing moves looking ahead")
	l.turn = Basis(Vector3.UP, 0.2).inverse() # the view turned to the left
	check(l.seen(mid).x > 900.0 and absf(l.seen(mid).y - 450.0) < 0.1, "the nose is to the right: %s" % l.seen(mid))
	l.turn = Basis(Vector3.UP, PI)
	check(not Rect2(Vector2.ZERO, l.size).has_point(l.seen(mid)), "gone looking back")
	l.free()


func test_the_clock_of_a_mission_runs_without_lighting_it_up() -> void:
	var o := UiObjective.make()
	tree.root.add_child(o)
	o.size.x = 300
	var s := UiState.new()
	s.connected = true
	s.context = "foot"
	s.objective = {"title": "Tea for the Ring", "steps": [{"text": "Load 6 crates", "done": false}], "time": "1:15 left"}
	o.show_state(s)
	check(o._time.visible and o._time.text == "1:15 left", "the time left shows")
	var head := o._head
	s.objective = s.objective.merged({"time": "1:14 left"}, true)
	o.show_state(s)
	same([o._time.text, o._head == head, o._flash], ["1:14 left", true, 0.0], "a second later nothing else is new")
	s.objective = {"title": "Tea for the Ring", "steps": [{"text": "Leave Vantry", "done": false}]}
	o.show_state(s)
	check(not o._time.visible and o._flash > 0.0, "the next step lights up, and a job without a clock shows none")
	o.free()
