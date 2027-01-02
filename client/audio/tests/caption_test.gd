extends SceneTree
## godot --headless --path client -s res://audio/tests/caption_test.gd
## Which sounds are put into words, with what direction, and which are not. Quits with 1 on failure.

class Errors:
	extends Logger
	var seen: Array[String] = []
	func _log_error(_f: String, file: String, line: int, code: String, why: String, _n: bool, type: int, _t: Array[ScriptBacktrace]) -> void:
		if type == ERROR_TYPE_SCRIPT:
			seen.append("%s:%d %s %s" % [file, line, code, why])


var bad := 0
var checks := 0
var d: AudioDirector
var said: Array[String] = []
var camera := Camera3D.new()


func ok(good: bool, what: String) -> void:
	checks += 1
	if not good:
		bad += 1
		printerr("FAIL ", what)


func _initialize() -> void:
	_run.call_deferred()
	create_timer(60.0).timeout.connect(func() -> void:
		printerr("FAIL: the test did not finish")
		quit(1))


func _run() -> void:
	var errors := Errors.new()
	OS.add_logger(errors)
	_words()
	_ids()
	root.add_child(camera)
	camera.make_current()
	d = AudioDirector.new()
	root.add_child(d)
	d.set_process(false)
	d.captioned.connect(func(t: String) -> void: said.append(t))
	await process_frame
	_heard()
	ok(errors.seen.is_empty(), "script errors: %s" % [errors.seen])
	print("captions: %d checks, %d failed" % [checks, bad])
	d.free()
	SoundBank._shared = null
	await Ears.let_go(self)
	quit(1 if bad else 0)


func _words() -> void:
	var ear := Transform3D()
	for to: Array in [[Vector3(0, 0, -5), "ahead"], [Vector3(5, 0, -5), "ahead right"], [Vector3(5, 0, 0), "right"],
			[Vector3(5, 0, 5), "behind right"], [Vector3(0, 0, 5), "behind"], [Vector3(-5, 0, 5), "behind left"],
			[Vector3(-5, 0, 0), "left"], [Vector3(-5, 0, -5), "ahead left"], [Vector3(1, 9, 0), "above"], [Vector3(0, -9, 1), "below"],
			[Vector3(0, 0.2, 0.3), ""]]:
		ok(SoundCaptions.direction(ear, to[0]) == to[1], "%s is %s, not %s" % [to[0], to[1], SoundCaptions.direction(ear, to[0])])
	# The listener's right, whichever way they face, and wherever they stand.
	var turned := Transform3D(Basis(Vector3.UP, PI / 2), Vector3(100, 0, 0))
	ok(SoundCaptions.direction(turned, Vector3(100, 0, -5)) == "right", "turned left, what was ahead is to the right")


func _ids() -> void:
	var bank := SoundBank.shared()
	for id: String in SoundCaptions.SOUNDS:
		var found := bank.has(id)
		if id.ends_with("/") or id.begins_with("*/"):
			found = bank.items.keys().any(func(k: String) -> bool: return k.begins_with(id) if id.ends_with("/") else k.ends_with(id.substr(1)))
		ok(found, "there is a sound " + id)
		var words: String = SoundCaptions.SOUNDS[id][0]
		ok(words != "" and not "," in words and words[0] == words[0].to_upper(), "words for %s: %s" % [id, words])
	for key: String in AudioDirector.CAPTIONS:
		ok(bank.items.values().any(func(i: Dictionary) -> bool: return i.get("caption") == key), "some sound has the caption " + key)


## Moves the director's clock on.
func later(seconds: float) -> void:
	d._clock += seconds


func heard(what: Callable) -> Array[String]:
	later(10.0)
	said.clear()
	what.call()
	return said.duplicate()


func _heard() -> void:
	ok(heard(func() -> void: d.play_at("gun/rifle", Vector3(-4, 0, 4))) == ["Gunshots, behind left"], "a shot behind: %s" % [said])
	ok(heard(func() -> void: d.play_at("gun/rifle", Vector3(0, 0, 4), 0.0, 0.0, true)).is_empty(), "not what the player does")
	ok(heard(func() -> void: d.play("gun/rifle")).is_empty(), "nor their own gun, which has no place")
	ok(heard(func() -> void: d.play("combat/hull_hit")) == ["Hull hit"], "but their own hull is hit")
	ok(heard(func() -> void: d.play_at("foot/cloth", Vector3(0, 0, 4))).is_empty(), "ambience says nothing")
	ok(heard(func() -> void: d.play_at("step/deck_walk", Vector3(0, 0, 4))).is_empty(), "a step says nothing by itself")
	ok(heard(func() -> void: d.steps_behind(Vector3(0, 0, 4), -5.0)) == ["Footsteps, behind"], "one behind does")
	ok(heard(func() -> void: d.steps_behind(Vector3(0, 0, -4), -5.0)).is_empty(), "not one in front")
	# Only what can be heard.
	ok(heard(func() -> void: d.play_at("gun/rifle", Vector3(0, 0, 270))).is_empty(), "too far to make out")
	ok(heard(func() -> void: d.play_at("gun/rifle", Vector3(0, 0, 4), -60.0)).is_empty(), "walls in the way")
	d.air_here = 0.0
	ok(heard(func() -> void: d.play_at("gun/rifle", Vector3(0, 0, 4))).is_empty(), "no air to carry it")
	d.air_here = AudioMix.SEA_AIR
	# Again and again is one caption, until it turns.
	later(10.0)
	said.clear()
	for i in 20:
		d.describe("gun/rifle", Vector3(0, 0, 4), 0.0)
		later(0.1)
	ok(said.size() >= 2 and said.size() <= 4, "told now and then while it goes on: %d" % said.size())
	# A loop that is said once, and again only after it has stopped.
	var storm := LoopLayer.new(d, "weather/storm")
	later(10.0)
	said.clear()
	for i in 300:
		storm.to(1.0, 0.05)
		later(0.05)
	ok(said == ["Storm wind"], "a storm once: %s" % [said])
	storm.to(0.0, 10.0)
	later(10.0)
	storm.to(1.0, 10.0)
	ok(said.size() == 2, "and once more when it comes back")
	storm.to(0.0, 10.0)
	var leak := LoopLayer.new(d, "cabin/leak", true)
	leak.player.position = Vector3(3, 0, 0)
	ok(heard(func() -> void: leak.to(1.0, 10.0)) == ["Air is leaking, right"], "a leak, and where: %s" % [said])
	leak.to(0.0, 10.0)
