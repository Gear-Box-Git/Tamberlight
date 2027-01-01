class_name ShipSound
extends Node3D
## Every sound one ship makes. Aboard, you hear it through the structure. From outside you hear
## engines through the air, so in space a passing ship is silent.

## What a Wick drive stops, in order, by how many of the lights are out.
const WICK_STOPS := {"ship/cooler": 0.2, "ship/cabin_air": 0.5, "ship/reactor": 0.8}

## Length in metres of the ship the sounds were recorded for.
const SIZE := 40.0
## The folder of each maker's engine sounds. Pitch goes with size, so a maker is known by its chord and how it swells.
const MAKERS := {"Dray & Sons": "dray", "Harrow": "harrow", "Ostrell Heavy": "ostrell", "Reefwright": "reef",
	"Calloway & Finch": "finch", "Halloran Volt": "volt", "Patchwork Union": "patch"}
## Engines more broken than this miss now and then.
const ROUGH := 0.15

var maker := "dray"
var director: AudioDirector
var throttle := 0.0
var lift := 0.0
var density := 0.0
var speed := 0.0
## How hard the small thrusters work, 0 to 1. ShipKnocks sets it for the ship the player is in.
var thrusting := 0.0
## A large ship's engines are deeper, and louder from outside, than a small one's.
var deep := 1.0
var loud := 1.0
## How well "engines", and the parts that make a sound of their own, run, 0 to 1, and the air round the player. CabinSound sets both.
var running: Dictionary[String, float] = {}
var room_air := 1.0
var _main := Vector3.ZERO
var _fitted := false
var _state := {}
var _own := {}
var _pilot := {}
var _layers: Dictionary[String, LoopLayer] = {}
var _was := {}
var _lit := false
var _pushed := 0.0
var _hatch := 0.0
## Damaged engines: seconds until the next charge misses, and how much of the last one is still felt.
var _miss := 0.0
var _sag := 0.0
## How far the legs and panels have gone since they last stood at an end.
var _travel: Dictionary[String, float] = {}
var _creak_left := 6.0
var _moving := {"gear": 0.0, "panels": 0.0, "flaps": 0.0}


func set_state(state: Dictionary) -> void:
	_state = state


## Only known for the ship you are flying: ShipOwn and PilotInput from tl-core. On foot the last input is stale.
func set_own(own: Dictionary, pilot: Dictionary) -> void:
	_own = own
	_pilot = {} if own.is_empty() else pilot


func hear(dt: float, aboard: bool, density_here: float) -> void:
	var ship: Dictionary = _state.get("ship", {}) if _state.get("ship") is Dictionary else {}
	density = move_toward(density, float(_state.get("air_density", 0.0)), dt * 0.6)
	speed = lerpf(speed, float(_state.get("speed", 0.0)), 1.0 - exp(-dt * 6.0))
	var power := float(ship.get("throttle", 0.0))
	# The last of it dies away slowly, so the autopilot's short pushes do not flutter.
	throttle = move_toward(throttle, power, dt * (0.15 if power < throttle and throttle < 0.2 else 1.6))
	lift = move_toward(lift, float(ship.get("lift", 0.0)), dt * 1.6)
	if not _fitted:
		_fit()
	_aboard(dt, ship, 1.0 if aboard else 0.0)
	_outside(dt, 0.0 if aboard else AudioMix.outside_gain(density_here, density))
	if aboard and not ship.is_empty():
		_changes(ship, dt)
		_strain(dt)
	_was = ship if aboard else {}


func _fit() -> void:
	var model := _model()
	if model:
		_fitted = true
		var size := model.data.length / SIZE
		deep = clampf(pow(size, -0.15), 0.74, 1.24)
		loud = clampf(sqrt(size), 0.6, 1.8)
		_main = _nozzles(&"main")
		var voice: String = MAKERS.get(model.data.raw["maker"], maker)
		for id: String in _layers.keys():
			if voice != maker and id.begins_with(maker + "/"):
				_layers[id].player.queue_free()
				_layers.erase(id)
		maker = voice


## Whether something of her must be heard aboard. A ship with everything off is rightly silent.
func is_humming() -> bool:
	return _layers.values().any(func(l: LoopLayer) -> bool: return l.level > 0.1 and l.player is AudioStreamPlayer and l.player.playing)


## `nozzles` places the sound at the engines of that kind.
func _layer(id: String, dt: float, level: float, pitch := 1.0, nozzles := &"") -> void:
	if not _layers.has(id):
		if level <= LoopLayer.SILENT:
			return
		_layers[id] = LoopLayer.new(self, id, nozzles != &"")
		if nozzles != &"":
			_layers[id].player.position = _nozzles(nozzles)
	_layers[id].to(level, dt, pitch)


func _aboard(dt: float, ship: Dictionary, on: float) -> void:
	var lit := smoothstep(0.0, 0.04, throttle)
	var mix := AudioMix.engine_layers(throttle) * lit * on
	var hurt := _limp(dt) if on > 0.0 else 0.0
	var whole := deep
	deep *= 1.0 - 0.05 * hurt - 0.14 * _sag
	var push := lerpf(0.55, 1.0, throttle) * _nearness() * (1.0 - 0.8 * _sag)
	# All of them hum one note, so they turn as one. Two pitches at once would waver.
	var note := deep * _turn()
	_layer(maker + "/engine_idle", dt, mix.x * push, note)
	_layer(maker + "/engine_mid", dt, mix.y * push, note)
	_layer(maker + "/engine_full", dt, mix.z * push, note)
	_layer(maker + "/lift_loop", dt, sqrt(lift) * 0.85 * on * (1.0 - 0.8 * _sag), note)
	_layer("engine/grind", dt, on * hurt * maxf(throttle, lift) * 0.8, 0.8 + 0.4 * maxf(throttle, lift) - 0.2 * _sag)
	deep = whole
	_layer("ship/reactor", dt, 0.35 * on * _runs(ship, "ship/reactor"), lerpf(1.0, deep, 0.5))
	_layer("ship/cabin_air", dt, 0.4 * on * AudioMix.air_gain(AudioMix.SEA_AIR * room_air) * _runs(ship, "ship/cabin_air"))
	_layer("ship/cooler", dt, on * (0.15 + 0.4 * float(_own.get("heat", 0.0))) * _runs(ship, "ship/cooler"))
	_layer("air/roar", dt, on * AudioMix.roar(density, speed), 0.85 + 0.25 * AudioMix.roar(density, speed))
	_layer("air/whistle", dt, on * 0.5 * AudioMix.whistle(density, speed))
	_layer("air/entry", dt, on * AudioMix.entry(density, speed, float(ship.get("skin_temp", 0.0))))
	_layer("air/buffet", dt, on * _shake(ship))
	var turn: Vector3 = _axes(_pilot.get("rotate"))
	var slide: Vector3 = _axes(_pilot.get("translate"))
	var thin := 1.0 - 0.8 * AudioMix.air_gain(density)
	# Held keys count at once; the rest of what the thrusters do shows in how the ship moves.
	var keys := 0.0 if thrusting == 0.0 and lift > 0.05 else clampf(0.25 * turn.length() + 0.7 * slide.length(), 0.0, 0.7)
	_layer("ship/rcs_loop", dt, on * thin * maxf(thrusting, keys) * 0.6)
	for part: String in _moving:
		_moving[part] = maxf(_moving[part] - dt, 0.0)
	_layer("ship/gear_loop", dt, on * (0.7 if _moving["gear"] > 0.0 else 0.0))
	_layer("ship/panels_loop", dt, on * (0.6 if _moving["panels"] > 0.0 else 0.0))
	_layer("ship/flap_loop", dt, on * (0.35 if _moving["flaps"] > 0.0 else 0.0))


## How fast the engines turn: a little higher the harder they work.
func _turn() -> float:
	return 0.92 + 0.16 * maxf(throttle, lift)


## Damaged engines miss, more often the worse they are. Gives how bad it is, 0 to 1.
func _limp(dt: float) -> float:
	_sag = move_toward(_sag, 0.0, dt * 2.5)
	var hurt := 1.0 - running.get("engines", 1.0) as float
	if hurt < ROUGH or maxf(throttle, lift) < 0.05:
		return 0.0
	_miss -= dt
	if _miss <= 0.0:
		_miss = lerpf(7.0, 0.7, hurt) * randf_range(0.4, 1.6)
		_sag = lerpf(0.4, 1.0, hurt)
		director.play("engine/misfire", lerpf(-12.0, -3.0, hurt))
	return hurt


## 1 while a system runs, 0 once the Wick drive or a fight has stopped it.
func _runs(ship: Dictionary, system: String) -> float:
	return 0.0 if float(ship.get("dimmed", 0.0)) > WICK_STOPS[system] else running.get(system, 1.0)


## The main engines are louder in the engine room than on the bridge, and most of all aboard a long ship.
## 1 is a Tern's cockpit. Looked at from outside it stays as it is.
func _nearness() -> float:
	var ear := get_viewport().get_camera_3d()
	if ear == null or not _fitted or director.get_parent().get("outside") == true:
		return 1.0
	return clampf(loud * sqrt(36.0 / maxf(to_local(ear.global_position).distance_to(_main), 1.0)), 0.5, 1.5)


## Near a stall, and with the legs out too fast, the ship shakes. Not while the lift engines hold it up.
func _shake(ship: Dictionary) -> float:
	var push := AudioMix.pressure(density, speed)
	var legs: float = float(ship.get("gear", 0.0)) * smoothstep(3000.0, 9000.0, push)
	return clampf((0.8 if _own.get("stalling", false) and push > 100.0 and lift < 0.05 else 0.0) + legs * 0.7, 0.0, 1.0)


func _outside(dt: float, gain: float) -> void:
	_layer(maker + "/engine_out_near", dt, gain * loud * sqrt(throttle), deep * _turn(), &"main")
	_layer(maker + "/engine_out_far", dt, gain * loud * sqrt(throttle), deep * _turn(), &"main")
	_layer(maker + "/lift_out", dt, gain * loud * sqrt(lift), deep * _turn(), &"lift")


func _model() -> ShipModel:
	return director.stage.ships.get(director.ships.find_key(self)) if director and director.stage else null


## The middle of the ship's nozzles of one kind, in its own axes. Its origin if it has no model.
func _nozzles(kind: StringName) -> Vector3:
	var model := _model()
	var points := model.engine_points(kind) if model else ([] as Array[EnginePoint])
	var sum := Vector3.ZERO
	for p in points:
		sum += p.position
	return sum / maxf(points.size(), 1.0)


func _changes(ship: Dictionary, dt: float) -> void:
	if _was.is_empty():
		_lit = float(ship.get("throttle", 0.0)) > 0.004
		_hatch = _model().group_value(&"lift") if _model() else 0.0
		return
	# Holding speed and the autopilot give many short, weak pushes. Those are not a start each time.
	var power := float(ship.get("throttle", 0.0))
	_pushed = _pushed + dt if power > 0.12 else 0.0
	if not _lit and (power > 0.3 or _pushed > 0.3):
		_lit = true
		director.play("ship/burn_start" if _mode(ship) == "Travel" else maker + "/engine_start", -7.0)
	elif _lit and power < 0.004:
		_lit = false
		director.play(maker + "/engine_stop", -8.0)
	for part: String in ["gear", "panels"]:
		var now: float = ship.get(part, 0.0)
		var before: float = _was.get(part, 0.0)
		if before - now > 0.6 and AudioMix.pressure(density, speed) > 500.0: # torn off by the wind
			director.play("knock/hard", -2.0)
			director.play("ship/clank", -4.0)
		elif not is_equal_approx(now, before):
			_moving[part] = 0.2
			# The server may take back the first of a move it forbids. The end of that is no end.
			_travel[part] = _travel.get(part, 0.0) + absf(now - before)
			if (now >= 1.0 or now <= 0.0) and _travel[part] > 0.1:
				director.play("ship/panels_lock" if part == "panels" else "ship/gear_lock" if now >= 1.0 else "ship/gear_up_lock")
			if now >= 1.0 or now <= 0.0:
				_travel[part] = 0.0
	var model := _model()
	var hatch := model.group_value(&"lift") if model else 0.0
	if hatch != _hatch: # the covers of the lift engines
		_moving["panels"] = 0.2
		if hatch <= 0.0 or hatch >= 1.0:
			director.play("ship/panels_lock", -5.0)
	_hatch = hatch
	var flaps: Array = ship.get("flaps", [0, 0])
	var old: Array = _was.get("flaps", [0, 0])
	if absf(flaps[0] - old[0]) + absf(flaps[1] - old[1]) > 0.01:
		_moving["flaps"] = 0.2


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
