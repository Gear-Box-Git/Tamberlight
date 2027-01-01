extends "res://audio/tests/place_test.gd"
## godot --headless --path client -s res://audio/tests/animal_test.gd
## Every kind of animal is put through everything it can do, on its own clock, and must be heard at its place.

## What each act must sound like. An act that is not here must be silent.
const HEARD := {
	"cave_crab": {"Threat": "crab_click", "Attack": "crab_pinch", "Tuck": "crab_tuck", "Hurt": "crab_hurt", "Dead": "crab_tuck"},
	"dune_grazer": {"Call": "grazer_call", "Alert": "grazer_snort", "LieDown": "grazer_snort", "Hurt": "grazer_hurt", "Dead": "grazer_down"},
	"gas_drifter": {"Call": "drifter_call", "Vent": "drifter_gas", "Hurt": "drifter_hurt", "Dead": "drifter_gas"},
	"ice_eel": {"Threat": "eel_threat", "Attack": "eel_bite", "Hurt": "eel_hurt", "Dead": "eel_hurt"},
	"pack_hunter": {"Threat": "hunter_growl", "Call": "hunter_call", "Attack": "hunter_bite", "Hurt": "hunter_hurt", "Dead": "hunter_down"},
	"sill_giant": {"Call": "giant_call", "Shake": "giant_ice"}}


class Wild:
	extends Main
	var animals: Node3D


func _run() -> void:
	var main := Wild.new()
	main.entities = stage
	root.add_child(main)
	main.add_child(stage)
	main.add_child(game)
	main.animals = load("res://animals/animals_root.gd").new() # needs the Game autoload, which is there only now
	main.add_child(main.animals)
	main.add_child(d)
	main.add_child(VfxRoot.new())
	d.set_process(false)
	d.listen_to(game)
	var part: AnimalSound = d.parts.filter(func(p: SoundPart) -> bool: return p is AnimalSound)[0]
	part.hear(1.0, {})
	ok(main.animals.did.is_connected(part._did), "the animals are listened to")
	var id := 100
	for kind: String in HEARD:
		for act: String in HEARD[kind]:
			id += 1
			main.animals._on_spawned(id, {"kind": {"type": "Animal", "kind": kind}})
			var a: Animal = main.animals.animals[id]
			a.global_position = Vector3(3, 0, 4)
			var heard := await _through(main.animals, part, id, act)
			heard.erase("animal/" + AnimalSound.PAIN.get(kind, "") if act == "Dead" and HEARD[kind][act] != AnimalSound.PAIN[kind] else "")
			ok(heard == ["animal/" + HEARD[kind][act]], "%s, %s: heard %s" % [kind, act, heard])
			main.animals._remove(id)
			part.hear(10.0, {})
			await process_frame
	hush()
	part.hear(10.0, {})
	part._did("dune_grazer", "look", Vector3.ZERO)
	ok(not playing().is_empty(), "a wary herd snorts")
	hush()
	part.hear(3.0, {})
	part._did("dune_grazer", "look", Vector3.ZERO)
	ok(playing().is_empty(), "and not again at once")
	# One that lay dead before you came is quiet, and pain comes no faster than a cry can.
	main.animals._on_spawned(1, {"kind": {"type": "Animal", "kind": "pack_hunter"}})
	hush()
	_tell(1, "Dead", 30.0)
	ok(playing().is_empty(), "a carcass says nothing")
	main.animals._on_spawned(2, {"kind": {"type": "Animal", "kind": "pack_hunter"}})
	for i in 5:
		_tell(2, "Hurt", 0.0)
	var cries := d._placed.filter(func(p: Node) -> bool: return p.playing and p.stream.resource_path.contains("hunter_hurt"))
	ok(cries.size() == 1, "five quick hits are one cry, not %d" % cries.size())
	for id_: String in AnimalSound.DID.values() + AnimalSound.PAIN.values() + ["hunter_growl"]:
		ok(SoundBank.shared().has("animal/" + id_), "animal/" + id_)
	game.disconnected.emit("")
	main.free()
	SoundBank._shared = null
	print("OK %d checks" % checks if bad == 0 else "%d of %d checks failed" % [bad, checks])
	await Ears.let_go(self)
	quit(1 if bad > 0 else 0)


func _tell(id: int, act: String, since: float) -> void:
	game.event.emit({"type": "Animal", "value": {"type": "Act", "id": id, "act": act, "act_for": since}})


## Everything heard while the animal goes through one act, run faster than life.
func _through(wild: Node3D, part: AnimalSound, id: int, act: String) -> Array:
	var a: Animal = wild.animals[id]
	var all := []
	hush()
	a.set_process(false)
	a._process(0.05)
	a.show_state({"act": act, "act_for": 0.0})
	_tell(id, act, 0.0)
	for i in 140:
		a._process(0.05)
		part.hear(0.05, {})
		for s: String in playing():
			if s.get_basename() not in all:
				all.append(s.get_basename())
	return all
