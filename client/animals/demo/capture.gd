extends Node3D
## Pictures of the animals: `<kind>_close.png` has close-ups from about half a metre (further for the big
## ones), `<kind>_moves.png` has each clip as a row of whole-animal frames, time running left to right.
## The floor squares stay where they are, so a sliding foot shows. See run_demo.sh.

const DT := 1.0 / 60.0
const FRAMES := 6
const COLUMNS := 4

## name: [bone, what is looked at from the bone, where the camera is from there, act, seconds into it].
const CLOSE := {
	cave_crab = {
		face = ["body", Vector3(0, 0.02, -0.2), Vector3(0.05, 0.12, -0.42), "Stand", 0.0],
		eyes = ["body", Vector3(0.03, 0.02, -0.2), Vector3(0.05, 0.04, -0.16), "Stand", 0.0],
		claw_big = ["claw_R", Vector3(0, 0, -0.07), Vector3(0.18, 0.14, -0.3), "Stand", 0.0],
		claw_open = ["claw_R", Vector3(0, 0, -0.07), Vector3(0.35, 0.1, -0.1), "Threat", 1.0],
		claw_small = ["claw_L", Vector3(0, 0, -0.05), Vector3(-0.3, 0.1, -0.1), "Stand", 0.0],
		legs = ["R2_shin", Vector3(0, -0.05, 0), Vector3(0.3, 0.12, -0.35), "Stand", 0.0],
		joint = ["R2_shin", Vector3(0, 0, 0), Vector3(0.1, 0.12, -0.15), "Stand", 0.0],
		foot = ["R2_point", Vector3(0.05, -0.2, 0), Vector3(0.15, 0.06, -0.25), "Stand", 0.0],
		back = ["body", Vector3(0, 0.08, 0), Vector3(0.1, 0.4, 0.25), "Stand", 0.0],
		tail = ["body", Vector3(0, 0, 0.2), Vector3(-0.1, 0.05, 0.4), "Stand", 0.0],
		belly = ["body", Vector3(0, -0.05, 0), Vector3(0.12, -0.2, -0.4), "Threat", 1.0],
		tucked = ["body", Vector3(0, 0, -0.05), Vector3(0.2, 0.3, -0.6), "Tucked", 0.5]},
	pack_hunter = {
		face = ["head", Vector3(0, -0.02, -0.12), Vector3(0.2, 0.08, -0.45), "Stand", 0.0],
		eyes = ["head", Vector3(0.06, 0.03, -0.11), Vector3(0.16, 0.03, -0.16), "Stand", 0.0],
		mouth = ["head", Vector3(0, -0.05, -0.2), Vector3(0.38, 0.02, -0.22), "Threat", 1.0],
		throat = ["head", Vector3(0, -0.06, -0.2), Vector3(0.08, 0.02, -0.35), "Threat", 1.0],
		collar = ["neck1", Vector3(0, 0.08, 0), Vector3(-0.35, 0.3, -0.3), "Threat", 1.0],
		shoulder = ["FR_upper", Vector3(0, -0.05, 0), Vector3(0.45, 0.1, -0.2), "Stand", 0.0],
		foot = ["FR_pad", Vector3(0, -0.03, -0.05), Vector3(0.25, 0.15, -0.3), "Stand", 0.0],
		foot_side = ["FR_pad", Vector3(0, -0.02, -0.03), Vector3(0.3, 0.03, 0), "Stand", 0.0],
		hock = ["HR_cannon", Vector3(0, 0, 0), Vector3(0.4, 0.1, 0.2), "Stand", 0.0],
		back = ["body", Vector3(0, 0.12, 0), Vector3(0.3, 0.45, 0.3), "Stand", 0.0],
		belly = ["body", Vector3(0, -0.1, 0), Vector3(0.45, -0.35, 0.05), "Stand", 0.0],
		tail = ["tail2", Vector3(0, 0, 0.1), Vector3(-0.4, 0.2, 0.3), "Stand", 0.0]},
	dune_grazer = {
		face = ["head", Vector3(0, -0.05, -0.2), Vector3(0.45, 0.1, -0.7), "Stand", 0.0],
		eyes = ["head", Vector3(0.12, 0.05, -0.14), Vector3(0.35, 0.04, -0.2), "Stand", 0.0],
		mouth = ["head", Vector3(0, -0.12, -0.42), Vector3(0.45, 0.02, -0.25), "Call", 1.0],
		throat = ["head", Vector3(0, -0.12, -0.42), Vector3(0.05, 0.05, -0.5), "Call", 1.0],
		sac = ["sac", Vector3(0, 0, 0), Vector3(0.6, 0, -0.35), "Call", 1.0],
		plates = ["chest", Vector3(0, 0.45, 0), Vector3(0.55, 0.3, 0.1), "Stand", 0.0],
		shoulder = ["FR_upper", Vector3(0, -0.1, 0), Vector3(0.8, 0.1, -0.35), "Stand", 0.0],
		knee = ["FR_cannon", Vector3(0, 0, 0), Vector3(0.45, 0.15, -0.3), "Stand", 0.0],
		foot = ["FR_pad", Vector3(0, -0.05, -0.08), Vector3(0.25, 0.25, -0.45), "Stand", 0.0],
		hip = ["HR_lower", Vector3(0, 0.1, 0), Vector3(0.8, 0.1, 0.35), "Stand", 0.0],
		belly = ["ribs", Vector3(0, -0.4, 0), Vector3(0.6, -0.55, -0.3), "Stand", 0.0],
		tail = ["tail4", Vector3(0, -0.15, 0), Vector3(0.4, 0.15, 0.4), "Stand", 0.0]},
	ice_eel = {
		face = ["head", Vector3(0, 0, -0.3), Vector3(0.25, 0.1, -0.5), "Stand", 0.0],
		eyes = ["head", Vector3(0.1, 0.07, -0.25), Vector3(0.25, 0.03, -0.12), "Stand", 0.0],
		mouth = ["head", Vector3(0, -0.04, -0.3), Vector3(0.5, 0.02, -0.1), "Threat", 1.0],
		throat = ["head", Vector3(0, -0.03, -0.3), Vector3(0.1, 0, -0.55), "Threat", 1.0],
		gills = ["front3", Vector3(0.1, 0, -0.15), Vector3(0.5, 0.05, 0.05), "Stand", 0.0],
		fin = ["fin_R", Vector3(0.1, 0, 0.1), Vector3(0.4, 0.35, -0.15), "Stand", 0.0],
		lights = ["body", Vector3(0.12, 0, 0), Vector3(0.45, 0.1, 0.1), "Stand", 0.0],
		ribbon = ["back1", Vector3(0, 0.25, 0), Vector3(0.5, 0.15, 0.2), "Stand", 0.0],
		sunlit = ["back2", Vector3(0, 0.15, 0), Vector3(-0.6, -0.05, -0.3), "Stand", 0.0],
		belly = ["back1", Vector3(0, -0.15, 0), Vector3(0.35, -0.5, 0.1), "Stand", 0.0],
		back = ["front2", Vector3(0, 0.15, 0), Vector3(0.1, 0.55, -0.2), "Stand", 0.0],
		tail = ["back9", Vector3(0, 0, 0.2), Vector3(0.6, 0.1, 0.3), "Stand", 0.0]},
	gas_drifter = {
		face = ["mouth", Vector3(0, 0.2, 0), Vector3(1.6, 0.2, -2.6), "Stand", 0.0],
		eyes = ["head", Vector3(1.35, -0.15, 0), Vector3(0.9, 0.1, -0.7), "Stand", 0.0],
		mouth = ["mouth", Vector3(0, 0.05, -0.2), Vector3(0.3, -0.05, -1.3), "Call", 1.5],
		throat = ["mouth", Vector3(0, 0.1, 0), Vector3(0.2, -0.9, -1.2), "Call", 1.5],
		fin_root = ["fin_R4", Vector3(0.2, 0, 0), Vector3(1.0, 1.0, -0.9), "Stand", 0.0],
		fin_edge = ["fintip_R4", Vector3(1.0, -0.1, 0), Vector3(1.0, 0.5, 0.6), "Stand", 0.0],
		fin_below = ["fintip_R3", Vector3(0, 0, 0), Vector3(1.0, -1.8, -0.6), "Stand", 0.0],
		skin = ["bag", Vector3(2.4, 0.6, 0), Vector3(1.0, 0.4, -0.5), "Stand", 0.0],
		keel = ["body", Vector3(0.6, -1.8, -0.8), Vector3(1.6, -0.7, -1.2), "Stand", 0.0],
		thread = ["thread5_3", Vector3(0, 0, 0), Vector3(1.2, 0.1, -0.8), "Stand", 0.0],
		back = ["bag", Vector3(0, 2.6, 0), Vector3(1.2, 1.5, -1.2), "Stand", 0.0],
		tail = ["rudder", Vector3(0, 0, 0.6), Vector3(1.8, 0.6, 1.4), "Stand", 0.0]},
	sill_giant = {
		face = ["trunk1", Vector3(0, 0, -1), Vector3(9, 0, -12), "Stand", 0.0],
		eyes = ["trunk1", Vector3(2.8, 0, -2.4), Vector3(3.2, 0, -2.0), "Stand", 0.0],
		lips = ["trunk7", Vector3(0, -3.3, 0), Vector3(3, -0.6, -4), "Stand", 0.0],
		lips_open = ["trunk7", Vector3(0, -1.5, 0), Vector3(1.5, -5.5, -2.5), "Stand", 0.0],
		lips_call = ["trunk7", Vector3(0, 0, 0), Vector3(-4, 1.0, -5.0), "Call", 5.0],
		knee = ["FR_lower", Vector3(0, 0, 0), Vector3(5, -1, -5), "Stand", 0.0],
		foot = ["FR_foot", Vector3(0, -2.4, -1), Vector3(3, 0.4, -5), "Stand", 0.0],
		foot_near = ["FR_foot", Vector3(0.6, -2.6, -2.4), Vector3(0.7, 0.4, -1.6), "Stand", 0.0],
		ice = ["body", Vector3(0, 6.0, 0), Vector3(6, 3, -5), "Stand", 0.0],
		flank = ["ribs", Vector3(6, 0, 0), Vector3(5, -1, -2), "Stand", 0.0],
		belly = ["ribs", Vector3(0, -5, 0), Vector3(6, -8, -8), "Stand", 0.0],
		tail = ["tail3", Vector3(0, -2, 0), Vector3(5, 1, 7), "Stand", 0.0]},
}
## How the server names each clip that is not a gait.
const ACTS := {bite = "Attack", pinch = "Attack", strike = "Attack", collapse = "Dead", idle = "Stand"}
const FLOATS: Array[String] = ["ice_eel", "gas_drifter"]

var camera := Camera3D.new()
var floor_ := MeshInstance3D.new()
var out := ""


func _ready() -> void:
	var args := OS.get_cmdline_user_args()
	out = args[0]
	_stage()
	for kind in Animal.KINDS:
		if args.size() < 2 or kind in args.slice(1):
			await _close(kind)
			await _moves(kind)
	get_tree().quit()


func _stage() -> void:
	add_child(camera)
	camera.fov = 45
	var sun := DirectionalLight3D.new()
	sun.rotation_degrees = Vector3(-42, 145, 0)
	sun.light_energy = 1.5
	sun.shadow_enabled = true
	add_child(sun)
	var env := Environment.new()
	env.background_mode = Environment.BG_COLOR
	env.background_color = Color(0.36, 0.40, 0.45)
	env.ambient_light_source = Environment.AMBIENT_SOURCE_SKY
	env.reflected_light_source = Environment.REFLECTION_SOURCE_SKY
	env.sky = Sky.new()
	env.sky.sky_material = ProceduralSkyMaterial.new()
	env.ambient_light_energy = 0.8
	env.tonemap_mode = Environment.TONE_MAPPER_FILMIC
	var world := WorldEnvironment.new()
	world.environment = env
	add_child(world)
	add_child(floor_)


func _lay_floor(square: float) -> void:
	var img := Image.create(2, 2, false, Image.FORMAT_RGB8)
	for i in 4:
		img.set_pixel(i % 2, i / 2, Color(0.42, 0.40, 0.37) if (i + i / 2) % 2 else Color(0.34, 0.33, 0.31))
	var paint := StandardMaterial3D.new()
	paint.albedo_texture = ImageTexture.create_from_image(img)
	paint.texture_filter = BaseMaterial3D.TEXTURE_FILTER_NEAREST
	paint.uv1_scale = Vector3(100, 100, 1)
	var plane := PlaneMesh.new()
	plane.size = Vector2.ONE * square * 200.0
	plane.material = paint
	floor_.mesh = plane


func _new(kind: String) -> Animal:
	var a := Animal.build(kind)
	add_child(a)
	a.set_process(false)
	camera.near = 0.02 * a.size if a.size > 10.0 else 0.02
	camera.far = a.size * 20.0 + 20.0
	_lay_floor(0.1 if a.size < 3.0 else 0.25 if a.size < 10.0 else 2.0)
	floor_.visible = kind not in FLOATS
	return a


func _wanted(variable: String, all: Array) -> Array:
	if not OS.has_environment(variable):
		return all
	var some := OS.get_environment(variable).split(",")
	return all.filter(func(x: String) -> bool: return x in some)


func _close(kind: String) -> void:
	var shots := _wanted("CLOSE", CLOSE[kind].keys())
	var pictures: Array[Image] = []
	for shot: String in shots:
		var s: Array = CLOSE[kind][shot]
		var a := _new(kind)
		a.show_state({"act": s[3], "act_for": s[4]})
		a.advance(DT)
		await get_tree().process_frame
		var at := a.skeleton.get_bone_global_pose(a.skeleton.find_bone(s[0])).origin + (s[1] as Vector3)
		camera.look_at_from_position(at + s[2], at)
		pictures.append(await _shoot())
		a.free()
	_sheet(pictures, COLUMNS, kind + "_close")


func _moves(kind: String) -> void:
	var probe := _new(kind)
	var clips := probe._clips
	probe.free()
	var pictures: Array[Image] = []
	for clip: String in _wanted("MOVES", clips.keys()):
		var c: Dictionary = clips[clip]
		var gait := c.has("cycle")
		var a := _new(kind)
		var act: String = ACTS.get(clip, clip.to_pascal_case())
		if gait:
			act = "Stalk" if clip.begins_with("stalk") else "Snap" if clip == "run_bite" else "Go"
		var v := Vector3(c["side"], 0, -c["speed"])
		var view := Vector3(0.95, 0.35, -0.75) * a.size * (0.8 if kind in FLOATS else 1.15)
		if c["side"]:
			view = Vector3(0.1, 0.4, -1.2) * a.size * 1.25
		for i in FRAMES:
			var t: float = c["seconds"] * i / (FRAMES if c["loop"] else FRAMES - 1)
			if gait:
				a.show_state({"act": act, "speed": c["speed"], "slip": c["side"], "turn": c["turn"]})
				var steps := maxi(1, roundi((c["seconds"] / FRAMES if i else 0.02) / DT))
				for k in steps:
					a.advance(DT)
					a.position += a.basis * v * DT
					a.rotate_y(c["turn"] * DT)
			else:
				# straight to the moment: a new animal has nothing to blend from
				a.free()
				a = _new(kind)
				a.show_state({"act": act, "act_for": maxf(t - DT, 0.0)})
				a.advance(DT)
			await get_tree().process_frame
			var middle := a.position + Vector3.UP * (0.0 if kind in FLOATS else a.size * (0.42 if a.size > 1.0 and a.size < 10.0 else 0.25))
			camera.look_at_from_position(middle + view, middle)
			pictures.append(await _shoot())
		a.free()
	_sheet(pictures, FRAMES, kind + "_moves")


func _shoot() -> Image:
	await RenderingServer.frame_post_draw
	var shot := get_viewport().get_texture().get_image()
	shot.convert(Image.FORMAT_RGB8)
	return shot


func _sheet(pictures: Array[Image], columns: int, title: String) -> void:
	if pictures.is_empty():
		return
	var cell := pictures[0].get_size()
	var sheet := Image.create(cell.x * mini(columns, pictures.size()), cell.y * ceili(pictures.size() / float(columns)), false, Image.FORMAT_RGB8)
	for i in pictures.size():
		sheet.blit_rect(pictures[i], Rect2i(Vector2i.ZERO, cell), Vector2i(i % columns, i / columns) * cell)
	sheet.save_png(out.path_join(title + ".png"))
	print("saved ", title, " ", pictures.size(), " pictures")
