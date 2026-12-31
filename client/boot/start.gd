extends Node
## The first scene. Shows something moving at once, and gets the big models ready a little in each frame,
## so that the title screen and the first ship do not stop the game while they load.
## Not on a second thread: Godot updates new materials on the main thread while the other is still making
## them, and closing the window made each thread wait for the other.

const PLACES := ["corrin_hangar", "corrin_hub", "corrin_rim", "vantry"]
const PEOPLE := ["body_m", "body_f", "body_m2", "body_f2"]
## Scripts of these folders are read one at a time. Left to boot.gd, they would all come in one frame.
const SCRIPTS := ["res://boot/", "res://ui/", "res://ships/", "res://character/", "res://world/", "res://look/", "res://vfx/", "res://audio/"]
## Small jobs share a frame until it has taken this long.
const FRAME_MS := 12

## Held for as long as the game runs, so that Godot's cache keeps them.
static var kept: Array = []

var _curtain := Curtain.new()
var _jobs: Array[Callable] = []
var _done := 0


func _ready() -> void:
	add_child(_curtain)
	# Without a graphics card, most of a picture's time went into drawing this. boot.gd draws again.
	if Array(OS.get_cmdline_user_args()).any(func(a: String) -> bool: return a.begins_with("--capture=")):
		RenderingServer.render_loop_enabled = false
	for c: Dictionary in ProjectSettings.get_global_class_list():
		if SCRIPTS.any(func(folder: String) -> bool: return c["path"].begins_with(folder)):
			_jobs.append(_keep.bind(c["path"]))
	var kits := {}
	for p: String in PLACES:
		kits[p] = true
		for i: Dictionary in JSON.parse_string(FileAccess.get_file_as_string(Place.DIR + p + ".json"))["instances"]:
			kits[i["kit"]] = true
	for k: String in kits:
		_model(Place.DIR + k + ".glb")
		_jobs.append(_dress.bind(Place.DIR + k + ".glb"))
	for part: String in ["out_lod0", "out_lod1", "out_lod2", "in"]:
		_model("%s/tern/tern_%s.glb" % [ShipData.FOLDER, part])
	_jobs.append(func() -> void: kept.append(ShipFiles.load_ship("tern")))
	for b: String in PEOPLE:
		for stem: String in [b, "suit_dray_" + b]:
			for level: String in ["", "_lod1", "_lod2"]:
				_jobs.append(_keep.bind("res://assets/character/%s%s.glb" % [stem, level]))
	_jobs.append(_keep.bind("res://boot/boot.tscn"))


## The model's pictures come first, each as a job of its own.
func _model(path: String) -> void:
	for d in ResourceLoader.get_dependencies(path):
		_jobs.append(_keep.bind(d.get_slice("::", 0)))
	_jobs.append(_keep.bind(path))


static func _keep(path: String) -> void:
	if ResourceLoader.exists(path):
		kept.append(load(path))


## The pictures that a place's materials use.
static func _dress(path: String) -> void:
	if not ResourceLoader.exists(path):
		return
	var all: Node = load(path).instantiate()
	for mi: MeshInstance3D in all.find_children("*", "MeshInstance3D", true, false):
		PlaceMaterials.dress(mi.mesh)
	all.free()


func _process(_dt: float) -> void:
	var until := Time.get_ticks_msec() + FRAME_MS
	while _done < _jobs.size() and Time.get_ticks_msec() < until:
		_jobs[_done].call()
		_done += 1
	_curtain.progress = float(_done) / _jobs.size()
	if _done == _jobs.size():
		set_process(false)
		get_tree().change_scene_to_packed(load("res://boot/boot.tscn"))
