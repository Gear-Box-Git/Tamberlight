extends SceneTree
## godot --headless --path client -s res://audio/tests/cabin_test.gd
## Pretend reports of a fight aboard a real Tern model, and what they must and must not sound like. Quits with 1 on failure.

const STEP := 1.0 / 30.0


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
	signal combat(e: Dictionary)
	var me := {}
	var docked := ""
	var aims := {}
	func local_state() -> Dictionary: return me
	func ship_of(_id: int) -> int: return 10
	func transform_of(_id: int) -> Transform3D: return Transform3D()
	func true_place(at: Vector3) -> Array: return [0, at.x, at.y, at.z, 0]
	func docked_door(_ship: int) -> String: return docked
	func turrets_of(_ship: int) -> Dictionary: return aims


class Stage:
	extends Node3D
	var nodes: Dictionary[int, Node3D] = {}
	var ships: Dictionary[int, ShipModel] = {}
	var people: Dictionary[int, PersonRig] = {}
	var crates: Dictionary[int, CargoCrate] = {}
	var places: Dictionary[int, Place] = {}
	var seats := {}


class Boot:
	extends Node3D
	var entities := Stage.new()


var bad := 0
var checks := 0
var game := FakeGame.new()
var boot := Boot.new()
var d := AudioDirector.new()
var cabin: CabinSound
var tern: ShipModel
var heard: Array[String] = []


func ok(good: bool, what: String) -> void:
	checks += 1
	if not good:
		bad += 1
		printerr("FAIL ", what, " ", heard)


func _initialize() -> void:
	_run.call_deferred()


func _run() -> void:
	var errors := Errors.new()
	OS.add_logger(errors)
	root.add_child(game)
	root.add_child(boot)
	boot.add_child(boot.entities)
	boot.add_child(d)
	tern = ShipModel.create("tern")
	tern.set_process(false)
	boot.entities.add_child(tern)
	boot.entities.ships[10] = tern
	var eye := Camera3D.new()
	boot.add_child(eye)
	eye.make_current()
	eye.position = Vector3(0, 2.2, -16)
	d.set_process(false)
	d.listen_to(game)
	d.played.connect(func(id: String, _at: Variant) -> void: heard.append(id))
	for p in d.parts:
		if p is CabinSound:
			cabin = p
	game.spawned.emit(10, {"kind": {"type": "Ship", "model": "tern"}})
	_news()
	_hazards()
	_systems()
	_drawers()
	_doors()
	_legs()
	_engines()
	game.disconnected.emit("")
	ok(cabin._spots.is_empty(), "nothing is left after leaving")
	boot.free()
	game.free()
	SoundBank._shared = null
	ok(errors.seen.is_empty(), "no errors: " + "\n".join(errors.seen))
	print("OK %d checks" % checks if bad == 0 else "%d of %d checks failed" % [bad, checks])
	await Ears.let_go(self)
	quit(1 if bad > 0 else 0)


## Every maker has a voice, and damaged engines miss.
func _engines() -> void:
	for f in ShipData.names():
		var data := ShipData.load_ship(f)
		if data == null:
			continue
		var voice: String = ShipSound.MAKERS.get(data.raw["maker"], "")
		for part: String in ["idle", "mid", "full", "start", "stop", "out_near", "out_far"]:
			ok(SoundBank.shared().has("%s/engine_%s" % [voice, part]), "%s has its maker's engine_%s" % [f, part])
		ok(SoundBank.shared().has(voice + "/lift_loop") and SoundBank.shared().has(voice + "/lift_out"), f + " has lift engines")
	var s := d.ships[10]
	s.lift = 0.0
	for hurt: float in [0.0, 0.8]:
		heard.clear()
		s.running["engines"] = 1.0 - hurt
		s.throttle = 0.8
		for i in 300:
			s._limp(STEP)
		ok(("engine/misfire" in heard) == (hurt > 0.0), "engines %.0f%% broken" % (hurt * 100.0))
	s.running.erase("engines")
	s.throttle = 0.0


## A report with all well, but for `more`.
func report(more := {}) -> void:
	var c := {"ship": 10, "role": "Pilot", "turret": null, "eye": null, "lock": 0.0, "tube_lock": 0.0, "tubes": 0, "status": "Working",
		"guns": [{"mine": true, "hot": false, "rounds": 9}], "shield": [1.0, 1.0], "runaway": null, "doing": null, "docked": null,
		"power": [{"id": "Air", "blocks": 2}, {"id": "Cooling", "blocks": 3}],
		"parts": [{"name": "Reactor", "state": 1.0}, {"name": "Cooler", "state": 1.0}, {"name": "Air plant", "state": 1.0}],
		"rooms": [room(Vector3(0, 2.3, -16.7)), room(Vector3(0, -1, -4))]}
	c.merge(more, true)
	game.me = {"id": 1, "context": "pilot", "combat": c}


func room(at: Vector3, more := {}) -> Dictionary:
	var r := {"at": at, "half": Vector3(2.5, 1.1, 2.3), "fire": 0.0, "air": 1.0, "smoke": 0.0, "breach": false, "vent": false}
	r.merge(more, true)
	return r


func pass_time(seconds: float) -> void:
	heard.clear()
	for i in roundi(seconds / STEP):
		tern._process(STEP)
		d._process(STEP)


func level(id: String, which := 0) -> float:
	var l: LoopLayer = cabin._spots.get("%d %s" % [which, id])
	return l.level if l else 0.0


func _news() -> void:
	report({"tubes": 2, "shield": [0.0, 1.0], "turret": 1, "lock": 1.0})
	pass_time(0.5)
	ok(heard.is_empty(), "the first report is no news")
	report({"tubes": 2, "turret": 1, "lock": 1.0})
	pass_time(0.5)
	ok(heard == ["cabin/shield_up"], "a shield comes back")
	report()
	pass_time(0.5)
	ok(heard == ["cabin/turret_lock"], "a turret let go of")
	report({"tubes": 1, "lock": 1.0, "power": [{"id": "Air", "blocks": 0}, {"id": "Cooling", "blocks": 3}]})
	pass_time(0.5)
	ok(heard == ["cabin/relay", "cabin/breech", "cabin/lock"], "power moved, a tube loaded and a lock")
	pass_time(2.0)
	ok(heard.is_empty(), "each once")
	game.combat.emit({"type": "Happened", "ship": 11, "what": "ShieldDown", "text": ""})
	ok(heard.is_empty(), "not another ship's")
	game.combat.emit({"type": "Happened", "ship": 10, "what": "ShieldDown", "text": ""})
	ok(heard == ["cabin/shield_down"], "but our own")
	report({"doing": {"text": "Swap a fuse for the reactor", "left": 1.0}})
	pass_time(0.5)
	ok("cabin/fuse_out" in heard, "a fuse out")
	report({"doing": {"text": "Load the tube", "left": 9.0}})
	pass_time(1.0)
	ok("cabin/fuse_in" in heard and cabin._loops["cabin/crank"].level > 0.5, "and in, and the hoist turns")
	report()
	pass_time(1.0)
	ok(cabin._loops["cabin/crank"].level == 0.0, "until the work is done")


func _hazards() -> void:
	report({"rooms": [room(Vector3(0, 2.3, -16.7), {"fire": 0.5}), room(Vector3(0, -1, -4), {"fire": 0.5})]})
	pass_time(3.0)
	var here := level("cabin/fire")
	ok(here > 0.6 and level("cabin/fire", 1) < here * 0.5, "a fire is loud in its room and dull through a wall")
	ok(cabin._spots["0 cabin/fire"].player.get_parent() == tern, "and goes where the ship goes")
	report({"rooms": [room(Vector3(0, 2.3, -16.7), {"breach": true, "air": 0.5}), room(Vector3(0, -1, -4))]})
	pass_time(3.0)
	var half := level("cabin/leak")
	ok(level("cabin/fire") == 0.0 and half > 0.4, "it goes out, and air leaves through a hole")
	report({"rooms": [room(Vector3(0, 2.3, -16.7), {"breach": true, "air": 0.1}), room(Vector3(0, -1, -4), {"fire": 0.5})]})
	pass_time(3.0)
	ok(level("cabin/leak") < half and level("cabin/fire", 1) < 0.15, "in thin air everything is faint")
	report({"rooms": [room(Vector3(0, 2.3, -16.7), {"vent": true, "air": 0.5}), room(Vector3(0, -1, -4))]})
	pass_time(3.0)
	ok(level("cabin/leak") > 0.4 and cabin._spots["0 cabin/leak"].player.position.y > 2.3, "a vented room roars overhead")
	report({"rooms": [room(Vector3(0, 2.3, -16.7), {"vent": true, "air": 0.0}), room(Vector3(0, -1, -4))]})
	pass_time(3.0)
	ok(level("cabin/leak") == 0.0, "until its air is gone")
	report()
	pass_time(3.0)
	ok(cabin._spots.is_empty(), "nothing is left of either")


func _systems() -> void:
	var s := d.ships[10]
	pass_time(1.0)
	ok(s._layers["ship/reactor"].level > 0.3, "a live ship hums")
	report({"power": [{"id": "Air", "blocks": 0}, {"id": "Cooling", "blocks": 3}]})
	pass_time(2.0)
	ok(s._layers["ship/cabin_air"].level == 0.0 and s._layers["ship/cooler"].level > 0.1, "no power, no air pump")
	report({"status": "Disabled"})
	pass_time(2.0)
	ok(s._layers["ship/reactor"].level == 0.0 and s._layers["ship/cooler"].level == 0.0, "a dead ship is quiet")
	report()
	game.aims = {"turret 1": Vector3.FORWARD}
	pass_time(1.0)
	ok(not cabin._loops.has("cabin/turret") or cabin._loops["cabin/turret"].level == 0.0, "a still turret is silent")
	for i in 20:
		game.aims = {"turret 1": Vector3.FORWARD.rotated(Vector3.UP, i * 0.2)}
		pass_time(0.1)
	ok(cabin._loops["cabin/turret"].level > 0.2, "one that turns is not")
	pass_time(2.0)
	game.me = {"id": 1, "context": "pilot", "combat": {}}
	pass_time(2.0)
	ok(s._layers["ship/reactor"].level > 0.3 and s.running.is_empty(), "with no fights in this world nothing changes")


func _drawers() -> void:
	tern.move_group(&"drawer_bench_1", 1.0, 0.45)
	pass_time(1.0)
	ok(heard == ["cabin/drawer_open"], "a drawer opens")
	tern.move_group(&"drawer_bench_1", 0.0, 0.45)
	pass_time(1.0)
	ok(heard == ["cabin/drawer_shut"], "and shuts")


## Docked, a door opens only part of the way, and its motor must stop there.
func _doors() -> void:
	var doors: DoorSound
	for p in d.parts:
		if p is DoorSound:
			doors = p
	for docked: String in ["", "door_side"]:
		game.docked = docked
		for open: float in [1.0, 0.0]:
			game.event.emit({"type": "PointChanged", "target": 10, "point": "door_side", "open": open})
			tern.set_door("door_side", open > 0.5, docked != "")
			pass_time(5.0)
			ok("door/ramp_end" in heard and doors._moves.is_empty(), "door_side ends, docked at '%s', to %.0f" % [docked, open])


## At speed the server takes back the first of a move of the legs, again and again.
func _legs() -> void:
	report()
	var out := func(gear: float) -> void:
		game.state_changed.emit(10, {"ship": {"gear": gear, "panels": 0.0, "throttle": 0.0}, "air_density": 0.0, "speed": 0.0})
		pass_time(0.1)
	out.call(0.0)
	for i in 3:
		out.call(0.02)
		out.call(0.0)
		ok(not "ship/gear_up_lock" in heard, "legs that never left do not lock")
	for i in 6:
		out.call(i * 0.2)
	ok("ship/gear_lock" in heard, "legs that went all the way do")
