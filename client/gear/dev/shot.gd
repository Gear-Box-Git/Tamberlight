## Development only: takes still pictures of gear models for review.
## godot --path client -s res://gear/dev/shot.gd -- out.png model.glb[,yaw,pitch,zoom,wear,dirt] ...
## Or a gun with parts: ostrell_p9+muzzle_hush34+sight_scope26,90,8
## To catch it moving, add an event and seconds: ostrell_p9,90,8,1,0.3,0.1,Shot,0.04
## A person in armour: set:dray_light, or set:dray_light+harrow_heavy_helmet to swap pieces.
## On one of the game's people: body_f:dray_light, body_f:dray_bare for the pressure suit alone, or skin:dray. A pose may follow as field 7: squat, reach, run, sit (see poses.gd), and as field 8 how far
## up from the middle to look, in metres.
## Several models are laid out in a grid, each turned by yaw and pitch degrees.
extends SceneTree

const CELL := Vector2i(1280, 720)

var lod := float(OS.get_environment("LOD")) if OS.has_environment("LOD") else 1.0


func _initialize() -> void:
	await process_frame
	var args := OS.get_cmdline_user_args()
	var shots := args.slice(1)
	var columns := 1 if shots.size() == 1 else (2 if shots.size() < 7 else 3)
	var cell := CELL if columns == 1 else CELL / 2 * 3 / columns
	if shots[0].begins_with("set:") or shots[0].begins_with("body_") or shots[0].begins_with("skin:"):
		columns = mini(shots.size(), 4)
		cell = Vector2i(480, 900)
	var sheet := Image.create(cell.x * columns, cell.y * ceili(shots.size() / float(columns)), false, Image.FORMAT_RGB8)
	var view := _studio(cell)
	for i in shots.size():
		var bits := shots[i].split(",")
		var model := _open(bits[0], float(bits[4]) if bits.size() > 4 else 0.3, float(bits[5]) if bits.size() > 5 else 0.05)
		var num := func(at: int, other: float) -> float: return float(bits[at]) if bits.size() > at else other
		var turn := Node3D.new()
		turn.add_child(model)
		view.add_child(turn)
		if model is GunModel:
			var fit: Array[String] = []
			fit.assign(bits[0].split("+").slice(1))
			(model as GunModel).build(bits[0].get_slice("+", 0), fit, [], num.call(4, 0.35), num.call(5, 0.08))
			if bits.size() > 7:
				_catch(model as GunModel, bits[6], num.call(7, 0.0))
		elif model.has_meta("pose_me"):
			GearPoses.strike(model.find_children("*", "Skeleton3D", true, false)[0], bits[6] if bits.size() > 6 else "")
		else:
			GearLook.dress(model, [], num.call(4, 0.35), num.call(5, 0.08))
		var box := _bounds(model)
		model.position = -box.get_center()
		turn.rotation_degrees = Vector3(num.call(2, 12.0), num.call(1, 90.0), 0)
		var camera := view.get_node("Camera") as Camera3D
		var size := box.size
		var yaw := deg_to_rad(num.call(1, 90.0))
		var across := absf(size.z * sin(yaw)) + absf(size.x * cos(yaw))
		camera.position.z = maxf(across / (cell.x / float(cell.y)), size.y) * 1.95 / num.call(3, 1.0) + 0.05
		camera.near = 0.01
		if model.has_meta("pose_me"):
			camera.position.y = num.call(7, 0.0)
		for frame in 4:
			await process_frame
		await RenderingServer.frame_post_draw
		var image := view.get_texture().get_image()
		image.convert(Image.FORMAT_RGB8)
		sheet.blit_rect(image, Rect2i(Vector2i.ZERO, cell), Vector2i(i % columns, i / columns) * cell)
		turn.free()
	sheet.save_png(args[0])
	quit()


## A model file, or gun_id+part+part for a gun with parts fitted.
func _open(what: String, wear := 0.3, dirt := 0.05) -> Node3D:
	if what.ends_with(".glb"):
		return (load("res://assets/gear/" + what) as PackedScene).instantiate() as Node3D
	if what.begins_with("set:"):
		return _dressed(what.trim_prefix("set:"))
	if what.begins_with("skin:"):
		var bare := (load("res://assets/character/body_f.glb") as PackedScene).instantiate() as Node3D
		SuitLook.dress(bare, what.trim_prefix("skin:"))
		bare.set_meta("pose_me", true)
		return bare
	if what.begins_with("body_"):
		return _person(what.get_slice(":", 0), what.get_slice(":", 1), wear, dirt)
	return GunModel.new()


func _dressed(what: String) -> Node3D:
	var bits := what.split("+")
	var pieces := {"body": "stand_in_" + bits[0].get_slice("_", 0)}
	for slot: String in ["helmet", "chest", "arms", "legs", "boots", "pack"]:
		pieces[slot] = bits[0] + "_" + slot
	for other in bits.slice(1):
		pieces[other.get_slice("_", 2)] = other
	var person := Node3D.new()
	for slot: String in pieces:
		person.add_child((load("res://assets/gear/armour/%s.glb" % pieces[slot]) as PackedScene).instantiate())
	return person


func _person(body: String, what: String, wear := 0.3, dirt := 0.05) -> Node3D:
	var person := (load("res://assets/character/suit_dray_%s.glb" % body) as PackedScene).instantiate() as Node3D
	person.set_meta("pose_me", true)
	var skeleton := person.find_children("*", "Skeleton3D", true, false)[0] as Skeleton3D
	for hidden: String in ["plates", "pack", "helmet", "visor", "boots"]:
		(person.find_child(hidden, true, false) as Node3D).visible = false
	SuitLook.dress(person, what.get_slice("_", 0))
	if what.ends_with("_bare"):
		return person
	var bits := what.split("+")
	var pieces := {}
	for slot in ArmourModel.SLOTS:
		pieces[slot] = bits[0]
	for other in bits.slice(1):
		pieces[other.get_slice("_", 2)] = other
	for slot: String in pieces:
		var from: PackedStringArray = pieces[slot].split("_")
		ArmourModel.wear(skeleton, ArmourModel.BONES, from[0], from[1], slot, [], wear, dirt, body)
	# HOLDS="ostrell_p9 dray_courier" hangs these on the back and hip.
	if OS.has_environment("HOLDS"):
		var all: Array[Node3D] = []
		all.assign(skeleton.find_children("*_*", "BoneAttachment3D", false, false))
		person.set_script(load("res://gear/dev/stands.gd"))
		var sling := GunSling.new()
		person.add_child(sling)
		sling.set_up(person, Array(OS.get_environment("HOLDS").split(" ")).map(func(g: String) -> Array: return [g, []]), all)
	return person


func _catch(gun: GunModel, event: String, seconds: float) -> void:
	gun.show_event(event, 0, 0.6)
	for tween: Tween in gun._moves.values():
		tween.custom_step(seconds)
		if tween.is_valid():
			tween.pause()


func _bounds(root: Node3D) -> AABB:
	var box := AABB()
	for mesh: MeshInstance3D in root.find_children("*", "MeshInstance3D", true, false):
		if not mesh.is_visible_in_tree():
			continue
		var t := mesh.transform
		var up := mesh.get_parent()
		while up is Node3D and up != root:
			t = (up as Node3D).transform * t
			up = up.get_parent()
		var b := t * mesh.get_aabb()
		box = b if box.size == Vector3.ZERO else box.merge(b)
	return box


func _studio(size: Vector2i) -> SubViewport:
	return _studio_in(size, root)


func _studio_in(size: Vector2i, under: Node) -> SubViewport:
	var view := SubViewport.new()
	view.size = size
	view.msaa_3d = Viewport.MSAA_4X
	view.mesh_lod_threshold = lod
	view.render_target_update_mode = SubViewport.UPDATE_ALWAYS
	under.add_child(view)
	var env := Environment.new()
	env.background_mode = Environment.BG_COLOR
	env.background_color = Color("2a2d2f")
	env.ambient_light_source = Environment.AMBIENT_SOURCE_SKY
	env.reflected_light_source = Environment.REFLECTION_SOURCE_SKY
	env.ambient_light_energy = 0.45
	env.sky = Sky.new()
	var sky := ProceduralSkyMaterial.new()
	sky.sky_top_color = Color("b8bcc0")
	sky.sky_horizon_color = Color("5a5d60")
	sky.ground_horizon_color = Color("3a3836")
	sky.ground_bottom_color = Color("1c1a18")
	sky.sun_angle_max = 0.0
	env.sky.sky_material = sky
	env.tonemap_mode = Environment.TONE_MAPPER_AGX
	env.tonemap_exposure = 0.95
	var world := WorldEnvironment.new()
	world.environment = env
	view.add_child(world)
	for l: Array in [[Vector3(-38, -35, 0), 2.1, Color("fff1de")], [Vector3(-15, 130, 0), 0.9, Color("cfdcec")], [Vector3(-70, 60, 0), 0.7, Color.WHITE]]:
		var lamp := DirectionalLight3D.new()
		lamp.rotation_degrees = l[0]
		lamp.light_energy = l[1]
		lamp.light_color = l[2]
		lamp.shadow_enabled = l[1] > 1.5
		lamp.directional_shadow_max_distance = 6.0
		view.add_child(lamp)
	var camera := Camera3D.new()
	camera.name = "Camera"
	camera.fov = 30
	view.add_child(camera)
	return view
