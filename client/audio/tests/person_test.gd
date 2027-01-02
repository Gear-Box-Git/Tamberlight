extends SceneTree
## godot --headless --path client -s res://audio/tests/person_test.gd
## Walks, drops, dresses and seats drawn people and checks what is heard. Quits with 1 on failure.

const DT := 1.0 / 60.0


class Errors:
	extends Logger
	var seen: Array[String] = []
	func _log_error(_f: String, file: String, line: int, code: String, why: String, _n: bool, _type: int, _t: Array[ScriptBacktrace]) -> void:
		seen.append("%s:%d %s %s" % [file, line, code, why])


class FakeGame:
	extends Node
	signal state_changed(id: int, state: Dictionary)
	var ships := {1: -1, 2: -1, 3: -1}
	var people: Dictionary
	func ship_of(id: int) -> int: return ships[id]
	func transform_of(id: int) -> Transform3D: return people[id].global_transform


class FakeStage:
	extends Node3D
	var people: Dictionary[int, Node3D] = {}
	var ships: Dictionary[int, ShipModel] = {}
	var places: Dictionary[int, Place] = {}
	var seams: Dictionary[String, Node3D] = {}


class FakeBoot:
	extends Node3D
	var entities := FakeStage.new()
	var world: World
	var outside := false
	func _init() -> void: add_child(entities)


## Writes down what is asked of it instead of playing it.
class Ear:
	extends AudioDirector
	var heard: Array[Dictionary] = []
	func play_at(id: String, at: Vector3, extra_db := 0.0, _spread := 0.04, _own := false) -> void: heard.append({"id": id, "at": at, "db": extra_db})
	func play(id: String, extra_db := 0.0) -> void: heard.append({"id": id, "at": Vector3.ZERO, "db": extra_db})


var bad := 0
var checks := 0
var boot := FakeBoot.new()
var game := FakeGame.new()
var ear := Ear.new()
var part: PersonSound
var last := 1
var me := {"id": 1, "person": {"carrying": null}, "own_person": null}


func ok(good: bool, what: String) -> void:
	checks += 1
	if not good:
		bad += 1
		printerr("FAIL ", what)


func _initialize() -> void:
	_run.call_deferred()


func person(id: int, at: Vector3) -> PersonRig:
	var rig := PersonRig.new()
	rig.auto_update = false
	rig.always_animate = true
	boot.entities.add_child(rig)
	boot.entities.people[id] = rig
	rig.set_look("res://assets/character/body_m.glb", "", false)
	rig.set_ground_probe(func(from: Vector3, way: Vector3) -> Dictionary:
		return {} if way.y >= 0.0 or from.y < 0.0 or from.y + way.y > 0.0 else {"position": from - way * (from.y / way.y), "normal": Vector3.UP})
	rig.set_motion(at, Basis(), Vector3.ZERO, 0, 0.0, 0.0)
	return rig


## Moves one person for some seconds and gives the sounds that begin with `kind`.
func go(id: int, seconds: float, speed: Vector3, stance: int, kind := "step/") -> Array[Dictionary]:
	if id != last:
		var stop: PersonRig = boot.entities.people[last]
		last = id
		stop.set_motion(stop.position, Basis(), Vector3.ZERO, 0, 0.0, 0.0)
		go(id, 1.0, Vector3.ZERO, 0)
	ear.heard.clear()
	var rig: PersonRig = boot.entities.people[id]
	for i in roundi(seconds / DT):
		rig.set_motion(rig.position + speed * DT, Basis(), speed, stance, 0.0, 0.0)
		for r: PersonRig in boot.entities.people.values():
			r.advance(DT)
		part.hear(DT, me)
	return ear.heard.filter(func(h: Dictionary) -> bool: return h.id.begins_with(kind))


func loud(heard: Array[Dictionary]) -> float:
	return heard.reduce(func(sum: float, h: Dictionary) -> float: return sum + h.db, 0.0) / maxi(heard.size(), 1)


func _run() -> void:
	var errors := Errors.new()
	OS.add_logger(errors)
	root.add_child(boot)
	root.add_child(game)
	boot.add_child(ear)
	ear.set_process(false)
	ear._game = game
	game.people = boot.entities.people
	ear.air_here = AudioMix.SEA_AIR
	part = ear.parts.filter(func(p: SoundPart) -> bool: return p is PersonSound)[0]
	var camera := Camera3D.new()
	camera.position.y = 1.6
	boot.add_child(camera)
	camera.make_current()
	for p: Array in [[1, Vector3.ZERO], [2, Vector3(4, 0, 0)], [3, Vector3(60, 0, 0)]]:
		person(p[0], p[1])
	_steps()
	_moves()
	_worn()
	_seats()
	_floors()
	part.forget()
	ok(part._near.is_empty(), "leaving the game lets go of everyone")
	boot.free()
	game.free()
	SoundBank._shared = null
	ok(errors.seen.is_empty(), "no errors: " + "\n".join(errors.seen))
	print("%s %d checks, %d failed" % ["OK" if bad == 0 else "BAD", checks, bad])
	await Ears.let_go(self)
	quit(1 if bad > 0 else 0)


func _steps() -> void:
	go(1, 1.5, Vector3.ZERO, 0)
	ok(go(1, 2.0, Vector3.ZERO, 0).is_empty(), "standing still is silent")
	go(1, 1.0, Vector3(0, 0, -1.5), 0)
	var walk := go(1, 5.0, Vector3(0, 0, -1.5), 0)
	ok(walk.size() >= 9 and walk.size() <= 12, "about two steps a second at a walk, not %d in five" % walk.size())
	ok(walk.all(func(h: Dictionary) -> bool: return h.id.ends_with("_walk") and absf(h.at.y) < 0.05), "walking, on the floor")
	var run := go(1, 5.0, Vector3(0, 0, 5.5), 0)
	ok(run.size() >= 16 and run.size() <= 19, "three and a half at a run, not %d in five" % run.size())
	ok(run.slice(2).all(func(h: Dictionary) -> bool: return h.id.ends_with("_run")), "running")
	ok(part.effort > 0.4, "running is hard work: %.2f" % part.effort)
	var crouch := go(1, 4.0, Vector3(0, 0, -1.0), 1)
	ok(crouch.size() > 4 and loud(crouch.slice(2)) < loud(walk) - 6.0, "crouched steps are quieter")
	go(1, 20.0, Vector3.ZERO, 0)
	ok(part.effort < 0.15, "and rest brings the breath back")
	boot.entities.people[1].set_motion(Vector3.ZERO, Basis(), Vector3.ZERO, 0, 0.0, 0.0)
	go(1, 0.5, Vector3.ZERO, 0)
	var other := go(2, 3.0, Vector3(0, 0, -1.5), 0)
	ok(other.size() >= 5 and other.all(func(h: Dictionary) -> bool: return absf(h.at.x - 4.0) < 0.4), "others are heard where they are")
	ok(loud(other.slice(1)) > loud(walk), "one's own steps are a little quieter")
	ok(go(3, 2.0, Vector3(0, 0, -1.5), 0).is_empty(), "far away is not heard")
	ear.air_here = 0.0
	ok(go(2, 2.0, Vector3(0, 0, 1.5), 0).is_empty() and not go(1, 2.0, Vector3(0, 0, 1.5), 0).is_empty(), "without air only one's own feet")
	ear.air_here = AudioMix.SEA_AIR
	game.ships[2] = 7
	ok(go(2, 2.0, Vector3(0, 0, -1.5), 0).is_empty(), "not through a hull")
	game.ships[2] = -1


func _moves() -> void:
	var landed: Array[float] = []
	for speed: float in [3.0, 6.0]:
		ok(go(1, 0.1, Vector3(0, 3, 0), 2).size() == 1, "one push-off")
		var rig: PersonRig = boot.entities.people[1]
		ok(go(1, 0.6, Vector3(0, -speed, 0), 2).is_empty(), "no steps in the air")
		rig.set_motion(Vector3.ZERO, Basis(), Vector3.ZERO, 0, 0.0, 0.0)
		var down := go(1, 1.0, Vector3.ZERO, 0, "step/")
		ok(down.size() > 0 and down[0].id.ends_with("_land") and down.filter(func(h: Dictionary) -> bool: return h.id.ends_with("_land")).size() == 1, "one landing")
		landed.append(down[0].db)
	ok(landed[1] > landed[0] + 2.0, "a longer fall lands harder")
	ok(go(1, 1.1, Vector3(0, 0.9, 0), 3, "foot/ladder").size() == 3, "a rung each 0.3 m")
	ok(go(1, 1.0, Vector3(0, 2.5, 0), 3, "foot/ladder").is_empty(), "no rungs when pulling up over an edge")
	ok(go(1, 3.0, Vector3(0, 0, -1), 5).is_empty(), "no steps when floating")
	ok(go(1, 0.1, Vector3(0, 0, 0.5), 5, "foot/grab").size() == 1, "a hand on the wall that stops you")
	go(1, 1.0, Vector3.ZERO, 5)
	ok(go(1, 1.0, Vector3(0, 0, 0.2), 5, "suit/").is_empty(), "drifting needs no jets")
	var puffs := 0
	for i in 10:
		puffs += go(1, 0.1, Vector3(0, 0, 0.2 + 0.3 * i), 5, "suit/jet").size()
	ok(puffs in [2, 3], "a push in mid air is a few puffs")
	boot.entities.people[1].set_motion(Vector3.ZERO, Basis(), Vector3.ZERO, 0, 0.0, 0.0)
	ok(go(1, 1.0, Vector3.ZERO, 0, "foot/mag").size() == 1, "boots take hold when weight comes back")


func body(helmet: bool, tool: Variant, on: bool) -> void:
	game.state_changed.emit(2, {"person": {"helmet_on": helmet, "tool": tool, "tool_on": on, "carrying": null}})


func _worn() -> void:
	body(true, null, false)
	ok(go(2, 1.0, Vector3.ZERO, 0, "").is_empty(), "what someone already wears makes no sound")
	var bank := SoundBank.shared()
	body(false, null, false)
	ok(go(2, 0.5, Vector3.ZERO, 0, "foot/helmet_off").size() == int(bank.has("foot/helmet_off")), "helmet off, once")
	body(false, "Drill", true)
	ok(go(2, 0.5, Vector3.ZERO, 0, "tool/out").size() == int(bank.has("tool/out")), "tool out, once")
	var them: PersonSound.Near = part._near.filter(func(n: PersonSound.Near) -> bool: return n.id == 2)[0]
	if bank.has("tool/drill"):
		ok(them.loop.player.playing and them.loop.player.global_position.distance_to(them.rig.global_position) < 1.8, "the drill runs, in the hand")
		body(false, "Drill", false)
		go(2, 0.5, Vector3.ZERO, 0)
		ok(not them.loop.player.playing, "and stops")
	body(false, null, false)
	ok(go(2, 0.5, Vector3.ZERO, 0, "tool/away").size() == int(bank.has("tool/away")), "tool away")


func _seats() -> void:
	go(1, 0.1, Vector3.ZERO, 0)
	ear.heard.clear()
	part.on_event({"type": "Seated", "who": 1, "ship": 9, "seat": "seat_pilot"})
	ok(ear.heard.map(func(h: Dictionary) -> String: return h.id) == ["use/seat_in"], "into the seat")
	ok(go(1, 1.0, Vector3.ZERO, 6, "use/harness").size() == 1, "then the harness")
	ear.heard.clear()
	part.on_event({"type": "LeftSeat", "who": 1, "ship": 9, "seat": "seat_pilot"})
	ok(ear.heard.size() == 1 and ear.heard[0].id == "use/seat_out", "out of the seat")
	part.forget()
	go(1, 0.4, Vector3.ZERO, 0)
	ear.heard.clear()
	part.on_event({"type": "Seated", "who": 2, "ship": 9, "seat": "seat_pilot"})
	ok(ear.heard.is_empty(), "who already sat there is not heard sitting down")


## The tables of floors against what the models are made of.
func _floors() -> void:
	var tern := ShipData.load_ship("tern")
	var room := tern.room("engineer")
	ok(PersonSound.deck(tern, (room.min + room.max) * 0.5) == "grate" and PersonSound.deck(tern, Vector3(0, -2, 0)) == "deck", "the Tern's floors")
	for ship: String in PersonSound.DECKS:
		var data := ShipData.load_ship(ship)
		for name: String in PersonSound.DECKS[ship]:
			ok(name == "" or not data.room(name).is_empty(), "%s has a room called %s" % [ship, name])
	var made_of := {"floor_polished": "", "apron": "", "concrete": "", "pad_slab": "", "wall_panel_dark": "deck", "grating": "grate", "flagstone_wet": "stone", "rock": "stone", "dust": "dust", "tile_white": "tile", "terrazzo": "stone"}
	for spot: Array in [["corrin_hangar", "shell", Vector3(-15, 0, 10)], ["corrin_hangar", "gallery", Vector3(21.5, 4, 0)], ["corrin_hangar", "flat_room", Vector3(27, 0, 22.5)],
			["vantry", "pad_deck", Vector3(3, 0, 20)], ["vantry", "street_ground", Vector3(60, 0.3, 0.3)], ["vantry", "clinic", Vector3(68, 0.3, 5)], ["vantry", "side_pad_2", Vector3(22.5, 0, 45)],
			["vantry", "cutting_yard", Vector3(55, 0, 50)], ["vantry_hall", "hall_floor", Vector3(41.3, 0, -52.2)], ["bay_small", "shell", Vector3(3, 0, 5)],
			["bay_large", "shell", Vector3(10, 0, 40)], ["pit_small", "shell", Vector3(3, 0, 5)], ["pit_medium", "shell", Vector3(8, 0, 10)]]:
		var is_made := _drawn(Place.meshes(spot[0])[spot[1]], spot[2])
		ok(made_of.get(is_made, "?") == PersonSound.floor_at(spot[0], spot[2]), "%s at %s is %s" % [spot[0], spot[2], is_made])


## The material of the highest thing drawn within 30 cm of a point.
func _drawn(mesh: Mesh, at: Vector3) -> String:
	var found := ""
	var best := 0.3
	for i in mesh.get_surface_count():
		var arrays := mesh.surface_get_arrays(i)
		var points: PackedVector3Array = arrays[Mesh.ARRAY_VERTEX]
		var index: PackedInt32Array = arrays[Mesh.ARRAY_INDEX]
		for k in range(0, index.size(), 3):
			var hit: Variant = Geometry3D.segment_intersects_triangle(at + Vector3.UP * 0.1, at - Vector3.UP * 0.3, points[index[k]], points[index[k + 1]], points[index[k + 2]])
			if hit != null and at.y + 0.1 - hit.y < best:
				best = at.y + 0.1 - hit.y
				found = mesh.surface_get_material(i).resource_name
	return found
