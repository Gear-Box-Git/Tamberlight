extends SceneTree
## godot --headless --path client -s res://audio/tests/place_test.gd
## Walks a pretend player round the real places and works their real doors, and checks what is heard and where.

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
	var me := {"id": 1, "air_density": 0.0, "person": {"helmet_on": false}, "own_ship": {}, "pilot": {}}
	var in_ship := -1
	var at := {}
	func local_state() -> Dictionary: return me
	func ship_of(_id: int) -> int: return in_ship
	func transform_of(id: int) -> Transform3D: return Transform3D(Basis(), at.get(id, Vector3.ZERO))


## Holds the drawn things, as boot/entities.gd does.
class Stage:
	extends Node3D
	var nodes := {}
	var ships := {}
	var people := {}
	var crates := {}
	var places := {}
	var seats := {}


class Main:
	extends Node3D
	var entities: Node3D


const HOME := 100
const NEXT := 101
const TOWN := 102
const HALL := 103
const PIT := 104
const BAY := 105
const WRECK := 106
const SHIP := 10
const FAR := Vector3(0, 0, 5000)

var bad := 0
var checks := 0
var game := FakeGame.new()
var stage := Stage.new()
var d := AudioDirector.new()
var rooms: PlaceSound
var doors: DoorSound


func ok(good: bool, what: String) -> void:
	checks += 1
	if not good:
		bad += 1
		printerr("FAIL ", what)


func _initialize() -> void:
	_run.call_deferred()
	# A script error stops _run half way, so never wait for ever.
	create_timer(55.0).timeout.connect(func() -> void: quit(1))


## Moves time on without waiting for it, doors and all.
func run_for(seconds: float) -> void:
	for i in int(seconds * 30.0):
		for t in get_processed_tweens():
			t.custom_step(1.0 / 30.0)
		for p: Place in stage.places.values():
			p._process(1.0 / 30.0)
		for s: ShipModel in stage.ships.values():
			s._process(1.0 / 30.0)
		d._process(1.0 / 30.0)


func add_place(id: int, file: String, at: Vector3) -> Place:
	var p := Place.new()
	p.place = file
	stage.add_child(p)
	p.position = at
	stage.places[id] = p
	if file == "vantry":
		p.add_child(Tram.new())
	return p


## The player's feet, in a place's own metres.
func stand(id: int, x: float, y: float, z: float) -> void:
	game.at[1] = stage.places[id].to_global(Vector3(x, y, z))
	stage.people[1].position = game.at[1]
	game.me["air_density"] = 1.5 if id in [TOWN, HALL, PIT, WRECK] else 0.0
	run_for(0.5)


func turn(id: int, points: Array, open: float) -> void:
	for p: String in points:
		if stage.places.has(id):
			stage.places[id].set_point(p, open)
		else:
			stage.ships[id].set_door(p, open > 0.5)
		# The server's word reaches the sound before the drawn door has moved at all.
		game.event.emit({"type": "PointChanged", "target": id, "point": p, "open": open})


## Recordings playing now, by the file's name, and where.
func playing() -> Dictionary:
	var out := {}
	for p: AudioStreamPlayer3D in d._placed:
		if p.playing:
			out[p.stream.resource_path.trim_prefix("res://assets/audio/").trim_suffix(".ogg")] = p.global_position
	return out


func hush() -> void:
	for p: Node in d._placed:
		p.stop()


func _run() -> void:
	var errors := Errors.new()
	OS.add_logger(errors)
	var main := Main.new()
	main.entities = stage
	root.add_child(main)
	main.add_child(stage)
	main.add_child(game)
	var body := Node3D.new()
	stage.add_child(body)
	stage.people[1] = body
	add_place(HOME, "corrin_hangar", Vector3.ZERO)
	add_place(NEXT, "corrin_hangar", Vector3(200, 0, 0))
	add_place(TOWN, "vantry", FAR)
	add_place(HALL, "vantry_hall", FAR)
	add_place(PIT, "pit_medium", FAR + Vector3(-533, 0, 60))
	add_place(BAY, "bay_small", Vector3(400, 0, 0))
	add_place(WRECK, "wreck_half_measure", Vector3(600, 0, 0))
	main.add_child(d)
	d.set_process(false)
	d.listen_to(game)
	for part in d.parts:
		if part is PlaceSound:
			rooms = part
		elif part is DoorSound:
			doors = part
	_settle()
	_rooms()
	_great_door()
	_small_doors()
	_case()
	_lift()
	_bays()
	_ship()
	_spots()
	game.disconnected.emit("")
	ok(doors._moves.is_empty() and rooms._spots.is_empty() and d._bed == "", "leaving the game leaves nothing behind")
	main.free()
	SoundBank._shared = null
	OS.remove_logger(errors)
	ok(errors.seen.is_empty(), "no errors: " + "\n".join(errors.seen))
	print("OK %d checks" % checks if bad == 0 else "%d of %d checks failed" % [bad, checks])
	await Ears.let_go(self)
	quit(1 if bad > 0 else 0)


func _settle() -> void:
	game.event.emit({"type": "PointChanged", "target": HOME, "point": "door_main_1", "open": 1.0})
	run_for(0.3)
	game.event.emit({"type": "PointChanged", "target": HOME, "point": "door_main_1", "open": 1.0})
	ok(doors._moves.is_empty() and playing().is_empty(), "how doors stand on joining makes no sound")
	run_for(1.5)


func _rooms() -> void:
	for want: Array in [
			[HOME, -18, 0, 26, "hangar", true], [HOME, 27, 0, 20, "flat", true], [HOME, 21, 4, -4, "hangar", true], [HOME, 26, 4, 3.2, "hangar", true],
			[HOME, 0, 0, -45, "", false], [TOWN, 0, 0, 10, "vantry_pad", false], [TOWN, 2, 0, 142, "vantry_pad", false],
			[TOWN, 60, 0.3, 0, "vantry_street", false], [TOWN, 69, 0.3, 6, "clinic", true], [TOWN, 55, 0, 54, "canyon", false], [TOWN, 55, -80, 54, "canyon", false]]:
		stand(want[0], want[1], want[2], want[3])
		ok(d._bed == want[4] and d.room_air == want[5], "%s at %s: '%s', air %s" % [stage.places[want[0]].place, want.slice(1, 4), d._bed, d.room_air])
	stand(HOME, 27, 0, 14.6)
	var changes := 0
	var last := d._bed
	for i in 20:
		stand(HOME, 22.4 + 0.3 * (i % 2), 0, 14.6)
		changes += int(d._bed != last)
		last = d._bed
	ok(changes <= 1, "standing in the doorway does not flicker: %d changes" % changes)


## The new places: a lift car and the bay round it, and the hall and pits that stand inside Vantry's canyon.
func _bays() -> void:
	for want: Array in [
			[BAY, 0, 0, 0, "hangar", true], [BAY, 0, 0, 18, "flat", true], [PIT, 0, 0, 0, "hangar", false], [PIT, 0, 0, 32.8, "flat", true],
			[HALL, 40, 0, -55, "ring_hall", false], [HALL, 49.5, 0, -41.6, "flat", true], [TOWN, 60, 0.3, 0, "vantry_street", false]]:
		stand(want[0], want[1], want[2], want[3])
		ok(d._bed == want[4] and d.room_air == want[5], "%s at %s: '%s', air %s" % [stage.places[want[0]].place, want.slice(1, 4), d._bed, d.room_air])


func _great_door() -> void:
	stand(HOME, 0, 0, 0)
	hush()
	var leaves := ["door_main_1", "door_main_2", "door_main_3", "door_main_4", "door_main_5"]
	turn(HOME, leaves, 1.0)
	run_for(2)
	ok(doors._moves.size() == 1, "five leaves are one door")
	var m: DoorSound.Move = doors._moves.values()[0]
	ok(m.layer.player.playing and m.layer.level > 0.9, "the great door hums while it moves")
	ok(absf(m.anchor.global_position.x) < 0.5 and m.anchor.global_position.z < -32.0, "in the middle of the doorway: %s" % m.anchor.global_position)
	ok(playing().is_empty(), "nobody pressed anything, and it has not landed yet")
	turn(HOME, leaves, 0.0)
	ok(doors._moves.size() == 1 and m.layer.level < 0.5, "turned round half way, it is still one door")
	run_for(3.5)
	ok("door/hangar_end" in playing(), "it lands when the drawn door does")
	ok(doors._moves.is_empty(), "and the hum stops")
	hush()
	stand(NEXT, 0, 0, 0)
	turn(HOME, leaves, 1.0)
	run_for(1)
	ok(doors._moves.values()[0].layer.level == 0.0, "the next hangar does not hear it through space")
	stand(HOME, 0, 0, -60)
	ok(doors._moves.values()[0].layer.level == 0.0, "nor does anyone outside in vacuum")
	run_for(15)
	ok(playing().is_empty() and doors._moves.is_empty(), "and it ends in silence")


func _small_doors() -> void:
	stand(HOME, 21.5, 0, 14.6)
	hush()
	turn(HOME, ["door_flat"], 1.0)
	var heard := playing()
	ok("door/shop" in heard and heard["door/shop"].distance_to(Vector3(22.8, 1.2, 14.6)) < 0.6, "the flat's door is heard at the flat's door: %s" % heard)
	ok(heard.keys().any(func(k: String) -> bool: return k.begins_with("use/button")), "and the button under the hand")
	run_for(2)
	stand(TOWN, 60, 0.3, 0)
	hush()
	turn(TOWN, ["door_clinic"], 1.0)
	heard = playing()
	ok(heard.keys() == ["door/shop"] and heard["door/shop"].distance_to(FAR + Vector3(69, 1.4, 3)) < 0.6, "the clinic's, opened by someone else: %s" % heard)
	run_for(2)


## The lid of a case is drawn twice, shut and open, so there is no leaf to carry the sound.
func _case() -> void:
	stand(WRECK, -4.6, -0.2, -2)
	run_for(1) # what a place holds on coming into sight is no news
	hush()
	game.event.emit({"type": "PointChanged", "target": WRECK, "point": "term_find_1", "open": 1.0}) # as in the game, before it is drawn open
	var heard := playing()
	var lever := heard.keys().filter(func(k: String) -> bool: return k.begins_with("use/lever"))
	ok(lever.size() == 1 and heard[lever[0]].distance_to(stage.places[WRECK].to_global(Vector3(-5.7, -0.2, -1.8))) < 2.0, "a case in a wreck is heard as it opens: %s" % heard)
	run_for(2)


func _lift() -> void:
	stand(HOME, 22.2, 0, 3.2)
	hush()
	turn(HOME, ["lift_freight"], 1.0)
	run_for(1)
	var m: DoorSound.Move = doors._moves.values()[0]
	var low := m.anchor.global_position
	run_for(5)
	var high := m.anchor.global_position
	ok(m.layer.player.stream.resource_path.ends_with("lift/loop.ogg") and high.y - low.y > 2.0, "the hum rides up with the lift: %.1f m" % (high.y - low.y))
	run_for(2.5)
	ok("lift/stop" in playing() and doors._moves.is_empty(), "and it stops at the top")


func _ship() -> void:
	var tern := ShipModel.create("tern")
	stage.add_child(tern)
	stage.ships[SHIP] = tern
	stand(HOME, 9, 0, 0)
	hush()
	turn(SHIP, ["door_cargo"], 1.0)
	ok(doors._moves.is_empty() and playing().is_empty(), "a ship coming into view swings no doors")
	tern.set_group(&"door_cargo", 0.0)
	run_for(1.5)
	turn(SHIP, ["door_cargo"], 1.0)
	run_for(3)
	var m: DoorSound.Move = doors._moves.values()[0]
	ok(m.layer.level > 0.9 and m.anchor.global_position.distance_to(Vector3(-2.63, -0.98, -9)) < 0.1, "the ramp whirs at the ramp: %s" % m.anchor.global_position)
	run_for(3.3)
	ok("door/ramp_end" in playing(), "and meets the ground after its six seconds")
	hush()
	turn(SHIP, ["door_galley"], 1.0)
	ok(playing().has("door/ship_open"), "a cabin door is one short sound")
	game.in_ship = SHIP
	run_for(1)
	ok(d._bed == "hangar" and rooms.open_ship, "with the ramp down a little of the hangar comes in")
	turn(SHIP, ["door_cargo"], 0.0)
	run_for(7)
	ok(d._bed == "" and not d.room_air, "and is shut out with it")
	ok(rooms.loss_to(Vector3(0, 5, -33)) == PlaceSound.HULL, "a sound in the hangar is dulled by the hull")
	game.in_ship = -1


func _spots() -> void:
	var home: Place = stage.places[HOME]
	stand(HOME, 9, 0, 27)
	if SoundBank.shared().has("place/vent"):
		var fans := rooms._spots.filter(func(s: PlacedSound) -> bool: return s.is_processing() and s.sound == "place/vent").size()
		ok(fans > 0 and fans < 14, "only the near fans run: %d" % fans)
	var bench: PlacedSound = rooms._spots[0]
	var busy := 0
	var idle := 0
	for t in range(0, 120, 3):
		home.run_to(t, game.at[1])
		run_for(0.3)
		var there: bool = home.residents._who.any(func(w: Dictionary) -> bool: return w.pose.vel == Vector3.ZERO and w.pose.at.distance_to(Vector3(9.6, 0, 30.2)) < 0.1)
		ok(there == bench.is_processing(), "the bench is heard when someone is at it, second %d" % t)
		busy += int(there)
		idle += int(not there)
	ok(busy > 5 and idle > 5, "and they come and go")
	_effects()
	var town: Place = stage.places[TOWN]
	town.run_to(10, game.at[1])
	stand(TOWN, 60, 0.3, 0)
	run_for(3)
	var street := rooms._crowd_level
	ok(street > 0.2 and rooms._crowd.player.playing, "voices in the street: %.2f" % street)
	stand(TOWN, 2, 0, 142)
	ok(rooms._crowd_level == 0.0, "and none on the empty far pad")
	stand(TOWN, 5, 0, 78)
	var car: PlacedSound = rooms._spots.filter(func(s: PlacedSound) -> bool: return s.get_parent().name == "tram_car_1")[0]
	var tram: Tram = town.get_node("tram")
	var at_stop := 0
	var moving := 0
	for i in 60 * 30:
		var t := 5.0 + i / 30.0
		tram.run_to(t)
		var already := car.at_second() >= 0.0 # what began under way plays out
		car._process(1.0 / 30.0)
		if car.at_second() >= 0.0 and not already:
			var stands: bool = TramLine.doors(t)[0] == 1.0
			at_stop += int(stands)
			moving += int(not stands)
	ok(moving > 0 and (at_stop == 0), "a car begins to be heard under way, not at its stop: %d %d" % [at_stop, moving])
	var drawn: Vector3 = town.to_global(TramLine.cars(5.0 + (60 * 30 - 1) / 30.0)[0].origin)
	ok(car.global_position.distance_to(drawn) < 6.0, "and from the car: %.1f m" % car.global_position.distance_to(drawn))


func _effects() -> void:
	for made: Node3D in [PlaceVfx.steam_vent(), PlaceVfx.street_dust()]:
		var g: GPUParticles3D = made.get_child(0)
		var full := g.amount
		var cover := []
		for q in 4:
			PlaceVfx.set_quality(made, q)
			var density: Variant = g.material_override.get_shader_parameter("density")
			if density != null:
				cover.append(pow(1.0 - density, float(PlaceVfx.COUNT[q])))
		ok(g.amount > full, made.name + ": better settings draw more particles")
		ok(cover.all(func(c: float) -> bool: return absf(c - cover[2]) < 0.001), "%s hides the same at every setting" % made.name)
		PlaceVfx.run(made, false)
		ok(not g.emitting, made.name + " can be stopped")
		made.free()
