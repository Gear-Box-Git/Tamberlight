extends SceneTree
## Photographs one thing from every side a player can reach, in the game's own renderer. See README.md.
##   godot --path client -s "$PWD/tools/inspect/look_round.gd" -- subject=ship:tern out=/tmp/look [sets=walk,rooms] [only=text] [level=high] [size=1280x720]
## subject: ship:<name>, place:<name>, kit:<file in assets/places>, gun:<name>[+part...], model:<res path>,
##   person:<body>[:<clothes>], armour:<body>:<maker_weight>, animal:<kind>, module:<piece of a base>,
##   base:<kind of module, or a few joined with +>
## sets, for a ship: orbit, walk, near, under, moves, motion, rooms, states, flames, far. For a place: floors, things, doors, use, reach.
##   For the rest: still, motion, damaged (people and base modules). levels works on all of them, when asked for.
## cam=x,y,z,tx,ty,tz,fov takes a picture of your own instead; give more with ; between, each as name@pose@numbers. pose=gear:1,door_side:1 sets a ship's parts for it, and stage=space or ground. bays=1 stands a port's hangars too.
## Beside each picture goes a second one for the machine: holes (green) and the backs of surfaces (magenta).
## views.json lists every camera with the share of both, so any picture can be taken again.

const MOONS := {2: 200000.0, 3: 125000.0, 4: 90000.0}     # radius of each moon by body number
const FRAMES := {"vantry": [7, Vector3.ZERO], "corrin_hangar": [5, Vector3(0, 60, -63)]}
const DUG := {"hale_prison": "Hale Mine"}       ## Places whose walls are a cave of data/world/caves.ron.
const EYE := 1.65
const HIGH := Vector3(0, 400, 0)     ## Ships are looked at on an apron this far above Vantry, in its light.
const FOV := 80.0

var arg := {"subject": "", "out": "/tmp/look", "sets": "", "only": "", "level": "high", "size": "1280x720", "cam": "", "pose": "", "stage": "", "bays": "",
	"step": "", "checks": "1", "list": "", "time": "0", "ship": "tern", "frames": "4", "warm": "90", "lamps": "1", "floors": "40", "quick": "", "resume": "", "seen": "", "torch": "", "moving": ""}
var world: Node3D
var caves: Node3D                    ## Beside open ground, so that a cave's mouth is not a hole into nothing.
var cam := Camera3D.new()
var _stage: Node3D
var _views: Array[Dictionary] = []
var _frame := 5
var _settled := false
var _solid_ship: PhysicsDirectSpaceState3D
var _at := Vector3(0, 0, -3000)
var _turn := Basis.IDENTITY          ## How the stage is turned on the moon, for a place dug into it.
var _plain := Environment.new()
var _back: ShaderMaterial
var _ship: ShipModel
var _fx: ShipVfx                     ## Flames and the glow of entry, made when a view first wants them.
var _place: Place
var _apron: Node3D


func _initialize() -> void:
	for a in OS.get_cmdline_user_args():
		var kv := a.split("=", true, 1)
		if not arg.has(kv[0]):
			push_error("no option " + kv[0])
		arg[kv[0]] = kv[1]
	_run()


func _run() -> void:
	await process_frame
	var wh: PackedStringArray = arg.size.split("x")
	root.size = Vector2i(int(wh[0]), int(wh[1]))
	root.content_scale_size = root.size
	DirAccess.make_dir_recursive_absolute(arg.out)
	var kind: String = arg.subject.get_slice(":", 0)
	var studio: bool = arg.stage == "studio" or arg.stage != "world" and kind not in ["ship", "place", "spot"]
	if not studio:
		world = load("res://world/world.tscn").instantiate()
		root.add_child(world)
	cam.near = 0.05
	cam.far = 1000000.0
	cam.keep_aspect = Camera3D.KEEP_WIDTH
	root.add_child(cam)
	cam.current = true
	UiSettings.shared().set_value("graphics", arg.level)
	Quality.shared().apply_to(root)
	if studio:
		_studio()
	else:
		var look: Node = load("res://look/look.gd").new()
		look.world = world
		root.add_child(look)
	_plain.background_mode = Environment.BG_COLOR
	_plain.background_color = Color(0, 1, 0)
	_plain.tonemap_mode = Environment.TONE_MAPPER_LINEAR
	var sh := Shader.new()
	sh.code = "shader_type spatial; render_mode unshaded, cull_front, fog_disabled; void fragment() { ALBEDO = vec3(1.0, 0.0, 1.0); }"
	_back = ShaderMaterial.new()
	_back.shader = sh
	_stage = Node3D.new()
	root.add_child(_stage)
	var name: String = arg.subject.get_slice(":", 1)
	match kind:
		"ship": await _plan_ship(name)
		"place": await _plan_place(name)
		"spot": _plan_spot(name)
		"kit": _plan_kit(name)
		"base": _plan_base(name)
		"gun", "model", "person", "armour", "animal", "module", "cargo":
			for what in _each(kind, arg.subject.substr(kind.length() + 1)):
				await _plan_model(kind, what)
		_: push_error("no subject like " + arg.subject)
	if arg.cam != "":
		_views = []
		var all: String = FileAccess.get_file_as_string(arg.cam.trim_prefix("file:")).strip_edges() if arg.cam.begins_with("file:") else arg.cam
		for one: String in all.split(";", false):
			var c: PackedFloat64Array = one.get_slice("@", one.count("@")).split_floats(",")
			var v := {"name": one.get_slice("@", 0) if "@" in one else "cam%d" % _views.size(), "from": Vector3(c[0], c[1], c[2]), "to": Vector3(c[3], c[4], c[5]), "fov": c[6] if c.size() > 6 else FOV, "stage": arg.stage}
			v.pose = one.get_slice("@", 1) if one.count("@") > 1 else arg.pose
			_views.append(v)
	if "levels" in arg.sets.split(","):
		_level_views()
	if arg.only != "":
		var some := RegEx.create_from_string(arg.only)
		_views = _views.filter(func(v: Dictionary) -> bool: return some.search(v.name) != null)
	var before := JSON.parse_string(FileAccess.get_file_as_string(arg.out + "/views.json")) as Dictionary if arg.resume != "" and FileAccess.file_exists(arg.out + "/views.json") else {}
	if not before.is_empty():        # the same pieces as the first time
		var had: Array = before.views.map(func(v: Dictionary) -> String: return v.name)
		_views = _views.filter(func(v: Dictionary) -> bool: return not v.name.begins_with("thing_") or v.name in had)
	elif arg.seen != "":             # a piece of a kit photographed for one place need not be taken again for the next
		var old := FileAccess.get_file_as_string(arg.seen).split("\n", false)
		_views = _views.filter(func(v: Dictionary) -> bool: return not (v.name.begins_with("thing_") and not v.name.begins_with("thing_own_") and v.name in old))
		var f := FileAccess.open(arg.seen, FileAccess.READ_WRITE if FileAccess.file_exists(arg.seen) else FileAccess.WRITE)
		f.seek_end()
		for v in _views:
			f.store_line(v.name)
		f.close()
	print("views ", _views.size())
	_save_views()                    # so a run that is cut short still has its list
	if arg.quick != "" and world:
		world.set_quality(0, 0)
		_views = _views.filter(func(v: Dictionary) -> bool: return v.get("inside", false) or not v.name.begins_with("floor_") or v.name.right(1) in ["0", "1"])
	if arg.lamps == "0":
		_views = _views.filter(func(v: Dictionary) -> bool: return v.get("inside", true))
	if arg.moving != "":             # smoothing over time would smear one picture into the next
		root.use_taa = false
		root.msaa_3d = Viewport.MSAA_4X       # or the bars of every grating count as flicker
	if arg.list == "":
		for v in _views:
			if arg.resume == "" or not FileAccess.file_exists("%s/%s.jpg" % [arg.out, v.name]):      # goes on after a run that was cut short
				await _shoot(v)
	_save_views()
	print("DONE")
	OS.kill(OS.get_process_id())     # the world's threads can hold up a normal quit


## Single models stand in plain daylight: many times faster than the real world round them. stage=world gives that.
func _studio() -> void:
	var env := Environment.new()
	env.background_mode = Environment.BG_SKY
	env.sky = Sky.new()
	var sky := ProceduralSkyMaterial.new()
	sky.sky_top_color = Color(0.32, 0.36, 0.42)
	sky.sky_horizon_color = Color(0.62, 0.62, 0.6)
	sky.ground_bottom_color = Color(0.2, 0.19, 0.18)
	sky.ground_horizon_color = Color(0.5, 0.49, 0.47)
	env.sky.sky_material = sky
	env.ambient_light_source = Environment.AMBIENT_SOURCE_SKY
	env.ambient_light_energy = 1.3
	env.tonemap_mode = Environment.TONE_MAPPER_AGX
	env.ssao_enabled = true
	env.ssao_radius = 0.3
	var around := WorldEnvironment.new()
	around.environment = env
	root.add_child(around)
	var sun := DirectionalLight3D.new()
	sun.rotation_degrees = Vector3(-42, 215, 0)
	sun.light_energy = 2.2
	sun.shadow_enabled = true
	sun.directional_shadow_mode = DirectionalLight3D.SHADOW_ORTHOGONAL
	sun.directional_shadow_max_distance = 60.0 if arg.subject.begins_with("ship") or arg.subject.begins_with("place") or arg.subject.begins_with("base") or arg.subject.begins_with("module") else 12.0
	root.add_child(sun)
	var fill := DirectionalLight3D.new()
	fill.rotation_degrees = Vector3(-15, 50, 0)
	fill.light_energy = 0.7
	fill.sky_mode = DirectionalLight3D.SKY_MODE_LIGHT_ONLY
	root.add_child(fill)
	root.use_taa = false             # or the picture before shows through
	root.msaa_3d = Viewport.MSAA_4X


func _save_views() -> void:
	var f := FileAccess.open(arg.out + "/views.json", FileAccess.WRITE)
	f.store_string(JSON.stringify({"subject": arg.subject, "views": _views.map(func(v: Dictionary) -> Dictionary:
		var o := v.duplicate()
		o.from = [v.from.x, v.from.y, v.from.z]
		o.to = [v.to.x, v.to.y, v.to.z]
		for key in ["show", "act"]:
			o.erase(key)
		return o)}, " "))
	f.close()


func _view(name: String, from: Vector3, to: Vector3, more := {}) -> void:
	if from.distance_to(to) < 0.01:
		return
	var v := {"name": name, "from": from, "to": to, "fov": FOV}
	v.merge(more, true)
	_views.append(v)


var _torch: SpotLight3D
var _warm := false                   ## The first view for `moving.py` has been waited for.


func _shoot(v: Dictionary) -> void:
	if v.has("level") and v.level != UiSettings.shared().get_value("graphics"):
		UiSettings.shared().set_value("graphics", v.level)
		Quality.shared().apply_to(root)
	if _ship:
		_pose_ship(v)
	if v.has("act"):         # puts it part-way through something
		v.act.call()
	if v.has("show"):
		for n: Node3D in _stage.get_children():
			n.visible = n == v.show
	var up: Vector3 = v.get("up", Vector3.UP if absf((v.to - v.from).normalized().y) < 0.985 else Vector3.FORWARD)
	cam.look_at_from_position(v.from, v.to, up)
	cam.fov = v.fov
	if arg.torch != "":              # a lamp in the hand, for the dark side of things
		if _torch == null:
			_torch = SpotLight3D.new()
			_torch.spot_angle = 50.0
			_torch.spot_attenuation = 0.6
			_torch.position = Vector3(-0.3, 0.3, 0)
			cam.add_child(_torch)
		var off: float = v.from.distance_to(v.to)
		_torch.spot_range = off * 6.0
		_torch.light_energy = float(arg.torch) * pow(off, 0.6)
	var shut_in: bool = arg.quick != "" and world != null and (v.get("inside", false) or _ship != null or world != null and arg.quick != "" and _place != null and not (v.name.begins_with("floor_") and v.name.ends_with("_0")))
	if world:                        # quick=1 leaves the moon out of all but the views out in the open, which is many times faster without a graphics card
		world.get_node("Ground").visible = not shut_in
	if not shut_in or not _settled:
		await _settle()
		_settled = true
	if _place:
		for q: Dictionary in _place.points():        # doors and lifts go back to shut and down after each view
			if q.moves:
				_place.set_point(q.name, v.get("open", 0.0) if v.get("moves", "") == q.name else 0.0, 0.0)
		RenderingServer.viewport_set_disable_3d(root.get_viewport_rid(), true)
		for i in int(arg.warm):         # people come in one a frame, and need a few seconds to find their stride
			_place.run_to(float(arg.time) + (i + 1 - int(arg.warm)) / 60.0, cam.global_position)
			await process_frame
		RenderingServer.viewport_set_disable_3d(root.get_viewport_rid(), false)
	for i in int(arg.frames) + (4 if v.has("level") else 0):
		if arg.lamps == "0":         # what is still bright in a closed room is light that comes through its walls
			for l in root.find_children("*", "Light3D", true, false):
				if not l is DirectionalLight3D:
					l.visible = false
		await process_frame
	await RenderingServer.frame_post_draw
	root.get_texture().get_image().save_jpg("%s/%s.jpg" % [arg.out, v.name], 0.92)
	if arg.moving != "":
		await _moving(v)
	if arg.checks == "1":
		await _check(v)


## Takes the same view again for `moving.py`, in a folder of its own: as it is, twice; from a hair to the side, where only surfaces that
## flicker change. moving=2 adds every mesh at its finest, and nothing left out for being far away.
func _moving(v: Dictionary) -> void:
	var dir: String = arg.out + "/moving"
	DirAccess.make_dir_recursive_absolute(dir)
	var coarse := root.mesh_lod_threshold
	var shot := func(what: String) -> void:
		await RenderingServer.frame_post_draw
		root.get_texture().get_image().save_png("%s/%s.%s.png" % [dir, v.name, what])
	if not _warm:                    # reflections are caught in the first second
		_warm = true
		for i in 60:
			await process_frame
	await shot.call("a")
	await shot.call("same")
	var was := cam.position
	cam.position += cam.basis.x * 0.002 + cam.basis.y * 0.001
	cam.near *= 1.03
	await shot.call("hair")
	cam.position = was
	cam.near /= 1.03
	if arg.moving != "2":
		return
	root.mesh_lod_threshold = 0.0
	await shot.call("fine")
	root.mesh_lod_threshold = coarse
	var ranges: Array = []
	for n: GeometryInstance3D in _stage.find_children("*", "GeometryInstance3D", true, false):
		if n.visibility_range_end > 0.0 or n.visibility_range_begin > 0.0:
			ranges.append([n, n.visibility_range_begin, n.visibility_range_end])
			n.visibility_range_end = 0.0 if n.visibility_range_begin == 0.0 else 0.001       # the plain stand-ins go, the real pieces stay
			n.visibility_range_begin = 0.0
	if not ranges.is_empty():
		await shot.call("near")
	for r: Array in ranges:
		r[0].visibility_range_begin = r[1]
		r[0].visibility_range_end = r[2]


## Takes the same view with backs of surfaces and holes painted, and counts them.
func _check(v: Dictionary) -> void:
	var mats := {}
	for g: GeometryInstance3D in _stage.find_children("*", "GeometryInstance3D", true, false):
		if not g.is_visible_in_tree():
			continue
		var mesh: Mesh = g.mesh if g is MeshInstance3D else (g.multimesh.mesh if g is MultiMeshInstance3D and g.multimesh else null)
		if mesh == null:
			continue
		for i in mesh.get_surface_count():
			var m: Material = g.get_active_material(i) if g is MeshInstance3D else (g.material_override if g.material_override else mesh.surface_get_material(i))
			if m and m.next_pass == null and not mats.has(m) and _solid(m):
				mats[m] = true
				m.next_pass = _back
	cam.environment = _plain
	var haze: Node3D = world.get_node("Haze") if world else Node3D.new()
	var hazy := haze.visible
	haze.visible = false
	root.debug_draw = Viewport.DEBUG_DRAW_UNSHADED
	for i in 2:
		await process_frame
	await RenderingServer.frame_post_draw
	var im := root.get_texture().get_image()
	root.debug_draw = Viewport.DEBUG_DRAW_DISABLED
	haze.visible = hazy
	if world == null:
		haze.free()
	cam.environment = null
	for m: Material in mats:
		m.next_pass = null
	im.resize(im.get_width() / 2, im.get_height() / 2, Image.INTERPOLATE_NEAREST)
	var backs := 0
	var holes := 0
	for y in im.get_height():
		for x in im.get_width():
			var c := im.get_pixel(x, y)
			if c.r > 0.9 and c.b > 0.9 and c.g < 0.1:
				backs += 1
			elif c.g > 0.9 and c.r < 0.1 and c.b < 0.1:
				holes += 1
	var all := float(im.get_width() * im.get_height())
	v.backs = snappedf(backs / all, 0.00001)
	v.holes = snappedf(holes / all, 0.00001)
	if backs > 0 or (v.get("inside", false) and holes > 0):
		im.save_png("%s/%s.check.png" % [arg.out, v.name])


static func _solid(m: Material) -> bool:
	if m is BaseMaterial3D:
		return m.cull_mode == BaseMaterial3D.CULL_BACK and m.transparency == BaseMaterial3D.TRANSPARENCY_DISABLED
	if m is ShaderMaterial and m.shader:
		return not (m.shader.code.contains("cull_disabled") or m.shader.code.contains("cull_front") or m.shader.code.contains("ALPHA"))
	return false


## Waits, without drawing, until the ground round the camera is built.
func _settle() -> void:
	if world == null:
		return
	var at: Vector3 = _at + _turn * cam.global_position
	world.global_position = cam.global_position
	RenderingServer.viewport_set_disable_3d(root.get_viewport_rid(), true)
	var quiet := 0
	while quiet < 2:
		world.set_view(_frame, at.x, at.y, at.z, float(arg.time))
		if caves:
			caves.global_position = cam.global_position
			caves.set_view(_frame, at.x, at.y, at.z, float(arg.time))
			caves.light_way(cam.global_basis, true)
		quiet = quiet + 1 if world.surroundings.unfinished == 0 and (caves == null or caves.surroundings.unfinished == 0) else 0
		await process_frame
	RenderingServer.viewport_set_disable_3d(root.get_viewport_rid(), false)


func _sets(all: Array) -> Array:
	return all if arg.sets == "" else Array(arg.sets.split(","))


## The same views at every graphics level: those that fit `only`, or six spread over all there are.
func _level_views() -> void:
	var from := _views
	if arg.only != "":
		var some := RegEx.create_from_string(arg.only)
		from = _views.filter(func(v: Dictionary) -> bool: return some.search(v.name) != null)
	elif from.size() > 6:
		from = []
		for i in 6:
			from.append(_views[i * (_views.size() - 1) / 5])
	arg.only = ""
	_views = []
	for level: String in ["low", "medium", "high", "ultra"]:     # all of one level together: changing it is slow
		for v in from:
			var o := v.duplicate()
			o.name = "%s_level_%s" % [v.name, level]
			o.level = level
			_views.append(o)


# --- ships ---------------------------------------------------------------------------------------

func _pose_ship(v: Dictionary) -> void:
	var space: bool = v.get("stage", "ground") == "space" or arg.quick != ""      # the moon is what takes the time
	_frame = 5 if space else 7
	_at = Vector3(0, 0, -3000) if space else HIGH
	_apron.visible = not space
	for g in _ship.data.groups():
		_ship.set_group(g, 0.0)
	if not space:
		_ship.set_group("gear", 1.0)
	for t: ShipTurret in _ship._turrets:                     # straight there, not over the seconds it takes
		var called := StringName(t.data.name)
		if v.has("aim") or t.want != Vector3.ZERO:
			_ship.set_group(called, 1.0 if v.has("aim") else 0.0)
			for gun: Dictionary in t.data.guns:
				_ship.aim_turret(gun.name, v.get("aim"))
			for i in 200:
				if not _ship._step_turret(t, 0.1):
					break
	var state := {"throttle": 0.0, "lift": 0.0, "skin_temp": 290.0, "dimmed": 0.0}
	state.merge(v.get("state", {}), true)
	_ship.apply_visible(state, 0.0)
	for p: String in str(v.get("pose", "")).split(",", false):       # last, or idle lift engines shut their covers again
		_ship.set_group(p.get_slice(":", 0), p.get_slice(":", 1).to_float())
	_flames(v.get("fx", {}))
	for g: StringName in [&"nav", &"landing"]:
		_ship.set_lights(g, v.has("lights"))
	_ship.set_lights(&"alarm", v.has("alarm"))
	for g: StringName in _ship._lamp_groups:     # a dead ship has only its red lamps, as in the game
		if g != &"alarm":
			_ship.set_lights(g, not v.has("alarm"))
	var room := _ship.data.room_at(v.from, 0.1)
	_ship.set_aboard(room != "")
	if room != "":
		_ship.see_rooms_from(v.from)
	v.inside = room != ""


## Flames, thrusters and the glow of entry, as a ship in flight has them.
func _flames(state: Dictionary) -> void:
	if _fx == null:
		if state.is_empty():
			return
		_fx = ShipVfx.new()
		_ship.add_child(_fx)
		_fx.setup(_ship)
	for i in 60:                     # they grow over a second or so
		_fx.update(state, 0.1)


## Every engine and thruster burning, seen from beside it and from behind: the flame has to start in the nozzle and miss the hull.
func _flame_views(mid: Vector3, size: float) -> void:
	_flames({"throttle": 0.0})
	var near: Array[Dictionary] = []
	for e in _fx.engines:
		var same := near.filter(func(n: Dictionary) -> bool:
			return n.kind == e.kind and n.dir.dot(e.dir) > 0.9 and n.pos.distance_to(e.pos) < maxf(2.0, e.radius * (8.0 if e.kind == 0 else 3.0)))
		if same.is_empty():
			near.append({"kind": e.kind, "dir": e.dir, "pos": e.pos, "radius": e.radius, "box": AABB(e.pos, Vector3.ZERO)})
		else:
			same[0].box = same[0].box.expand(e.pos)
	for i in near.size():
		var n := near[i]
		var c: Vector3 = n.box.get_center()
		var dir: Vector3 = n.dir
		var far: float = maxf(n.box.size.length() * 1.1 + n.radius * 9.0, 2.5)
		var out: Vector3 = (c - mid).slide(dir)
		out = out.normalized() if out.length() > 0.3 else (Vector3.UP if absf(dir.y) < 0.9 else Vector3.RIGHT)
		var beside: Vector3 = (out + dir.cross(out) * 0.6 + dir * 0.5).normalized()
		var behind: Vector3 = (out * 0.5 + dir * 1.2).normalized()
		var burn := {"mode": 0, "throttle": 1.0} if n.kind == 0 else ({"lift": 1.0} if n.kind == 1 else {"rcs_translate": -dir})
		var aim: Vector3 = c + dir * n.radius * 1.5
		var what: String = ["main", "lift", "jet"][n.kind]
		for way: Array in [["a", beside], ["b", behind]]:
			_view("flame_%s_%02d%s" % [what, i, way[0]], aim + way[1] * far, aim, {"stage": "space", "state": burn, "fx": burn})
	for c: Array in [["thrust", {"throttle": 1.0}], ["travel", {"throttle": 1.0, "mode": 1}], ["air", {"throttle": 1.0, "air_density": 1.0, "lift": 1.0}], ["lift", {"lift": 1.0}],
			["entry", {"skin_temp": 1700.0, "air_density": 0.01, "speed": 2500.0, "velocity": Vector3(0, -600, -2400)}], ["entry_mild", {"skin_temp": 1000.0, "air_density": 0.02, "speed": 1500.0, "velocity": Vector3(0, -300, -1500)}]]:
		for way: Array in [["front", Vector3(1, 0.3, -1)], ["rear", Vector3(-1, 0.25, 1.2)], ["below", Vector3(0.6, -0.9, 0.5)]]:
			_view("flying_%s_%s" % [c[0], way[0]], mid + (way[1] as Vector3).normalized() * size * 0.85, mid, {"stage": "space", "state": c[1], "fx": c[1]})


func _plan_ship(name: String) -> void:
	_ship = ShipModel.create(name)
	_stage.add_child(_ship)
	_ship.apply_visible({"throttle": 0.0, "lift": 0.0, "skin_temp": 290.0})
	var d := _ship.data
	_apron = MeshInstance3D.new()
	var plane := PlaneMesh.new()
	plane.size = Vector2.ONE * maxf(300.0, d.length * 4.0)
	var m := StandardMaterial3D.new()
	m.albedo_color = Color(0.36, 0.35, 0.33)
	m.roughness = 0.9
	plane.material = m
	_apron.mesh = plane
	_apron.position.y = d.ground
	_stage.add_child(_apron)
	var box := _box_of(_ship._levels[0], false)
	var mid := box.get_center()
	var solid := _solids_of(_ship)
	_solid_ship = solid
	for i in 3:
		await physics_frame
	var sets := _sets(["orbit", "walk", "near", "under", "moves", "motion", "rooms", "states", "flames", "far"])
	if arg.sets == "levels":
		sets = ["orbit", "rooms"]
	if "orbit" in sets:
		var far := box.size.length() * 0.85
		for up: float in [-50.0, -15.0, 15.0, 50.0]:
			for i in 8:
				var way := Vector3.FORWARD.rotated(Vector3.RIGHT, deg_to_rad(up)).rotated(Vector3.UP, -TAU * (i + 0.5) / 8)
				_view("orbit_%+03d_%03d" % [up, i * 45 + 22], mid + way * far, mid, {"stage": "space"})
	var eye_y: float = d.ground + EYE
	var round_it := _outline(box, 3.0, maxf(5.0, d.length / 12.0))
	if "walk" in sets:
		for i in round_it.size():
			var p: Vector3 = round_it[i]
			p.y = eye_y
			var to := Vector3(clampf(p.x, box.position.x * 0.5, box.end.x * 0.5), lerpf(eye_y, mid.y, 0.5), clampf(p.z, box.position.z * 0.9, box.end.z * 0.9))
			_view("walk_%02d" % i, p, to)
	if "near" in sets:       # an arm's length from the skin, straight on and along it
		var n := 0
		var seen: Array[Vector3] = []
		for p: Vector3 in _outline(box, 1.0, maxf(2.5, d.length / 20.0)):
			var inward := Vector3(0, 0, mid.z) - Vector3(p.x, 0, clampf(p.z, box.position.z * 0.7, box.end.z * 0.7))
			inward = Vector3(-p.x, 0, clampf(p.z, box.position.z * 0.85, box.end.z * 0.85) - p.z).normalized()
			for high: float in [EYE, 3.2]:
				var hit := _hit(solid, Vector3(p.x, d.ground + high, p.z), inward, box.size.length())
				if hit.is_empty():
					continue
				if seen.any(func(s: Vector3) -> bool: return s.distance_to(hit.position) < 1.2):
					continue
				seen.append(hit.position)
				var out: Vector3 = hit.normal
				var from: Vector3 = hit.position + (out * Vector3(1, 0.3, 1)).normalized() * 1.3
				from.y = maxf(from.y, d.ground + 0.5)
				if high > EYE and from.y < d.ground + 2.2:
					continue
				_view("near_%02d_%s" % [n, "eye" if high == EYE else "high"], from, hit.position)
			n += 1
	if "under" in sets:
		var n := 0
		var z := box.position.z + 1.0
		while z < box.end.z:
			for x: float in [-0.3, 0.0, 0.3]:
				var at := Vector3(x * box.size.x, d.ground + 0.95, z)
				var hit := _hit(solid, Vector3(at.x, d.ground + 0.05, z), Vector3.UP, 30.0)
				if hit.is_empty() or hit.position.y < at.y + 0.35:
					continue
				_view("under_%02d_fwd" % n, at, at + Vector3(0, 0.75, -1.5))
				_view("under_%02d_aft" % n, at, at + Vector3(-x, 0.75, 1.5))
				n += 1
			z += maxf(5.0, d.length / 8.0)
	if "moves" in sets:
		for g in d.groups():
			var gb := _group_box(g)
			if gb.size == Vector3.ZERO:
				continue
			var c := gb.get_center()
			var far := clampf(gb.size.length() * 1.1, 0.7, d.length)
			var room := d.room_at(c, 0.05)
			var eyes: Array[Vector3] = []
			var outside_door := false
			for e in d.doors:
				outside_door = outside_door or (e.group == g and "outside" in e.joins)
			if room == "" or outside_door:
				var out := (c - Vector3(0, mid.y, clampf(c.z, box.position.z * 0.6, box.end.z * 0.6))).normalized()
				if absf(out.y) > 0.8:
					out = (out + Vector3(0.6, 0, 0)).normalized()
				for side: float in [-0.6, 0.6]:
					var from := c + out.rotated(Vector3.UP if absf(out.y) < 0.7 else Vector3.RIGHT, side) * far
					from.y = maxf(from.y, d.ground + 0.6)
					eyes.append(from)
			if room != "" and not outside_door and d.doors.any(func(e: Dictionary) -> bool: return e.group == g) and gb.size.y > minf(gb.size.x, gb.size.z):
				eyes.append_array(_door_eyes(gb, far, solid))
			elif room != "" or outside_door:
				var r := d.room(room) if room != "" else {}
				if not r.is_empty():
					var away: Vector3 = (r.min + r.max) * 0.5 - c
					away.y = 0
					away = away.normalized() if away.length() > 0.05 else Vector3.RIGHT
					var from: Vector3 = c + away * far
					from.y = r.min.y + EYE
					eyes.append(from.clamp(r.min + Vector3.ONE * 0.25, r.max - Vector3.ONE * 0.25))
			var low := -1.0 if ShipData.is_signed(d.motions_of(g)[0]) else 0.0
			for i in eyes.size():
				for open: float in [low, 0.5, 1.0]:
					_view("moves_%s_%d_%s" % [g, i, {-1.0: "low", 0.0: "shut", 0.5: "half", 1.0: "open"}[open]], eyes[i], c,
						{"pose": "%s:%s" % [g, open], "stage": "space" if g in ["dock", "hatch_dock"] else "ground"})
	if "motion" in sets:     # everything on its way at once, as when a pilot starts up in a hurry; then the guns
		var all: Array = Array(d.groups())
		var r2 := box.size.length() * 0.8
		for at: float in [0.25, 0.75]:
			for c: Array in [["front", Vector3(1, 0.15, -1)], ["rear", Vector3(-1, 0.15, 1)], ["below", Vector3(0.5, -0.8, 0.3)]]:
				_view("motion_%02d_%s" % [at * 100, c[0]], mid + (c[1] as Vector3).normalized() * r2, mid,
					{"stage": "space", "pose": ",".join(all.map(func(g: String) -> String: return "%s:%s" % [g, at]))})
		for g in _ship.turret_names():
			var of: ShipTurret
			for t: ShipTurret in _ship._turrets:
				if t.data.name == String(g) or t.data.guns.any(func(q: Dictionary) -> bool: return q.name == String(g)):
					of = t
			if of == null:
				continue
			var c: Vector3 = of.data.pivot
			var out: Vector3 = of.data.up
			var far: float = clampf((float(of.data.muzzle) + of.data.arm.length()) * 2.6, 2.0, 16.0)
			var aside := Vector3(1.0, 0, -0.8) if absf(out.y) > 0.5 else Vector3(0, 0.5, -1.0)
			for way: Array in [["ahead", Vector3.FORWARD], ["right", Vector3(1, 0, -0.3)], ["back", Vector3(0.2, 0, 1)], ["steep", Vector3(-0.6, signf(c.y - mid.y), -0.6)]]:
				_view("motion_%s_%s" % [g, way[0]], c + (aside + out * 0.7).normalized() * far, c, {"stage": "space", "aim": way[1]})
			_view("motion_%s_breech" % g, c - (Vector3(-0.6, 0, -1.0) - out * 0.5).normalized() * far * 0.6, c, {"stage": "space", "aim": Vector3(-0.6, 0, -1.0) + out * 9.0})      # its back, with the barrels as high as they go
	if "rooms" in sets:
		for r in d.rooms:
			_room_views(r)
	if "states" in sets:     # the whole ship, and every room, in each condition a player can find it in
		var side := mid + Vector3(1, 0.25, -1).normalized() * box.size.length() * 0.75
		var tail := mid + Vector3(-1, 0.2, 1.1).normalized() * box.size.length() * 0.75
		var all_doors := ",".join(Array(d.groups()).filter(func(g: String) -> bool: return g.begins_with("door_") or g.begins_with("hatch_") or g.begins_with("bay_")).map(func(g: String) -> String: return g + ":1"))
		for c: Array in [["dead", {"state": {"dimmed": 1.0}}], ["lamps", {"lights": true}], ["alarm", {"alarm": true}], ["open", {"pose": all_doors}],
				["half", {"pose": all_doors.replace(":1", ":0.5") + ",gear:0.5"}], ["thrust", {"stage": "space", "state": {"throttle": 1.0}}],
				["lift", {"stage": "space", "state": {"lift": 1.0}}], ["hot", {"stage": "space", "state": {"skin_temp": 1300.0}}], ["panels", {"stage": "space", "pose": "panels:1,wingtips:1"}]]:
			_view("state_%s_front" % c[0], side, mid, c[1])
			_view("state_%s_rear" % c[0], tail, mid, c[1])
			if c[0] in ["dead", "alarm", "open"]:
				for r in d.rooms:
					var p: Vector3 = Vector3(lerpf(r.min.x, r.max.x, 0.3), minf(r.min.y + EYE, r.max.y - 0.15), r.max.z - 0.4)
					_view("state_%s_%s" % [c[0], r.name], p, Vector3((r.min.x + r.max.x) / 2, r.min.y + 1.0, r.min.z), c[1])
	if "flames" in sets:
		_flame_views(mid, box.size.length())
	if "far" in sets:        # each detail level just before and just after it changes, seen through a long lens
		var size := d.length / 40.0
		for m2: float in [60.0, 110.0, 135.0, 560.0, 680.0]:
			_view("far_%04dm" % m2, mid + Vector3(1, 0.3, -0.8).normalized() * m2 * size, mid, {"stage": "space", "fov": rad_to_deg(2.0 * atan(d.length * 0.6 / (m2 * size)))})


func _room_views(r: Dictionary) -> void:
	var low: Vector3 = r.min
	var size: Vector3 = r.max - r.min
	var spots: Array[Vector3] = []
	var most := 6 if size.x * size.z < 60.0 else 12
	var across := maxi(2, roundi(size.x / 2.0))
	var along := maxi(2, roundi(size.z / 2.0))
	for i in across:
		for j in along:
			var p := low + Vector3(size.x * (i + 0.5) / across, minf(EYE, size.y - 0.15), size.z * (j + 0.5) / along)
			if _clear(p):
				spots.append(p)
	spots = _spread(spots, most)
	var c := low + size * 0.5
	for i in spots.size():
		var p := spots[i]
		var first := atan2(c.x - p.x, c.z - p.z)
		for k in 4:
			var way := Vector3(sin(first + k * PI / 2), -0.18 if k % 2 == 0 else -0.45, cos(first + k * PI / 2))
			_view("room_%s_%d_%d" % [r.name, i, k], p, p + way)
	if spots:
		_reach_views("room_%s" % r.name, spots[spots.size() / 2], low.y, _solid_ship, maxf(size.x, size.z))
		var p := spots[0]
		_view("room_%s_up" % r.name, p - Vector3(0, 0.3, 0), p + Vector3(c.x - p.x + 0.01, 1.2, c.z - p.z))
		_view("room_%s_down" % r.name, p, p + Vector3(c.x - p.x + 0.01, -1.2, c.z - p.z))


## No solid box of the ship within a head's width of this point.
func _clear(p: Vector3) -> bool:
	for s: Dictionary in _ship.data.raw.solids:
		if s.when == "open":
			continue
		var q: Vector3 = (s.quat as Quaternion).inverse() * (p - s.pos)
		var h: Vector3 = s.half + Vector3.ONE * 0.15
		if absf(q.x) < h.x and absf(q.y) < h.y and absf(q.z) < h.z:
			return false
	return true


func _group_box(group: String) -> AABB:
	var out := AABB()
	for m in _ship.data.motions_of(group):
		for n: Node in _ship.find_children(m.part, "Node3D", true, false):
			var b := _box_of(n, false)
			if b.size != Vector3.ZERO:
				out = b if out.size == Vector3.ZERO else out.merge(b)
	return out


# --- open ground ---------------------------------------------------------------------------------

## A spot of test mode's list on a moon, in daylight: at eye height, from a roof's height, and from a low ship.
func _plan_spot(id: String) -> void:
	var known: Array = JSON.parse_string(FileAccess.get_file_as_string(ProjectSettings.globalize_path("res://").path_join("../data/world/places.json")))
	known = known.filter(func(p: Dictionary) -> bool: return p.id == id and p.body > 0)
	if known.is_empty():
		push_error("no spot on a moon called " + id)
		return
	var p: Dictionary = known[0]
	_frame = int(p.body)
	_at = Vector3(p.foot[0], p.foot[1], p.foot[2])
	var up := _at.normalized()
	caves = load("res://world/cave.tscn").instantiate()
	root.add_child(caves)
	caves.open(world)
	var radius: float = MOONS[_frame]
	print("feet %.2f m above the ground" % (_at.length() - radius - world.get_node("Ground").ground_height(_frame, _at.x, _at.y, _at.z)))
	_daylight(up)
	arg.checks = "0"                 # there is only ground, which has its own tests
	var east := Vector3.UP.cross(up).normalized()
	for v: Array in [["eye", EYE, -0.05], ["roof", 12.0, -0.25], ["air", 250.0, -0.5]]:
		for k in 4:
			var away := east.rotated(up, k * TAU / 4)
			_view("%s_%s_%d" % [id, v[0], k], up * v[1], up * (v[1] + v[2] * 10.0) + away * 10.0, {"up": up})


## How far a point of a place stands above the real ground of the moon the place is on.
func _above_ground(pose: Transform3D, moon: int, p: Vector3) -> float:
	var at := pose * p
	return at.length() - float(MOONS[moon]) - float(world.get_node("Ground").ground_height(moon, at.x, at.y, at.z))


## Sets the time to the first with the sun a third of the way up, or the best there is, unless one was asked for.
func _daylight(up: Vector3) -> void:
	if arg.time != "0":
		return
	var best := -1.0
	for i in 48:
		var seconds := i * 300.0
		var high: float = up.dot(world.get_node("Ground").place_of(0, _frame, 0.0, 0.0, 0.0, seconds).origin.normalized())
		if high > best:
			best = high
			arg.time = str(seconds)
		if high > 0.5:
			break
	print("sun %.0f degrees up at %s s" % [rad_to_deg(asin(best)), arg.time])


# --- places --------------------------------------------------------------------------------------

func _plan_place(name: String) -> void:
	var f: Array = FRAMES.get(name, [5, Vector3(0, 0, -30000)])
	_frame = f[0]
	_at = f[1]
	var on_ground := name == "vantry"             # the game hides the ground a place was built with, as boot/scenery.gd does
	if world and not FRAMES.has(name):            # where it stands in the game, with the ground worked for it
		world.get_node("Ground").open_sites()
		var site: int = world.get_node("Ground").site(name)
		if site >= 0:
			_frame = site
			_at = Vector3.ZERO
			_daylight(Vector3.UP)
	if world and DUG.has(name):                   # in the rock that was cut for it
		var stands: Array = world.get_node("Ground").cave_stands(DUG[name])
		_frame = stands[0]
		_at = stands[1].origin
		_turn = stands[1].basis
		_daylight(_at.normalized())
		caves = load("res://world/cave.tscn").instantiate()
		root.add_child(caves)
		caves.open(world)
		for n: Node3D in [world, caves]:
			n.basis = _turn.inverse()
	var moon := 0
	var pose := Transform3D.IDENTITY
	if world and not FRAMES.has(name) and _at == Vector3.ZERO:
		for m: int in MOONS:
			var t: Transform3D = world.get_node("Ground").place_of(_frame, m, 0.0, 0.0, 0.0, 0.0)
			if absf(t.origin.length() - float(MOONS[m])) < 5000.0:
				moon = m
				pose = t
				on_ground = true
	_place = Place.new()
	_place.place = name
	_place.with_collision = true
	_stage.add_child(_place)
	_place.show_group("standin_ship", false)
	if arg.bays != "":  # a port's hangars stand where its file marks them, as in the game
		Bays.stand(_place, _place.data.spawns)
	if on_ground:
		_place.show_group("standin_terrain", false)
	if arg.ship != "" and name in ["vantry", "corrin_hangar"]:
		for sp: Dictionary in _place.data.spawns:
			if sp.name in ["ship_tern", "pad_1"]:
				var s := ShipModel.create(arg.ship)
				_place.add_child(s)
				s.position = Place._v(sp.at) - Vector3.UP * s.data.ground
				s.rotation_degrees.y = sp.yaw
				s.set_group("gear", 1.0)
	for i in 3:
		await physics_frame
	if arg.cam != "":                # pictures of somebody's own need no search for where a player can stand
		return
	var space := root.world_3d.direct_space_state
	var step := float(arg.step) if arg.step else 2.0
	var box := AABB()
	for c: Dictionary in _place.data.colliders:
		var b := AABB(Place._v(c.at), Vector3.ZERO).grow(0.5)
		box = b if box.size == Vector3.ZERO else box.merge(b)
	if box.size.x * box.size.z / step / step > 40000.0:
		step = sqrt(box.size.x * box.size.z / 40000.0)
	var spots: Array[Vector3] = []
	var body := CapsuleShape3D.new()
	body.radius = 0.28
	body.height = 1.5
	var x := box.position.x
	while x < box.end.x:
		var z := box.position.z
		while z < box.end.z:
			var y := box.end.y + 5.0
			for k in 12:
				var hit := space.intersect_ray(PhysicsRayQueryParameters3D.create(Vector3(x, y, z), Vector3(x, box.position.y - 2.0, z)))
				if hit.is_empty():
					break
				y = hit.position.y - 0.3
				if hit.normal.y < 0.8:
					continue
				var q := PhysicsShapeQueryParameters3D.new()
				q.shape = body
				q.transform.origin = hit.position + Vector3.UP * 1.05
				if space.intersect_shape(q, 1).is_empty():
					spots.append(hit.position + Vector3.UP * EYE)
			z += step
		x += step
	# Roofs and ledges nobody can walk to are left out: keep floors joined to a place where people appear.
	var starts: Array = _place.data.spawns.filter(func(s: Dictionary) -> bool: return not s.name.begins_with("ship") and not s.name.begins_with("hangar_origin")).map(func(s: Dictionary) -> Vector3: return Place._v(s.at) + Vector3.UP * EYE)
	for s: ShipModel in _place.find_children("*", "ShipModel", false, false):     # not inside a parked ship
		spots = spots.filter(func(p: Vector3) -> bool:
			var q := s.to_local(p)
			return absf(q.x) > 3.5 or absf(q.z) > s.data.length / 2 + 1.0)
	# A stand-in yard can lie below the real ground, where nobody can be. Rooms dug into the ground stay.
	var all := spots.size()
	if moon > 0:
		var dug: Array = _place.data.probes.filter(func(r: Dictionary) -> bool: return r.interior).map(func(r: Dictionary) -> AABB:
			return AABB(Place._v(r.at) - Place._v(r.size) * 0.5, Place._v(r.size)))
		spots = spots.filter(func(p: Vector3) -> bool:
			return _above_ground(pose, moon, p) > EYE - 0.4 or dug.any(func(b: AABB) -> bool: return b.has_point(p)))
	print("on moon ", moon, ", under its ground ", all - spots.size())
	var walk := _joined(spots, starts, step, space)
	print("floor spots ", spots.size(), ", walkable ", walk.size())
	if walk.size() < 12:
		walk = spots
	# Rooms behind an airlock or a shut door, which that walk never reaches. Two places in each room are always looked at.
	var rooms: Array[Vector3] = []
	for r: Dictionary in _place.data.probes:
		if not r.interior:
			continue
		var room := AABB(Place._v(r.at) - Place._v(r.size) * 0.5, Place._v(r.size)).grow(-0.3)
		var here: Array[Vector3] = []
		here.assign(spots.filter(room.has_point))
		# The box round a domed room has corners outside the dome: take the spots with a roof over them, if there are any.
		var roofed := here.filter(func(p: Vector3) -> bool:
			return not space.intersect_ray(PhysicsRayQueryParameters3D.create(p, Vector3(p.x, box.end.y + 5.0, p.z))).is_empty())
		if not roofed.is_empty():
			here.assign(roofed)
		if here.is_empty():
			print("no floor found in the room at ", r.at)
		for p in here:
			if p not in walk:
				walk.append(p)
		rooms.append_array(_spread(here, 2))
	print("in rooms ", rooms.size(), ", walkable with rooms ", walk.size())
	var sets := _sets(["floors", "things", "doors", "use", "reach", "walls"])
	if "walls" in sets:      # every stretch of wall, and what stands against it, from an arm's length
		_wall_views(walk, space)
	if "reach" in sets:      # the views that standing still in the middle misses: crouched, jumping, on top of things, close to a surface, over the shoulder
		var some := _spread(walk, 6)
		for i in some.size():
			_reach_views("reach_%02d" % i, some[i], some[i].y - EYE, space, 60.0)
		var tops: Array[Vector3] = []
		for p: Vector3 in spots:     # a crate or a bench that somebody can climb on to from the floor beside it
			if p not in walk and walk.any(func(w: Vector3) -> bool: return p.y - w.y > 0.35 and p.y - w.y < 1.4 and Vector2(p.x - w.x, p.z - w.z).length() < step * 1.5):
				tops.append(p)
		for p in _spread(tops, 4):
			_view("reach_top_%d" % _views.size(), p, p + Vector3(sin(_views.size() * 2.0), -0.35, cos(_views.size() * 2.0)), {"inside": _place.is_indoors(p)})
	if "doors" in sets:      # every door, gate and lift shut, half way and open, from both sides; a lift's rider as well
		for q: Dictionary in _place.points().filter(func(q: Dictionary) -> bool: return q.moves):
			_door_views(q, spots, space)
	if "use" in sets:        # every screen, bed, seat and ladder from where somebody would stand to use it
		for q: Dictionary in _place.points().filter(func(q: Dictionary) -> bool: return not q.moves):
			var at := Place._v(q.at) + Vector3.UP * (0.6 if q.kind in ["bed", "seat"] else 1.25)
			var near := spots.filter(func(p: Vector3) -> bool: return absf(p.y - EYE - q.at[1]) < 1.0 and p.distance_to(at) > 0.7 and p.distance_to(at) < 4.0)
			near.sort_custom(func(a: Vector3, b: Vector3) -> bool: return absf(a.distance_to(at) - 1.6) < absf(b.distance_to(at) - 1.6))
			if near.is_empty():
				print("nowhere to stand near ", q.name)
				continue
			_view("use_%s_a" % q.name, near[0], at, {"inside": _place.is_indoors(near[0])})
			for p: Vector3 in near:
				if ((p - at) * Vector3(1, 0, 1)).angle_to((near[0] - at) * Vector3(1, 0, 1)) > 0.9:
					_view("use_%s_b" % q.name, p, at, {"inside": _place.is_indoors(p)})
					break
	if "floors" in sets:
		var chosen := rooms + _spread(walk, int(arg.floors) if arg.step == "" else 90)
		for i in chosen.size():
			var p := chosen[i]
			var best := 0.0     # look first the way that sees farthest
			var first := 0.0
			for k in 12:
				var a := TAU * k / 12
				var hit := space.intersect_ray(PhysicsRayQueryParameters3D.create(p, p + Vector3(sin(a), 0, cos(a)) * 60.0))
				var far: float = 60.0 if hit.is_empty() else p.distance_to(hit.position)
				if far > best:
					best = far
					first = a
			for k in 4:
				_view("floor_%02d_%d" % [i, k], p, p + Vector3(sin(first + k * PI / 2), [-0.12, -0.4, -0.12, 0.35][k], cos(first + k * PI / 2)),
					{"inside": _place.is_indoors(p)})
	if arg.sets == "levels" and "floors" not in sets:
		for p in _spread(walk, 6):
			_view("floor_%d" % _views.size(), p, p + Vector3(sin(_views.size() * 2.0), -0.15, cos(_views.size() * 2.0)), {"inside": _place.is_indoors(p)})
	while walk.size() > 3000:         # enough to stand on, or a town takes minutes
		var few: Array[Vector3] = []
		for i in range(0, walk.size(), 2):
			few.append(walk[i])
		walk = few
	if "yard" in sets and moon > 0:
		_yard_views(pose, moon)
	if "things" in sets:     # each kind of piece, from where a player would stand to look at it
		for set: Dictionary in _place.data.instances:
			var mesh: Mesh = Place.meshes(set.kit)[set.piece]
			_thing(walk, "thing_%s" % set.piece, set.xf.map(func(f2: Array) -> AABB:
				return Transform3D(Vector3(f2[0], f2[1], f2[2]), Vector3(f2[3], f2[4], f2[5]), Vector3(f2[6], f2[7], f2[8]), Vector3(f2[9], f2[10], f2[11])) * mesh.get_aabb()))
		for n in _place.find_children("*", "MeshInstance3D", true, false):
			if n.mesh and n.owner == null and not _ship_part(n):
				_thing(walk, "thing_own_%s" % n.name, [_place.global_transform.affine_inverse() * n.global_transform * n.get_aabb()])


## An outpost from the land round it: from 12 sides at eye height, close along the edge of its yard, and from four sides in the air.
func _yard_views(pose: Transform3D, moon: int) -> void:
	var corners: Array[Vector2] = []
	for c: Dictionary in _place.data.colliders:
		var h: Vector3 = Place._v(c.half)
		var turn := Basis(Quaternion(c.rot[0], c.rot[1], c.rot[2], c.rot[3]))
		for k in 8:
			var q := Place._v(c.at) + turn * (h * Vector3(1 if k & 1 else -1, 1 if k & 2 else -1, 1 if k & 4 else -1))
			if _above_ground(pose, moon, q) > -0.3:     # what is buried does not count
				corners.append(Vector2(q.x, q.z))
	if corners.is_empty():
		return
	var all := Rect2(corners[0], Vector2.ZERO)
	for c in corners:
		all = all.expand(c)
	var mid := all.get_center()
	var edge := Geometry2D.convex_hull(PackedVector2Array(corners))
	var stand := func(p: Vector2, eye: float) -> Vector3:
		var q := Vector3(p.x, 0.0, p.y)
		for i in 3:
			q.y -= _above_ground(pose, moon, q) - eye
		return q
	for k in 12:
		var way := Vector2.from_angle(TAU * k / 12)
		var far := 4.0
		for i in edge.size() - 1:
			var hit: Variant = Geometry2D.segment_intersects_segment(mid, mid + way * 1000.0, edge[i], edge[i + 1])
			if hit != null:
				far = maxf(far, mid.distance_to(hit))
		_view("yard_round_%02d" % k, stand.call(mid + way * (far + 9.0), EYE), stand.call(mid + way * (far - 4.0), 1.5))
		_view("yard_edge_%02d" % k, stand.call(mid + way * (far + 3.5), EYE), stand.call(mid + way * (far - 1.0) + way.orthogonal() * 5.0, 0.2))
	for k in 4:
		var way := Vector2.from_angle(TAU * (k + 0.5) / 4)
		_view("yard_air_%d" % k, stand.call(mid + way * (all.size.length() * 0.42 + 5.0), all.size.length() * 0.3 + 5.0), stand.call(mid, 0.0))


func _reach_views(name: String, p: Vector3, floor_y: float, space: PhysicsDirectSpaceState3D, far: float) -> void:
	var inside: bool = _place != null and _place.is_indoors(p)
	var near := far
	var wall := Vector3.FORWARD
	var open := Vector3.BACK
	var most := 0.0
	for k in 12:
		var way := Vector3.FORWARD.rotated(Vector3.UP, TAU * k / 12)
		var hit := _hit(space, p - Vector3.UP * 0.4, way, far)
		var d: float = far if hit.is_empty() else hit.position.distance_to(p - Vector3.UP * 0.4)
		if d < near:
			near = d
			wall = way
		if d > most:
			most = d
			open = way
	var more := {"inside": inside}
	_view(name + "_crouch", Vector3(p.x, floor_y + 0.95, p.z), Vector3(p.x, floor_y + 0.95, p.z) + open + Vector3.UP * 0.12, more)
	var roof := _hit(space, p, Vector3.UP, 1.1)
	_view(name + "_jump", p + Vector3.UP * (0.7 if roof.is_empty() else maxf(0.0, roof.position.y - p.y - 0.2)), p + open - Vector3.UP * 0.35, more)
	if near < far:
		var close := p + wall * maxf(0.0, near - 0.5)
		_view(name + "_close", close, close + wall - Vector3.UP * 0.15, more)
		_view(name + "_along", close, close + wall.rotated(Vector3.UP, 1.2) - Vector3.UP * 0.1, more)
	if most > 2.5:
		_view(name + "_shoulder", p + Vector3.UP * 0.35 + open.rotated(Vector3.UP, 0.25) * 2.3, p - Vector3.UP * 0.3, more)


## Nose to the walls: one view for each 2.5 m of whatever stands up within reach of where people walk, up to `floors` times two.
func _wall_views(walk: Array[Vector3], space: PhysicsDirectSpaceState3D) -> void:
	var seen := {}
	var found: Array = []
	for p in walk:
		for k in 8:
			var way := Vector3.FORWARD.rotated(Vector3.UP, TAU * k / 8)
			var hit := space.intersect_ray(PhysicsRayQueryParameters3D.create(p - Vector3.UP * 0.4, p - Vector3.UP * 0.4 + way * 3.0))
			if hit.is_empty() or absf(hit.normal.y) > 0.5 or hit.normal.dot(-way) < 0.8:
				continue
			var key := Vector4i(roundi(hit.position.x / 2.5), roundi(hit.position.y / 2.5), roundi(hit.position.z / 2.5), roundi(atan2(hit.normal.x, hit.normal.z) / (PI / 4)))
			if seen.has(key):
				continue
			seen[key] = true
			found.append([hit.position + (hit.normal * Vector3(1, 0, 1)).normalized() * 0.85 + Vector3.UP * 0.4, hit.position + Vector3.UP * 0.15])
	var most := int(arg.floors) * 2
	for i in mini(most, found.size()):
		var f: Array = found[i * found.size() / mini(most, found.size())]
		_view("wall_%03d" % i, f[0], f[1], {"inside": _place.is_indoors(f[0])})


func _door_views(q: Dictionary, spots: Array[Vector3], space: PhysicsDirectSpaceState3D) -> void:
	var leaf: Node3D = _place.get_node_or_null(NodePath(String(q.name)))
	if leaf == null or leaf is not MeshInstance3D:
		for n in _place.find_children(q.name, "MeshInstance3D", true, false):
			leaf = n
	if leaf is not MeshInstance3D:
		print("no model of ", q.name)
		return
	var b: AABB = leaf.transform * (leaf as MeshInstance3D).get_aabb()
	var c := b.get_center()
	var lift: bool = q.kind == "lift"
	var across := Vector3.RIGHT if b.size.x < b.size.z else Vector3.BACK
	var want := clampf(b.size.length() * 0.9, 1.8, 9.0)
	for side: int in [1, -1]:
		var best := Vector3.INF
		var least := 5.0
		for p in spots:
			var off := (p - c) * Vector3(1, 0, 1)
			if p.y < b.position.y or p.y > b.end.y + (3.0 if lift else 1.0) or off.dot(across) * side < 0.5:
				continue
			var miss := absf(off.length() - want) + absf(off.cross(across).y) * 0.4
			if miss < least:
				least = miss
				best = p
		if not best.is_finite():
			print("no view of ", q.name, " from side ", side)
			continue
		var to := Vector3(c.x, clampf(c.y, best.y - 1.2, best.y + 1.0), c.z)
		for open: float in ([0.0, 0.5, 1.0] if side == 1 else [0.0, 1.0]):
			_view("door_%s_%s_%s" % [q.name, "a" if side == 1 else "b", {0.0: "shut", 0.5: "half", 1.0: "open"}[open]], best, to,
				{"moves": q.name, "open": open, "inside": _place.is_indoors(best)})
	if lift:
		for open: float in [0.0, 0.5, 1.0]:
			var on := Vector3(c.x, b.position.y + EYE + 0.1, c.z) + Place._v(q.travel) * smoothstep(0.0, 1.0, open)
			for k in 2:
				_view("door_%s_ride_%d_%d" % [q.name, roundi(open * 100), k], on, on + across.rotated(Vector3.UP, k * PI / 2 + 0.3) - Vector3.UP * 0.25, {"moves": q.name, "open": open})


func _ship_part(n: Node) -> bool:
	while n:
		if n is ShipModel or n is Residents:
			return true
		n = n.get_parent()
	return false


func _thing(walk: Array[Vector3], name: String, boxes: Array) -> void:
	var best: Array = []
	for b: AABB in _few(boxes, 12):
		var want := clampf(b.size.length() * 0.8, 0.9, 14.0)
		for p in walk:
			var near := p.clamp(b.position, b.end)
			var gap := absf(p.distance_to(near) - want)
			if gap < 4.0:
				best.append([gap, p, b])
	if best.is_empty():
		return
	best.sort_custom(func(a: Array, b: Array) -> bool: return a[0] < b[0])
	var first: Array = best[0]
	var c: Vector3 = first[2].get_center()
	_view(name + "_a", first[1], c, {"inside": _place.is_indoors(first[1])})
	var from_a: Vector3 = (first[1] - c) * Vector3(1, 0, 1)
	for o: Array in best:      # the same one again, from another side
		var from_b: Vector3 = (o[1] - c) * Vector3(1, 0, 1)
		if o[2] == first[2] and from_a.angle_to(from_b) > 1.0:
			_view(name + "_b", o[1], c, {"inside": _place.is_indoors(o[1])})
			break


static func _few(all: Array, most: int) -> Array:
	return all if all.size() <= most else range(most).map(func(i: int) -> Variant: return all[i * all.size() / most])


static func _joined(spots: Array[Vector3], starts: Array, step: float, space: PhysicsDirectSpaceState3D) -> Array[Vector3]:
	var cells := {}
	for p in spots:
		cells.get_or_add(Vector2i(roundi(p.x / step), roundi(p.z / step)), []).append(p)
	var seen := {}
	var todo: Array[Vector3] = []
	for s: Vector3 in starts:
		for p in spots:
			if p.distance_to(s) < step * 1.5 and not seen.has(p):
				seen[p] = true
				todo.append(p)
	while todo:
		var p: Vector3 = todo.pop_back()
		var c := Vector2i(roundi(p.x / step), roundi(p.z / step))
		for i in range(-1, 2):
			for j in range(-1, 2):
				for q: Vector3 in cells.get(c + Vector2i(i, j), []):
					if not seen.has(q) and absf(q.y - p.y) < step * 0.9 and space.intersect_ray(PhysicsRayQueryParameters3D.create(p, q)).is_empty():
						seen[q] = true
						todo.append(q)
	var out: Array[Vector3] = []
	out.assign(seen.keys())
	return out


# --- single models -------------------------------------------------------------------------------

func _plan_kit(name: String) -> void:
	_frame = 7
	_at = HIGH
	var pieces := Place.meshes(name)
	for piece: String in pieces:
		var n := MeshInstance3D.new()
		n.mesh = pieces[piece]
		_stage.add_child(n)
		_turn_round(piece, n, n.mesh.get_aabb())


## Several in one run save starting the game for each: names with commas between, or a folder of models.
func _each(kind: String, what: String) -> PackedStringArray:
	if kind == "model" and what.ends_with("/"):
		var out := PackedStringArray()
		for f in ResourceLoader.list_directory(what):
			if f.ends_with(".glb"):
				out.append(what + f)
		return out
	return what.split(",")


func _plan_model(kind: String, what: String) -> void:
	_frame = 7
	_at = HIGH
	var name := what.get_file().get_basename().replace(":", "_").replace("+", "_")
	var sets := _sets(["still", "motion", "damaged"])
	var still: bool = "still" in sets or arg.sets == "levels"
	var n: Node3D
	match kind:
		"person":
			_plan_person(what, sets, still)
			return
		"gun":
			n = GunModel.new()
			_stage.add_child(n)
			var parts: Array[String] = []
			parts.assign(what.split("+").slice(1))
			(n as GunModel).build(what.get_slice("+", 0), parts)
		"model":
			n = (load(what) as PackedScene).instantiate()
			_stage.add_child(n)
			if what.contains("/gear/") and not n.find_children("*", "MeshInstance3D", true, false).any(func(g: MeshInstance3D) -> bool: return g.mesh.surface_get_material(0).resource_name == "palette"):
				GearLook.dress(n, [], 0.2, 0.05)
		"animal":
			n = Animal.build(what)
			_stage.add_child(n)
		"cargo":
			n = CargoCrate.create(what)
			(n as CargoCrate).set_strapped(true)
			_stage.add_child(n)
		"module":
			n = BaseModel.new()
			_stage.add_child(n)
			_module(n, what, 1.0, true)
		"armour":
			var body := what.get_slice(":", 0)
			var dress := what.get_slice(":", 1)
			n = (load("res://assets/character/suit_dray_%s.glb" % body) as PackedScene).instantiate()
			_stage.add_child(n)
			for hidden: String in ["plates", "pack", "helmet", "visor", "boots"]:      # the suit's own, which armour takes the place of
				(n.find_child(hidden, true, false) as Node3D).visible = false
			SuitLook.dress(n, dress.get_slice("_", 0))
			var bones: Skeleton3D = n.find_children("*", "Skeleton3D", true, false)[0]
			for slot in ArmourModel.SLOTS:
				ArmourModel.wear(bones, ArmourModel.BONES, dress.get_slice("_", 0), dress.get_slice("_", 1), slot, [], 0.2, 0.05, body)
	await process_frame
	var box := _box_of(n, false)
	if still:
		_turn_round(name, n, box, kind == "armour", kind == "animal")
	if "motion" in sets:
		_motion_views(kind, name, n, box)
	if "damaged" in sets and kind == "module":
		for state: Array in [["worn", 0.6, true], ["broken", 0.15, false]]:
			_view("%s_damaged_%s" % [name, state[0]], box.get_center() + Vector3(0.6, 0.35, 0.8).normalized() * box.size.length(), box.get_center(),
				{"show": n, "act": _module.bind(n, what, state[1], state[2]), "fov": 62.0})


func _module(n: BaseModel, key: String, health: float, running: bool) -> void:
	n.build([{"key": key, "cell": Vector2i(7, 7), "turn": 0, "level": 3, "running": running, "health": health}])


## Things caught part-way through what they do.
func _motion_views(kind: String, name: String, n: Node3D, box: AABB) -> void:
	var c := box.get_center()
	var far := maxf(box.size.length() * 0.95, 0.12)
	match kind:
		"gun":
			for a: Array in [["trigger", "", 0, 0.0], ["shot_early", "Shot", 0, 0.02], ["shot_late", "Shot", 0, 0.06], ["lever", "LeverMoving", 1, 0.3], ["by_hand", "Shot", 0, 0.32], ["opened", "Opened", 0, 0.25], ["mag_out", "MagazineOut", 0, 0.1], ["mag_in", "MagazineIn", 0, 0.1]]:
				for side: float in [70.0, 290.0]:
					_view("%s_motion_%s_%03d" % [name, a[0], side], c + Vector3.BACK.rotated(Vector3.UP, deg_to_rad(side)) * far, c, {"show": n, "act": _gun_at.bind(n, a[1], a[2], a[3]), "fov": 62.0})
		"armour":                    # the hard poses, where plates run into each other
			for pose: String in ["squat", "reach", "aim", "run", "sit"]:
				for side: float in [0.0, 60.0, 150.0]:
					_view("%s_motion_%s_%03d" % [name, pose, side], c + Vector3.FORWARD.rotated(Vector3.UP, deg_to_rad(side)) * 2.0, c - Vector3(0, 0.1, 0),
						{"show": n, "act": func() -> void: GearPoses.strike(n.find_children("*", "Skeleton3D", true, false)[0], pose), "fov": 62.0})
		"animal", "model":
			for p: AnimationPlayer in n.find_children("*", "AnimationPlayer", true, false):
				for clip in p.get_animation_list():
					if clip == "RESET":
						continue
					for at: float in [0.3, 0.7]:
						_view("%s_motion_%s_%02d" % [name, clip.replace("/", "_"), at * 100], c + Vector3(0.9, 0.3, -0.6).normalized() * box.size.length(), c, {"show": n, "act": _clip_at.bind(n, p, clip, at), "fov": 62.0})


func _clip_at(n: Node, p: AnimationPlayer, clip: String, at: float) -> void:
	n.process_mode = Node.PROCESS_MODE_DISABLED
	for tree: AnimationTree in n.find_children("*", "AnimationTree", true, false):
		tree.active = false
	p.active = true
	p.play(clip)
	p.seek(p.get_animation(clip).length * at, true)
	p.advance(0.0)


## Runs one event of a gun and stops it dead after `after` seconds.
func _gun_at(n: GunModel, event: String, value: int, after: float) -> void:
	n.build(n.id)
	if event == "":
		n.set_trigger(true)
		return
	n.show_event(event, value, 0.12 if after < 0.3 else 0.8)       # slow guns are worked by hand
	for t: Tween in n._moves.values():
		if t and t.is_valid():
			t.pause()
			t.custom_step(after)


## What a person is caught doing: speed ahead, stance (Stand, Crouch, Fall, Climb, Swim, Float, Seated), look right, look up, seconds in.
const ACTS := {
	"stand": [0.0, 0, 0.0, 0.0, 1.3], "look": [0.0, 0, 1.1, 0.5, 1.0], "walk_a": [1.4, 0, 0.0, 0.0, 2.0], "walk_b": [1.4, 0, 0.0, 0.0, 2.27],
	"run_a": [4.5, 0, 0.0, 0.0, 2.0], "run_b": [4.5, 0, 0.0, 0.0, 2.18], "crouch": [0.9, 1, 0.0, 0.0, 2.0], "fall": [0.0, 2, 0.0, 0.0, 0.6],
	"swim": [1.0, 4, 0.0, 0.0, 2.2], "float": [0.3, 5, 0.2, 0.1, 1.5], "sit": [0.0, 6, 0.4, 0.0, 1.0],
	"gun_low": [1.4, 0, 0.0, 0.0, 2.0], "gun_aim": [0.0, 0, 0.3, 0.1, 1.5]}


## Dressed and moved by the same rig as in the game. clothes: work (as people wear), suit_dray, a set of armour such as harrow_heavy, or none.
## Then, if you like, which gun to aim: person:body_m:work:kettle_lever
var _held := "dray_no20"


func _plan_person(what: String, sets: Array, still: bool) -> void:
	var body := what.get_slice(":", 0).get_slice("@", 0)
	var who := what.get_slice(":", 0).get_slice("@", 1) if "@" in what else ""          # whose face: a name, or a number for a passer-by
	var wear := what.get_slice(":", 1) if ":" in what else "work"
	var jacket := wear if wear.begins_with("jacket_") else ""        # one earned by teaching, over the suit
	if jacket != "":
		wear = "suit_dray"
	var rig: Node3D = load("res://character/person.tscn").instantiate()
	rig.auto_update = false
	rig.always_animate = true
	_stage.add_child(rig)
	cam.current = true
	for extra in ["Camera", "Hands"]:
		rig.get_node(extra).process_mode = Node.PROCESS_MODE_DISABLED
	var file := "res://assets/character/%s.glb"
	var armoured := "_" in wear and wear != "suit_dray"          # harrow_heavy and so on: a whole set over the suit
	if not rig.set_look(file % body, file % (("suit_dray" if armoured else wear) + "_" + body) if wear != "none" else "", armoured):
		return
	if armoured:
		rig.set_covered(PackedStringArray(["plates", "pack", "helmet", "visor", "boots"]))      # the suit's own, as the game does
		var sets_worn := wear.split("+")
		SuitLook.dress(rig, sets_worn[0].get_slice("_", 0))
		for i in ArmourModel.SLOTS.size():
			var piece: String = sets_worn[i % sets_worn.size()]
			ArmourModel.wear(rig.get_skeleton(), ArmourModel.BONES, piece.get_slice("_", 0), piece.get_slice("_", 1), ArmourModel.SLOTS[i], [], 0.2, 0.05, body)
	elif jacket != "":
		EarnedLooks.trim_suit(rig, body, true)
		rig.set_covered(PackedStringArray(["plates"]))
		EarnedLooks.wear(rig.get_skeleton(), body, [jacket], "jacket")
	if who != "":
		PersonFace.wear(rig, body, int(who) if who.is_valid_int() else who)
	_person_at(rig, "stand")
	var name := (body if who == "" else body + "_" + who) + "_" + (jacket if jacket != "" else wear)
	_held = "dray_no20"
	if what.get_slice_count(":") > 2:
		_held = what.get_slice(":", 2)
		name += "_" + _held
	var tall := 1.75
	var mid := Vector3(0, tall / 2, 0)
	if still:
		for v: Array in [["front", 0.0, 0.1], ["side", 90.0, 0.1], ["back", 180.0, 0.1], ["above", 35.0, 1.0]]:
			_view("%s_%s" % [name, v[0]], mid + Vector3(0, v[2], -1.9).rotated(Vector3.UP, deg_to_rad(v[1])), mid, {"show": rig, "act": _person_at.bind(rig, "stand"), "fov": 62.0})
		for spot: Array in [["face", "head", [0.0, 50.0, 90.0, 180.0], 0.45, Vector3(0, 0.09, -0.04)], ["hand", "hand_r", [20.0, 90.0, 200.0], 0.33, Vector3(0, -0.08, 0)], ["feet", "foot_l", [30.0, 200.0], 0.7, Vector3.ZERO]]:
			for a: float in spot[2]:
				_close("%s_%s_%03d" % [name, spot[0], a], rig, "stand", spot[1], a, spot[3], spot[4])
	if "motion" in sets:
		for act: String in ACTS:
			if act in ["stand", "look"]:
				_close("%s_motion_%s" % [name, act], rig, act, "neck_01", 25.0, 0.9, Vector3.ZERO)
				continue
			for a: float in [90.0, 330.0]:
				_close("%s_motion_%s_%03d" % [name, act, a], rig, act, "pelvis", a, 2.0, Vector3.ZERO)
		for joint: Array in [["elbow", "gun_aim", "lowerarm_r"], ["grip", "gun_aim", "hand_l"], ["knee", "run_a", "calf_r"], ["hip", "sit", "pelvis"], ["shoulder", "gun_aim", "upperarm_l"]]:
			_close("%s_motion_%s_close" % [name, joint[0]], rig, joint[1], joint[2], 50.0, 0.6, Vector3.ZERO)
		for a: float in [0.0, 50.0, 90.0, 180.0, 270.0]:         # the stock against the cheek, neck and shoulder
			_close("%s_motion_cheek_%03d" % [name, a], rig, "gun_aim", "neck_01", a, 0.6, Vector3(0, 0.06, 0))
	if "damaged" in sets:            # hurt people limp and favour an arm, or lie down: no wounds are drawn
		for act: String in ["hurt_leg", "hurt_arm", "down"]:
			_close("%s_damaged_%s" % [name, act], rig, act, "pelvis", 60.0, 2.2, Vector3.ZERO)


func _close(name: String, rig: Node3D, act: String, bone: String, turn: float, far: float, off: Vector3) -> void:
	_person_at(rig, act)
	var bones: Skeleton3D = rig.get_skeleton()
	var i := bones.find_bone(bone)
	if i < 0:
		push_warning("no bone " + bone)
		return
	var at := bones.global_transform * bones.get_bone_global_pose(i).origin + off
	_view(name, at + Vector3(0, far * 0.12, -far).rotated(Vector3.UP, deg_to_rad(-turn)), at, {"show": rig, "act": _person_at.bind(rig, act, _held), "fov": 62.0})


func _person_at(rig: Node3D, act: String, held := _held) -> void:
	for old in rig.tool_mount().get_children():
		old.free()
	rig.clear_gun()
	var a: Array = ACTS.get(act, [1.0 if act == "hurt_leg" else 0.0, 0, 0.0, 0.0, 2.0])
	rig.set_hurt(1.0 if act == "hurt_leg" else 0.0, 0.0, 0.0, 1.0 if act == "hurt_arm" else 0.0)
	if act.begins_with("gun"):
		var gun := GunModel.new()
		rig.tool_mount().add_child(gun)
		gun.build(held)
		var up := 1.0 if act == "gun_aim" else 0.0
		rig.set_gun(gun.to_local(gun.point("hand_left").global_position), gun.eye_shouldered(true, rig.has_helmet()), up, up)
	var frames := roundi(a[4] * 60)
	var y := 1.0 if a[1] in [2, 4, 5] else 0.0
	for i in 30:                     # forget what it did before
		rig.set_down(0)
		rig.set_motion(Vector3(0, y, 0), Basis.IDENTITY, Vector3.ZERO, a[1], 0.0, 0.0)
		rig.advance(0.2)
	for i in frames:                 # ends at the middle of the stage
		if act == "down" and i == 20:
			rig.set_down(2)
		rig.set_motion(Vector3(0, y, a[0] * (frames - 1 - i) / 60.0), Basis.IDENTITY, Vector3(0, 0, -a[0]), a[1], a[2], a[3])
		rig.advance(1.0 / 60.0)


func _turn_round(name: String, n: Node3D, box: AABB, person := false, animal := false) -> void:
	var far := maxf(box.size.length() * 0.85, 0.12)
	var c := box.get_center()
	for v: Array in [["front", 0.0, 12.0], ["right", 90.0, 12.0], ["back", 180.0, 12.0], ["left", 270.0, 12.0], ["above", 35.0, 55.0], ["below", 215.0, -50.0]]:
		var turn: float = v[1] + (180.0 if person else 0.0)       # people face -Z
		var way := Vector3.BACK.rotated(Vector3.RIGHT, -deg_to_rad(v[2])).rotated(Vector3.UP, deg_to_rad(turn))
		var side: String = {"front": "back", "back": "front"}.get(v[0], v[0]) if animal else v[0]      # so do animals
		_view("%s_%s" % [name, side], c + way * far, c, {"show": n, "fov": 62.0})
	if person:                     # a person: the face and the hands, as close as talking to them
		var head := Vector3(c.x, box.end.y - 0.17, c.z)
		for a: float in [0.0, 60.0, 180.0, 300.0]:
			_view("%s_head_%03d" % [name, a], head + Vector3.FORWARD.rotated(Vector3.UP, deg_to_rad(a)) * 0.6, head, {"show": n, "fov": 55.0})


# --- players' bases -------------------------------------------------------------------------------

## Each level from every side, each state it can be in, on level ground and on a slope, and the rooms inside.
## Modules joined with + stand side by side, so that their walls get doorways.
func _plan_base(name: String) -> void:
	_frame = 7
	_at = HIGH
	var kinds := name.split("+")
	var sets := _sets(["stages", "states", "close", "inside"])
	var looks := {}
	for level in [1, 2, 3]:
		looks["l%d" % level] = {"level": level}
	looks.merge({"building": {"level": 0}, "worn": {"health": 0.5}, "broken": {"health": 0.08, "running": false}, "off": {"running": false}, "steep": {"slope": 0.2}, "sunk": {"slope": -0.2}})
	if name == "tent":
		looks.erase("l2")
		looks.erase("l3")
	for look: String in looks:
		var slope: float = looks[look].get("slope", 0.0)
		var list := []
		var x := 4 if kinds[0] != "landing_pad" else 2
		for k in kinds:
			var m := {"id": x, "key": k, "cell": Vector2i(x, 5 if k != "landing_pad" else 2), "turn": 0, "level": 1, "running": true, "health": 1.0}
			m.merge(looks[look], true)
			x += BaseModel.footprint(k, 0).x
			list.append(m)
		var b := BaseModel.new()
		_stage.add_child(b)
		var middle := BaseModel.middle(kinds[0], list[0].cell, 0)
		b.ground = func(px: float, _z: float) -> float: return 1.5 + slope * (px - middle.x)
		b.build(list)
		var ground := MeshInstance3D.new()
		var plane := PlaneMesh.new()
		plane.size = Vector2.ONE * 160.0
		var paint := StandardMaterial3D.new()
		paint.albedo_color = Color(0.36, 0.3, 0.26)
		plane.material = paint
		ground.mesh = plane
		ground.position = Vector3(middle.x, -1.5, middle.z)
		ground.rotation.z = -atan(slope)
		b.add_child(ground)
		var box := AABB()
		for g in b.find_children("*", "GeometryInstance3D", true, false):
			if g != ground:
				var one: AABB = g.global_transform * g.get_aabb()
				box = one if box.size == Vector3.ZERO else box.merge(one)
		var c := box.get_center()
		var plain: bool = looks[look].has("level") and look != "building"
		if ("stages" if plain else "states") in sets:
			var far := maxf(box.size.x, maxf(box.size.y, box.size.z)) * 0.75 + 5.0
			for a: float in ([20.0, 110.0, 200.0, 290.0] if plain else [20.0, 200.0]):
				var eye := c + Vector3.FORWARD.rotated(Vector3.UP, -deg_to_rad(a)) * far
				eye.y = -1.5 - slope * (eye.x - middle.x) + EYE
				_view("%s_%03d" % [look, a], eye, Vector3(c.x, lerpf(c.y, eye.y, 0.4), c.z), {"show": b})
			_view(look + "_above", c + Vector3(-0.5, 0.9, -0.7) * far, c, {"show": b})
		var s: Dictionary = BaseModel.spec.modules[kinds[0]]
		if "close" in sets and plain:        # from where a person stands beside it, all the way round
			var half := Vector2(s.size[0], s.size[1]) * float(BaseModel.spec.cell) * 0.5
			for i in 12:
				var way := Vector3.FORWARD.rotated(Vector3.UP, -TAU * i / 12.0)
				var off := minf(half.x / maxf(absf(way.x), 0.01), half.y / maxf(absf(way.z), 0.01)) + 0.3
				_view("%s_close_%03d" % [look, i * 30], middle + way * off + Vector3.UP * (EYE + 0.2), middle + Vector3.UP * 1.3, {"show": b, "fov": 65.0})
		if "inside" in sets and s.sealed and (plain or look == "broken" or look == "off"):
			var deep: float = s.size[1] * float(BaseModel.spec.cell) * 0.5
			for z: float in ([-0.7, 0.35] if deep > 3.0 else [0.0]):
				var at := middle + Vector3(0, EYE, z * deep)
				for a in ([20, 110, 200, 290] if plain else [20, 200]):
					_view("%s_in%d_%03d" % [look, 1 if z < 0 else 2, a], at, at + Vector3.FORWARD.rotated(Vector3.UP, -deg_to_rad(a)) - Vector3(0, 0.1, 0), {"show": b, "inside": true, "fov": 62.0 if deep > 3.0 else 95.0})


# --- helpers -------------------------------------------------------------------------------------

func _box_of(n: Node, seen_only: bool) -> AABB:
	var out := AABB()
	var all := n.find_children("*", "MeshInstance3D", true, false)
	if n is MeshInstance3D:
		all.append(n)
	for g: MeshInstance3D in all:
		if g.mesh == null or (seen_only and not g.is_visible_in_tree()):
			continue
		var b := g.global_transform * g.get_aabb()
		out = b if out.size == Vector3.ZERO else out.merge(b)
	for m: MultiMeshInstance3D in n.find_children("*", "MultiMeshInstance3D", true, false):
		for i in m.multimesh.instance_count:        # its own box is not ready until it has been drawn
			var b := m.global_transform * m.multimesh.get_instance_transform(i) * m.multimesh.mesh.get_aabb()
			out = b if out.size == Vector3.ZERO else out.merge(b)
	return out


## Real triangles of a ship's outside, to put cameras against.
func _solids_of(n: Node) -> PhysicsDirectSpaceState3D:
	var body := StaticBody3D.new()
	_stage.add_child(body)
	var outside: Node = _ship._levels[0]
	for g: MeshInstance3D in outside.find_children("*", "MeshInstance3D", true, false):
		var s := CollisionShape3D.new()
		var shape: ConcavePolygonShape3D = g.mesh.create_trimesh_shape()
		if shape == null:
			continue
		shape.backface_collision = true
		s.shape = shape
		body.add_child(s)
		s.global_transform = g.global_transform
	return root.world_3d.direct_space_state


func _hit(space: PhysicsDirectSpaceState3D, from: Vector3, way: Vector3, far: float) -> Dictionary:
	return space.intersect_ray(PhysicsRayQueryParameters3D.create(from, from + way * far))


## Where a person stands to look at a door from either side, on its own floor: a stair hall has its middle, and its
## lowest floor, decks away from most of its doors.
static func _door_eyes(door: AABB, far: float, solid: PhysicsDirectSpaceState3D) -> Array[Vector3]:
	var way := Vector3.RIGHT if door.size.x < door.size.z else Vector3.BACK
	var c := door.get_center()
	var eyes: Array[Vector3] = []
	for side: float in [1.0, -1.0]:
		var from := Vector3(c.x, door.position.y + EYE, c.z) + way * side * 0.3
		var room := far
		if solid:
			var hit := solid.intersect_ray(PhysicsRayQueryParameters3D.create(from, from + way * side * far))
			if not hit.is_empty():
				room = from.distance_to(hit.position) - 0.25
		if room > 0.6:         # with less room than that, nobody can stand there either
			eyes.append(from + way * side * room)
	return eyes


func _outline(box: AABB, gap: float, step: float) -> Array[Vector3]:
	var b := box.grow(gap)
	var out: Array[Vector3] = []
	var across := maxi(1, roundi(b.size.x / step))
	var along := maxi(1, roundi(b.size.z / step))
	for i in across:
		out.append(Vector3(b.position.x + b.size.x * i / across, 0, b.position.z))
	for i in along:
		out.append(Vector3(b.end.x, 0, b.position.z + b.size.z * i / along))
	for i in across:
		out.append(Vector3(b.end.x - b.size.x * i / across, 0, b.end.z))
	for i in along:
		out.append(Vector3(b.position.x, 0, b.end.z - b.size.z * i / along))
	return out


## Up to `most` points, each as far as possible from the ones before.
static func _spread(points: Array[Vector3], most: int) -> Array[Vector3]:
	if points.size() <= most:
		return points
	var out: Array[Vector3] = [points[0]]
	var gap := PackedFloat32Array()
	gap.resize(points.size())
	gap.fill(INF)
	while out.size() < most:
		var far := 0
		for i in points.size():
			gap[i] = minf(gap[i], points[i].distance_squared_to(out[-1]))
			if gap[i] > gap[far]:
				far = i
		out.append(points[far])
	return out
