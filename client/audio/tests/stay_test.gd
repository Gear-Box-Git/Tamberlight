extends "res://audio/tests/place_test.gd"
## godot --headless --path client -s res://audio/tests/stay_test.gd
## Does the background last? Goes round every kind of place many times over, lets every loop run past its end,
## and puts sounds and the camera where nothing can be, which used to silence the game for good.

const OUTPOSTS: Array[String] = ["burrow", "stack_clinic", "ostrell_canyon_fort"]

var tap := AudioEffectCapture.new()


func _run() -> void:
	var main := Main.new()
	main.entities = stage
	root.add_child(main)
	main.add_child(stage)
	main.add_child(game)
	stage.people[1] = Node3D.new()
	stage.add_child(stage.people[1])
	add_place(HOME, "corrin_hangar", Vector3.ZERO)
	add_place(TOWN, "vantry", FAR)
	main.add_child(d)
	d.set_process(false)
	d.listen_to(game)
	_long_session()
	await _loops_go_on()
	await _outposts()
	await _nowhere()
	game.disconnected.emit("")
	main.free()
	SoundBank._shared = null
	print("OK %d checks" % checks if bad == 0 else "%d of %d checks failed" % [bad, checks])
	await Ears.let_go(self)
	quit(1 if bad > 0 else 0)


## The background here is `bed`, whole and on an open channel.
func sounding(bed: String, when: String) -> void:
	var layer: LoopLayer = d._beds.get(bed)
	var world := AudioServer.get_bus_index("World")
	ok(d._bed == bed and layer != null and layer.player.playing and layer.level > 0.95, "%s: the background is %s, not '%s'" % [when, bed, d._bed])
	ok(absf(AudioServer.get_bus_volume_db(world)) < 1.0 and (AudioServer.get_bus_effect(world, 0) as AudioEffectLowPassFilter).cutoff_hz > 15000.0, when + ": and nothing holds it back")


func _long_session() -> void:
	for lap in 25:
		var when := "lap %d" % lap
		for stop: Array in [[HOME, 27, 0, 20, "flat"], [HOME, -18, 0, 26, "hangar"], [TOWN, 0, 0, 10, "vantry_pad"], [TOWN, 60, 0.3, 0, "vantry_street"], [TOWN, 69, 0.3, 6, "clinic"]]:
			stand(stop[0], stop[1], stop[2], stop[3])
			run_for(2.5)
			sounding(stop[4], when)
			match lap % 4: # what comes between two places
				0: # out where there is no air, in a helmet
					game.me["person"]["helmet_on"] = true
					stand(HOME, 0, 0, -4000)
					run_for(1.0)
					ok(d._bed == "", when + ": nothing is heard in space")
					game.me["person"]["helmet_on"] = false
				1: # the connection is lost and comes back
					game.disconnected.emit("")
					run_for(1.0)
				2: # the server names the place anew
					var place: Place = stage.places[stop[0]]
					stage.places.erase(stop[0])
					run_for(0.5)
					stage.places[stop[0]] = place


## Started just before its end, each loop must still be there a while later.
func _loops_go_on() -> void:
	var all: Array[AudioStreamPlayer] = []
	for id: String in SoundBank.shared().items:
		if SoundBank.shared().items[id]["loop"]:
			var p := AudioStreamPlayer.new()
			p.stream = SoundBank.shared().stream(id)
			p.volume_db = -80.0
			root.add_child(p)
			p.play(p.stream.get_length() - 0.1)
			all.append(p)
	await create_timer(0.8).timeout
	ok(all.size() > 60, "there are loops to try: %d" % all.size())
	for p in all:
		ok(p.playing, p.stream.resource_path.get_file() + " goes on past its end")
		p.stop()
		p.queue_free()


## An outpost is named before it has been read from the disk. Whoever arrives early must still hear it later.
func _outposts() -> void:
	for i in OUTPOSTS.size():
		var p := Place.new()
		p.place = OUTPOSTS[i]
		p.slowly = true
		p.position = Vector3(20000 * (i + 1), 0, 0)
		var data: Dictionary = JSON.parse_string(FileAccess.get_file_as_string("res://assets/places/%s.json" % p.place))
		var inside: Array = data.probes.filter(func(b: Dictionary) -> bool: return b.interior)
		var built := [false]
		p.finished.connect(func() -> void: built[0] = true)
		stage.add_child(p)
		stage.places[200 + i] = p
		game.at[1] = p.position + Place._v(inside[0].at) - Vector3(0, 1.5, 0)
		run_for(0.5)
		var end := Time.get_ticks_msec() + 10000
		while not p.data.has("name") and Time.get_ticks_msec() < end:
			await process_frame
		run_for(3.0)
		ok(d._bed in ["flat", "hangar"] and d._beds[d._bed].level > 0.95, "%s is heard from inside: '%s'" % [p.place, d._bed])
		stage.places.erase(200 + i)
		while not built[0] and Time.get_ticks_msec() < end:
			await process_frame


## What comes out of the game in the next moments, in decibels. NAN once the mix has died.
func level() -> float:
	await create_timer(0.1).timeout
	tap.clear_buffer()
	await create_timer(0.3).timeout
	var sum := 0.0
	var heard := tap.get_buffer(tap.get_frames_available())
	for v in heard:
		sum += v.length_squared()
	return linear_to_db(sqrt(sum / maxf(heard.size(), 1.0)))


func _nowhere() -> void:
	AudioServer.add_bus_effect(0, tap)
	stand(HOME, 27, 0, 20)
	run_for(3.0)
	stage.people.clear() # they are no real people, and a camera would look at their feet
	var camera := Camera3D.new()
	stage.add_child(camera)
	camera.make_current()
	d.set_process(true)
	ok(await level() > -60.0, "the flat is heard")
	d.play_at("door/shop", Vector3(NAN, 0, 0))
	var vent := PlacedSound.new()
	vent.sound = "place/vent"
	stage.add_child(vent)
	await level()
	vent.position = Vector3(NAN, 0, 0)
	ok(await level() > -60.0, "and still is after a machine went nowhere")
	vent.free()
	camera.position = Vector3(INF, 0, 0)
	ok(await level() > -60.0, "and after the camera did")
	camera.position = Vector3.ZERO
	ok(await level() > -60.0, "and when it is back")
	# One that nobody guards.
	var stray := AudioStreamPlayer3D.new()
	stray.stream = SoundBank.shared().stream("place/vent")
	stray.bus = "World"
	stage.add_child(stray)
	stray.position = Vector3(NAN, 0, 0)
	stray.play()
	ok(is_nan(await level()), "a sound at no place at all kills the mix")
	stray.free()
	await create_timer(3.0).timeout
	ok(await level() > -60.0, "and it comes back to life")
	# A ship with everything off is silent, and that is no fault.
	d.set_process(false)
	var ship := ShipSound.new()
	ship.director = d
	d.add_child(ship)
	ship._layer("ship/reactor", 1.0, 0.8)
	ok(ship.is_humming(), "a ship with her power on hums")
	ship._layer("ship/reactor", 1.0, 0.0)
	ok(not ship.is_humming(), "one with everything off does not")
	ship.free()
	for i in AudioServer.get_bus_effect_count(0):
		if AudioServer.get_bus_effect(0, i) == tap:
			AudioServer.remove_bus_effect(0, i)
			break
