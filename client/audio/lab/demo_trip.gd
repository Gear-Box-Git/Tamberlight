extends Node3D
## A whole trip in 100 seconds, for listening. Records sound only:
## xvfb-run -a godot --path client --rendering-driver opengl3 --resolution 64x64 --fixed-fps 30 \
##     --write-movie /tmp/trip.avi res://audio/lab/demo_trip.tscn

signal spawned(id: int, info: Dictionary)
signal despawned(id: int)
signal state_changed(id: int, state: Dictionary)
signal event(e: Dictionary)
signal disconnected(why: String)

## time, throttle, lift, gear, panels, air density, speed, height, skin temperature, a passing ship's throttle
const PATH := [
	[0, 0, 0, 1, 0, 1.2, 0, 0, 280, 0], [16, 0, 0, 1, 0, 1.2, 0, 0, 280, 0], [18, 0.12, 0, 1, 0, 1.2, 0, 0, 280, 0],
	[24, 0.3, 0, 1, 0, 0, 5, 9e3, 280, 0], [27, 0.3, 0, 0, 0, 0, 40, 9e3, 280, 0], [30, 0.3, 0, 0, 1, 0, 100, 9e4, 280, 1],
	[34, 1, 0, 0, 1, 0, 900, 9e4, 280, 1], [42, 1, 0, 0, 1, 0, 2500, 9e4, 280, 1], [44, 0, 0, 0, 0, 0, 2500, 9e4, 280, 1],
	[50, 0, 0, 0, 0, 0.0002, 2400, 8e4, 500, 0], [58, 0, 0, 0, 0, 0.004, 2100, 6e4, 1500, 0], [64, 0, 0, 0, 0, 0.02, 1400, 4e4, 1700, 0],
	[72, 0.1, 0, 0, 0, 0.3, 500, 2e4, 700, 0], [78, 0.25, 0.1, 0, 0, 0.9, 220, 3e3, 350, 0], [84, 0.1, 0.6, 1, 0, 1.2, 60, 200, 300, 0],
	[92, 0, 0.8, 1, 0, 1.2, 3, 5, 290, 0], [94, 0, 0, 1, 0, 1.2, 0, 2, 290, 0], [112, 0, 0, 1, 0, 1.2, 0, 2, 290, 0]]
const LAST := 111.0

var aboard := false
var clock := 0.0
var _done := 0
var _step := 0.0
var _sky := 1.2
var _todo: Array = []


func _ready() -> void:
	var d := AudioDirector.new()
	add_child(d)
	d.listen_to(self)
	add_child(AudioListener3D.new())
	spawned.emit(10, {"kind": {"type": "Ship"}})
	spawned.emit(11, {"kind": {"type": "Ship"}})
	_todo = [
		[0.0, func() -> void: d.set_place("hangar")],
		[4.0, func() -> void: d.play("hangar/tool", -10)],
		[7.0, func() -> void: event.emit({"type": "PointChanged", "target": 10, "point": "door_side", "open": 1.0})],
		[11.0, func() -> void: aboard = true; event.emit({"type": "Seated", "who": 1})],
		[12.5, func() -> void: d.play("use/switch")], [13.2, func() -> void: d.play("use/switch")],
		[13.5, func() -> void: event.emit({"type": "Tower", "station": 5, "line": {"type": "Cleared", "pad": 3}})],
		[22.0, func() -> void: d.set_place("")],
		[79.0, func() -> void: event.emit({"type": "Tower", "station": 7, "line": {"type": "Cleared", "pad": 2}})],
		[93.0, func() -> void: d.play("ship/touchdown")],
		[95.5, func() -> void: event.emit({"type": "Tower", "station": 7, "line": "Landed"})],
		[95.0, func() -> void: d.set_place("vantry_street")],
		[99.5, func() -> void: aboard = false; event.emit({"type": "LeftSeat", "who": 1})],
		[106.0, func() -> void: event.emit({"type": "Paid", "amount": 400, "balance": 400})]]
	_todo.sort_custom(func(a: Array, b: Array) -> bool: return a[0] < b[0])


func _process(dt: float) -> void:
	clock += dt
	while _done < _todo.size() and clock >= _todo[_done][0]:
		_todo[_done][1].call()
		_done += 1
	var now := PackedFloat64Array()
	for i in PATH.size() - 1:
		if clock < PATH[i + 1][0]:
			var w := inverse_lerp(PATH[i][0], PATH[i + 1][0], clock)
			for k in range(1, 10):
				# Air density falls away by equal factors, not equal steps.
				now.append(exp(lerpf(log(PATH[i][k] + 1e-6), log(PATH[i + 1][k] + 1e-6), w)) if k == 5 and clock > 44 else lerpf(PATH[i][k], PATH[i + 1][k], w))
			break
	if now.is_empty() or clock > LAST:
		get_tree().quit()
		return
	_sky = now[4]
	state_changed.emit(10, {"air_density": now[4], "speed": now[5], "height": now[6], "ship": {"mode": "Travel" if now[3] > 0.9 else "Work",
		"throttle": now[0], "lift": now[1], "gear": now[2], "panels": now[3], "flaps": [0, 0], "skin_temp": now[7]}})
	state_changed.emit(11, {"air_density": now[4], "speed": now[5], "height": now[6], "ship": {"throttle": now[8]}})
	_step -= dt
	if not aboard and _step <= 0.0 and clock > 1.0:
		_step = 0.55
		AudioDirector.current.footstep("concrete" if clock < 50 else "stone", "walk", Vector3(0, -1.6, 0))


func local_state() -> Dictionary:
	return {"id": 1, "air_density": _sky, "person": {"helmet_on": false}}


func ship_of(_id: int) -> int:
	return 10 if aboard else -1


func transform_of(_id: int) -> Transform3D:
	return Transform3D(Basis(), Vector3(12, 0, -20))
