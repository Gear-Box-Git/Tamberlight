extends SceneTree
## godot --headless --path client -s res://audio/tests/stress_test.gd
## Far too much at once, leaving in the middle of it, and half an hour of play in a moment. Quits with 1 on failure.

const ME := 1
const HOME := 10
const TOWN := 102


class Errors:
	extends Logger
	var seen: Array[String] = []
	func _log_error(_f: String, file: String, line: int, code: String, why: String, _n: bool, _type: int, _t: Array[ScriptBacktrace]) -> void:
		seen.append("%s:%d %s %s" % [file, line, code, why])


class FakeGame:
	extends Node
	signal spawned(id: int, info: Dictionary)
	signal despawned(id: int)
	signal state_changed(id: int, state: Dictionary)
	signal event(e: Dictionary)
	signal disconnected(why: String)
	signal origin_moved
	var me := {}
	var in_ship := -1
	var at := {}
	var middle := [2, 0.0, 0.0, 0.0, 0.0]
	func true_place(_drawn: Vector3) -> Array: return middle
	func local_state() -> Dictionary: return me
	func ship_of(id: int) -> int: return in_ship if id == ME else -1
	func transform_of(id: int) -> Transform3D: return Transform3D(Basis(), at.get(id, Vector3.ZERO))


class Stage:
	extends Node3D
	var nodes: Dictionary[int, Node3D] = {}
	var ships: Dictionary[int, ShipModel] = {}
	var people: Dictionary[int, PersonRig] = {}
	var places: Dictionary[int, Place] = {}
	var seams := {}


class Main:
	extends Node3D
	var entities := Stage.new()


var bad := 0
var checks := 0
var game := FakeGame.new()
var main := Main.new()
var d := AudioDirector.new()
var eye := Camera3D.new()


func ok(good: bool, what: String) -> void:
	checks += 1
	if not good:
		bad += 1
		printerr("FAIL ", what)


func _initialize() -> void:
	_run.call_deferred()
	# A script error stops _run half way, so never wait for ever.
	create_timer(55.0).timeout.connect(func() -> void: quit(1))


## Moves time on without waiting for it.
func run_for(seconds: float, dt := 1.0 / 30.0) -> void:
	for i in ceili(seconds / dt):
		d._process(dt)


## Files of the sounds playing under a node.
func playing(under: Node = root) -> Array[String]:
	var out: Array[String] = []
	for kind: String in ["AudioStreamPlayer", "AudioStreamPlayer3D"]:
		for p: Node in under.find_children("*", kind, true, false):
			if p.playing:
				out.append(p.stream.resource_path.trim_prefix("res://assets/audio/"))
	return out


func count(sound: String) -> int:
	return playing().filter(func(f: String) -> bool: return f.begins_with(sound)).size()


func report(id: int, ship := {}, air := 1.2) -> void:
	var s := {"mode": "Work", "throttle": 0.0, "lift": 0.0, "gear": 1.0, "panels": 0.0, "flaps": [0.0, 0.0], "skin_temp": 280.0}
	s.merge(ship, true)
	game.state_changed.emit(id, {"ship": s, "air_density": air, "speed": 0.0, "height": 500.0, "vel": {"linear": [0, 0, 0], "angular": [0, 0, 0]},
		"pose": {"frame": {"type": "Body", "value": 7}, "pos": [0, 0, 0], "rot": [0, 0, 0, 1]}})


func join() -> void:
	game.me = {"id": ME, "air_density": 1.2, "person": {"helmet_on": false, "carrying": null}, "own_ship": {}, "pilot": {}}
	game.in_ship = -1
	for i in 60:
		var id := HOME + i
		# Eight close by, six at the edge of what is heard, the rest beyond the horizon.
		game.at[id] = Vector3(20 + 10 * i, 0, 0) if i < 8 else Vector3(0, 0, 3000 + i if i < 14 else 20000 + 500 * i)
		game.spawned.emit(id, {"kind": {"type": "Ship", "model": "tern"}})
		report(id, {"throttle": 1.0, "lift": 1.0})


func _run() -> void:
	var errors := Errors.new()
	OS.add_logger(errors)
	root.add_child(main)
	main.add_child(main.entities)
	main.add_child(game)
	main.add_child(eye)
	eye.make_current()
	var town := Place.new()
	town.place = "vantry"
	main.entities.add_child(town)
	town.position = Vector3(5000, 0, 0)
	main.entities.places[TOWN] = town
	main.add_child(d)
	d.set_process(false)
	d.listen_to(game)
	await _crowd_of_sounds()
	_moved_world()
	_ships()
	_make_way()
	_volumes()
	_leaving()
	_teleports()
	_half_an_hour()
	_hush()
	await create_timer(0.2, true).timeout
	main.free()
	SoundBank._shared = null
	Place.forget("vantry")
	ok(errors.seen.is_empty(), "no errors: " + "\n".join(errors.seen))
	print("OK %d checks" % checks if bad == 0 else "%d of %d checks failed" % [bad, checks])
	await Ears.let_go(self)
	quit(1 if bad > 0 else 0)


func _crowd_of_sounds() -> void:
	d.play("alarm/stall")
	d.play_at("step/deck_walk", Vector3(0, -1.5, 0), -3.0, 0.0, true)
	for i in 100:
		for id: String in ["step/stone_walk", "step/stone_run", "crate/set", "crate/bump", "door/shop", "combat/gun"]:
			d.play_at(id, Vector3(0, 0, -1.5))
			d.play(id)
	ok(count("alarm/stall") == 1, "no crowd takes the alarm's place")
	ok(count("step/deck_walk") == 1, "nor that of your own step")
	d.play("alarm/missile")
	d.play_at("step/tile_walk", Vector3(0, -1.5, 0), -3.0, 0.0, true)
	ok(count("alarm/missile") == 1 and count("step/tile_walk") == 1, "and new ones always get in")
	ok(d._flat.size() <= AudioDirector.ONE_SHOTS and d._placed.size() <= AudioDirector.ONE_SHOTS, "players are limited")
	ok(count("combat/gun") <= AudioDirector.ALIKE * 2, "one kind of sound cannot fill them")
	var near := playing(d)
	d.play_at("step/stone_walk", Vector3(0, 0, -70))
	d.play_at("step/stone_walk", Vector3(0, 0, -5000))
	ok(playing(d).size() == near.size(), "what is too far off to hear is not played")
	d.radio("tower_vantry_landed")
	for i in 200:
		d.play("combat/gun")
	# On a slow computer the click that opens the radio, a quarter of a second, is over by now. The words follow on the next frame.
	for i in 2:
		await process_frame
	ok(d._speaker.playing, "nothing takes the place of speech")


func _moved_world() -> void:
	var blast := func() -> Array: return d._placed.filter(func(p: Node) -> bool: return p.playing and d._saying[p] == "combat/blast")
	game.origin_moved.emit()
	d.play_at("combat/blast", Vector3(30, 0, 0))
	game.middle = [2, 1000.0, 0.0, 0.0, 0.0]
	game.origin_moved.emit()
	ok(blast.call().size() == 1 and blast.call()[0].position.is_equal_approx(Vector3(-970, 0, 0)), "a sound stays where it was when the drawn world moves")
	game.middle = [5, 0.0, 0.0, 0.0, 0.0]
	game.origin_moved.emit()
	ok(blast.call().is_empty(), "and stays behind in another frame")


func _ships() -> void:
	join()
	run_for(3)
	var loud := d.ships.keys().filter(func(id: int) -> bool: return not playing(d.ships[id]).is_empty())
	ok(loud.size() == AudioDirector.SHIPS, "the nearest ships are heard: %d" % loud.size())
	ok(loud.all(func(id: int) -> bool: return id < HOME + 8), "and no others")
	ok(d.ships[HOME + 40]._layers.is_empty(), "a far ship has made nothing at all")
	game.at[HOME] = Vector3(0, 0, 90000)
	game.origin_moved.emit()
	run_for(2)
	ok(playing(d.ships[HOME]).is_empty() and not playing(d.ships[HOME + AudioDirector.SHIPS]).is_empty(), "one goes out of earshot, and the next is heard")
	# Aboard, everything is changed while away.
	game.in_ship = HOME
	run_for(2)
	ok(playing(d.ships[HOME]).any(func(f: String) -> bool: return "engine_full" in f), "your own is heard however far the others")
	game.in_ship = -1
	run_for(2)
	ok(playing(d.ships[HOME]).is_empty(), "and not when you have left it")
	report(HOME, {"gear": 0.0, "panels": 1.0})
	for p in d._flat:
		p.stop()
	game.in_ship = HOME
	run_for(1)
	ok(count("ship/gear") == 0 and count("ship/panels") == 0, "what changed while you were away makes no sound on coming back")
	game.in_ship = -1
	for id: int in d.ships.keys():
		report(id, {"throttle": 1.0}, 0.0)
	run_for(3)
	ok(d.heard_ships.is_empty() and d._near.is_empty(), "without air no ship is attended to")


func _make_way() -> void:
	var duck: AudioEffectAmplify = AudioServer.get_bus_effect(AudioServer.get_bus_index("Around"), 0)
	d._speech.clear()
	d._speaker.stop()
	run_for(6)
	ok(duck.volume_db > -0.5, "nothing gives way without a reason")
	d.play("alarm/heat")
	run_for(0.4)
	ok(duck.volume_db < AudioDirector.MAKE_WAY + 1.0, "the rest gives way to an alarm")
	run_for(8)
	ok(duck.volume_db > -0.5, "and comes back")
	d.radio("fd_air")
	run_for(0.4)
	ok(duck.volume_db < AudioDirector.MAKE_WAY + 1.0, "and to speech")
	for bus: String in ["UI", "Speech"]:
		ok(AudioServer.get_bus_send(AudioServer.get_bus_index(bus)) != "Around", bus + " itself does not")


func _volumes() -> void:
	for bus: String in ["Master", "Effects", "Speech", "Music", "Voice"]:
		var i := AudioServer.get_bus_index(bus)
		for v: float in [0.0, 1.0, 0.3]:
			AudioServer.set_bus_volume_db(i, linear_to_db(maxf(v, 0.0001)))
			AudioServer.set_bus_mute(i, v <= 0.0)
			run_for(1)
			ok(is_equal_approx(AudioServer.get_bus_volume_db(i), linear_to_db(maxf(v, 0.0001))) and AudioServer.is_bus_mute(i) == (v <= 0.0), bus + " stays where the player set it")
		AudioServer.set_bus_volume_db(i, 0.0)
	AudioServer.output_device = "Default"
	d._make_buses()
	ok(AudioServer.bus_count == 1 + AudioDirector.BUSES.size() and AudioServer.get_bus_effect_count(0) == 1, "buses are made once")


func _leaving() -> void:
	game.in_ship = HOME
	report(HOME, {"throttle": 1.0, "lift": 1.0})
	d.set_place("vantry_street")
	d.play("alarm/stall")
	d.play_music("music/oru")
	d.radio("tower_vantry_landed")
	run_for(2)
	ok(playing().size() > 8 and count("music/oru") == 1, "a loud moment")
	game.me = {}
	game.in_ship = -1
	game.disconnected.emit("")
	clear_freed()
	ok(count("alarm") + count("voice") + count("radio") + count("dray") == 0, "leaving ends alarms, speech and engines at once")
	run_for(3)
	ok(playing().is_empty(), "and the rest soon after: %s" % [playing()])
	var before := nodes()
	for i in 5:
		join()
		run_for(1)
		game.me = {}
		game.disconnected.emit("")
		run_for(3)
	clear_freed()
	ok(nodes() <= before, "coming and going leaves nothing behind")


## A place, a ship, another place, before the last has faded.
func _teleports() -> void:
	join()
	for i in 40:
		var inside := i % 3 == 0
		game.in_ship = HOME if inside else -1
		game.at[ME] = Vector3(5000 + 63, 0.3, 0) if i % 2 else Vector3(0, 0, i * 500.0)
		game.at[HOME] = game.at[ME]
		eye.position = game.at[ME]
		if i % 5 == 0:
			game.origin_moved.emit()
		run_for(0.3)
	game.in_ship = -1
	game.at[ME] = Vector3(5063, 0.3, 0)
	eye.position = game.at[ME]
	run_for(5)
	var beds := playing(d).filter(func(f: String) -> bool: return f.begins_with("bed/"))
	ok(beds == ["bed/vantry_street.ogg"], "one background after many moves: %s" % [beds])
	game.at[ME] = Vector3(0, 0, 0)
	run_for(4)
	ok(count("bed/") == 0 and count("vantry/") == 0, "and none of the town once you are gone")


func _half_an_hour() -> void:
	var rng := RandomNumberGenerator.new()
	rng.seed = 7
	var ids := SoundBank.shared().items.keys().filter(func(id: String) -> bool: return not SoundBank.shared().items[id]["loop"] and not id.begins_with("voice/"))
	var most := 0
	var early := 0
	for i in 3600: # half a second each
		if i % 5 == 0:
			d.play(ids[rng.randi() % ids.size()])
		d.play_at(ids[rng.randi() % ids.size()], Vector3(rng.randf_range(-20, 20), 0, rng.randf_range(-20, 20)))
		if i % 40 == 0:
			var id := HOME + rng.randi() % 60
			game.despawned.emit(id)
			game.spawned.emit(id, {"kind": {"type": "Ship", "model": "tern"}})
			report(id, {"throttle": rng.randf()})
		if i % 100 == 0:
			game.at[ME] = Vector3(5063, 0.3, 0) if i % 200 else Vector3.ZERO
			game.in_ship = HOME if i % 300 == 0 else -1
		run_for(0.5, 0.25)
		if i % 300 == 299:
			clear_freed()
			most = maxi(most, nodes())
			if i < 600:
				early = most
	ok(most <= early + 60, "half an hour makes no more nodes than five minutes: %d, then %d" % [early, most])


func _hush() -> void:
	d.play("alarm/fuel")
	d.play_music("music/oru")
	d.radio("fd_air")
	run_for(1)
	ok(not playing().is_empty(), "something to stop")
	d.hush()
	ok(playing().is_empty() and paused, "closing the game stops every sound")


func nodes() -> int:
	return root.find_children("*", "", true, false).size()


## Nodes let go in this frame are gone after it, and none of this waits for frames.
func clear_freed() -> void:
	for n in root.find_children("*", "", true, false):
		if is_instance_valid(n) and n.is_queued_for_deletion():
			n.free()
