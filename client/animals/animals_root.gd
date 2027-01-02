class_name AnimalsRoot
extends Node3D
## Every animal the server tells us of: its model, how it moves, the dust and sound of its feet, and
## the card of what the player has learned while a scanner is on one.

## One did something with its voice or body: "voice", "hit", "gas" or "ice_falls". For whoever makes sounds.
signal did(kind: String, what: String, at: Vector3)

## Weight of a footfall by kind, 0 to 1. Those left out are too light to raise dust or be heard.
const TREAD := {"dune_grazer": 0.5, "pack_hunter": 0.2}
## Steps further off than this many metres are neither heard nor seen.
const NEAR := 70.0
const ICE := Color(0.86, 0.91, 0.95)
## The scanner reads the largest of them from here, metres.
const READS := 1500.0

var animals: Dictionary[int, Animal] = {}
var card: FieldCard


func _init(ui: UiRoot = null) -> void:
	name = "Animals"
	card = FieldCard.new(ui)


func _ready() -> void:
	add_child(card)
	Game.spawned.connect(_on_spawned)
	Game.despawned.connect(_remove)
	Game.event.connect(_on_event)


## Whether there is one near enough to be worth taking a scanner out for.
func in_reach(from: Vector3) -> bool:
	return animals.values().any(func(a: Animal) -> bool: return a.global_position.distance_to(from) < minf(READS, a.size * 45.0))


func _on_spawned(id: int, info: Dictionary) -> void:
	_remove(id)
	if info["kind"]["type"] != "Animal":
		return
	var a := Animal.build(info["kind"]["kind"])
	if a == null:
		push_error("The server named an animal that has no model: " + info["kind"]["kind"])
		return
	animals[id] = a
	add_child(a)
	a.stepped.connect(func(_foot: String, at: Vector3) -> void: _step(a, a.to_global(at)))
	a.cue.connect(_cue.bind(a))
	Game.follow(id, a)


## Legs go with the body that is drawn, which is a little behind the newest the server said.
func _process(_dt: float) -> void:
	for id: int in animals:
		var now: Dictionary = Game.motion_of(id)
		if not now.is_empty():
			animals[id].show_state(gait(now["rot"], now["vel"]))


## What the server's velocity means for legs: along the nose, to the right, up, and round to the left.
static func gait(rot: Array, vel: Dictionary) -> Dictionary:
	var back := Quaternion(rot[0], rot[1], rot[2], rot[3]).normalized().inverse()
	var v: Array = vel["linear"]
	var w: Array = vel["angular"]
	var along := back * Vector3(v[0], v[1], v[2])
	return {"speed": maxf(0.0, -along.z), "slip": along.x, "climb": along.y, "turn": (back * Vector3(w[0], w[1], w[2])).y}


func _on_event(e: Dictionary) -> void:
	match e["type"]:
		"Animal":
			_hear(e["value"])


func _hear(news: Dictionary) -> void:
	match news["type"]:
		"Act":
			if animals.has(news["id"]):
				animals[news["id"]].show_state({"act": news["act"], "act_for": news["act_for"]})
		"Notes":
			card.show_notes(news)


func _remove(id: int) -> void:
	if animals.has(id):
		animals[id].queue_free()
		animals.erase(id)


func _step(a: Animal, at: Vector3) -> void:
	var camera := get_viewport().get_camera_3d()
	if camera == null:
		return
	var far := camera.global_position.distance_to(at)
	var vfx := VfxRoot.current
	if a.kind == "sill_giant":
		if far < 900.0:
			AudioDirector.current.play_at("hit/dirt", at, 14.0)
			AudioDirector.current.play_at("step/stone_land", at, 16.0)
			AudioDirector.current.steps_behind(at, 16.0)
			vfx.bursts.dust(at, vfx.up_at(at), 7.0, 0.8, ICE)
		return
	if far > NEAR or not TREAD.has(a.kind):
		return
	var weight: float = TREAD[a.kind] * (1.6 if a.is_running() else 1.0)
	AudioDirector.current.play_at("step/dust_run" if a.is_running() else "step/dust_walk", at, 10.0 * weight - 4.0)
	if a.kind == "pack_hunter":
		AudioDirector.current.steps_behind(at, 10.0 * weight - 4.0)
	if weight > 0.25:
		vfx.steps.step(at, vfx.ground_colour(), weight, vfx.up_at(at))


func _cue(what: String, a: Animal) -> void:
	did.emit(a.kind, what, a.global_position)
	var vfx := VfxRoot.current
	var at := a.global_position
	match what:
		"gas":
			vfx.bursts.air(at - vfx.up_at(at) * a.size * 0.3, -vfx.up_at(at), a.size * 0.6)
		"ice_falls":
			vfx.bursts.dust(at, vfx.up_at(at), a.size * 0.4, 0.7, ICE)
