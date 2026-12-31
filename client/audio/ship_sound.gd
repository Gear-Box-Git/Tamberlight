class_name ShipSound
extends Node3D
## Every sound one ship makes. Aboard, you hear it through the structure. From outside you hear
## engines through the air, so in space a passing ship is silent.

const ALARM_GAP := {"stall": 1.7, "heat": 4.0, "gear": 3.0, "fuel": 20.0, "caution": 6.0}
const TOO_HOT := 1900.0
const GEAR_WARN_HEIGHT := 120.0

var maker := "dray"
var director: AudioDirector
var throttle := 0.0
var lift := 0.0
var density := 0.0
var speed := 0.0
var _state := {}
var _own := {}
var _pilot := {}
var _layers: Dictionary[String, LoopLayer] = {}
var _was := {}
var _alarm_left: Dictionary[String, float] = {}
var _creak_left := 6.0
var _moving := {"gear": 0.0, "panels": 0.0, "flaps": 0.0}


func set_state(state: Dictionary) -> void:
	_state = state


## Only known for the ship you are flying: ShipOwn and PilotInput from tl-core.
func set_own(own: Dictionary, pilot: Dictionary) -> void:
	_own = own
	_pilot = pilot


func hear(dt: float, aboard: bool, density_here: float) -> void:
	var ship: Dictionary = _state.get("ship", {}) if _state.get("ship") is Dictionary else {}
	density = move_toward(density, float(_state.get("air_density", 0.0)), dt * 0.6)
	speed = lerpf(speed, float(_state.get("speed", 0.0)), 1.0 - exp(-dt * 6.0))
	throttle = move_toward(throttle, float(ship.get("throttle", 0.0)), dt * 1.6)
	lift = move_toward(lift, float(ship.get("lift", 0.0)), dt * 1.6)
	_aboard(dt, ship, 1.0 if aboard else 0.0)
	_outside(dt, 0.0 if aboard else AudioMix.outside_gain(density_here, density))
	if aboard and not ship.is_empty():
		_changes(ship)
		_warnings(dt, ship)
		_strain(dt)
	_was = ship if aboard else {}


func _layer(id: String, dt: float, level: float, pitch := 1.0, placed := false) -> void:
	if not _layers.has(id):
		if level <= LoopLayer.SILENT:
			return
		_layers[id] = LoopLayer.new(self, id, placed)
	_layers[id].to(level, dt, pitch)


func _aboard(dt: float, ship: Dictionary, on: float) -> void:
	var lit := smoothstep(0.0, 0.04, throttle)
	var mix := AudioMix.engine_layers(throttle) * lit * on
	var push := lerpf(0.55, 1.0, throttle)
	_layer(maker + "/engine_idle", dt, mix.x * push, 0.95 + throttle * 0.2)
	_layer(maker + "/engine_mid", dt, mix.y * push, 0.9 + throttle * 0.2)
	_layer(maker + "/engine_full", dt, mix.z * push, 0.85 + throttle * 0.15)
	_layer(maker + "/lift_loop", dt, sqrt(lift) * 0.85 * on, 0.9 + lift * 0.15)
	_layer("ship/reactor", dt, 0.35 * on)
	_layer("ship/cabin_air", dt, 0.4 * on)
	_layer("ship/cooler", dt, on * (0.15 + 0.4 * float(_own.get("heat", 0.0))))
	_layer("air/roar", dt, on * AudioMix.roar(density, speed), 0.85 + 0.25 * AudioMix.roar(density, speed))
	_layer("air/whistle", dt, on * 0.5 * AudioMix.whistle(density, speed))
	_layer("air/entry", dt, on * AudioMix.entry(density, speed, float(ship.get("skin_temp", 0.0))))
	_layer("air/buffet", dt, on * _shake(ship))
	var turn: Vector3 = _axes(_pilot.get("rotate"))
	var slide: Vector3 = _axes(_pilot.get("translate"))
	var thin := 1.0 - 0.8 * AudioMix.air_gain(density)
	_layer("ship/rcs_loop", dt, on * thin * clampf(turn.length() + slide.length(), 0.0, 1.0) * 0.6)
	for part: String in _moving:
		_moving[part] = maxf(_moving[part] - dt, 0.0)
	_layer("ship/gear_loop", dt, on * (0.7 if _moving["gear"] > 0.0 else 0.0))
	_layer("ship/panels_loop", dt, on * (0.6 if _moving["panels"] > 0.0 else 0.0))
	_layer("ship/flap_loop", dt, on * (0.35 if _moving["flaps"] > 0.0 else 0.0))


## Near a stall, and with the legs out too fast, the ship shakes.
func _shake(ship: Dictionary) -> float:
	var push := AudioMix.pressure(density, speed)
	var legs: float = float(ship.get("gear", 0.0)) * smoothstep(3000.0, 9000.0, push)
	return clampf((0.8 if _own.get("stalling", false) and push > 100.0 else 0.0) + legs * 0.7, 0.0, 1.0)


func _outside(dt: float, gain: float) -> void:
	_layer(maker + "/engine_out_near", dt, gain * sqrt(throttle), 0.85 + throttle * 0.2, true)
	_layer(maker + "/engine_out_far", dt, gain * sqrt(throttle), 0.85 + throttle * 0.2, true)
	_layer(maker + "/lift_out", dt, gain * sqrt(lift), 0.9 + lift * 0.15, true)


func _changes(ship: Dictionary) -> void:
	if _was.is_empty():
		return
	if _crossed(ship, "throttle", 0.02) > 0:
		director.play(maker + "/engine_start", -7.0)
	elif _crossed(ship, "throttle", 0.02) < 0:
		director.play(maker + "/engine_stop", -8.0)
	if _mode(ship) == "Travel" and _mode(_was) != "Travel":
		director.play("ship/burn_start", -6.0)
	for part: String in ["gear", "panels"]:
		var now: float = ship.get(part, 0.0)
		var before: float = _was.get(part, 0.0)
		if not is_equal_approx(now, before):
			_moving[part] = 0.2
			if now >= 1.0 or now <= 0.0:
				director.play("ship/panels_lock" if part == "panels" else "ship/gear_lock" if now >= 1.0 else "ship/gear_up_lock")
	var flaps: Array = ship.get("flaps", [0, 0])
	var old: Array = _was.get("flaps", [0, 0])
	if absf(flaps[0] - old[0]) + absf(flaps[1] - old[1]) > 0.01:
		_moving["flaps"] = 0.2


func _crossed(ship: Dictionary, key: String, at: float) -> int:
	return int(float(ship.get(key, 0.0)) > at) - int(float(_was.get(key, 0.0)) > at)


func _warnings(dt: float, ship: Dictionary) -> void:
	var height: float = _state.get("height", 0.0)
	var low: bool = density > 0.05 and height > 6.0 and height < GEAR_WARN_HEIGHT and speed < 90.0
	var fuel_max: float = _own.get("fuel_max", 0.0)
	_alarm("stall", dt, _own.get("stalling", false))
	_alarm("heat", dt, float(ship.get("skin_temp", 0.0)) > TOO_HOT or float(_own.get("heat", 0.0)) > 0.9)
	_alarm("gear", dt, low and float(ship.get("gear", 0.0)) < 1.0 and _moving["gear"] <= 0.0)
	_alarm("fuel", dt, fuel_max > 0.0 and float(_own.get("fuel", 0.0)) < fuel_max * 0.1)


func _alarm(which: String, dt: float, on: bool) -> void:
	_alarm_left[which] = maxf(_alarm_left.get(which, 0.0) - dt, 0.0)
	if on and _alarm_left[which] == 0.0:
		_alarm_left[which] = ALARM_GAP[which]
		director.play("alarm/" + which)


## Now and then the hull creaks under load. More load, more often.
func _strain(dt: float) -> void:
	var load_now := maxf(throttle * 0.6, AudioMix.roar(density, speed))
	_creak_left -= dt * load_now
	if _creak_left <= 0.0:
		_creak_left = randf_range(5.0, 16.0)
		director.play("ship/creak", lerpf(-16.0, -6.0, load_now))


static func _mode(ship: Dictionary) -> String:
	var m: Variant = ship.get("mode", "Work")
	return str(m.get("type", "")) if m is Dictionary else str(m)


static func _axes(v: Variant) -> Vector3:
	if v is Vector3:
		return v
	return Vector3(v[0], v[1], v[2]) if v is Array and v.size() == 3 else Vector3.ZERO
