extends Node
## The first scene. Shows something moving at once, and gets the big models ready on another thread,
## so that the title screen and the first ship do not stop the game while they load.

const PLACES := ["corrin_hangar", "corrin_hub", "corrin_rim", "vantry"]
const PEOPLE := ["body_m", "body_f", "body_m2", "body_f2"]

## Held for as long as the game runs, so that Godot's cache keeps them.
static var kept: Array = []

var _thread := Thread.new()
var _curtain := Curtain.new()
var _done := 0
var _jobs: Array[Callable] = []
var _next: PackedScene


func _ready() -> void:
	add_child(_curtain)
	var kits := {}
	for p: String in PLACES:
		kits[p] = true
		for i: Dictionary in JSON.parse_string(FileAccess.get_file_as_string(Place.DIR + p + ".json"))["instances"]:
			kits[i["kit"]] = true
	for k: String in kits:
		_jobs.append(_place.bind(Place.DIR + k + ".glb"))
	_jobs.append(func() -> void: kept.append(ShipFiles.load_ship("tern")))
	for b: String in PEOPLE:
		for stem: String in [b, "suit_dray_" + b]:
			for level: String in ["", "_lod1", "_lod2"]:
				_jobs.append(func() -> void: kept.append(load("res://assets/character/%s%s.glb" % [stem, level])))
	_jobs.append(func() -> void: _next = load("res://boot/boot.tscn"))
	_thread.start(_work)


func _work() -> void:
	for job in _jobs:
		job.call()
		_done += 1


## A place's models, and the pictures their materials use.
static func _place(path: String) -> void:
	if not ResourceLoader.exists(path):
		return
	var scene: PackedScene = load(path)
	kept.append(scene)
	var all := scene.instantiate()
	for mi: MeshInstance3D in all.find_children("*", "MeshInstance3D", true, false):
		PlaceMaterials.dress(mi.mesh)
	all.free()


func _process(_dt: float) -> void:
	_curtain.progress = float(_done) / _jobs.size()
	if _thread.is_alive():
		return
	_thread.wait_to_finish()
	set_process(false)
	get_tree().change_scene_to_packed(_next)


func _exit_tree() -> void:
	if _thread.is_started():
		_thread.wait_to_finish()
