extends "res://look/lab/look_shots.gd"
## Counts what the game draws in fixed views, and fails if a view is over budget. Counts are exact without a
## graphics card; speed is not measured.
##   xvfb-run -a godot --path client -s res://look/lab/view_costs.gd -- level=high [shots=hold,hangar] [out=/tmp/shots] [why=1]
## `why` tries each view without people, the ship, lamps' shadows and so on.
## `result` also writes how many views were over, and the rows, to a file.
## `out` also saves pictures, `tall` lines high, to check that a view shows what it should.

## Per view at High. Triangles and draws count every pass, shadows too. Lamps are those that reach what is in view.
const MOST := {"draws": 2000, "triangles": 3_000_000, "lamps": 40, "shadow lamps": 8, "video MB": 3000}
## Views allowed to go over for now, with the reason in docs/PERFORMANCE.md. Lower these, never raise them.
const FOR_NOW := {
	"hangar": {"lamps": 46},
	"ships_22": {"draws": 2650, "triangles": 4_250_000, "lamps": 60},
	"pad": {"draws": 2260, "triangles": 3_150_000, "lamps": 43},
	"street": {"lamps": 44},
	"street_full": {"triangles": 3_750_000, "lamps": 44},
}

var tall := 90  ## Lines drawn. Meshes are simplified as for 1080.

var look: Look
var _over := 0
var _rows: Array[String] = []
var _ship_here: ShipModel
var _stage := SpeedViews.new()


func _init() -> void:
	arg.why = ""
	arg.result = ""
	arg.tall = "90"


func _run() -> void:
	tall = int(arg.tall)
	arg.level = "high" if arg.level == "ultra" and not OS.get_cmdline_user_args().has("level=ultra") else arg.level
	await process_frame
	var t0 := Time.get_ticks_msec()
	root.size = Vector2i(tall * 16 / 9, tall)
	root.content_scale_size = root.size
	world = load("res://world/world.tscn").instantiate()
	root.add_child(world)
	cam.near = 0.05
	cam.far = 1000000.0
	cam.keep_aspect = Camera3D.KEEP_WIDTH
	root.add_child(cam)
	cam.current = true
	UiSettings.shared().set_value("graphics", arg.level)
	Quality.shared().apply_to(root)
	root.mesh_lod_threshold *= tall / 1080.0
	PlaceGlow.as_tall = 1080.0
	# Drawn small and plain: none of this changes what is counted, and without a graphics card it is most of the time.
	root.positional_shadow_atlas_size = 1024
	RenderingServer.directional_shadow_atlas_set_size(1024, true)
	RenderingServer.directional_soft_shadow_filter_set_quality(RenderingServer.SHADOW_QUALITY_HARD)
	RenderingServer.positional_soft_shadow_filter_set_quality(RenderingServer.SHADOW_QUALITY_HARD)
	RenderingServer.sub_surface_scattering_set_quality(RenderingServer.SUB_SURFACE_SCATTERING_QUALITY_DISABLED)
	root.msaa_3d = Viewport.MSAA_DISABLED
	root.use_taa = false
	look = Look.new()
	look.world = world
	root.add_child(look)
	await process_frame
	for key: String in ["ssao_enabled", "ssr_enabled", "ssil_enabled", "glow_enabled"]:
		look._env.set(key, false)
	# Look sets these every frame. On Ultra they take most of the time here, and change no count.
	RenderingServer.frame_pre_draw.connect(func() -> void:
		look._env.sdfgi_enabled = false
		look._env.volumetric_fog_enabled = false)
	print("%-14s %7s %7s %10s %10s %6s %7s %8s" % ["view", "draws", "shadow", "triangles", "shadow", "lamps", "shadow", "video MB"])
	root.add_child(_stage)
	for n: String in SpeedViews.VIEWS:
		if arg.shots == "" or n in arg.shots.split(","):
			_stage.build(n)
			_ship_here = _stage.ship
			await _count(n)
	print("counted in %d s" % ((Time.get_ticks_msec() - t0) / 1000))
	print("VIEWS OK" if _over == 0 else "VIEWS FAILED: %d over budget" % _over)
	if arg.result != "":
		FileAccess.open(arg.result, FileAccess.WRITE).store_string("%d\n%s" % [_over, "\n".join(_rows)])
	quit(mini(_over, 1))


func _count(name: String) -> void:
	_stage.show_view(name, cam)
	var aboard: bool = _stage.view.has("room") or _stage.view.has("seat")
	_stage.run(0.0, 0.1, cam.global_position)
	var at := _stage.where(cam.global_position)
	var frame := {"frame": at[0], "at": Vector3(at[1], at[2], at[3]) - cam.global_position, "time": 0.0}
	await _settle(frame)
	RenderingServer.render_loop_enabled = false
	# Long enough for rooms out of sight to go dark, and people to appear one a frame.
	# Always as many frames, so that people have walked equally far: near a lamp they cost a few hundred thousand triangles.
	for i in 150 if aboard else 24:
		_stage.run(0.0, 0.1, cam.global_position)
		await process_frame
	RenderingServer.render_loop_enabled = true
	# Lamps' shadows are drawn once and kept until something in them moves, so the first frames count more.
	for j in 5:
		_stage.run(j / 60.0, 1.0 / 60.0, cam.global_position)
		await process_frame
	await RenderingServer.frame_post_draw
	if arg.why != "":
		await _why(name)
	var got := ViewCount.of(root)
	var limits: Dictionary = MOST.merged(FOR_NOW.get(name, {}), true)
	var bad: Array[String] = []
	for key: String in limits:
		if got[key] > limits[key]:
			bad.append("%s %d, budget %d" % [key, got[key], limits[key]])
	if arg.out != "/tmp/shots":
		DirAccess.make_dir_recursive_absolute(arg.out)
		root.get_texture().get_image().save_png("%s/%s%s.png" % [arg.out, name, arg.tag])
	if await _restless():
		bad.append("lamps draw their shadows again though nothing moves")
	_rows.append("%-14s %7d %7d %10d %10d %6d %7d %8d  %s" % [name, got["draws"], got["shadow draws"], got["triangles"], got["shadow triangles"],
		got["lamps"], got["shadow lamps"], got["video MB"], "OVER: " + "; ".join(bad) if bad else ""])
	print(_rows[-1])
	if bad and arg.level == "high":
		_over += 1


## True if a lamp draws its shadow when nothing in its light has moved. A ship once told its lamps twice a second to
## start afresh, which nobody saw and everybody paid for.
func _restless() -> bool:
	var sun: DirectionalLight3D = world.get_node("Sun")
	var lit := sun.shadow_enabled
	var people := root.find_children("Residents", "Node3D", true, false)
	people.append(_stage._extra)
	var shown := people.map(func(p: Node3D) -> bool: return p.visible)
	look.set_process(false)  # it says whether the Sun casts shadows
	sun.shadow_enabled = false
	for p: Node3D in people:
		p.visible = false
	for i in 6:  # a shadow is drawn twice after a change
		await process_frame
	var drawn: Array[int] = []
	for i in 20:  # longer than half a second
		await process_frame
		await RenderingServer.frame_post_draw
		drawn.append(ViewCount.cheap(root)["shadow draws"])
	if drawn.max() > 0:
		print("shadow draws with nobody about, frame by frame: ", drawn)
	sun.shadow_enabled = lit
	look.set_process(true)
	for i in people.size():
		people[i].visible = shown[i]
	return drawn.max() > 0


## why=1: what the shadow work goes to.
func _why(name: String) -> void:
	var tell := func(what: String) -> void:
		for i in 6: await process_frame
		await RenderingServer.frame_post_draw
		var c := ViewCount.cheap(root)
		print("   %-44s draws %6d (shadows %6d)  triangles %9d (shadows %9d)" % [what, c["draws"], c["shadow draws"], c["triangles"], c["shadow triangles"]])
	await tell.call("standing still")
	var ship := func(on: bool) -> void: _ship_here.visible = on
	var people := func(on: bool) -> void:
		for q: Node3D in root.find_children("Residents", "Node3D", true, false): q.visible = on
	var lamps := root.find_children("*", "Light3D", true, false).filter(func(l: Light3D) -> bool: return l.shadow_enabled and l.is_visible_in_tree() and not l is DirectionalLight3D)
	var lamp := func(on: bool) -> void:
		for l: Light3D in lamps: l.shadow_enabled = on
	var tests := {"people": people, "ship": ship, "ship rooms": func(on: bool) -> void: _ship_here._rooms.visible = on, "lamp shadows": lamp}
	for what: String in tests:
		tests[what].call(false)
		await tell.call("without " + what)
		tests[what].call(true)
	var sun: DirectionalLight3D = world.get_node("Sun")
	sun.shadow_enabled = false
	await tell.call("no Sun shadows")
	# One lamp at a time with nobody about. One that still draws is being woken by something else.
	people.call(false)
	_stage._extra.visible = false
	lamp.call(false)
	for l: Light3D in lamps:
		l.shadow_enabled = true
		await tell.call("only %s at %s, reach %.1f m" % [l.get_class(), l.global_position.snapped(Vector3.ONE * 0.1), ViewCount.reach_of(l)])
		l.shadow_enabled = false
	lamp.call(true)
	people.call(true)
	_stage._extra.visible = true
	sun.shadow_enabled = true
