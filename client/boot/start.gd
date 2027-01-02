extends Node
## The first scene. Shows something moving at once, and gets the big models ready a little in each frame,
## so that the title screen and the first ship do not stop the game while they load.
## Not on a second thread: Godot updates new materials on the main thread while the other is still making
## them, and closing the window made each thread wait for the other.

const PLACES := ["corrin_hangar", "corrin_hub", "corrin_rim", "corrin_hall", "vantry", "bay_small", "bay_large", "pit_small",
	"pit_medium", "vantry_hall"]
const PEOPLE := ["body_m", "body_f", "body_m2", "body_f2"]
## Scripts of these folders are read one at a time. Left to boot.gd, they would all come in one frame.
const SCRIPTS := ["res://boot/", "res://ui/", "res://ships/", "res://character/", "res://world/", "res://look/", "res://vfx/", "res://audio/"]
## Small jobs share a frame until it has taken this long.
const FRAME_MS := 12

## Held for as long as the game runs, so that Godot's cache keeps them.
static var kept: Array = []

var _curtain := Curtain.new()
var _warm := WarmUp.new()
var _jobs: Array[Callable] = []
var _done := 0


func _ready() -> void:
	FrameLog.begin(get_tree())
	add_child(_curtain)
	add_child(_warm)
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
	_jobs.append(_ship.bind("tern"))
	for b: String in PEOPLE:
		for stem: String in [b, "suit_dray_" + b]:
			for level: String in ["", "_lod1", "_lod2"]:
				_jobs.append(_keep.bind("res://assets/character/%s%s.glb" % [stem, level]))
	for wear: String in ["suit_dray_", "work_"]:
		_jobs.append(func() -> void: _warm.show_person("res://assets/character/body_m.glb", "res://assets/character/%sbody_m.glb" % wear))
	_jobs.append(func() -> void: _warm.show_person("res://assets/character/body_m.glb", "res://assets/character/work_body_m.glb", true))
	_jobs.append(func() -> void: _warm.show_person("res://assets/character/body_m.glb", "res://assets/character/suit_dray_body_m.glb", true, true))
	_jobs.append(_warm.show_effects)
	_jobs.append(_keep.bind("res://boot/boot.tscn"))
	_jobs.append(_sky)


## The model's pictures come first, each as a job of its own.
func _model(path: String) -> void:
	for d in ResourceLoader.get_dependencies(path):
		_jobs.append(_keep.bind(d.get_slice("::", 0)))
	_jobs.append(_keep.bind(path))


static func _keep(path: String) -> void:
	if ResourceLoader.exists(path):
		kept.append(load(path))


## The pictures that a place's materials use.
func _dress(path: String) -> void:
	if not ResourceLoader.exists(path):
		return
	var all: Node = load(path).instantiate()
	for mi: MeshInstance3D in all.find_children("*", "MeshInstance3D", true, false):
		PlaceMaterials.dress(mi.mesh)
	_warm.show_all(all)
	all.free()


## Its materials are kept, because shaders are thrown away with the last material that uses them. So are those that
## other ships need, or the first Arc 44 to fly past would stop the game while they are made.
func _ship(ship: String) -> void:
	var m := ShipModel.create(ship)
	if m:
		_warm.show_all(m)
		var worn := {}
		var in_file := {}  # a mesh with each material
		for part: MeshInstance3D in m.find_children("*", "MeshInstance3D", true, false):
			for i in part.mesh.get_surface_count() if part.mesh else 0:
				worn[part.get_active_material(i)] = true
				in_file[part.mesh.surface_get_material(i)] = part.mesh
		kept.append_array(worn.keys())
		var kinds := {}
		for of: Material in worn:
			kinds[WarmUp.kind_of(of)] = true
		for of: Material in in_file:
			for other in WarmUp.kin_of(of, kinds):
				kept.append(other)
				_warm.show_mesh(in_file[of], other)
		# And one that somebody has painted.
		m.wear_paint({"rgb": [[200, 200, 200], null, null], "wear": 10, "number": null})
		for coat in m.find_children("*", "MeshInstance3D", true, false).map(func(p: MeshInstance3D) -> Material: return p.get_active_material(0) if p.mesh else null):
			if coat is ShaderMaterial and coat.shader == ShipPaint.SHADER:
				kept.append(coat)
				_warm.show_mesh(in_file.values()[0], coat)
				break
		m.free()


## The air and the ground of the moons.
func _sky() -> void:
	var world: Node = load("res://world/world.tscn").instantiate()
	kept.append(world.get_node("Haze").material_override)
	_warm.show_mesh(QuadMesh.new(), kept[-1])
	kept.append(world.get_node("Ground").ground_material)
	var ground := ArrayMesh.new()  # holds what TamberWorld's own pieces hold, because each kind of mesh needs its own shaders
	var parts := []
	parts.resize(Mesh.ARRAY_MAX)
	parts[Mesh.ARRAY_VERTEX] = PackedVector3Array([Vector3.ZERO, Vector3.UP, Vector3.RIGHT])
	parts[Mesh.ARRAY_NORMAL] = PackedVector3Array([Vector3.BACK, Vector3.BACK, Vector3.BACK])
	parts[Mesh.ARRAY_COLOR] = PackedColorArray([Color.WHITE, Color.WHITE, Color.WHITE])
	parts[Mesh.ARRAY_CUSTOM0] = PackedFloat32Array([0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0])
	parts[Mesh.ARRAY_INDEX] = PackedInt32Array([0, 1, 2])
	ground.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, parts, [], {}, Mesh.ARRAY_CUSTOM_RGBA_FLOAT << Mesh.ARRAY_FORMAT_CUSTOM0_SHIFT)
	_warm.show_mesh(ground, kept[-1])
	world.free()


func _process(_dt: float) -> void:
	var until := Time.get_ticks_msec() + FRAME_MS
	while _done < _jobs.size() and Time.get_ticks_msec() < until:
		FrameLog.doing("%s %s" % [_jobs[_done].get_method(), " ".join(_jobs[_done].get_bound_arguments())])
		_jobs[_done].call()
		_done += 1
	_curtain.progress = float(_done) / _jobs.size()
	if _done == _jobs.size() and _warm.is_done():
		set_process(false)
		FrameLog.doing("the first scene")
		get_tree().change_scene_to_packed(load("res://boot/boot.tscn"))
