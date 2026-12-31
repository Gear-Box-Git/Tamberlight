extends SceneTree
## Photographs one thing from every side a player can reach, in the game's own renderer. See README.md.
##   godot --path client -s "$PWD/tools/inspect/look_round.gd" -- subject=ship:tern out=/tmp/look [sets=walk,rooms] [only=text] [level=high] [size=1280x720]
## subject: ship:<name>, place:<name>, kit:<file in assets/places>, gun:<name>, model:<res path>,
##   person:<look in people.json>, armour:<body>:<maker_weight>, base:<kind of module, or a few joined with +>
## sets, for a ship: orbit, walk, near, under, moves, rooms, states, far. For a place: floors, things. Others have one set.
## cam=x,y,z,tx,ty,tz,fov takes one picture of your own instead. pose=gear:1,door_side:1 sets a ship's parts for it, and stage=space or ground.
## Beside each picture goes a second one for the machine: holes (green) and the backs of surfaces (magenta).
## views.json lists every camera with the share of both, so any picture can be taken again.

const FRAMES := {"vantry": [7, Vector3.ZERO], "corrin_hangar": [5, Vector3(0, 60, -63)]}
const EYE := 1.65
const HIGH := Vector3(0, 400, 0)     ## Ships are looked at on an apron this far above Vantry, in its light.
const FOV := 80.0

var arg := {"subject": "", "out": "/tmp/look", "sets": "", "only": "", "level": "high", "size": "1280x720", "cam": "", "pose": "", "stage": "",
	"step": "", "checks": "1", "list": "", "time": "0", "ship": "tern", "frames": "4"}
var world: Node3D
var cam := Camera3D.new()
var _stage: Node3D
var _views: Array[Dictionary] = []
var _frame := 5
var _at := Vector3(0, 0, -3000)
var _plain := Environment.new()
var _back: ShaderMaterial
var _ship: ShipModel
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
	world = load("res://world/world.tscn").instantiate()
	root.add_child(world)
	cam.near = 0.05
	cam.far = 1000000.0
	cam.keep_aspect = Camera3D.KEEP_WIDTH
	root.add_child(cam)
	cam.current = true
	UiSettings.shared().set_value("graphics", arg.level)
	Quality.shared().apply_to(root)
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
	var kind: String = arg.subject.get_slice(":", 0)
	var name: String = arg.subject.get_slice(":", 1)
	match kind:
		"ship": await _plan_ship(name)
		"place": await _plan_place(name)
		"kit": _plan_kit(name)
		"base": _plan_base(name)
		"gun", "model", "person", "armour": await _plan_model(kind, arg.subject.substr(kind.length() + 1))
		_: push_error("no subject like " + arg.subject)
	if arg.cam != "":
		var c: PackedFloat64Array = arg.cam.split_floats(",")
		_views = [{"name": "cam", "from": Vector3(c[0], c[1], c[2]), "to": Vector3(c[3], c[4], c[5]), "fov": c[6] if c.size() > 6 else FOV, "stage": arg.stage}]
		if arg.pose != "":
			_views[0].pose = arg.pose
	if arg.only != "":
		var some := RegEx.create_from_string(arg.only)
		_views = _views.filter(func(v: Dictionary) -> bool: return some.search(v.name) != null)
	print("views ", _views.size())
	if arg.list == "":
		for v in _views:
			await _shoot(v)
	var f := FileAccess.open(arg.out + "/views.json", FileAccess.WRITE)
	f.store_string(JSON.stringify({"subject": arg.subject, "views": _views.map(func(v: Dictionary) -> Dictionary:
		var o := v.duplicate()
		o.from = [v.from.x, v.from.y, v.from.z]
		o.to = [v.to.x, v.to.y, v.to.z]
		o.erase("show")
		return o)}, " "))
	f.close()
	print("DONE")
	OS.kill(OS.get_process_id())     # the world's threads can hold up a normal quit


func _view(name: String, from: Vector3, to: Vector3, more := {}) -> void:
	if from.distance_to(to) < 0.01:
		return
	var v := {"name": name, "from": from, "to": to, "fov": FOV}
	v.merge(more, true)
	_views.append(v)


func _shoot(v: Dictionary) -> void:
	if _ship:
		_pose_ship(v)
	if v.has("show"):
		for n: Node3D in _stage.get_children():
			n.visible = n == v.show
	var up := Vector3.UP if absf((v.to - v.from).normalized().y) < 0.985 else Vector3.FORWARD
	cam.look_at_from_position(v.from, v.to, up)
	cam.fov = v.fov
	await _settle()
	if _place:
		_place.run_to(float(arg.time), cam.global_position)
	for i in int(arg.frames):
		await process_frame
	await RenderingServer.frame_post_draw
	root.get_texture().get_image().save_jpg("%s/%s.jpg" % [arg.out, v.name], 0.92)
	if arg.checks == "1":
		await _check(v)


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
	var haze: Node3D = world.get_node("Haze")
	var hazy := haze.visible
	haze.visible = false
	root.debug_draw = Viewport.DEBUG_DRAW_UNSHADED
	for i in 2:
		await process_frame
	await RenderingServer.frame_post_draw
	var im := root.get_texture().get_image()
	root.debug_draw = Viewport.DEBUG_DRAW_DISABLED
	haze.visible = hazy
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
	var at: Vector3 = _at + cam.global_position
	world.position = cam.global_position
	RenderingServer.viewport_set_disable_3d(root.get_viewport_rid(), true)
	var quiet := 0
	while quiet < 2:
		world.set_view(_frame, at.x, at.y, at.z, float(arg.time))
		quiet = quiet + 1 if world.surroundings.unfinished == 0 else 0
		await process_frame
	RenderingServer.viewport_set_disable_3d(root.get_viewport_rid(), false)


func _sets(all: Array) -> Array:
	return all if arg.sets == "" else Array(arg.sets.split(","))


# --- ships ---------------------------------------------------------------------------------------

func _pose_ship(v: Dictionary) -> void:
	var space: bool = v.get("stage", "ground") == "space"
	_frame = 5 if space else 7
	_at = Vector3(0, 0, -3000) if space else HIGH
	_apron.visible = not space
	for g in _ship.data.groups():
		_ship.set_group(g, 0.0)
	if not space:
		_ship.set_group("gear", 1.0)
	for p: String in str(v.get("pose", "")).split(",", false):
		_ship.set_group(p.get_slice(":", 0), p.get_slice(":", 1).to_float())
	var state := {"throttle": 0.0, "lift": 0.0, "skin_temp": 290.0, "dimmed": 0.0}
	state.merge(v.get("state", {}), true)
	_ship.apply_visible(state, 0.0)
	for g: StringName in [&"nav", &"landing"]:
		_ship.set_lights(g, v.has("lights"))
	_ship.set_lights(&"alarm", v.has("alarm"))
	var room := _ship.data.room_at(v.from, 0.1)
	_ship.set_aboard(room != "")
	if room != "":
		_ship.see_rooms_from(v.from)
	v.inside = room != ""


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
	for i in 3:
		await physics_frame
	var sets := _sets(["orbit", "walk", "near", "under", "moves", "rooms", "states", "far"])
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
		for p: Vector3 in _outline(box, 1.0, maxf(2.5, d.length / 20.0)):
			var inward := Vector3(0, 0, mid.z) - Vector3(p.x, 0, clampf(p.z, box.position.z * 0.7, box.end.z * 0.7))
			inward = Vector3(-p.x, 0, clampf(p.z, box.position.z * 0.85, box.end.z * 0.85) - p.z).normalized()
			for high: float in [EYE, 3.2]:
				var hit := _hit(solid, Vector3(p.x, d.ground + high, p.z), inward, box.size.length())
				if hit.is_empty():
					continue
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
			if room != "" or outside_door:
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


# --- places --------------------------------------------------------------------------------------

func _plan_place(name: String) -> void:
	var f: Array = FRAMES.get(name, [5, Vector3(0, 0, -30000)])
	_frame = f[0]
	_at = f[1]
	_place = Place.new()
	_place.place = name
	_place.with_collision = true
	_stage.add_child(_place)
	_place.show_group("standin_ship", false)
	if name == "vantry":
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
	var walk := _joined(spots, starts, step)
	print("floor spots ", spots.size(), ", walkable ", walk.size())
	if walk.size() < 12:
		walk = spots
	var sets := _sets(["floors", "things"])
	if "floors" in sets:
		var chosen := _spread(walk, 40 if arg.step == "" else 90)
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
	if "things" in sets:     # each kind of piece, from where a player would stand to look at it
		for set: Dictionary in _place.data.instances:
			var mesh: Mesh = Place.meshes(set.kit)[set.piece]
			_thing(walk, "thing_%s" % set.piece, set.xf.map(func(f2: Array) -> AABB:
				return Transform3D(Vector3(f2[0], f2[1], f2[2]), Vector3(f2[3], f2[4], f2[5]), Vector3(f2[6], f2[7], f2[8]), Vector3(f2[9], f2[10], f2[11])) * mesh.get_aabb()))
		for n in _place.find_children("*", "MeshInstance3D", true, false):
			if n.mesh and n.owner == null and not _ship_part(n):
				_thing(walk, "thing_own_%s" % n.name, [_place.global_transform.affine_inverse() * n.global_transform * n.get_aabb()])


func _ship_part(n: Node) -> bool:
	while n:
		if n is ShipModel or n is Residents:
			return true
		n = n.get_parent()
	return false


func _thing(walk: Array[Vector3], name: String, boxes: Array) -> void:
	var best: Array = []
	for b: AABB in boxes.slice(0, 60):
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


static func _joined(spots: Array[Vector3], starts: Array, step: float) -> Array[Vector3]:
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
					if not seen.has(q) and absf(q.y - p.y) < step * 0.9:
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


func _plan_model(kind: String, what: String) -> void:
	_frame = 7
	_at = HIGH
	var n: Node3D
	match kind:
		"gun":
			n = GunModel.new()
			_stage.add_child(n)
			n.build(what)
		"model":
			n = (load(what) as PackedScene).instantiate()
			_stage.add_child(n)
			if what.contains("/gear/"):
				GearLook.dress(n, [], 0.2, 0.05)
		_:
			var body := what.get_slice(":", 0)
			n = (load("res://assets/character/%s.glb" % body) as PackedScene).instantiate()
			_stage.add_child(n)
			if kind == "armour":
				var dress := what.get_slice(":", 1)
				SuitLook.dress(n, dress.get_slice("_", 0))
				var bones: Skeleton3D = n.find_children("*", "Skeleton3D", true, false)[0]
				for slot in ArmourModel.SLOTS:
					ArmourModel.wear(bones, ArmourModel.BONES, dress.get_slice("_", 0), dress.get_slice("_", 1), slot, [], 0.2, 0.05, body)
	await process_frame
	_turn_round(what.get_file().replace(":", "_"), n, _box_of(n, false))


func _turn_round(name: String, n: Node3D, box: AABB) -> void:
	var far := maxf(box.size.length() * 0.85, 0.12)
	var c := box.get_center()
	var tall := box.size.y > 1.5 and box.size.y < 2.6
	for v: Array in [["front", 0.0, 12.0], ["right", 90.0, 12.0], ["back", 180.0, 12.0], ["left", 270.0, 12.0], ["above", 35.0, 55.0], ["below", 215.0, -50.0]]:
		var way := Vector3.BACK.rotated(Vector3.RIGHT, -deg_to_rad(v[2])).rotated(Vector3.UP, deg_to_rad(v[1]))
		_view("%s_%s" % [name, v[0]], c + way * far, c, {"show": n, "fov": 62.0})
	if tall:                       # a person: the face and the hands, as close as talking to them
		var head := Vector3(c.x, box.end.y - 0.17, c.z)
		for a: float in [0.0, 60.0, 180.0, 300.0]:
			_view("%s_head_%03d" % [name, a], head + Vector3.BACK.rotated(Vector3.UP, deg_to_rad(a)) * 0.6, head, {"show": n, "fov": 55.0})


# --- players' bases -------------------------------------------------------------------------------

## Each level from every side, each state it can be in, on level ground and on a slope, and the rooms inside.
## Modules joined with + stand side by side, so that their walls get doorways.
func _plan_base(name: String) -> void:
	_frame = 7
	_at = HIGH
	var kinds := name.split("+")
	var sets := _sets(["levels", "states", "inside"])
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
		if ("levels" if plain else "states") in sets:
			var far := maxf(box.size.x, maxf(box.size.y, box.size.z)) * 0.75 + 5.0
			for a: float in ([20.0, 110.0, 200.0, 290.0] if plain else [20.0, 200.0]):
				var eye := c + Vector3.FORWARD.rotated(Vector3.UP, -deg_to_rad(a)) * far
				eye.y = -1.5 - slope * (eye.x - middle.x) + EYE
				_view("%s_%03d" % [look, a], eye, Vector3(c.x, lerpf(c.y, eye.y, 0.4), c.z), {"show": b})
			_view(look + "_above", c + Vector3(-0.5, 0.9, -0.7) * far, c, {"show": b})
		var s: Dictionary = BaseModel.spec.modules[kinds[0]]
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
