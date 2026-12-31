class_name WeatherSound
extends SoundPart
## Wind, gusts, storms, blown dust, caves and water, wherever the player's ears are.

## Behind walls or a hull this much of the wind is left.
const INDOORS := 0.12
const ABOARD := 0.35
## Outdoor places have a background of their own, with some wind in it.
const OVER_BED := 0.6
## A ship this fast hears its own airflow, not the weather, m/s.
const FLYING := 15.0

var wind := 0.0
var _loops: Dictionary[String, LoopLayer] = {}
var _gust := 8.0
var _drip := 5.0
var _caves: CaveView
var _search := 0.0


func forget() -> void:
	wind = 0.0


func hear(dt: float, me: Dictionary) -> void:
	var world: Variant = director.get_parent().get("world")
	var around: Dictionary = world.surroundings if world is World and me.has("id") else {}
	var cave := _cave(dt)
	var under: bool = cave.get("under_water", false)
	var air := AudioMix.air_gain(float(around.get("air_density", 0.0)))
	var blowing: Vector3 = around.get("wind", Vector3.ZERO)
	var dust := float(around.get("dust", 0.0))
	var reach := _reach() * (0.0 if under else 1.0)
	var open := reach * air
	# The wind itself wanders over seconds; ease the steps between places.
	wind = lerpf(wind, blowing.length() * float(cave.get("wind", 1.0)), 1.0 - exp(-dt * 0.8))
	var strength := smoothstep(1.0, 22.0, wind)
	var dull := 0.8 if director.aboard >= 0 or director.room_air else 1.0
	_layer("weather/wind", sqrt(strength) * 0.8 * open * (OVER_BED if director._bed != "" else 1.0), dt, dull * (0.85 + 0.35 * strength))
	var storm := smoothstep(0.35, 0.9, dust)
	_layer("weather/storm", storm * open, dt, dull)
	# Dust hisses on a helmet or a hull. A room's roof is too thick for it.
	var skin := director.helmet or director.aboard >= 0
	_layer("weather/grit", dust * smoothstep(3.0, 14.0, wind) * open * 0.7 if skin and not director.room_air else 0.0, dt)
	_layer("bed/cave", smoothstep(0.2, 0.9, float(cave.get("darkness", 0.0))) * air * (0.0 if under or director.aboard >= 0 else 1.0), dt)
	_layer("swim/under", 0.8 if under else 0.0, dt)
	_now_and_then(dt, strength * open, cave, under)


## How much of the weather gets to the player.
func _reach() -> float:
	if director.aboard >= 0:
		var ship := director.ships.get(director.aboard) as ShipSound
		return ABOARD * (1.0 - smoothstep(FLYING * 0.3, FLYING, ship.speed)) if ship else ABOARD
	return INDOORS if director.room_air else 1.0


func _now_and_then(dt: float, blow: float, cave: Dictionary, under: bool) -> void:
	_gust -= dt * blow
	if _gust <= 0.0:
		_gust = randf_range(3.0, 9.0)
		if SoundBank.shared().has("weather/gust"):
			director.play("weather/gust", lerpf(-16.0, -3.0, blow))
	if cave.has("water") and not under and director.aboard < 0:
		_drip -= dt
		var camera := get_viewport().get_camera_3d()
		if _drip <= 0.0 and camera and SoundBank.shared().has("cave/drip"):
			_drip = randf_range(2.0, 11.0)
			var way := Vector3(randf_range(-1.0, 1.0), 0.0, randf_range(-1.0, 1.0)).normalized()
			director.play_at("cave/drip", camera.global_position + camera.global_basis * way * randf_range(4.0, 14.0), -4.0, 0.12)


## What the cave round the player is like: `cave`, `darkness`, `wind`, `under_water`, and `water` if it
## has a pool. Empty in the open, and until the game has caves at all.
func _cave(dt: float) -> Dictionary:
	if not is_instance_valid(_caves):
		_caves = null
		_search -= dt
		if _search > 0.0:
			return {}
		_search = 3.0
		for n in director.get_parent().get_children():
			if n is CaveView:
				_caves = n
		return {}
	var s: Dictionary = _caves.surroundings
	if not s.has("cave"):
		return {}
	var out := {"darkness": s["darkness"], "wind": s["wind"], "under_water": s["under_water"]}
	if _caves._dressed.get(s["cave"], {}).has("water"):
		out["water"] = true
	return out


func _layer(id: String, level: float, dt: float, pitch := 1.0) -> void:
	if not _loops.has(id):
		if level <= LoopLayer.SILENT or not SoundBank.shared().has(id):
			return
		_loops[id] = LoopLayer.new(self, id, false, 1.5, 1.5)
	_loops[id].to(level, dt, pitch)
