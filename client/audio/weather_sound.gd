class_name WeatherSound
extends SoundPart
## Wind, gusts, storms and their thunder, blown dust, caves and water, wherever the player's ears are.

## Behind walls or a hull this much of the wind is left.
const INDOORS := 0.12
const ABOARD := 0.35
const OPEN_SHIP := 0.6
## Outdoor places have a background of their own, with some wind in it.
const OVER_BED := 0.6
## Oru's own background is a recording of a fresh wind. In still air it is this much softer, decibels.
const STILL := -13.0
## A ship this fast hears its own airflow, not the weather, m/s.
const FLYING := 15.0
## What roars in each kind of storm (World.STORMS). Metal dust only blows on Hale, where there is next to no air to roar:
## what is heard there is what strikes the helmet, which needs none.
const STORMS: Array[String] = ["weather/storm", "weather/snow", ""]
const METAL := 2
const TOUCHED := 0.3
## Thunder is not heard from further off than this, metres, and past NEAR_THUNDER only its low end is left.
const THUNDER := 18000.0
const NEAR_THUNDER := 5000.0
const SIDES: Array[Vector3] = [Vector3.UP, Vector3.RIGHT, Vector3.LEFT, Vector3.FORWARD, Vector3.BACK]

var wind := 0.0
var _loops: Dictionary[String, LoopLayer] = {}
var _gust := 8.0
var _drip := 5.0
## How far the player is under a roof and between walls that no room is written down for, such as a base, 0 to 1.
var _shelter := 0.0
var _walled := 0.0
var _feel := 0.0
var _side := 0
var _sides := 0
var _caves: CaveView
var _rooms: PlaceSound
var _search := 0.0
var _spark := 3.0
var _seen: Array[int] = []  # flashes that have been counted
## Thunder under way: seconds left, metres, and the side it comes from.
var _rolling: Array[Array] = []


func forget() -> void:
	wind = 0.0
	_rolling.clear()


func hear(dt: float, me: Dictionary) -> void:
	var world: Variant = director.get_parent().get("world")
	var around: Dictionary = world.surroundings if world is World and me.has("id") else {}
	var cave := _cave(dt)
	var under: bool = cave.get("under_water", false)
	var air := AudioMix.air_gain(float(around.get("air_density", 0.0)))
	var blowing: Vector3 = around.get("wind", Vector3.ZERO)
	var dust := float(around.get("dust", 0.0))
	_feel_walls(dt, me)
	var reach := _reach() * (0.0 if under else 1.0)
	var open := reach * air
	# The wind itself wanders over seconds; ease the steps between places.
	wind = lerpf(wind, blowing.length() * float(cave.get("wind", 1.0)), 1.0 - exp(-dt * 0.8))
	var strength := smoothstep(1.0, 22.0, wind)
	var dull := 0.8 if director.aboard >= 0 or director.room_air or _shelter > 0.5 else 1.0
	_layer("weather/wind", sqrt(strength) * 0.8 * open * (OVER_BED if director._bed != "" else 1.0), dt, dull * (0.85 + 0.35 * strength))
	var country: LoopLayer = director._beds.get("oru_wind")
	if country:
		country._gain = SoundBank.shared().items["bed/oru_wind"]["gain"] + STILL * (1.0 - smoothstep(0.5, 9.0, wind)) + linear_to_db(lerpf(1.0, INDOORS, _shelter))
	var storm := smoothstep(0.35, 0.9, dust)
	var kind: int = around.get("storm_kind", 0)
	for i in STORMS.size():
		if STORMS[i] != "":
			_layer(STORMS[i], storm * open if i == kind else 0.0, dt, dull)
	# Dust hisses on a helmet or a hull. A room's roof is too thick for it.
	var skin := director.helmet or director.aboard >= 0
	var struck := dust * smoothstep(3.0, 14.0, wind) if skin and not director.room_air and _shelter < 0.5 else 0.0
	_layer("weather/grit", struck * open * 0.7 if kind != METAL else 0.0, dt)
	_layer("weather/filings", struck * reach * maxf(air, TOUCHED) if kind == METAL else 0.0, dt)
	_sparks(dt, storm * (1.0 - _shelter) if kind == METAL and director.aboard < 0 and not director.room_air and not under else 0.0, air)
	_thunder(dt, around, open)
	_layer("bed/cave", smoothstep(0.2, 0.9, float(cave.get("darkness", 0.0))) * air * (0.0 if under or director.aboard >= 0 else 1.0), dt)
	_layer("swim/under", 0.8 if under else 0.0, dt)
	_now_and_then(dt, strength * open, cave, under)


## Static jumps across a suit in metal dust, at arm's length.
func _sparks(dt: float, charge: float, air: float) -> void:
	_spark -= dt * charge
	var camera := get_viewport().get_camera_3d()
	if _spark > 0.0 or camera == null or not SoundBank.shared().has("weather/static"):
		return
	_spark = randf_range(1.2, 6.0)
	var way := Vector3(randf_range(-1.0, 1.0), randf_range(-0.8, 0.3), randf_range(-1.0, 0.4)).normalized()
	director.play_at("weather/static", camera.global_position + camera.global_basis * way * randf_range(0.6, 1.8), AudioMix.to_db(maxf(air, TOUCHED)), 0.1)


## Every flash is followed by its thunder, as late as it is far off. Air wears the high notes off it on the way.
func _thunder(dt: float, around: Dictionary, open: float) -> void:
	for strike: Dictionary in around.get("strikes", []):
		if int(strike.id) not in _seen:
			_seen.append(int(strike.id))
			if _seen.size() > 20:
				_seen.pop_front()
			var away := (strike.at as Vector3).length()
			if away < THUNDER:
				_rolling.append([away / maxf(float(around.get("sound_speed", 260.0)), 50.0) - float(strike.age), away, (strike.at as Vector3) / maxf(away, 1.0), float(strike.power)])
	for one in _rolling.duplicate():
		one[0] -= dt
		if one[0] > 0.0:
			continue
		_rolling.erase(one)
		var camera := get_viewport().get_camera_3d()
		var loud: float = open * one[3] * (1.0 - smoothstep(THUNDER * 0.6, THUNDER, one[1])) * pow(2000.0 / maxf(one[1], 1000.0), 0.7)
		if camera and loud > 0.01:
			director.play_at("weather/thunder" if one[1] < NEAR_THUNDER else "weather/thunder_far", camera.global_position + one[2] * 30.0, AudioMix.to_db(minf(loud, 1.0)), 0.06)


## How much of the weather gets to the player.
func _reach() -> float:
	if director.aboard >= 0:
		var ship := director.ships.get(director.aboard) as ShipSound
		var hull := OPEN_SHIP if _hall().open_ship else ABOARD
		return hull * (1.0 - smoothstep(FLYING * 0.3, FLYING, ship.speed)) if ship else hull
	return INDOORS if director.room_air else lerpf(1.0, INDOORS, _shelter)


## Looks for a roof now and then, and if there is one for the walls, one side a frame.
func _feel_walls(dt: float, me: Dictionary) -> void:
	_shelter = move_toward(_shelter, _walled, dt * 1.5)
	_feel -= dt
	var camera := get_viewport().get_camera_3d()
	if _feel > 0.0 or camera == null or not me.has("id") or not director._game.has_method("clear_way"):
		return
	if director.aboard < 0 and _hall().room.is_empty():
		var way: Vector3 = (director._game.call("transform_of", me["id"]) as Transform3D).basis * SIDES[_side]
		var met := _meets(camera.global_position, way)
		if _side > 0:
			_sides += int(met)
		if met or _side > 0:
			_side += 1
			if _side < SIDES.size():
				return
	_walled = smoothstep(1.0, 3.0, _sides)
	_side = 0
	_sides = 0
	_feel = 0.4


## Whether a wall or roof stands within eight metres that way. The game only feels a few metres at a time.
func _meets(from: Vector3, way: Vector3) -> bool:
	for piece in 3:
		if float(director._game.call("clear_way", from + way * 2.7 * piece, way * 2.7, 0.05)) < 1.0:
			return true
	return false


func _hall() -> PlaceSound:
	if _rooms == null:
		for p in director.parts:
			if p is PlaceSound:
				_rooms = p
	return _rooms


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
