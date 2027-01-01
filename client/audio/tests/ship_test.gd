extends SceneTree
## godot --headless --path client -s res://audio/tests/ship_test.gd
## Pretend reports from the server, and what they must and must not sound like. Quits with 1 on failure.

const STEP := 1.0 / 15.0
const MORE := "res://assets/audio/more.json"
const PORT := {"type": "Body", "value": 5}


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
	var me := {}
	var in_ship := 10
	func local_state() -> Dictionary: return me
	func ship_of(id: int) -> int: return in_ship if id == 1 else 10
	func transform_of(id: int) -> Transform3D: return Transform3D(Basis(), Vector3(id - 10, 0, 0))


class Stage:
	extends Node
	var nodes: Dictionary[int, Node3D] = {}
	var ships: Dictionary[int, ShipModel] = {}
	var people: Dictionary[int, PersonRig] = {}
	var crates: Dictionary[int, CargoCrate] = {}
	var places: Dictionary[int, Place] = {}


class Ui:
	extends Node
	var state := UiState.new()


class Boot:
	extends Node3D
	var entities := Stage.new()
	var ui := Ui.new()
	var world := World.new()


var bad := 0
var checks := 0
var game := FakeGame.new()
var boot := Boot.new()
var d := AudioDirector.new()
var played: Array[String] = []
var vel := Vector3.ZERO
var pos := Vector3(0, 74, -63)
var ship := {}


func ok(good: bool, what: String) -> void:
	checks += 1
	if not good:
		bad += 1
		printerr("FAIL ", what)


func _initialize() -> void:
	_run.call_deferred()


func _run() -> void:
	var errors := Errors.new()
	OS.add_logger(errors)
	var more: Variant = JSON.parse_string(FileAccess.get_file_as_string(MORE))
	if more is Dictionary: # until the bank lists it itself
		for id: String in more:
			SoundBank.shared().items[id] = more[id]
	root.add_child(game)
	root.add_child(boot)
	for n: Node in [boot.entities, boot.ui, d]:
		boot.add_child(n)
	var eye := Camera3D.new()
	boot.add_child(eye)
	eye.make_current()
	d.set_process(false)
	d.listen_to(game)
	if not d.parts.any(func(p: Node) -> bool: return p is WickSound):
		var w := WickSound.new()
		w.director = d
		d.add_child(w)
		d.parts.append(w)
	game.spawned.emit(10, {"kind": {"type": "Ship", "model": "tern"}})
	_pilot()
	_walls()
	_flying()
	_landing()
	_ships_meet()
	_thrusters()
	_levers()
	await _warnings()
	_cargo()
	_weather()
	_wick()
	_others()
	game.disconnected.emit("")
	d._process(0.1)
	boot.world.free()
	boot.free()
	game.free()
	SoundBank._shared = null
	ok(errors.seen.is_empty(), "no errors: " + "\n".join(errors.seen))
	print("OK %d checks" % checks if bad == 0 else "%d of %d checks failed" % [bad, checks])
	await Ears.let_go(self)
	quit(1 if bad > 0 else 0)


func _pilot() -> void:
	ship = {"mode": "Work", "throttle": 0.0, "lift": 0.0, "gear": 1.0, "panels": 0.0, "flaps": [0.0, 0.0], "skin_temp": 290.0}
	game.me = {"id": 1, "context": "pilot", "air_density": 0.0, "person": {"helmet_on": false}, "own_ship": {"heat": 0.0}, "ship": {"g": 5.0},
		"pilot": {"translate": [0, 0, 0], "rotate": [0, 0, 0], "throttle": 0.0, "mode": "Work", "gear_down": true, "panels_open": false,
			"lift_engines": false, "assists": {"hold_velocity": true, "autoland": false}}}
	report(0.5)


## The ship goes on for a while at this speed. Returns what was heard.
func report(seconds := STEP, frame: Variant = PORT, spin := Vector3.ZERO, more := {}) -> Array[String]:
	played.clear()
	for i in maxi(roundi(seconds / STEP), 1):
		pos += vel * STEP
		var state := {"ship": ship.duplicate(true), "pose": {"frame": frame, "pos": [pos.x, pos.y, pos.z], "rot": [0.0, 0.0, 0.0, 1.0]},
			"vel": {"linear": [vel.x, vel.y, vel.z], "angular": [spin.x, spin.y, spin.z]}, "speed": vel.length(), "air_density": 0.0}
		state.merge(more, true)
		game.state_changed.emit(10, state)
		pass_time(STEP)
	return played.duplicate()


## Time without news. Adds to `played`.
func pass_time(seconds: float) -> void:
	for i in maxi(roundi(seconds * 30.0), 1):
		var before: Array[Node] = []
		for p: Node in d._flat + d._placed:
			p.stop()
		d._process(1.0 / 30.0)
		for p: Node in d._flat + d._placed:
			if p.playing:
				played.append(p.stream.resource_path.trim_prefix("res://assets/audio/").get_basename().get_basename())


func loop(part: Script, id: String) -> float:
	for p: Node in d.parts:
		if p.get_script() == part:
			return p._loops[id].level if p._loops.has(id) else 0.0
	return 0.0


## Speeds up evenly to `to`, as engines do.
func speed_up(to: Vector3, rate: float) -> Array[String]:
	var all: Array[String] = []
	while vel.distance_to(to) > 0.001:
		vel = vel.move_toward(to, rate * STEP)
		all.append_array(report())
	return all


func knocks(all: Array[String]) -> Array[String]:
	return all.filter(func(s: String) -> bool: return s.begins_with("knock/") or s in ["ship/touchdown", "ship/clank"])


func _walls() -> void:
	ship["lift"] = 0.65
	speed_up(Vector3(0, 1.5, 0), 3.0)
	report(1.0)
	ok(knocks(speed_up(Vector3(-9, 0, 0), 9.4)).is_empty(), "no knock on the way to the wall")
	vel = Vector3(0.9, 0, 0)
	var hit := report()
	ok("knock/hull" in hit and "knock/hard" in hit, "a wall at 9 m/s is a hard knock: %s" % [hit])
	ok(knocks(report(1.0)).is_empty(), "one knock for one wall")
	speed_up(Vector3(-1, 0, 0), 9.4)
	vel = Vector3(0.1, 0, 0)
	hit = report()
	ok("knock/hull" in hit and not "knock/hard" in hit, "a slow bump is a soft knock")
	report(1.0)
	# Pushed forward at a wall while sliding along it, slowing.
	vel = Vector3(6, 0, 0)
	report(0.5)
	ok(loop(ShipKnocks, "knock/scrape") == 0.0, "sliding free is silent")
	game.me["pilot"]["translate"] = [0.0, 0.0, -1.0]
	report(0.6)
	ok(loop(ShipKnocks, "knock/scrape") > 0.3, "sliding along a wall it is pushed at scrapes")
	game.me["pilot"]["translate"] = [0.0, 0.0, 0.0]
	report(1.0)
	ok(loop(ShipKnocks, "knock/scrape") == 0.0, "and stops when let go")


## Far from any port, going round the sun at 30 km/s.
func _ships_meet() -> void:
	const SUN := {"type": "System"}
	var speed := Vector3(0, 0, -30000)
	game.spawned.emit(20, {"kind": {"type": "Ship", "model": "pick"}})
	var tell := func(ours: Vector3, theirs: Vector3, apart: float) -> Array[String]:
		played.clear()
		for one: Array in [[10, ours, 0.0], [20, theirs, apart]]:
			var v: Vector3 = one[1] + speed
			game.state_changed.emit(one[0], {"ship": ship.duplicate(true), "pose": {"frame": SUN, "pos": [2.0e11 + one[2], 0.0, 0.0], "rot": [0.0, 0.0, 0.0, 1.0]},
				"vel": {"linear": [v.x, v.y, v.z], "angular": [0.0, 0.0, 0.0]}, "speed": v.length(), "air_density": 0.0})
		pass_time(STEP)
		return knocks(played)
	ship["lift"] = 0.0
	for i in 20:
		tell.call(Vector3(3, 0, 0), Vector3.ZERO, 20.0)
	ok(tell.call(Vector3(3, 0, 0), Vector3.ZERO, 18.0).is_empty(), "coming up to another ship is silent")
	var hit: Array = tell.call(Vector3(1.0, 0, 0), Vector3(1.3, 0, 0), 18.0)
	ok("knock/hull" in hit, "running into another ship is heard: %s" % [hit])
	ok(tell.call(Vector3(1.0, 0, 0), Vector3(1.3, 0, 0), 18.1).is_empty(), "once")
	for i in 20:
		tell.call(Vector3(3, 0, 0), Vector3.ZERO, 900.0)
	ok(tell.call(Vector3(1.0, 0, 0), Vector3(1.3, 0, 0), 900.0).is_empty(), "far apart nothing touched")
	for i in 20:
		tell.call(Vector3(0, 0, 0), Vector3.ZERO, 18.0)
	ok(tell.call(Vector3(-2.0, 0, 0), Vector3.ZERO, 18.0).is_empty(), "backing off is no knock")
	game.despawned.emit(20)
	report(1.0)


func _flying() -> void:
	var all: Array[String] = []
	all.append_array(speed_up(Vector3(0, 0, -60), 27.0))
	all.append_array(speed_up(Vector3(12, 5, -60), 10.0))
	# The dampeners take speed away in shares, faster at first.
	for i in 60:
		vel *= 0.87
		all.append_array(report())
	ok(knocks(all).is_empty(), "engines, thrusters and dampeners never knock: %s" % [knocks(all)])
	# New frame of reference: another speed at once.
	vel = Vector3(3000, 0, 0)
	all = report(1.0, "System")
	vel = Vector3.ZERO
	all.append_array(report(0.5, {"type": "Body", "value": 2}, Vector3.ZERO, {"height": 90000.0}))
	pos = Vector3(0, 900000, 0)
	vel = Vector3(-4000, 0, 0)
	all.append_array(report(0.2, {"type": "Body", "value": 2}, Vector3.ZERO, {"height": 90000.0}))
	vel = Vector3(200, 0, 0) # the end of a burn, far from anything
	all.append_array(report(0.2, {"type": "Body", "value": 2}, Vector3.ZERO, {"height": 90000.0}))
	ok(knocks(all).is_empty(), "no knock from frames, burns or crossings: %s" % [knocks(all)])
	pos = Vector3(0, 74, -63)
	vel = Vector3.ZERO
	report(0.5)
	# The autopilot holds speed with short pushes: from a real landing at Vantry.
	all.clear()
	for i in 60:
		ship["throttle"] = 0.17 if i % 4 == 0 else 0.09 if i % 4 == 1 else 0.0
		all.append_array(report())
	ship["throttle"] = 0.09
	all.append_array(report(1.0))
	ship["throttle"] = 0.0
	all.append_array(report(2.0))
	ok(not all.any(func(s: String) -> bool: return "engine_st" in s), "short pushes are no engine start: %s" % [all])
	ship["throttle"] = 0.2
	all = report(1.0)
	ship["throttle"] = 0.0
	all.append_array(report(1.0))
	ok(all.count("dray/engine_start") == 1 and all.count("dray/engine_stop") == 1, "a held push is one start and one stop: %s" % [all])


## Speeds down onto the pad as written down from the real game.
func _landing() -> void:
	for sink: float in [1.25, 0.9, 0.5]:
		ship["lift"] = 0.65
		game.me["ship"]["g"] = 1.0
		speed_up(Vector3(0, 1.5, 0), 3.0)
		report(1.0)
		var all := speed_up(Vector3(0, -sink, 0), 3.0)
		all.append_array(report(1.5))
		ok(knocks(all).is_empty(), "coming down is silent")
		all.clear()
		for part: Array in [[0.71, 0.62], [0.23, 0.45], [0.05, 0.28], [0.05, 0.11], [0.13, 0.0], [0.15, 0.0], [0.12, 0.0], [0.07, 0.0], [0.0, 0.0]]:
			vel = Vector3(0, -sink * part[0], 0)
			ship["lift"] = part[1]
			game.me["ship"]["g"] = 1.0 + sink * 0.7 * part[0]
			all.append_array(report())
		game.me["ship"]["g"] = 1.0
		all.append_array(report(1.0))
		ok(knocks(all) == ["ship/touchdown"], "legs meet the pad once at %.1f m/s: %s" % [sink, all])
	ok(knocks(report(5.0)).is_empty(), "standing is silent")
	# Out through the hangar door, sinking, where its weight goes before the lift engines ease off.
	ship["lift"] = 0.65
	speed_up(Vector3(0, 1.5, 0), 3.0)
	report(1.0)
	speed_up(Vector3(0, -0.9, -5), 5.0)
	var all: Array[String] = []
	for part: Array in [[-0.5, 0.64, 0.9], [0.05, 0.47, 0.8], [0.42, 0.31, 0.6], [0.59, 0.14, 0.4], [0.58, 0.0, 0.3]]:
		vel.y = part[0]
		ship["lift"] = part[1]
		game.me["ship"]["g"] = part[2]
		all.append_array(report())
	ok(knocks(all).is_empty(), "leaving the hangar's weight behind is no landing: %s" % [all])
	game.me["ship"]["g"] = 5.0
	vel = Vector3.ZERO


func _thrusters() -> void:
	ship["lift"] = 0.0
	pos = Vector3(0, 0, 9000)
	report(1.0, "System")
	var all := report(STEP, "System", Vector3(0, 0.2, 0))
	ok("ship/rcs" in all, "starting to turn is a thump of the thrusters")
	all = report(2.0, "System", Vector3(0, 0.2, 0))
	ok(not "ship/rcs" in all, "going on turning is not")
	ok("ship/rcs" in report(STEP, "System"), "stopping is")
	game.me["ship"]["g"] = 0.0
	vel.y -= 0.6
	ok(not "ship/rcs" in report(STEP, "System"), "falling is not")
	vel = Vector3.ZERO
	report(1.0, "System")


func _levers() -> void:
	var pilot: Dictionary = game.me["pilot"]
	var clicks := func(all: Array[String]) -> int: return all.count("use/switch") + all.count("use/lever")
	for change: Array in [["mode", "Travel"], ["gear_down", false], ["panels_open", true], ["lift_engines", true], ["throttle", 1.0], ["throttle", 0.0]]:
		pilot[change[0]] = change[1]
		ok(clicks.call(report(0.5)) == 1, "one click for %s" % change[0])
	pilot["throttle"] = 1.0
	report(0.5)
	game.me["wick"] = {"dark_s": 8.0}
	pilot["throttle"] = 0.0
	ok(clicks.call(report(0.5)) == 0, "a crossing cuts the throttle without a click")
	game.me.erase("wick")
	pilot["throttle"] = 0.5
	ok(clicks.call(report(0.5)) == 0, "none in the middle of the throttle")
	game.me["context"] = "foot"
	report(0.5)
	pilot["mode"] = "Air"
	pilot["gear_down"] = true
	game.me["context"] = "pilot"
	ok(clicks.call(report(1.0)) == 0, "taking the seat is not a change")


## Everything the HUD can warn a pilot of, and the tone that goes with it.
func _warnings() -> void:
	var s: UiState = boot.ui.state
	s.connected = true
	s.context = "pilot"
	var calm := {"mode": "Work", "hull": 1.0, "heat": 0.1, "fuel": 1.0, "gear": 1.0, "panels": 0.0, "skin_temp": 300.0, "height": 5000.0}
	s.ship = calm
	ok(report(5.0).filter(tones).is_empty(), "nothing wrong, no tone")
	for c: Array in [
		[{"stalling": true}, "stall"], [{"hull": 0.0}, "caution"], [{"hull": 0.2}, "caution"], [{"hull": 0.4}, "caution"],
		[{"mode": "Air", "climb": -50.0, "height": 100.0}, "caution"], [{"heat": 0.95}, "heat"], [{"heat": 0.87}, "caution"],
		[{"skin_temp": 1550.0}, "heat"], [{"skin_temp": 1200.0}, ""], [{"mode": "Air", "panels": 1.0}, "caution"],
		[{"fuel": 0.0}, "fuel"], [{"fuel": 0.04}, "fuel"], [{"fuel": 0.1}, "fuel"], [{"gear": 0.5}, ""], [{"g": 6.0}, ""]]:
		await process_frame # the engine is slow to clear away the sounds of many minutes at once
		s.ship = calm
		report(12.0)
		s.ship = calm.merged(c[0], true)
		var shown := UiWarnings.of(s)
		ok(shown.size() == 1, "the HUD shows %s" % c[0])
		var all := report(60.0).filter(tones)
		var most := 31 if "climb" in c[0] else 12 if c[1] == "stall" else 5
		if c[1] == "":
			ok(all.is_empty(), "no tone for %s" % c[0])
		else:
			ok(not all.is_empty() and all.all(func(t: String) -> bool: return t == "alarm/" + c[1]), "%s sounds like %s: %s" % [c[0], c[1], all])
			ok(all.size() <= (most if shown[0]["tone"] == "danger" else 1), "%s does not nag: %d in a minute" % [c[0], all.size()])
	s.ship = calm.merged({"gear": 0.0, "height": 200.0}, true)
	ok(report(2.0).filter(tones).is_empty(), "taking off with the gear up is no reason for an alarm")
	s.landing = {"state": "cleared"}
	ok("alarm/gear" in report(1.0), "coming in to land with it up is")
	s.landing = {}
	s.ship = calm


func tones(sound: String) -> bool:
	return sound.begins_with("alarm/")


func _cargo() -> void:
	boot.entities.nodes[30] = Node3D.new()
	boot.add_child(boot.entities.nodes[30])
	d._process(0.1)
	game.spawned.emit(30, {"kind": {"type": "Crate", "good": "tea"}})
	game.spawned.emit(2, {"kind": {"type": "Person", "name": "Ada"}})
	var someone := func(crate: Variant) -> Dictionary: return {"person": {"carrying": crate}, "ship": null, "pose": {}}
	var stands := func(x: float) -> Dictionary: return {"person": null, "ship": null, "pose": {"frame": PORT, "pos": [x, 0.0, 0.0]}}
	played.clear()
	game.event.emit({"type": "CrateStrapped", "id": 30, "strapped": true})
	game.state_changed.emit(2, someone.call(30))
	ok(_now_heard().is_empty(), "what was already so on joining is silent")
	game.state_changed.emit(2, someone.call(null))
	ok(_now_heard() == ["crate/set"], "a crate is put down")
	pass_time(1.5)
	game.state_changed.emit(2, someone.call(30))
	ok(_now_heard() == ["crate/lift"], "and picked up")
	game.state_changed.emit(30, stands.call(0.0))
	game.state_changed.emit(30, stands.call(5.0))
	ok(_now_heard().is_empty(), "a carried crate moves without a sound")
	game.state_changed.emit(2, someone.call(null))
	_now_heard()
	game.state_changed.emit(30, stands.call(9.0))
	ok(_now_heard().is_empty(), "where it was carried to is no second bang")
	game.event.emit({"type": "CrateStrapped", "id": 30, "strapped": true})
	ok(_now_heard() == ["crate/strap"], "strapped")
	game.event.emit({"type": "CrateStrapped", "id": 30, "strapped": false})
	ok(_now_heard() == ["crate/unstrap"], "let go")
	game.event.emit({"type": "CrateDamaged", "id": 30, "condition": 0.8})
	ok(_now_heard() == ["crate/bump"], "knocked")
	game.state_changed.emit(30, stands.call(12.0))
	ok(_now_heard() == ["crate/set"], "shifted by the dock hands")
	boot.entities.nodes[30].position = Vector3(200, 0, 0)
	game.event.emit({"type": "CrateDamaged", "id": 30, "condition": 0.5})
	ok(_now_heard().is_empty(), "too far away to hear")


## What was started since the last look, without moving time.
func _now_heard() -> Array[String]:
	var out: Array[String] = []
	for p: Node in d._placed:
		if p.playing:
			out.append(p.stream.resource_path.trim_prefix("res://assets/audio/").get_basename().get_basename())
			p.stop()
	return out


func _weather() -> void:
	var w := func(id: String) -> float: return loop(WeatherSound, id)
	boot.world.surroundings = {"air_density": 1.6, "wind": Vector3(12, 0, 0), "dust": 0.0}
	report(8.0)
	var inside: float = w.call("weather/wind")
	game.in_ship = -1
	d.room_air = false
	pass_time(8.0)
	var outside: float = w.call("weather/wind")
	ok(outside > 0.4 and inside > 0.0 and inside < outside * 0.5, "wind, and less of it through a hull: %.2f and %.2f" % [outside, inside])
	ok(w.call("weather/storm") == 0.0 and w.call("weather/grit") == 0.0, "clean wind has no dust in it")
	boot.world.surroundings["dust"] = 1.0
	d.helmet = true
	game.me["person"]["helmet_on"] = true
	pass_time(4.0)
	ok(w.call("weather/storm") > 0.8 and w.call("weather/grit") > 0.2, "a dust storm roars and hisses on the helmet")
	boot.world.surroundings = {"air_density": 0.0, "wind": Vector3(12, 0, 0), "dust": 0.0}
	pass_time(4.0)
	ok(w.call("weather/wind") == 0.0, "no wind without air")
	boot.world.surroundings = {"air_density": 1.6, "wind": Vector3(12, 0, 0), "dust": 0.0}
	game.in_ship = 10
	vel = Vector3(0, 0, -100)
	report(8.0, "System")
	ok(w.call("weather/wind") == 0.0, "in flight the ship's own airflow is enough")
	vel = Vector3.ZERO
	boot.world.surroundings = {}
	game.me["person"]["helmet_on"] = false
	report(6.0, "System")


func _wick() -> void:
	var on := func(id: String) -> float: return d.ships[10]._layers[id].level
	ok(on.call("ship/reactor") > 0.3 and not ship.has("dimmed"), "a ship without the drive runs as usual")
	var downs := 0
	for i in 60:
		ship["dimmed"] = i / 60.0
		downs += report(1.0, "System").count("wick/down")
	ok(downs == 3, "three systems stop one at a time: %d" % downs)
	ok(on.call("ship/reactor") == 0.0 and on.call("ship/cabin_air") == 0.0 and on.call("ship/cooler") == 0.0, "until none is left")
	ok(loop(WickSound, "foot/breath_calm") > 0.1, "but breath")
	ok(loop(WickSound, "wick/glass") > 0.5 and loop(WickSound, "wick/warm") == 0.0, "and the glass")
	ship["dimmed"] = 1.0
	report(STEP, "System")
	game.event.emit({"type": "Wick", "ship": 10, "news": "Crossed"})
	ok(report(1.0, "System").is_empty() and loop(WickSound, "wick/glass") == 0.0, "crossing is silence")
	var all: Array[String] = []
	for i in 80:
		ship["dimmed"] = maxf(1.0 - (i / 10.0 + 1.0) / 8.0, 0.0)
		all.append_array(report(0.1, "System"))
	ok(all == ["wick/arrive"] and on.call("ship/cooler") > 0.1, "then the first pump, and the rest: %s" % [all])
	ship["dimmed"] = 0.4
	report(1.0, "System")
	ship["dimmed"] = 0.0
	ok(report(1.0, "System") == ["wick/snuffed"], "another course puts it out")
	d._music.stream = SoundBank.shared().stream("music/corrin")
	d._music.play()
	report(1.5, "System")
	ship["dimmed"] = 0.4
	report(1.0, "System")
	ok(d._music.volume_db < -4.0, "the port's music makes way for the quiet")
	d._music.stop()
	ship["dimmed"] = 0.0
	game.event.emit({"type": "Wick", "ship": 10, "news": "Snuffed"})
	report(1.0, "System")
	ok(loop(WickSound, "wick/warm") == 0.0, "put out, the hum stops")
	game.event.emit({"type": "Wick", "ship": 99, "news": "Snuffed"})
	ok(report(0.2, "System").is_empty(), "someone else's is not heard")
	var flame := {"in_hand": true, "inside": false, "grip": 1.0}
	var sound: WickSound = d.find_children("*", "WickSound", true, false)[0]
	var knocks := func(seconds: float, damped: Variant) -> int:
		var n := 0
		for i in int(seconds / 0.1):
			var was: float = sound._pulse
			sound._strain({"flame": flame, "damped": damped}, 0.1)
			n += int(sound._pulse > was)
		return n
	var calm: int = knocks.call(3.0, null)
	flame["grip"] = 0.1
	var hard: int = knocks.call(3.0, {"way": [1.0, 0.0], "force": 1.0})
	ok(calm >= 3 and hard > calm, "a flame on the glass knocks, and quicker as the grip goes: %d, %d" % [calm, hard])
	flame["inside"] = true
	ok(knocks.call(2.0, null) == 0, "in the ring it does not")
	played.clear()
	game.event.emit({"type": "EmberRead", "ember": 5, "to": 2})
	ok(d._flat.any(func(p: Node) -> bool: return p.playing and "wick/ember" in p.stream.resource_path), "an ember is read")


func _others() -> void:
	var tern := ShipModel.create("tern")
	boot.add_child(tern)
	boot.entities.ships[11] = tern
	game.spawned.emit(11, {"kind": {"type": "Ship", "model": "tern"}})
	game.in_ship = -1
	game.me["context"] = "foot"
	boot.world.surroundings = {"air_density": 1.2}
	game.state_changed.emit(11, {"ship": ship.merged({"throttle": 1.0, "lift": 1.0}, true), "pose": {"frame": PORT, "pos": [0, 50, 0], "rot": [0, 0, 0, 1]},
		"vel": {"linear": [0, 0, 0], "angular": [0, 0, 0]}, "speed": 0.0, "air_density": 1.2})
	pass_time(3.0)
	var layers: Dictionary = d.ships[11]._layers
	ok(layers["dray/engine_out_near"].player.position.z > 5.0, "its engines are heard from the tail")
	ok(layers["dray/lift_out"].player.position.y < -1.0, "and its lift engines from the belly")
	var tern_pitch: float = layers["dray/engine_out_near"].player.pitch_scale
	tern.data.length *= 5.0
	d.ships[11]._fitted = false
	pass_time(0.5)
	ok(layers["dray/engine_out_near"].player.pitch_scale < tern_pitch * 0.8, "a ship five times as long is deeper")
	tern.data.length /= 5.0
	boot.world.surroundings = {}
