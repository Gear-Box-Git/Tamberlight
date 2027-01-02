extends SceneTree
## godot --headless --path client -s res://audio/tests/run.gd
## Flies a pretend trip and checks what can be heard. Quits with 1 on failure.

const Space := 0.0
const Air := 1.2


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
	var me := {"id": 1, "air_density": 0.0, "person": {"helmet_on": false}, "own_ship": {}, "pilot": {}}
	var in_ship := 10
	func local_state() -> Dictionary: return me
	func ship_of(_id: int) -> int: return in_ship
	func transform_of(id: int) -> Transform3D: return Transform3D(Basis(), Vector3(id, 0, 0))


var bad := 0
var checks := 0
var game: FakeGame
var d: AudioDirector


func ok(good: bool, what: String) -> void:
	checks += 1
	if not good:
		bad += 1
		printerr("FAIL ", what)


func _initialize() -> void:
	_run.call_deferred()


func state(density: float, speed: float, ship := {}, frame := 2, pos := [0, 0, 50000]) -> Dictionary:
	var s := {"mode": "Work", "throttle": 0.0, "lift": 0.0, "gear": 0.0, "panels": 0.0, "flaps": [0.0, 0.0], "skin_temp": 280.0}
	s.merge(ship, true)
	return {"ship": s, "air_density": density, "speed": speed, "height": 5000.0, "pose": {"frame": {"type": "Body", "value": frame}, "pos": pos}}


## Moves time on without waiting for it.
func run_for(seconds: float) -> void:
	for i in int(seconds * 30.0):
		d._process(1.0 / 30.0)


func level(ship: int, id: String) -> float:
	var layers: Dictionary = d.ships[ship]._layers
	return layers[id].level if layers.has(id) else 0.0


func loudest(ship: int, part: String) -> float:
	var most := 0.0
	for id: String in d.ships[ship]._layers:
		if part in id:
			most = maxf(most, level(ship, id))
	return most


func _run() -> void:
	var errors := Errors.new()
	OS.add_logger(errors)
	_bank()
	_mix()
	game = FakeGame.new()
	root.add_child(game)
	d = AudioDirector.new()
	root.add_child(d)
	d.set_process(false)
	d.listen_to(game)
	game.spawned.emit(10, {"kind": {"type": "Ship", "model": "tern"}})
	game.spawned.emit(11, {"kind": {"type": "Ship", "model": "tern"}})
	game.spawned.emit(12, {"kind": {"type": "Crate", "good": "tea"}})
	ok(d.ships.size() == 2, "only ships get ship sound")
	_flight()
	_changes()
	_radio()
	_places()
	_music()
	game.despawned.emit(11)
	ok(d.ships.size() == 1, "a ship that leaves stops sounding")
	game.disconnected.emit("")
	ok(d.ships.is_empty(), "leaving the game stops every ship")
	run_for(3)
	d.free()
	game.free()
	SoundBank._shared = null
	ok(errors.seen.is_empty(), "no errors: " + "\n".join(errors.seen))
	print("%d sound checks, %d failed" % [checks, bad])
	await Ears.let_go(self)
	_others()
	quit(1 if bad > 0 else 0)


## The automatic checks start only this file, so it runs the ones beside it.
func _others() -> void:
	for file: String in DirAccess.get_files_at("res://audio/tests"):
		if file.ends_with("_test.gd"):
			var said := []
			var code := OS.execute(OS.get_executable_path(), ["--headless", "--path", ProjectSettings.globalize_path("res://"), "-s", "res://audio/tests/" + file], said, true)
			print("\n".join(said))
			if code != 0:
				bad += 1


func _bank() -> void:
	var b := SoundBank.shared()
	ok(b.items.size() > 170, "all four lists load")
	for id: String in b.items:
		for f: String in b.items[id]["files"]:
			var s: AudioStream = b._load(f, b.items[id]["loop"])
			ok(s != null and s.get_length() > 0.03, "%s opens" % f)
			ok(s is AudioStreamOggVorbis and s.loop == b.items[id]["loop"], "%s loops only if it should" % f)
		if id.begins_with("music/"):
			ok(not b.items[id]["loop"], id + " plays once")
	var last: AudioStream = null
	for i in 40:
		var s := b.stream("step/deck_walk")
		ok(s != last, "never the same step twice running")
		last = s
	# Every sound id written in the code exists.
	var quoted := RegEx.create_from_string("\"((?:ship|air|alarm|bed|crate|door|foot|lift|music|radio|ui|use|vantry|hangar)/[a-z_]+)\"")
	for f in DirAccess.get_files_at("res://audio"):
		if f.ends_with(".gd"):
			for m in quoted.search_all(FileAccess.get_file_as_string("res://audio/" + f)):
				ok(b.has(m.get_string(1)), "%s names a real sound: %s" % [f, m.get_string(1)])
	for part: String in ["engine_idle", "engine_mid", "engine_full", "engine_start", "engine_stop", "engine_out_near", "engine_out_far", "lift_loop", "lift_out"]:
		ok(b.has("dray/" + part), "dray/" + part)


func _mix() -> void:
	ok(AudioMix.air_gain(0.0) == 0.0, "vacuum carries nothing")
	ok(is_equal_approx(AudioMix.air_gain(1.6), 1.0), "thick air carries everything")
	var before := -1.0
	for i in 200:
		var rho := 1.6 * pow(i / 199.0, 3)
		var g := AudioMix.air_gain(rho)
		ok(g >= before and g - maxf(before, 0.0) < 0.05, "outside level climbs smoothly with air density")
		before = g
		ok(AudioMix.roar(rho, 0.0) == 0.0, "no roar standing still")
		var e := AudioMix.engine_layers(i / 199.0)
		ok(is_equal_approx(e.length(), 1.0), "engine layers hold their loudness")
	ok(AudioMix.outside_gain(1.2, 0.0) == 0.0 and AudioMix.outside_gain(0.0, 1.2) == 0.0, "sound needs air at both ends")


func _flight() -> void:
	# Space, own ship at full burn, another ship at full burn beside it.
	game.state_changed.emit(10, state(Space, 4000, {"throttle": 1.0}))
	game.state_changed.emit(11, state(Space, 4000, {"throttle": 1.0, "lift": 1.0}))
	run_for(3)
	ok(level(10, "dray/engine_full") > 0.9, "you hear your own engines in space")
	ok(loudest(10, "air/") == 0.0, "no rush of air in space")
	ok(loudest(11, "") == 0.0, "another ship is silent in space")
	# The same two ships coming down: quiet, then whistle, then roar.
	var last := 0.0
	var whistled := false
	for i in 30:
		var rho := 1.2 * pow(i / 29.0, 3)
		game.state_changed.emit(10, state(rho, 400))
		run_for(1.5)
		var now := level(10, "air/roar")
		ok(now >= last - 0.001, "roar only grows on the way down")
		whistled = whistled or level(10, "air/whistle") > now
		last = now
	ok(whistled, "thin air whistles before it roars")
	ok(last > 0.9, "full roar in thick air")
	game.state_changed.emit(10, state(0.01, 2000, {"skin_temp": 1700.0}))
	run_for(4)
	ok(level(10, "air/entry") > 0.9, "re-entry rumbles")
	game.state_changed.emit(10, state(Space, 2000, {"skin_temp": 1700.0}))
	run_for(4)
	ok(level(10, "air/entry") == 0.0, "a hot hull is silent without air")
	game.state_changed.emit(10, state(Air, 0))
	game.state_changed.emit(11, state(Air, 100, {"throttle": 1.0}))
	run_for(3)
	ok(level(11, "dray/engine_out_near") > 0.9, "in air you hear other ships")
	ok(loudest(11, "engine_full") == 0.0, "but not from the inside")
	# On foot outside.
	game.in_ship = -1
	game.me["air_density"] = Air
	run_for(3)
	ok(loudest(10, "ship/") == 0.0, "leaving the ship leaves its cabin sounds")
	game.me["air_density"] = Space
	game.me["person"]["helmet_on"] = true
	run_for(4)
	ok(loudest(11, "") == 0.0, "standing in vacuum you hear no ship")
	ok(d._breath.level > 0.2, "only your own breath")
	ok(AudioServer.get_bus_volume_db(AudioServer.get_bus_index("World")) < -70.0, "the world is silent in vacuum")
	ok(AudioServer.get_bus_volume_db(AudioServer.get_bus_index("Foot")) > -10.0, "steps still reach you through your boots")
	game.in_ship = 10
	game.me["person"]["helmet_on"] = false
	run_for(3)
	ok(d._breath.level == 0.0, "no helmet, no breathing sound")


## Ids started by one step of time.
func heard(ship: Dictionary, height := 5000.0, own := {}) -> Array:
	for p: Node in d._flat:
		p.stop()
	var s := state(Air, 40, ship)
	s["height"] = height
	game.me["own_ship"] = own
	game.state_changed.emit(10, s)
	d._process(1.0 / 30.0)
	var out := []
	for p: Node in d._flat:
		if p.playing:
			out.append(p.stream.resource_path.trim_prefix("res://assets/audio/"))
	return out


func _changes() -> void:
	game.state_changed.emit(10, state(Air, 40))
	run_for(3)
	ok("dray/engine_start.ogg" in heard({"throttle": 0.5}), "engines light")
	ok(heard({"throttle": 0.5}).is_empty(), "and light once")
	ok("dray/engine_stop.ogg" in heard({}), "engines stop")
	ok("ship/burn_start.ogg" in heard({"mode": "Travel", "throttle": 0.5}), "a long burn shoves")
	heard({"gear": 0.0})
	heard({"gear": 0.5})
	run_for(0.1)
	ok(level(10, "ship/gear_loop") > 0.0, "gear motors run")
	ok("ship/gear_lock.ogg" in heard({"gear": 1.0}), "gear locks down")
	heard({"gear": 0.5})
	ok("ship/gear_up_lock.ogg" in heard({"gear": 0.0}), "gear locks up")
	run_for(1)
	var said: Array[String] = []
	var note := func(t: String) -> void: said.append(t)
	d.captioned.connect(note)
	d.play("alarm/gear")
	ok(said == ["Landing gear warning"], "alarms can be shown as text")
	d.captioned.disconnect(note)
	heard({})


func _radio() -> void:
	var b := SoundBank.shared()
	for station: int in [5, 7]:
		for line: Variant in [{"type": "Cleared", "pad": 0}, {"type": "Cleared", "pad": 14}, {"type": "Queue", "place": 1}, "TooFast", {"type": "Landed"}]:
			ok(b.has("voice/" + AudioDirector.tower_line(station, line)), "station %d says %s" % [station, line])
	game.event.emit({"type": "Tower", "station": 5, "line": "TooFast"})
	game.event.emit({"type": "Tower", "station": 5, "line": "Landed"})
	ok(d._speaker.playing and d._speech.size() == 5, "tower lines wait their turn")
	d._speech.clear()
	d._speaker.stop()
	# Nothing is recorded past pad 20 or for a place that far down the queue: the words are only shown.
	for station: int in [5, 7]:
		for line: Variant in [{"type": "Cleared", "pad": 20}, {"type": "Cleared", "pad": 25}, {"type": "Queue", "place": 13}]:
			game.event.emit({"type": "Tower", "station": station, "line": line})
	ok(d._speech.is_empty() and not d._speaker.playing, "hangars without a recorded line stay quiet: %s" % [d._speech])
	d._speaker.stop()


func _places() -> void:
	d.set_place("hangar")
	run_for(3)
	d.set_place("vantry_street")
	run_for(4)
	ok(d._beds["hangar"].level == 0.0 and d._beds["vantry_street"].level > 0.1, "place sounds cross over")
	d.set_place("")
	run_for(4)
	ok(d._beds["vantry_street"].level == 0.0, "and stop")
	for e: Dictionary in [{"type": "PointChanged", "target": 10, "point": "door_ramp", "open": 1.0}, {"type": "PointChanged", "target": 10, "point": "term_job", "open": 0.0},
			{"type": "Seated", "who": 1, "ship": 10, "seat": "seat_pilot"}, {"type": "CrateDamaged", "id": 12, "condition": 0.5}, {"type": "Paid", "amount": 5, "balance": 5},
			{"type": "Jobs", "offers": [], "active": [], "balance": 0}, {"type": "Guide", "line": "x"}]:
		game.event.emit(e)
	for surface: String in ["deck", "grate", "concrete", "tile", "dust", "stone", "wood", "unknown"]:
		for gait: String in ["walk", "run", "land"]:
			d.footstep(surface, gait, Vector3.ZERO)
	ok(d._placed.size() <= AudioDirector.ONE_SHOTS, "sounds at once are limited")
	var spot := PlacedSound.new()
	root.add_child(spot)
	spot._process(100.0)
	spot.queue_free()


func pose(frame: int, pos: Array) -> Dictionary:
	return state(0, 0, {}, frame, pos)["pose"]


func _music() -> void:
	var c := MusicCues.new()
	ok(c.moved(1, pose(5, [0, 0, 100])) == "", "no music in the hangar")
	ok(c.moved(200, pose(5, [0, 0, 5000])) == "music/corrin", "music on leaving the Ring")
	ok(c.moved(300, pose(0, [0, 0, 5000])) == "", "none on the long burn")
	c.moved(1, pose(7, [0, 0, 6500]))
	ok(c.moved(200, pose(7, [0, 0, 5000])) == "music/oru", "music as Vantry comes near")
	ok(c.cleared(7) == "", "not again when the tower answers")
	c.moved(200, {})
	ok(c.paid() == "music/oru_short", "a short ending when paid")
	c.moved(300, {})
	ok(c.cleared(5) == "music/corrin_short", "and on coming home")
	c.moved(1, pose(5, [0, 0, 100]))
	ok(c.moved(200, pose(5, [0, 0, 5000])) == "", "the same theme does not come back too soon")
	var n := 0
	for i in 200: # hopping back and forth must not turn it into a loop
		n += int(c.moved(5, pose(5, [0, 0, 100 if i % 2 else 5000])) != "")
	ok(n <= 1, "never becomes a loop")
