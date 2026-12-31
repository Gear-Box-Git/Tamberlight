extends SceneTree
## godot --headless --path client -s res://audio/tests/story_test.gd
## Airlocks, the suit and news of stories, aboard a real Tern model. Quits with 1 on failure.

const STEP := 1.0 / 30.0
const Aid := preload("res://audio/tests/cabin_test.gd")

var bad := 0
var checks := 0
var game := Aid.FakeGame.new()
var boot := Aid.Boot.new()
var d := AudioDirector.new()
var heard: Array[String] = []


func ok(good: bool, what: String) -> void:
	checks += 1
	if not good:
		bad += 1
		printerr("FAIL ", what, " ", heard)


func _initialize() -> void:
	_run.call_deferred()


func point(name: String, to: float) -> void:
	game.event.emit({"type": "PointChanged", "target": 10, "point": name, "open": to})


func pass_time(seconds: float) -> void:
	for i in roundi(seconds / STEP):
		d._process(STEP)


## What one event sounds like.
func hears(e: Dictionary) -> Array[String]:
	heard.clear()
	game.event.emit(e)
	pass_time(0.1)
	return heard


func pumps() -> float:
	var loud := 0.0
	for p in d.parts:
		if p is StorySound:
			for l: LoopLayer in p._pumps.values():
				loud = maxf(loud, l.level)
	return loud


func _run() -> void:
	var errors := Aid.Errors.new()
	OS.add_logger(errors)
	root.add_child(game)
	root.add_child(boot)
	boot.add_child(boot.entities)
	boot.add_child(d)
	var tern := ShipModel.create("tern")
	tern.set_process(false)
	boot.entities.add_child(tern)
	boot.entities.ships[10] = tern
	var eye := Camera3D.new()
	boot.add_child(eye)
	eye.make_current()
	var side: Dictionary = tern.data.door("door_side")
	var lock: String = side["joins"][0] if side["joins"][1] == "outside" else side["joins"][1]
	var room: Dictionary = tern.data.room(lock)
	eye.position = (room["min"] + room["max"]) * 0.5
	d.set_process(false)
	d.listen_to(game)
	d.played.connect(func(id: String, _at: Variant) -> void: heard.append(id))
	game.spawned.emit(10, {"kind": {"type": "Ship", "model": "tern"}})
	game.me = {"id": 1, "context": "foot", "air_density": 0.0, "person": {"helmet_on": true}, "combat": {}}

	pass_time(0.2)
	point("air_" + lock, 0.0)
	point("air_" + lock, 1.0)
	pass_time(0.1)
	ok(heard.is_empty(), "how things stand on joining is silent")
	pass_time(1.5)
	ok(d.air_here > 1.0, "a full airlock has air")

	point("wait_door_side", 1.0)
	pass_time(1.0)
	ok(pumps() > 0.9, "the pump runs while the door waits")
	for step in 9:
		point("air_" + lock, 0.9 - step * 0.1)
		pass_time(0.3)
	ok(not "lock/rush" in heard, "pumping out is no rush")
	ok(d.air_here < 0.2, "the air goes with it: %.2f" % d.air_here)
	point("air_" + lock, 0.0)
	point("wait_door_side", 0.0)
	heard.clear()
	point("door_side", 1.0)
	pass_time(1.0)
	ok("lock/felt" in heard, "with no air the door is felt")
	ok(pumps() == 0.0, "and the pump has stopped")
	point("air_" + lock, 1.0)
	pass_time(0.1)
	ok(d.air_here > 1.0, "air again")
	heard.clear()
	point("air_" + lock, 0.0)
	pass_time(0.1)
	ok("lock/rush" in heard, "a door open on nothing lets it all out at once")
	heard.clear()
	point("warn_door_side", 1.0)
	ok("alarm/caution" in heard, "warns before a big room is emptied")

	ok("ui/ok" in hears({"type": "JobCount", "job": 1, "stage": 0, "done": 1}), "counted")
	ok(hears({"type": "JobCount", "job": 1, "stage": 0, "done": 2}).is_empty(), "not every kilogram")
	ok("ui/message" in hears({"type": "StoryFound", "text": ""}), "found something")
	ok("ui/back" in hears({"type": "StoryAgain", "text": ""}), "starts again")
	ok("ui/job" in hears({"type": "StoryEnded"}), "ended")
	ok("ui/back" in hears({"type": "Back", "value": "Stopped"}), "not brought back")
	ok("body/wake" in hears({"type": "Back", "value": {"type": "Done", "fee": 0}}), "brought back")
	ok("body/wake" in hears({"type": "Suit", "news": "BroughtBack"}), "woke aboard")
	ok(hears({"type": "Suit", "news": "AirLow"}).is_empty(), "the HUD warns of low air")
	game.disconnected.emit("")
	pass_time(0.1)
	ok(d.lock_air == 1.0, "forgotten on leaving")

	boot.free()
	game.free()
	SoundBank._shared = null
	ok(errors.seen.is_empty(), "no errors: " + "\n".join(errors.seen))
	print("OK %d checks" % checks if bad == 0 else "%d of %d checks failed" % [bad, checks])
	await Ears.let_go(self)
	quit(1 if bad > 0 else 0)
