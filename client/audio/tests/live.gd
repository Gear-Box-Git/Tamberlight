extends SceneTree
## Sounds that only the real game can bring about, on a real server: ore broken out of the rock, the crate that
## comes of it, wind, a ship on the move, and a whole Wick crossing. Prints what was heard and when. Under two minutes.
##
##   XDG_DATA_HOME=$(mktemp -d) godot --headless --path client -s res://audio/tests/live.gd

## A second in the mix that nobody would call sound, decibels. The ship at rest is about -33.
const SILENCE := -55.0
const NOT_DURING_WICK := ["alarm/", "music/", "radio/", "ship/rcs", "engine_", "knock/", "weather/", "ship/creak", "use/"]

var ok := true
var game: Node ## the autoload. Naming it Game here would need the name before Godot knows it.
var boot: Node
var director: AudioDirector
var ears: Ears
var seam: SeamRock
var log: Array[String] = []
var began := Time.get_ticks_msec()


func _initialize() -> void:
	_run.call_deferred()


func _run() -> void:
	if DirAccess.dir_exists_absolute("user://test"):
		print("FAIL  Set XDG_DATA_HOME to an empty folder first. This one belongs to a real player.")
		quit(1)
		return
	RenderingServer.render_loop_enabled = false
	Engine.max_fps = 60
	game = root.get_node("Game")
	boot = load("res://boot/boot.tscn").instantiate()
	root.add_child(boot)
	game.play_test("Tester", true)
	await _until(func() -> bool: return boot.ui.state.connected and boot.ui.state.testing, 30.0)
	director = AudioDirector.current
	ears = Ears.new()
	root.add_child(ears)
	director.played.connect(func(id: String, _at: Variant) -> void:
		log.append(id)
		if not id.begins_with("step/"):
			print("      %5.1f  %s" % [_now(), id]))
	await _wait(1.0)
	await _ore()
	await _crate()
	await _wind()
	await _flying()
	await _wick()
	game.leave()
	await _wait(1.0)
	ears.free()
	seam = null
	director = null
	boot.queue_free()
	await _wait(0.5)
	print("LIVE SOUND OK, %.0f s" % _now() if ok else "LIVE SOUND FAILED")
	await Ears.let_go(self)
	quit(0 if ok else 1)


## Test, warm and crack a seam at Vantry.
func _ore() -> void:
	await _ask([["ship", "pad/7/1"], ["foot", "vantry/seam_1"]], 3.0)
	say(not "seam/crack" in log, "seams that were there already are silent")
	for rock: SeamRock in boot.entities.seams.values():
		if seam == null or _away(rock) < _away(seam):
			seam = rock
	_face(seam.global_position)
	await _wait(0.3)
	_face(seam.global_position)
	log.clear()
	await _head("Drill")
	say("tool/out" in log, "the tool comes out")
	_trigger(true)
	await _until(func() -> bool: return seam.state["tested"] != null, 6.0)
	_trigger(false)
	await _head("")
	say("tool/away" in log, "and goes away")
	await _head("Cutter")
	_trigger(true)
	await _wait(1.0)
	say(_plays("tool/cutter"), "the cutter runs")
	await _until(func() -> bool: return seam.state["heat"] > 0.72, 12.0)
	_trigger(false)
	await _wait(0.8)
	say(not _plays("tool/cutter"), "and stops")
	await _head("Drill")
	_trigger(true)
	await _wait(0.8)
	say(_plays("tool/drill"), "the drill runs")
	await _until(func() -> bool: return "seam/crack" in log, 8.0)
	_trigger(false)
	say(log.count("seam/crack") == 1, "the rock cracks once")
	await _head("")


## The crate that came out of the rock.
func _crate() -> void:
	log.clear()
	await _until(func() -> bool: return not boot.entities.crates.is_empty(), 3.0)
	if boot.entities.crates.is_empty():
		say(false, "the rock left a crate")
		return
	var crate: int = boot.entities.crates.keys()[0]
	await _wait(1.0)
	game.request({"type": "PickUp", "item": crate})
	await _wait(1.0)
	say(log.count("crate/lift") == 1, "picked up")
	boot.ui.controls.yaw += PI # there is no room on the rock
	await _wait(0.5)
	game.request({"type": "Place", "pose": Hands._in_front(game.local_state()["pose"], game.local_state()["person"].get("look_yaw", 0.0)), "strap": false})
	await _wait(1.0)
	say(log.count("crate/set") == 1 and log.count("crate/lift") == 1, "and put down, once: %d" % log.count("crate/set"))


func _wind() -> void:
	await _ask([["foot", "wild/dune_sea"]], 6.0)
	var weather: WeatherSound = director.parts.filter(func(p: SoundPart) -> bool: return p is WeatherSound)[0]
	ears.open()
	await _wait(2.0)
	var level := _level(2.0)
	say(_plays("weather/wind") and _plays("bed/oru_wind"), "wind on the dunes")
	say(level < (-28.0 if weather.wind < 5.0 else -15.0), "%.1f m/s of it sounds at %.0f dB" % [weather.wind, level])


## A step or a door aboard a moving ship stays where it was made.
func _flying() -> void:
	await _ask([["mend"], ["ship", "flight/vantry"]], 2.0)
	game.request({"type": "LeaveSeat"})
	await _wait(0.6)
	log.clear()
	var ship: int = game.ship_of(game.local_state()["id"])
	var spot := Vector3(0.0, 1.5, -15.0)
	director.play_at("crate/set", game.transform_of(ship) * spot)
	await _wait(0.15)
	for p: AudioStreamPlayer3D in director._placed:
		if p.playing and "crate/set" in p.stream.resource_path:
			var gone: float = p.global_position.distance_to(boot.entities.nodes[ship].to_global(spot))
			say(gone < 5.0, "a sound aboard keeps up at %.0f m/s: %.1f m off" % [director.ships[ship].speed, gone])
			return
	say(false, "a sound aboard is heard")


## A minute of lights going out, silence, and the first pump.
func _wick() -> void:
	await _ask([["mend"], ["ship", "flight/far"]], 2.0)
	game.set_crossing("oru")
	boot.ui.controls.flight_mode = "Travel"
	boot.ui.controls.panels_open = true
	boot.ui.controls.throttle = 1.0
	await _until(func() -> bool: return _drive("warmed") > 0.1, 15.0)
	log.clear()
	await _until(func() -> bool: return _drive("warmed") > 0.95, 65.0)
	say(log.count("wick/down") == 3, "three systems stop, one at a time")
	say(_plays("wick/glass") and _plays("foot/breath_calm") and not _plays("wick/warm") and not _plays("ship/reactor"), "glass and breath are left: %s" % [_loops()])
	ears.open()
	await _wait(1.0)
	var glass := _level(1.0)
	await _until(func() -> bool: return _drive("dark_s") > 0.0, 5.0)
	await _wait(0.2)
	ears.open()
	await _wait(1.0)
	var none := _level(1.0)
	say(none < SILENCE and glass > none and glass < -30.0, "%.0f dB before the crossing, %.0f after" % [glass, none])
	var spoilt := log.filter(func(id: String) -> bool: return NOT_DURING_WICK.any(func(s: String) -> bool: return s in id))
	say(spoilt.is_empty(), "nothing else spoke: %s" % [spoilt])
	await _until(func() -> bool: return _drive("dark_s") <= 0.0, 10.0)
	say(log.count("wick/arrive") == 1 and _plays("ship/reactor") and _plays("ship/cabin_air") and _plays("ship/cooler"), "the first pump, then all of them")


func _drive(what: String) -> float:
	return game.local_state().get("wick", {}).get(what, 0.0)


## The mix over the last seconds, in decibels under full scale.
func _level(seconds: float) -> float:
	var from := maxi(ears._pcm.size() - int(seconds * AudioServer.get_mix_rate()), 0)
	var sum := 0.0
	for i in range(from, ears._pcm.size()):
		sum += ears._pcm[i].length_squared() * 0.5
	return linear_to_db(sqrt(sum / maxi(ears._pcm.size() - from, 1)) + 1e-6)


func _loops() -> Array:
	return Ears.playing(root).map(func(s: String) -> String: return s.get_slice(" ", 0).get_basename())


func _plays(id: String) -> bool:
	return _loops().any(func(s: String) -> bool: return s.begins_with(id))


func _away(rock: Node3D) -> float:
	return rock.global_position.distance_to(boot.camera.global_position)


func _face(at: Vector3) -> void:
	var up: Vector3 = game.transform_of(game.local_state()["id"]).basis.y
	var to: Vector3 = at - boot.camera.global_position
	boot.ui.controls.yaw += (-boot.camera.global_basis.z).slide(up).signed_angle_to(to.slide(up), up)
	boot.ui.controls.pitch = asin(to.normalized().dot(up))


## Goes through the heads of the tool as the button does.
func _head(wanted: String) -> void:
	for i in 3:
		if boot.tools.head != wanted:
			var key := InputEventKey.new()
			key.physical_keycode = KEY_T
			for down: bool in [true, false]:
				key = key.duplicate()
				key.pressed = down
				Input.parse_input_event(key)
				await _wait(0.12)
	await _wait(0.8)


func _trigger(down: bool) -> void:
	var button := InputEventMouseButton.new()
	button.button_index = MOUSE_BUTTON_LEFT
	button.pressed = down
	Input.parse_input_event(button)


func _ask(asks: Array, wait: float) -> void:
	for a: Array in asks:
		game.request(TryList.ask(a))
	await _wait(wait)


func _now() -> float:
	return (Time.get_ticks_msec() - began) / 1000.0


func _until(done: Callable, seconds: float) -> void:
	var end := Time.get_ticks_msec() + seconds * 1000.0
	while not done.call() and Time.get_ticks_msec() < end:
		await process_frame


func _wait(seconds: float) -> void:
	await create_timer(seconds).timeout


func say(good: bool, what: String) -> void:
	print("ok    " if good else "FAIL  ", what)
	ok = ok and good
