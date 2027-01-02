extends SceneTree
## godot --headless --path client -s res://audio/tests/rover_test.gd
## What the ground rover sounds like: still, driving, knocked, and where there is no air. Quits with 1 on failure.

const STEP := 1.0 / 30.0


class Errors:
	extends Logger
	var seen: Array[String] = []
	func _log_error(_f: String, file: String, line: int, code: String, why: String, _n: bool, _type: int, _t: Array[ScriptBacktrace]) -> void:
		seen.append("%s:%d %s %s" % [file, line, code, why])


var bad := 0
var checks := 0
var d: AudioDirector
var knocks := 0


func ok(good: bool, what: String) -> void:
	checks += 1
	if not good:
		bad += 1
		printerr("FAIL ", what)


func _initialize() -> void:
	_run.call_deferred()


func drive(r: RoverSound, seconds: float, speed: float, ground := 1.0, own := true) -> void:
	for i in int(seconds / STEP):
		r.run(STEP, speed, ground, own)


func level(layer: LoopLayer) -> float:
	return layer.level if layer else 0.0


func sounding(r: RoverSound) -> int:
	return r.get_children().filter(func(p: Node) -> bool: return not p.is_queued_for_deletion() and p.get("playing")).size()


## How rough the join of a loop is, against the roughest that the rest of it gets.
func seam(id: String) -> float:
	var s := SoundBank.shared().stream(id)
	var rate := AudioServer.get_mix_rate()
	var play := s.instantiate_playback()
	play.start(0.0)
	var pcm := play.mix_audio(1.0, int((s.get_length() + 0.5) * rate))
	var join := int(s.get_length() * rate)
	var rough := PackedFloat32Array()
	var at_join := 0.0
	# The first moments are left out: the player fades them in.
	for i in range(1000, pcm.size() - 2):
		var r := absf(pcm[i + 2].x - 2.0 * pcm[i + 1].x + pcm[i].x)
		if absi(i - join) < 64:
			at_join = maxf(at_join, r)
		else:
			rough.append(r)
	rough.sort()
	return at_join / maxf(rough[int(rough.size() * 0.999)], 1.2e-4)


func _run() -> void:
	var errors := Errors.new()
	OS.add_logger(errors)
	d = AudioDirector.new()
	root.add_child(d)
	d.set_process(false)
	d.played.connect(func(id: String, _at: Variant) -> void: knocks += int(id == "rover/knock"))
	_samples()
	_driving()
	_knocking()
	_others()
	d.hush()
	await process_frame
	d.free()
	SoundBank._shared = null
	ok(errors.seen.is_empty(), "no errors: " + "\n".join(errors.seen))
	print("%d rover sound checks, %d failed" % [checks, bad])
	await Ears.let_go(self)
	quit(1 if bad > 0 else 0)


func _samples() -> void:
	var b := SoundBank.shared()
	for id: String in ["rover/hum", "rover/roll"]:
		ok(b.has(id) and b.items[id]["loop"], id + " is a loop")
		ok(b.stream(id).get_length() >= 6.0, id + " is long enough not to be heard going round")
		var rough := seam(id)
		ok(rough <= 1.5, "%s joins without a tick: %.2f" % [id, rough])
	ok(b.has("rover/knock") and b.items["rover/knock"]["files"].size() == 3, "three knocks")


func _driving() -> void:
	var r := RoverSound.new()
	root.add_child(r)
	drive(r, 2, 0.0)
	ok(sounding(r) == 0, "a rover that stands is silent")
	drive(r, 2, 4.0)
	var slow_hum := level(r._hum)
	var slow_roll := level(r._roll)
	ok(sounding(r) == 2 and slow_hum > 0.2 and slow_roll > 0.2, "driving, it hums and rolls")
	var pitch: float = r._hum.player.pitch_scale
	drive(r, 2, -17.0)
	ok(level(r._hum) > slow_hum and level(r._roll) > slow_roll, "louder when faster, backwards too")
	ok(r._hum.player.pitch_scale > pitch, "and a little higher")
	for speed: float in [17.0, 400.0, -400.0, INF, NAN]:
		drive(r, 0.5, speed)
		ok(r._hum.player.pitch_scale <= RoverSound.TOP_PITCH + 0.001, "never higher than the cap at %s" % speed)
	ok(RoverSound.TOP_PITCH <= 1.2, "the cap is low")
	drive(r, 2, 12.0, 0.0)
	ok(level(r._roll) == 0.0 and level(r._hum) > 0.3, "off the ground the tyres are silent and the motor is not")
	drive(r, 2, 0.0)
	ok(sounding(r) == 0, "and stopping ends it all")
	drive(r, 2, 10.0)
	ok(r._hum.player is AudioStreamPlayer and r._hum.player.bus == &"Foot", "your own comes through the seat")
	d.air_here = 0.0
	drive(r, 2, 10.0)
	ok(level(r._hum) > 0.3 and sounding(r) == 2, "and is still felt with no air")
	d.air_here = AudioMix.SEA_AIR
	r.free()


func _knocking() -> void:
	var r := RoverSound.new()
	root.add_child(r)
	drive(r, 0.5, 5.0)
	knocks = 0
	for hard: float in [0.0, 0.3, 0.59, -3.0, NAN]:
		r.knock(hard)
	ok(knocks == 0, "a soft touch is not a knock")
	r.knock(0.6)
	ok(knocks == 1, "a blow is")
	var soft: float = r._knocks[r._next].volume_db
	r.knock(6.0)
	ok(knocks == 1, "not twice at once")
	drive(r, 0.5, 5.0)
	r.knock(6.0)
	ok(knocks == 2 and r._knocks[r._next].volume_db > soft, "a harder one is louder")
	r.free()


func _others() -> void:
	var r := RoverSound.new()
	root.add_child(r)
	drive(r, 2, 10.0)
	var mine := level(r._hum)
	drive(r, 2, 10.0, 1.0, false)
	var p: AudioStreamPlayer3D = r._hum.player
	ok(p.bus == &"World" and level(r._hum) < mine * 0.7, "somebody else's is placed and quieter")
	ok(p.attenuation_filter_cutoff_hz <= 2500.0, "and duller")
	knocks = 0
	d.air_here = 0.0
	drive(r, 2, 10.0, 1.0, false)
	r.knock(5.0)
	ok(sounding(r) == 0 and knocks == 0, "with no air it is silent")
	d.air_here = AudioMix.SEA_AIR
	d.aboard = 10
	drive(r, 2, 10.0, 1.0, false)
	ok(sounding(r) == 0, "and from inside a ship")
	d.aboard = -1
	drive(r, 2, 10.0, 1.0, false)
	ok(sounding(r) == 2, "back in the air, it is heard again")
	r.free()
