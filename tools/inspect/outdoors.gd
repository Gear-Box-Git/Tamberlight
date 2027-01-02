extends SceneTree
## Pictures of the country, the caves, the belt and space from any place, at any hour and in any weather. See README.md.
##   godot --path client -s "$PWD/tools/inspect/outdoors.gd" -- views=FILE out=FOLDER [level=medium] [size=960x540] [frames=4] [only=TEXT] [sharp=1] [wait=90]
## It draws the same world as the game with none of the game round it, so it starts quickly and needs little memory.
##
## Each line of FILE is one picture: a name, a kind, its numbers, and words. Angles are degrees, lengths metres.
##   NAME at BODY LAT LON UP HEADING PITCH      over the ground of a moon; heading clockwise from north
##   NAME spot ID UP HEADING PITCH              the same over a spot of data/world/places.json
##   NAME cave NUMBER X Y Z HEADING PITCH       in a cave's own frame; heading from +X towards +Z; the suit lamp is on
##   NAME space FRAME X Y Z TX TY TZ            from a point to another, in a body's or station's own axes; -1 is the system
##   NAME rock LEAST MOST ABOVE SIDE OFF        a belt rock by radius, from so many radii above it (see belt_lab.gd)
##   NAME site SCENE X Y Z HEADING PITCH        at an outpost, which is built there; heading from its own -Z to +X;
##                                              or at corrin_ring, all of it, from its hub's own axes
##   NAME ship MODEL AROUND ABOVE LENGTHS       a ship in open space, shut and stowed, from so many of its lengths off: AROUND 0 is its
##                                              starboard side, which the Sun shines on, 90 its bow, 180 the dark side
## Words: sun=DEGREES up (the morning one), evening (the other one), sun=-DEGREES for night, time=SECONDS, storm (at: in the
## middle of that moon's storm, LAT and LON are then degrees off it), glow and bolt (waits for lightning in it, within=METRES), later=SECONDS, fov=DEGREES, lit (waits for the sky's own light, for nights), edge (to a pixel: no smoothing),
## detail=NUMBER (how many of its edges off ground or belt rock gives way to finer pieces), slide=NUMBER (after the picture,
## detail becomes this, and ten more, NAME_0 to NAME_9, show finer ground settle; with --fixed-fps 10 they are 0.1 s apart).

const RADIUS := {2: 200000.0, 3: 125000.0, 4: 90000.0}
const DAY := 9000

var arg := {"views": "", "out": "/tmp/outdoors", "level": "medium", "size": "960x540", "frames": "4", "only": "", "sharp": "0", "wait": "90"}
var world: Node3D
var caves: Node3D
var belt: Node3D
var ground: Node3D
var cam := Camera3D.new()
var eye := Vector3(7, 3, 5)
var built := {}
var wind := WindVfx.new()  # what it carries past someone who stands outside
var ships: Array[Node3D] = []  # the one in this picture, if any


func _initialize() -> void:
	_run.call_deferred()


func _run() -> void:
	for a in OS.get_cmdline_user_args():
		arg[a.get_slice("=", 0)] = a.split("=", true, 1)[1]
	DirAccess.make_dir_recursive_absolute(arg.out)
	var wh: PackedStringArray = arg.size.split("x")
	root.size = Vector2i(int(wh[0]), int(wh[1]))
	root.content_scale_size = root.size
	RenderingServer.render_loop_enabled = false
	var lines := Array(FileAccess.get_file_as_string(arg.views).split("\n", false)).filter(func(l: String) -> bool: return not l.begins_with("#") and (arg.only == "" or arg.only in l))
	world = load("res://world/world.tscn").instantiate()
	root.add_child(world)
	ground = world.get_node("Ground")
	ground.open_sites()
	caves = load("res://world/cave.tscn").instantiate()
	root.add_child(caves)
	caves.open(world)
	belt = load("res://world/belt.tscn").instantiate()
	root.add_child(belt)
	root.add_child(wind)
	cam.near = 0.1
	cam.far = 1000000.0
	cam.keep_aspect = Camera3D.KEEP_WIDTH
	root.add_child(cam)
	cam.current = true
	UiSettings.shared().set_value("graphics", arg.level)
	Quality.shared().apply_to(root)
	root.use_taa = false
	# Without a graphics card, a cliff takes half a minute a frame with it. Ask for sharp=1 to judge far ground at a low angle.
	if arg.sharp == "0":
		root.anisotropic_filtering_level = Viewport.ANISOTROPY_DISABLED
	var look: Node = load("res://look/look.gd").new()
	look.world = world
	root.add_child(look)
	for line: String in lines:
		await _take(line.split(" ", false))
	print("DONE")
	OS.kill(OS.get_process_id())


func _take(w: PackedStringArray) -> void:
	var began := Time.get_ticks_msec()
	var n: Array[float] = []
	var words := {}
	for x in w.slice(2):
		if x.is_valid_float():
			n.append(x.to_float())
		else:
			words[x.get_slice("=", 0)] = x.get_slice("=", 1)
	var seconds := float(words.get("time", "0"))
	var frame := -1
	var at := [0.0, 0.0, 0.0]
	var look := Vector3.FORWARD
	var up := Vector3.UP
	match w[1]:
		"at", "spot":
			var dir: Vector3
			if w[1] == "spot":
				var all: Array = JSON.parse_string(FileAccess.get_file_as_string(ProjectSettings.globalize_path("res://").path_join("../data/world/places.json")))
				var p: Dictionary = all.filter(func(s: Dictionary) -> bool: return s.id == w[2])[0]
				frame = int(p.body)
				dir = Vector3(p.foot[0], p.foot[1], p.foot[2]).normalized()
				words.erase(w[2])
				n = [0.0, 0.0, 0.0, n[0], n[1], n[2]]
			else:
				frame = int(n[0])
				dir = _dir(n[1], n[2])
			if words.has("storm"):
				var found := _storm_by_day(words, frame)
				seconds = found[0] + float(words.get("later", "0"))
				if words.has("glow") or words.has("bolt"):
					seconds = ground.next_strike(frame, seconds, words.has("bolt"), n[1], n[2], float(words.get("within", "12000")))
					var mid: Vector3 = ground.storm(frame, seconds)
					found = [seconds, rad_to_deg(asin(mid.y)), rad_to_deg(atan2(-mid.z, mid.x))]
				dir = _dir(found[1] + n[1], found[2] + n[2])
			elif words.has("sun"):
				seconds = _when(frame, dir, float(words.sun))
			var r: float = RADIUS[frame]
			r += float(ground.ground_height(frame, dir.x * r, dir.y * r, dir.z * r)) + n[3]
			at = [dir.x * r, dir.y * r, dir.z * r]
			up = dir
			look = _way(dir, n[4], n[5])
		"cave":
			while caves.place(int(n[0]), Vector3.ZERO).is_empty():
				caves.set_view(2, 0.0, 0.0, 0.0, 0.0)
				await process_frame
			var p: Array = caves.place(int(n[0]), Vector3(n[1], n[2], n[3]))
			at = [p[0], p[1], p[2]]
			frame = int(p[3])
			if words.has("sun"):
				seconds = _when(frame, Vector3(at[0], at[1], at[2]).normalized(), float(words.sun))
		"space", "site":
			if w[1] == "site":
				frame = 5 if w[2] == "corrin_ring" else int(ground.site(w[2]))
				var a := deg_to_rad(n[3])
				var b := deg_to_rad(n[4])
				look = Vector3(sin(a) * cos(b), sin(b), -cos(a) * cos(b))
				at = [n[0], n[1], n[2]]
				if not built.has(w[2]):
					# One at a time: each that stays makes every later picture slower.
					for old: String in built:
						built[old][0].queue_free()
					built.clear()
					if w[2] == "corrin_ring":
						var ring := CorrinRing.new()
						root.add_child(ring)
						ring.set_time(seconds)
						ring.look_from(Vector3(n[0], n[1], n[2]))
						built[w[2]] = [ring, frame]
					else:
						var place := Place.new()
						place.place = w[2]
						root.add_child(place)
						place.show_group("standin_terrain", false)
						place.show_group("standin_ship", false)
						built[w[2]] = [place, frame]
				if words.has("sun"):
					seconds = _when(frame, Vector3.UP, float(words.sun))
			else:
				frame = int(n[0])
				at = [n[1], n[2], n[3]]
				look = Vector3(n[4] - n[1], n[5] - n[2], n[6] - n[3]).normalized()
		"ship":
			frame = 1
			at = [30000000.0, 4000000.0, -5000000.0]  # far from any station and out of every shadow
			var ship := ShipModel.create(w[2])
			var sun: Vector3 = (ground.place_of(0, 1, at[0], at[1], at[2], 0.0).origin as Vector3).normalized()
			var bow := Vector3.UP.cross(sun).normalized()
			ship.basis = Basis(sun, sun.cross(bow), -bow).orthonormalized()
			var out := Vector3.RIGHT.rotated(Vector3.BACK, deg_to_rad(n[1])).rotated(Vector3.UP, deg_to_rad(n[0]))
			ship.position = eye - ship.basis * (out * n[2] * ship.data.length + ship.data.box.get_center())
			look = -(ship.basis * out)
			up = ship.basis.y
			root.add_child(ship)
			ships.append(ship)
		"rock":
			var rocks: Node3D = belt.get_node("Rocks")
			var home: Array = rocks.station()
			var best := {}
			for r: Dictionary in rocks.rocks(home[0], home[1], home[2], 40.0 * n[0] + 16000.0, n[0]):
				if r.radius < n[1] and (best.is_empty() or _apart(r.at, home) < _apart(best.at, home)):
					best = r
			var sun := -Vector3(best.at[0], best.at[1], best.at[2]).normalized()
			var side := sun.cross(Vector3.UP).normalized()
			var out := sun.rotated(Vector3.UP, deg_to_rad(n[3])).rotated(side, 0.25).normalized()
			var surface: float = rocks.rock_surface(best.id, best.at[0] + out.x * 1e4, best.at[1] + out.y * 1e4, best.at[2] + out.z * 1e4, seconds)
			var r: float = surface + best.radius * n[2]
			at = [best.at[0] + out.x * r, best.at[1] + out.y * r, best.at[2] + out.z * r]
			look = (-out).rotated(Vector3.UP, deg_to_rad(n[4]))
			up = out if absf(look.dot(out)) < 0.95 else Vector3.UP
		_:
			push_error("no kind " + w[1])
			return
	cam.fov = float(words.get("fov", "75"))
	cam.look_at_from_position(eye, eye + look, up if absf(look.dot(up)) < 0.995 else up.cross(Vector3.RIGHT))
	for part: Node3D in [world, caves, belt]:
		part.position = eye
	if words.has("slide"):  # so that it is all there when the film starts
		_detail(float(words.slide), w[1])
		var steady := 0
		while steady < 5:
			await process_frame
			for part: Node3D in [world, belt]:
				part.set_view(frame, at[0], at[1], at[2], seconds)
			steady = steady + 1 if int(world.surroundings.get("unfinished", 0)) + int(belt.surroundings.get("unfinished", 0)) == 0 else 0
	if words.has("detail"):
		_detail(float(words.detail), w[1])
	var quiet := 0
	var rounds := 0
	var waited := Time.get_ticks_msec()
	while quiet < 4:
		if Time.get_ticks_msec() - waited > int(arg.wait) * 1000:
			print("WRONG: the ground of %s was not finished, so its picture shows less than the game. Left of ground, caves, belt: %s" % [w[0], [world, caves, belt].map(func(part: Node3D) -> int: return int(part.surroundings.get("unfinished", 0)))])
			break
		rounds += 1
		for part: Node3D in [world, caves, belt]:
			part.set_view(frame, at[0], at[1], at[2], seconds)
		var left := 0
		for part: Node3D in [world, caves, belt]:
			left += int(part.surroundings.get("unfinished", 0))
		quiet = quiet + 1 if left == 0 else 0
		await process_frame
	if w[1] == "cave":
		var axes: Basis = caves.holder(int(n[0])).global_basis
		var a := deg_to_rad(n[4])
		var b := deg_to_rad(n[5])
		cam.look_at(eye + axes * Vector3(cos(a) * cos(b), sin(b), sin(a) * cos(b)), axes.y)
		var lit := Time.get_ticks_msec()
		while Time.get_ticks_msec() - lit < 1000:  # it turns down for rock close by little by little, in seconds and not in frames
			caves.light_way(cam.global_basis, true)
			await process_frame
	for name: String in built:
		var place: Node3D = built[name][0]
		place.visible = built[name][1] == frame
		if place.visible:
			place.global_transform = ground.place_of(built[name][1], frame, at[0], at[1], at[2], seconds).translated(eye)
			for i in 120:
				await process_frame
	wind.amount = 0.0
	wind.visible = false
	if w[1] in ["at", "spot"] and n[3] < 5.0 and world.surroundings.has("planet"):
		var s: Dictionary = world.surroundings
		var want := WindVfx.strength((s.wind as Vector3).length(), s.dust, VfxRoot.LOOSE[frame])
		for i in 200:
			wind.blow(0.05, eye, eye - up * n[3], up, s.wind, want, World.LOOKS[frame]["sand"].lerp(World.STORMS[s.storm_kind].near, smoothstep(0.1, 0.6, s.dust)), s.dust if s.storm_kind == 2 else 0.0, World.storm_light(s) * s.dust, world.ground_lean())
	var drawn := int(arg.frames) + (20 if words.has("lit") else 0)
	RenderingServer.render_loop_enabled = true
	var start := Time.get_ticks_msec()
	for i in drawn:
		await RenderingServer.frame_post_draw
	root.get_texture().get_image().save_jpg("%s/%s.jpg" % [arg.out, w[0]], 0.92)
	if words.has("slide"):
		_detail(float(words.slide), w[1])
		for i in 10:
			for part: Node3D in [world, belt]:
				part.set_view(frame, at[0], at[1], at[2], seconds)
			await RenderingServer.frame_post_draw
			root.get_texture().get_image().save_jpg("%s/%s_%d.jpg" % [arg.out, w[0], i], 0.95)
			print("%s_%d: %d pieces to come or to settle" % [w[0], i, int(world.surroundings.get("unfinished", 0)) + int(belt.surroundings.get("unfinished", 0))])
	RenderingServer.render_loop_enabled = false
	for ship in ships:
		ship.free()
	ships.clear()
	var s: Dictionary = world.surroundings
	print("%s: time %.0f, altitude %.0f, dust %.2f, unfinished after %d rounds, cave %s, %.1f s, %.1f s a frame, %d draws, %d triangles" % [w[0], seconds, s.get("altitude", 0.0), s.get("dust", 0.0), rounds, caves.surroundings.get("cave", "no"), (Time.get_ticks_msec() - began) / 1000.0, (Time.get_ticks_msec() - start) / 1000.0 / drawn,
		RenderingServer.get_rendering_info(RenderingServer.RENDERING_INFO_TOTAL_DRAW_CALLS_IN_FRAME), RenderingServer.get_rendering_info(RenderingServer.RENDERING_INFO_TOTAL_PRIMITIVES_IN_FRAME)])


func _detail(to: float, kind: String) -> void:
	if kind == "rock":
		belt.get_node("Rocks").detail = to
	else:
		ground.set_detail_level(to, world.STONES_REACH[2], world.BOULDERS_REACH[2])


func _dir(lat: float, lon: float) -> Vector3:
	var a := deg_to_rad(lat)
	var o := deg_to_rad(lon)
	return Vector3(cos(a) * cos(o), sin(a), -cos(a) * sin(o))


func _way(up: Vector3, heading: float, pitch: float) -> Vector3:
	var east := Vector3.UP.cross(up).normalized()
	var north := up.cross(east)
	var a := deg_to_rad(heading)
	var b := deg_to_rad(pitch)
	return (north * cos(a) + east * sin(a)) * cos(b) + up * sin(b)


## The first time at which the sun is this high over a place, or as near as it comes.
func _when(frame: int, up: Vector3, high: float) -> float:
	var best := 0.0
	var close := 999.0
	for k in DAY / 30:
		var t := k * 30.0
		var off := absf(rad_to_deg(asin(up.dot((ground.place_of(0, frame, 0.0, 0.0, 0.0, t).origin as Vector3).normalized()))) - high)
		if off < close - 0.3:
			close = off
			best = t
	return best


## When the middle of the storm has the sun at the height asked for, and its latitude and longitude then.
func _storm_by_day(words: Dictionary, frame: int) -> Array:
	var best := [0.0, 0.0, 0.0]
	var close := 999.0
	for k in DAY / 60:
		var t := k * 60.0
		var mid: Vector3 = ground.storm(frame, t)
		var sun := (ground.place_of(0, frame, 0.0, 0.0, 0.0, t).origin as Vector3).normalized()
		var off := absf(rad_to_deg(asin(mid.dot(sun))) - float(words.get("sun", "40")))
		if off < close and (sun.dot(Vector3.UP.cross(mid)) < 0.0) == words.has("evening"):
			close = off
			best = [t, rad_to_deg(asin(mid.y)), rad_to_deg(atan2(-mid.z, mid.x))]
	return best


func _apart(a: Array, b: Array) -> float:
	return Vector3(a[0] - b[0], a[1] - b[1], a[2] - b[2]).length()
