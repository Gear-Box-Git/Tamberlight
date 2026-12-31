extends "res://look/lab/look_shots.gd"
## Counts what the game draws in fixed views, and fails if a view is over budget. Counts are exact without a
## graphics card; speed is not measured.
##   xvfb-run -a godot --path client -s res://look/lab/view_costs.gd -- level=high [shots=hold,hangar] [out=/tmp/shots] [why=1]
## `why` tries each view without people, the ship, lamps' shadows and so on.
## `out` also saves pictures, `tall` lines high, to check that a view shows what it should.

## Per view at High. Triangles and draws count every pass, shadows too. Lamps are those that reach what is in view.
const MOST := {"draws": 2000, "triangles": 3_000_000, "lamps": 40, "shadow lamps": 8, "video MB": 3000}
## Views allowed to go over for now, with the reason in docs/PERFORMANCE.md. Lower these, never raise them.
const FOR_NOW := {}

const HANGAR_AT := Vector3(0, 60, -63)
const VIEWS := {
	# The whole of Corrin Ring, with the Tern parked in the first hangar, as a player starts.
	"hangar": {"set": "ring", "cam": Vector3(-20.4, 1.9, 27.3), "to": Vector3(1.5, 5.6, -6.0), "fov": 72.0},
	"hangar_wall": {"set": "ring", "cam": Vector3(12.0, 1.62, 29.6), "to": Vector3(10.2, 0.95, 31.6), "fov": 75.0},
	"cockpit": {"set": "ring", "seat": "pilot"},
	"hold": {"set": "ring", "room": "hold"},
	"galley": {"set": "ring", "room": "galley"},
	"bunks": {"set": "ring", "room": "bunks"},
	"outside_ring": {"set": "ring", "cam": Vector3(-470.0, 150.0, 313.0), "to": Vector3(0.0, -50.0, 63.0), "fov": 60.0},
	"pad": {"set": "vantry", "cam": Vector3(-24.0, 13.5, -33.0), "to": Vector3(0.0, 1.0, 2.0), "fov": 62.0},
	"street": {"set": "vantry", "cam": Vector3(37.3, 1.95, 0.1), "to": Vector3(60.0, 2.9, 0.0), "fov": 70.0},
	"city": {"set": "vantry", "cam": Vector3(-52.0, 104.0, -350.0), "to": Vector3(-215.0, -8.0, 260.0), "fov": 66.0},
	"cockpit_pad": {"set": "vantry", "seat": "pilot"},
}
var tall := 90  ## Lines drawn. Meshes are simplified as for 1080.

var _over := 0
var _ship_here: ShipModel


func _init() -> void:
	arg.why = ""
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
	# Drawn small and plain: none of this changes what is counted, and without a graphics card it is most of the time.
	root.positional_shadow_atlas_size = 1024
	RenderingServer.directional_shadow_atlas_set_size(1024, true)
	var look := Look.new()
	look.world = world
	root.add_child(look)
	await process_frame
	for key: String in ["ssao_enabled", "ssr_enabled", "ssil_enabled", "glow_enabled"]:
		look._env.set(key, false)
	print("%-14s %7s %7s %10s %10s %6s %7s %8s" % ["view", "draws", "shadow", "triangles", "shadow", "lamps", "shadow", "video MB"])
	for set_name: String in ["ring", "vantry"]:
		var names := VIEWS.keys().filter(func(n: String) -> bool:
			return VIEWS[n].set == set_name and (arg.shots == "" or n in arg.shots.split(",")))
		if names.is_empty():
			continue
		var stage := _stage(set_name)
		print("built after %d s" % ((Time.get_ticks_msec() - t0) / 1000))
		for n: String in names:
			await _count(n, stage)
		stage.free()
	print("VIEWS OK" if _over == 0 else "VIEWS FAILED: %d over budget" % _over)
	quit(mini(_over, 1))


func _stage(what: String) -> Node3D:
	var stage := Node3D.new()
	root.add_child(stage)
	if what == "ring":
		var ring := CorrinRing.new()
		stage.add_child(ring)
		ring.position = -HANGAR_AT
		for h in ring.hangars:
			h.run_to(0.0, cam.global_position)
	else:
		var p := Place.new()
		p.place = what
		stage.add_child(p)
		p.show_group("standin_terrain", false)
	_ship(stage, {"ship": {"name": "tern", "at": Vector3(3, 0, 0) if what == "ring" else Vector3.ZERO, "yaw": 180.0 if what == "ring" else 90.0, "gear": 1.0}})
	_ship_here = stage.find_children("*", "Node3D", false, false).filter(func(n: Node) -> bool: return n is ShipModel)[0]
	return stage


func _count(name: String, stage: Node3D) -> void:
	var v: Dictionary = VIEWS[name]
	var aboard: bool = v.has("room") or v.has("seat")
	_ship_here.set_aboard(aboard)
	if aboard:
		cam.fov = 85.0
		cam.global_transform = _ship_here.global_transform * (_ship_here.data.eye(v.seat) if v.has("seat") else _room_eye(v.room))
	else:
		cam.fov = v.fov
		cam.look_at_from_position(v.cam, v.to)
	if stage.get_child(0) is CorrinRing:
		stage.get_child(0).look_from(cam.global_position)
	for p: Place in stage.find_children("*", "Place", true, false):
		p.run_to(0.0, cam.global_position)
	var frame := {"frame": 5 if v.set == "ring" else 7, "at": HANGAR_AT if v.set == "ring" else Vector3.ZERO, "time": 0.0}
	await _settle(frame)
	RenderingServer.render_loop_enabled = false
	# Long enough for rooms out of sight to go dark, and people to appear one a frame.
	var until := Time.get_ticks_msec() + (1600 if aboard else 0)
	var i := 0
	while i < 24 or Time.get_ticks_msec() < until:
		for p: Place in stage.find_children("*", "Place", true, false):
			p.run_to(0.0, cam.global_position)
		await process_frame
		i += 1
	RenderingServer.render_loop_enabled = true
	# Lamps' shadows are drawn once and kept until something in them moves, so the first frames count more.
	for j in 5:
		for p: Place in stage.find_children("*", "Place", true, false):
			p.run_to(j / 60.0, cam.global_position)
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
	print("%-14s %7d %7d %10d %10d %6d %7d %8d  %s" % [name, got["draws"], got["shadow draws"], got["triangles"], got["shadow triangles"],
		got["lamps"], got["shadow lamps"], got["video MB"], "OVER: " + "; ".join(bad) if bad else ""])
	if bad and arg.level == "high":
		_over += 1
	if arg.out != "/tmp/shots":
		DirAccess.make_dir_recursive_absolute(arg.out)
		root.get_texture().get_image().save_png("%s/%s%s.png" % [arg.out, name, arg.tag])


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
	sun.shadow_enabled = true


func _room_eye(called: String) -> Transform3D:
	var r := _ship_here.data.room(called)
	var from := Vector3((r.min.x + r.max.x) * 0.5, r.min.y + 1.65, r.max.z - 0.4)
	return Transform3D(Basis(), from).looking_at(Vector3(from.x, r.min.y + 1.2, r.min.z))

