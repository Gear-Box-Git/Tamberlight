extends "res://audio/tests/place_test.gd"
## godot --headless --path client -s res://audio/tests/weather_test.gd
## Puts a player in each kind of storm and checks what is heard of it, and that thunder comes as late as it is far off.

var main := Main.new()
var world: World
var sound: WeatherSound
## Everything that was started, as [id, seconds since the last look].
var began: Array[Array] = []
var clock := 0.0


func _run() -> void:
	# The real drawing of the world is not needed, only its word for what the weather is like.
	world = load("res://world/world.gd").new()
	main.entities = stage
	root.add_child(main)
	var holder := Holder.new()
	root.add_child(holder)
	holder.entities = stage
	holder.world = world
	var camera := Camera3D.new()
	holder.add_child(camera)
	camera.make_current()
	holder.add_child(stage)
	holder.add_child(game)
	stage.people[1] = Node3D.new()
	stage.add_child(stage.people[1])
	holder.add_child(d)
	d.set_process(false)
	d.listen_to(game)
	sound = d.parts.filter(func(p: Node) -> bool: return p is WeatherSound)[0]
	_kinds()
	_sparks()
	_thunder()
	world.free()
	print("OK %d checks" % checks if bad == 0 else "%d of %d checks failed" % [bad, checks])
	await Ears.let_go(self)
	quit(1 if bad > 0 else 0)


class Holder:
	extends Node3D
	var entities: Node3D
	var world: World


## Moves time on and writes down which placed sounds begin.
func go(seconds: float) -> void:
	for i in int(seconds * 30.0):
		clock += 1.0 / 30.0
		sound.hear(1.0 / 30.0, game.me)
		for p: Node in d._placed:
			if p.playing:
				began.append([p.stream.resource_path.get_file().get_slice(".", 0), clock, p.volume_db, p.global_position])
				p.stop()


func level(id: String) -> float:
	return sound._loops[id].level if sound._loops.has(id) else 0.0


func air(density: float, kind: int, dust: float) -> void:
	world.surroundings = {"planet": 2, "air_density": density, "wind": Vector3(24, 0, 0), "dust": dust, "storm_kind": kind, "sound_speed": 250.0, "strikes": []}


func _kinds() -> void:
	d.helmet = true
	air(1.6, 0, 1.0)
	go(6.0)
	ok(level("weather/storm") > 0.8 and level("weather/grit") > 0.2 and level("weather/snow") == 0.0, "dust roars, and hisses on the helmet")
	air(0.7, 1, 1.0)
	go(6.0)
	ok(level("weather/snow") > 0.5 and level("weather/storm") == 0.0 and level("weather/filings") == 0.0, "an ice storm has a voice of its own: %.2f" % level("weather/snow"))
	air(0.047, 2, 1.0)
	go(6.0)
	var loudest := maxf(level("weather/storm"), level("weather/snow"))
	ok(loudest == 0.0 and level("weather/wind") < 0.25, "on Hale there is hardly any air to roar: wind %.2f" % level("weather/wind"))
	ok(level("weather/filings") > 0.1 and level("weather/filings") < 0.4, "but filings tick on the helmet: %.2f" % level("weather/filings"))
	d.room_air = true
	go(6.0)
	ok(level("weather/filings") == 0.0, "and not in a room")
	d.room_air = false
	air(1.6, 0, 0.0)
	go(6.0)
	ok(level("weather/storm") == 0.0 and level("weather/filings") == 0.0, "clear weather has no storm in it")


func _sparks() -> void:
	began.clear()
	air(0.047, 2, 1.0)
	go(40.0)
	var sparks := began.filter(func(b: Array) -> bool: return b[0] == "static")
	ok(sparks.size() >= 5 and sparks.size() < 40, "static now and then: %d in 40 s" % sparks.size())
	ok(sparks.all(func(b: Array) -> bool: return b[3].length() < 2.5), "at arm's length")
	began.clear()
	air(1.6, 0, 1.0)
	go(20.0)
	ok(began.filter(func(b: Array) -> bool: return b[0] == "static").is_empty(), "and only in metal dust")


func flash(id: int, at: Vector3) -> Dictionary:
	return {"id": id, "at": at, "age": 0.0, "light": 1.0, "power": 1.0, "bolt": true}


## When the thunder of a flash comes, its sound, loudness and place.
func after(id: int, at: Vector3, seconds: float) -> Array:
	began.clear()
	clock = 0.0
	# The world tells of a flash for a good half second, and it must count once.
	world.surroundings["strikes"] = [flash(id, at)]
	go(0.6)
	world.surroundings["strikes"] = []
	go(seconds)
	return began.filter(func(b: Array) -> bool: return b[0].begins_with("thunder"))


func _thunder() -> void:
	air(1.6, 0, 0.0)
	go(4.0)
	var near := after(1, Vector3(3000, 0, 0), 20.0)
	ok(near.size() == 1 and near[0][0] == "thunder" and absf(near[0][1] - 12.0) < 0.2, "three kilometres take twelve seconds: %s" % [near])
	var far := after(2, Vector3(0, 0, -10000), 60.0)
	ok(far.size() == 1 and far[0][0] == "thunder_far" and absf(far[0][1] - 40.0) < 0.2, "ten take forty, and only the low end arrives: %s" % [far])
	ok(far[0][2] < near[0][2] - 3.0, "it is fainter as well")
	ok(near[0][3].x > 10.0 and far[0][3].z < -10.0, "each comes from its own side")
	ok(after(3, Vector3(25000, 0, 0), 120.0).is_empty(), "past eighteen nothing is heard")
	world.surroundings["strikes"] = [flash(4, Vector3(5000, 0, 0))]
	go(0.5)
	sound.forget()
	ok(after(5, Vector3(90000, 0, 0), 30.0).is_empty(), "nor what belongs to a world that was left")
	air(0.0, 0, 0.0)
	go(4.0)
	ok(after(6, Vector3(2000, 0, 0), 20.0).is_empty(), "nor anything without air")
