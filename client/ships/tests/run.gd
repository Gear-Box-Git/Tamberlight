extends SceneTree
## Checks the ship code and every ship in res://assets/ships. Import the project once first.
##   godot --headless --path client --import
##   godot --headless --path client -s res://ships/tests/run.gd
## The expected poses are worked out here from the JSON alone, not with the code under test.

const SIGHTS: Array[String] = ["shut", "open", "mixed"]

var _sights: Array = SIGHTS
var _rest := true                                # everything but looking round the rooms
var _checks := 0
var _fails := 0
var _ship := ""
var _json: Dictionary
var _told := {}
var _loads := {}                                 # box, and triangles and surfaces, of each part of the inside


func _initialize() -> void:
	await process_frame                            # nodes are in the tree only from here on
	seed(7)
	var ships := DirAccess.get_directories_at("res://assets/ships")
	_ship = "all"
	_crates()
	_slivers()
	_ok(ships.size() > 0, "no ships in res://assets/ships")
	var only := Array(OS.get_cmdline_user_args())    # after --, to check just these. tools/build/build.py runs them one by one
	# A big ship goes in parts, side by side: sight=shut, sight=open or sight=mixed looks round its rooms with the doors
	# like that and does nothing else, and sight=none does all the rest.
	for a: String in only.filter(func(o: String) -> bool: return o.begins_with("sight=")):
		only.erase(a)
		_sights = [] if a == "sight=none" else [a.trim_prefix("sight=")]
		_rest = a == "sight=none"
		_ok(_rest or _sights[0] in SIGHTS, "no such part: %s" % a)
	for s in only:
		_ok(s in ships, "there is no ship called %s" % s)
	var warm := _kinds("tern")
	for m: Material in warm.values():
		WarmUp.kin_of(m, warm)
	for s in ships:
		if only and s not in only:
			continue
		_ship = s
		var kinds := _kinds(s)
		for kind: String in kinds:
			_ok(warm.has(kind), "%s has a material that the title screen does not get ready, so meeting it stops the game (WarmUp.kin_of): %s, %s" % [s, kinds[kind].resource_name, kind])
		_json = JSON.parse_string(FileAccess.get_file_as_string("res://assets/ships/%s/%s.json" % [s, s]))
		var before := _fails
		_all()
		print("%s: %s" % [s, "ok" if _fails == before else "%d failed" % (_fails - before)])
	print("%d checks, %d failed" % [_checks, _fails])
	quit(1 if _fails else 0)


## The kinds of material a ship wears, each with one material of that kind.
func _kinds(ship: String) -> Dictionary:
	var out := {}
	var m := ShipModel.create(ship)
	for part: MeshInstance3D in m.find_children("*", "MeshInstance3D", true, false):
		for i in part.mesh.get_surface_count():
			for of: Material in [part.mesh.surface_get_material(i), part.get_active_material(i)]:
				out[WarmUp.kind_of(of)] = of
	m.free()
	return out


func _crates() -> void:
	# the sizes must be the server's
	var edges: Dictionary[String, float] = {}
	var find := RegEx.create_from_string("(?s)\"(\\w+)\": \\(.*?crate_edge_m: ([\\d.]+)")
	for file in ["goods", "market"]:
		var path := ProjectSettings.globalize_path("res://").path_join("../data/goods/%s.ron" % file)
		for hit in find.search_all(FileAccess.get_file_as_string(path)):
			edges[hit.get_string(1)] = hit.get_string(2).to_float()
	_ok(edges.size() > 20, "found only %d goods" % edges.size())
	for good in CargoCrate.EDGES:
		_ok(edges.has(good), "%s is not a good" % good)
	var seen := {}
	for good in edges:
		var edge := edges[good]
		_ok(is_equal_approx(CargoCrate.edge_of(good), edge), "%s is %s m, not %s" % [good, edge, CargoCrate.edge_of(good)])
		var c := CargoCrate.create(good)
		root.add_child(c)
		c.set_strapped(true)
		var box := AABB(Vector3(0, edge / 2, 0), Vector3.ZERO)
		for g: MeshInstance3D in c.find_children("*", "MeshInstance3D", true, false):
			box = box.merge(g.global_transform * g.get_aabb())
			if g.name.begins_with("crate_"):
				seen[g.name] = true
		var room := AABB(Vector3(-edge / 2, 0, -edge / 2), Vector3.ONE * edge).grow(0.002)
		_ok(room.encloses(box), "%s sticks out of its %s m: %s" % [good, edge, box])
		_ok(box.size.x > edge * 0.9 and box.size.y > edge * 0.6, "%s is too small: %s" % [good, box])
		_ok(c.hand("left").origin.x < 0.0 and c.hand("right").origin.x > 0.0, "%s has its hands crossed" % good)
		for side in ["left", "right"]:
			var hand := c.hand(side)
			_ok(room.grow(0.03).has_point(hand.origin), "%s: %s hand is off the crate" % [good, side])
			_ok(is_equal_approx(hand.basis.determinant(), 1.0), "%s: %s hand is inside out" % [good, side])
			_ok(hand.basis.y.x * hand.origin.x > 0.0, "%s: %s palm faces away" % [good, side])
		var labels := c.find_children("*", "Label3D", true, false)
		_ok(labels.size() > 0 and labels.all(func(l: Label3D) -> bool: return l.text != ""), "%s has no label" % good)
		c.free()
	_ok(seen.size() == 3, "crates come in %d colours" % seen.size())


func _in_ship(m: ShipModel, n: Node3D) -> Transform3D:
	var t := Transform3D.IDENTITY
	while n != m:
		t = n.transform * t
		n = n.get_parent()
	return t


func _turrets(m: ShipModel) -> void:
	for d in m.data.turrets:
		var side: Vector3 = d.guns[0].at
		var t: String = d.guns[0].name.replace("_", " ")
		var gun: Node3D = _nodes(m, d.gun)[0]
		var was := _in_ship(m, gun)
		for way: Vector3 in [Vector3.FORWARD, Vector3.BACK, Vector3(1, 0.4, -0.3), Vector3(-1, 0.1, 0.2), d.up, -d.up, Vector3(0.2, 1, 0) * (signf(d.up.y) if absf(d.up.y) > 0.5 else 1.0)]:
			m.aim_turret(t, way)
			_run(m, 6.0)
			_ok(not m.is_processing(), "%s never settles" % t)
			var now := _in_ship(m, gun)
			var points := now.basis * (d.rest as Vector3)
			var mouth: Transform3D = m.turret_muzzle(t)
			var hub: Vector3 = now.origin - Basis(d.up, (d.rest as Vector3).signed_angle_to(points - d.up * points.dot(d.up), d.up)) * (d.arm as Vector3)
			if absf(points.dot(d.up)) < 0.99:
				_ok(hub.distance_to(d.pivot) < 0.002, "%s: pivot is at %s, the data says %s" % [t, hub, d.pivot])
			_ok(mouth.origin.distance_to(now * (side + (d.rest as Vector3) * d.muzzle)) < 0.002 and (-mouth.basis.z).dot(points) > 0.9999, "%s: shots leave from the wrong place" % t)
			var tilt := asin(clampf(way.normalized().dot(d.up), -1.0, 1.0))
			if tilt >= d.low and tilt <= d.high:
				_ok(points.angle_to(way) < 0.005, "%s points %s, not %s" % [t, points, way])
			_ok((now.basis * (d.up as Vector3)).dot(d.up) > -0.02, "%s is upside down" % t)
		m.aim_turret(t, null)
		_run(m, 0.5)
		m.aim_turret(t, Vector3.FORWARD)                    # changed their mind half way
		_run(m, 6.0)
		_ok((-(m.turret_muzzle(t) as Transform3D).basis.z).angle_to(Vector3.FORWARD) < 0.005, "%s does not come back out" % t)
		m.aim_turret(t, null)
		_run(m, 8.0)
		_ok(_in_ship(m, gun).is_equal_approx(was) and not m.is_processing(), "%s does not fold away" % t)


func _all() -> void:
	var m := ShipModel.create(_ship)
	if not _ok(m != null, "does not load"):
		return
	m.free()
	for t: Callable in [_parts_exist, _no_scale, _poses, _sweeps, _open_and_back, _turrets, _nose_forward, _gear, _doors,
			_visible_glides, _covers, _engines, _lamps, _dimmed, _sight, _hidden_rooms, _screens, _draw_ranges, _quality, _own_hull, _heat, _nozzles, _rooms, _no_leaks, _print, _backs, _painted]:
		if not (_rest if t != _hidden_rooms else _sights.size() > 0):
			continue
		m = ShipModel.create(_ship)
		t.call(m)
		m.free()


func _ok(good: bool, what: String) -> bool:
	_checks += 1
	if not good:
		_fails += 1
		var line := "  FAIL %s: %s" % [_ship, what]
		if not _told.has(line):
			_told[line] = true
			if _told.size() <= 100:
				printerr(line)
	return good


## Somebody's colours go on and come off again, and there is a place for a number on both sides.
func _painted(m: ShipModel) -> void:
	_ok(ShipPaint.MAKERS.has(_json.maker), "nobody knows the colours of %s" % _json.maker)
	var plates := func() -> Array: return m.find_children("Number*", "Decal", false, false).filter(func(d: Node) -> bool: return not d.is_queued_for_deletion())
	var skins := func() -> Array:
		return m.find_children("*", "MeshInstance3D", true, false).filter(func(p: MeshInstance3D) -> bool: return p.mesh != null).map(func(p: MeshInstance3D) -> Array:
			return range(p.mesh.get_surface_count()).map(func(i: int) -> Material: return p.get_surface_override_material(i)))
	var before: Array = skins.call()
	m.wear_paint({})
	_ok(m._paint == null, "one that nobody painted costs nothing")
	m.wear_paint({"rgb": [[158, 70, 46], null, [92, 104, 116]], "wear": 50, "number": 42})
	_ok(m._paint.coats.size() >= 2 and skins.call() != before, "takes no paint")
	var coats: Array = [] # of any kind, because Godot complains when a typed one is asked about another
	coats.append_array(m._paint.coats)
	var sides := {}
	for d: Decal in plates.call():
		sides[signf(d.position.x)] = true
		_ok(d.basis.y.x * d.position.x > 0.0, "a number faces into the ship")
		_ok(m.data.box.grow(1.0).has_point(d.position), "a number is off the ship")
	_ok(sides.size() == 2, "no number on both sides")
	for p: MeshInstance3D in m._rooms.find_children("*", "MeshInstance3D", true, false) if m._rooms else []:
		for i in p.mesh.get_surface_count() if p.mesh else 0:
			_ok(not p.get_surface_override_material(i) in coats, "paint got into the rooms")
	m.apply_visible({skin_temp = 1500.0}, 0.0)
	_ok(m._paint.coats[0].get_shader_parameter(&"glow_power") > 0.0, "painted tiles stay dark on a hot entry")
	m.wear_paint({"rgb": [null, null, null], "wear": 0, "number": null})
	_ok(skins.call() == before and plates.call().is_empty(), "the maker's own paint does not come back")


# ---------------------------------------------------------------- the sums, done separately

func _v(a: Array) -> Vector3:
	return Vector3(a[0], a[1], a[2])


func _signed(m: Dictionary) -> bool:
	return (m.group.begins_with("flap_") or m.group.begins_with("rudder_") or m.group.begins_with("stick")) and m.start == 0 and m.rest == 0


func _by(m: Dictionary, value: float) -> float:
	var t: float = (value - m.start) / (m.end - m.start)
	return m.amount * (minf(1, maxf(-1 if _signed(m) else 0, t)) - m.rest)


## Where a part should be, with each group at the value given (0 if not).
func _expect(part: String, home: Vector3, at: Dictionary) -> Transform3D:
	var b := Basis.IDENTITY
	for m: Dictionary in _json.motions:
		if m.part == part:
			if m.kind == "turn":
				b = b * Basis(_v(m.axis).normalized(), _by(m, at.get(m.group, 0.0)))
			else:
				home += _v(m.axis).normalized() * _by(m, at.get(m.group, 0.0))
	return Transform3D(b, home)


## Untouched copies of the model files: level -> {part name -> node}
func _models() -> Array[Node]:
	var out: Array[Node] = []
	var f := ShipFiles.load_ship(_ship)
	for s in f.outside + ([f.inside] if f.inside else []):
		out.append(s.instantiate())
	return out


func _moving() -> Array:
	var out := []
	for m: Dictionary in _json.motions:
		if m.part not in out:
			out.append(m.part)
	return out


func _groups() -> Array:
	var out := []
	for m: Dictionary in _json.motions:
		if m.group not in out:
			out.append(m.group)
	return out


func _low(group: String) -> float:
	return -1.0 if _json.motions.any(func(m: Dictionary) -> bool: return m.group == group and _signed(m)) else 0.0


func _nodes(m: ShipModel, part: String) -> Array[Node]:
	return m.find_children(part, "Node3D", true, false)


## Lowest point of a mesh, and everything hanging from it if `deep`.
func _lowest(m: ShipModel, n: Node3D, deep: bool) -> float:
	var y := INF
	if n is MeshInstance3D:
		var at := n.transform
		var up := n.get_parent()
		while up != m:
			at = up.transform * at
			up = up.get_parent()
		for s in n.mesh.get_surface_count():
			for p: Vector3 in n.mesh.surface_get_arrays(s)[Mesh.ARRAY_VERTEX]:
				y = minf(y, (at * p).y)
	if deep:
		for c in n.get_children():
			if c is Node3D:
				y = minf(y, _lowest(m, c, true))
	return y


func _run(m: ShipModel, seconds: float, dt := 1.0 / 60) -> void:
	while seconds > 0:
		if m.is_processing():
			m._process(dt)
		seconds -= dt


# ---------------------------------------------------------------- tests

func _parts_exist(_m: ShipModel) -> void:
	var models := _models()
	for part in _moving():
		var most := {}
		for i in models.size():
			var n := models[i].find_child(part, true, false)
			if n:
				most[i] = n
		_ok(not most.is_empty(), "%s moves but is in no model" % part)
		# A part in the far level must be in the nearer ones, else it would appear as you leave.
		for i in range(1, models.size() - (1 if ShipFiles.load_ship(_ship).inside else 0)):
			if most.has(i):
				_ok(most.has(i - 1), "%s is in lod%d but not lod%d" % [part, i, i - 1])
		if most.is_empty():
			continue
		var first: Node3D = most.values()[0]
		for n: Node3D in most.values():
			_ok(n.position.is_equal_approx(first.position) and n.get_parent().name.begins_with(_ship) == first.get_parent().name.begins_with(_ship),
				"%s hangs differently in two levels" % part)
	for d: Dictionary in _json.doors:
		_ok(d.group in _groups(), "door %s has no moving part" % d.name)
	for x in models:
		x.free()


func _no_scale(m: ShipModel) -> void:
	for g in _groups():
		m.set_group(g, 0.6)
	for part in _moving():
		for n: Node3D in _nodes(m, part):
			_ok(n.basis.is_equal_approx(n.basis.orthonormalized()) and n.basis.determinant() > 0, "%s is scaled or mirrored" % part)
	for x in _models():
		for n: Node3D in x.find_children("*", "Node3D", true, false):
			_ok(n.basis == Basis.IDENTITY, "%s is turned or scaled in the file" % n.name)
		x.free()


func _poses(m: ShipModel) -> void:
	var home := {}
	for x in _models():
		for n: Node3D in x.find_children("*", "Node3D", true, false):
			home[String(n.name)] = n.position
		x.free()
	# Exactly where it was modelled, when every motion is at its rest end.
	for g in _groups():
		m.set_group(g, _json.motions.filter(func(k: Dictionary) -> bool: return k.group == g)[0].rest)
	for part in _moving():
		var own: Array = _json.motions.filter(func(k: Dictionary) -> bool: return k.part == part)
		if own.all(func(k: Dictionary) -> bool: return k.rest in [0.0, 1.0] and _by(k, m.group_value(k.group)) == 0.0):
			for n: Node3D in _nodes(m, part):
				_ok(n.transform == Transform3D(Basis.IDENTITY, home[part]), "%s is not back where it was modelled" % part)
	for value: float in [0.0, 1.0, 0.37, -1.0]:
		var at := {}
		for g in _groups():
			at[g] = maxf(value, _low(g))
			m.set_group(g, value)
		for part in _moving():
			if home.has(part):
				var want := _expect(part, home[part], at)
				for n: Node3D in _nodes(m, part):
					_ok(n.position.distance_to(want.origin) < 1e-4 and n.basis.is_equal_approx(want.basis), "%s wrong with groups at %s" % [part, value])


## Small steps in give small steps out, always the same way, both when set and when played.
func _sweeps(m: ShipModel) -> void:
	for g in _groups():
		var parts := {}
		for k: Dictionary in _json.motions:
			if k.group == g and _nodes(m, k.part):
				parts[k.part] = _nodes(m, k.part)[0]
		m.set_group(g, _low(g))
		_sweep(m, g, parts, 300, func(i: int) -> void: m.set_group(g, lerpf(_low(g), 1.0, i / 300.0)), "set")
		m.set_group(g, _low(g))
		m.move_group(g, 1.0, 3.0)
		_sweep(m, g, parts, 200, func(_i: int) -> void: _run(m, 0.0001, randf_range(0.005, 0.035)), "played")
		_ok(m.group_value(g) == 1.0 and not m.is_processing(), "%s did not finish" % g)
		m.set_group(g, _low(g))


func _sweep(m: ShipModel, g: String, parts: Dictionary, steps: int, go: Callable, how: String) -> void:
	var was := {}
	for p in parts:
		was[p] = parts[p].transform
	var last := m.group_value(g)
	for i in range(1, steps + 1):
		go.call(i)
		var now := m.group_value(g)
		_ok(now >= last, "%s %s runs backwards" % [g, how])
		_ok(now - last < 0.025 * (1.0 - _low(g)), "%s %s jumps" % [g, how])
		for p in parts:
			var most_turn := 0.0
			var most_slide := 0.0
			var active: Array[Dictionary] = []
			for k: Dictionary in _json.motions:
				if k.part == p and k.group == g:
					var share: float = absf(k.amount) * (now - last) / (k.end - k.start)
					if k.kind == "turn":
						most_turn += share
					else:
						most_slide += share
					if _by(k, now) != _by(k, last):
						active.append(k)
			var step: Transform3D = was[p].affine_inverse() * parts[p].transform
			var angle := step.basis.get_rotation_quaternion().get_angle()
			var slid: Vector3 = parts[p].position - was[p].origin
			_ok(angle <= most_turn + 2e-3 and slid.length() <= most_slide + 1e-4, "%s jumps as %s is %s" % [p, g, how])
			if active.size() == 1:
				var way := _v(active[0].axis) * signf(active[0].amount)
				if active[0].kind == "slide":
					_ok(slid.dot(way) > -1e-5, "%s goes backwards as %s is %s" % [p, g, how])
				elif angle > 2e-3:
					_ok(step.basis.get_rotation_quaternion().get_axis().dot(way) > 0, "%s turns backwards as %s is %s" % [p, g, how])
			was[p] = parts[p].transform
		last = now


func _open_and_back(m: ShipModel) -> void:
	var was := {}
	for part in _moving():
		for n: Node3D in _nodes(m, part):
			was[n] = n.transform
	for g in _groups():
		m.move_group(g, 1.0, 2.0)
	_run(m, 1.3)                                         # turned round part way
	for g in _groups():
		m.move_group(g, 0.0, 2.0)
	_run(m, 2.1)
	for n: Node3D in was:
		_ok(n.transform == was[n], "%s did not come back" % n.name)
	_ok(not m.is_processing(), "still working with nothing moving")


func _nose_forward(m: ShipModel) -> void:
	var pilot := m.data.seat("pilot")
	if _ok(not pilot.is_empty(), "no pilot seat"):
		_ok((-m.data.eye("pilot").basis.z).z < -0.99, "the pilot does not look along -Z")
	var lo := INF
	var hi := -INF
	for mi: MeshInstance3D in m.find_child("Outside0", false, false).find_children("*", "MeshInstance3D", false, false):
		var box := mi.get_aabb()
		lo = minf(lo, mi.position.z + box.position.z)
		hi = maxf(hi, mi.position.z + box.end.z)
	var main := m.engine_points(&"main")
	_ok(main.size() > 0, "no main engines")
	for e in main:
		_ok(e.position.z > lerpf(lo, hi, 0.6), "%s is not at the back" % e.name)
		_ok((-e.basis.z).z > 0.9, "%s does not fire backwards" % e.name)


func _gear(m: ShipModel) -> void:
	var legs: Array[Node3D] = []
	for part in _moving():
		var on_gear: bool = _json.motions.any(func(k: Dictionary) -> bool: return k.part == part and k.group == "gear")
		var n := m.find_child("Outside0", false, false).find_child(part, true, false) as Node3D
		if on_gear and n:
			legs.append(n)
	if not _ok(legs.size() > 0, "no gear"):
		return
	m.set_group(&"gear", 1.0)
	var down := INF
	for n in legs:
		down = minf(down, _lowest(m, n, true))
	_ok(absf(down - _json.ground) < 0.05, "gear down reaches %.3f, ground is %.3f" % [down, _json.ground])
	m.set_group(&"gear", 0.0)
	var up := INF
	for n in legs:
		up = minf(up, _lowest(m, n, true))
	var hull := INF
	for n: Node3D in m.find_child("Outside0", false, false).find_children("*", "MeshInstance3D", true, false):
		if not legs.any(func(l: Node3D) -> bool: return n == l or l.is_ancestor_of(n)):
			hull = minf(hull, _lowest(m, n, false))
	_ok(up >= hull - 0.01, "gear up hangs to %.3f, below the hull at %.3f" % [up, hull])


func _doors(m: ShipModel) -> void:
	for d: Dictionary in _json.doors:
		var was := {}
		for k: Dictionary in _json.motions:
			if k.group == d.group:
				for n: Node3D in _nodes(m, k.part):
					was[n] = n.transform
		var open := {}
		var good := true
		for i in 1000:
			m.set_door(d.name, true)
			_run(m, d.seconds + 0.01, d.seconds * randf_range(0.2, 0.45))
			good = good and m.group_value(d.group) == 1.0
			for n: Node3D in was:
				if i == 0:
					open[n] = n.transform
					good = good and n.transform != was[n]
				good = good and n.transform == open[n]
			m.set_door(d.name, false)
			_run(m, d.seconds + 0.01, d.seconds * randf_range(0.2, 0.45))
			for n: Node3D in was:
				good = good and n.transform == was[n]
		_ok(good, "%s drifts or sticks over 1,000 goes" % d.name)
		# On a station's port only the leaf moves: steps would go through the floor there.
		var dock: String = d.group.replace("door_", "dock_")
		if dock != d.group and m.has_group(dock):
			m.set_door(d.name, true, true)
			_run(m, d.seconds + 0.01, 0.1)
			_ok(m.group_value(dock) == 1.0 and m.group_value(d.group) == 0.0 and m.door_open(d.group) == 1.0, "%s opens wrong when docked" % d.name)
			m.set_door(d.name, false)
			_run(m, d.seconds + 0.01, 0.1)
			_ok(m.group_value(dock) == 0.0 and was.keys().all(func(n: Node3D) -> bool: return n.transform == was[n]), "%s shuts wrong after docking" % d.name)
		else:
			m.set_door(d.name, true, true)
			_run(m, d.seconds + 0.01, 0.1)
			_ok(m.group_value(d.group) == 1.0, "%s stays shut when docked" % d.name)
			m.set_door(d.name, false)
			_run(m, d.seconds + 0.01, 0.1)


## 15 updates a second with a third of them lost, drawn at 60 a second.
func _visible_glides(m: ShipModel) -> void:
	var flap := [1.0, 1.0]
	for i in 2:
		for k: Dictionary in _json.motions:
			if k.group == ["flap_left", "flap_right"][i]:
				flap[i] = absf(k.amount)
	var read := {
		throttle = func() -> float: return m.engine_level(&"main"),
		lift = func() -> float: return m.engine_level(&"lift"),
		gear = func() -> float: return m.group_value(&"gear"),
		panels = func() -> float: return m.group_value(&"panels"),
		flap_left = func() -> float: return m.group_value(&"flap_left"),
		flap_right = func() -> float: return m.group_value(&"flap_right"),
	}
	var target := {}
	var was := {}
	for k in read:
		target[k] = 0.0
	m.apply_visible({mode = 0, throttle = 0.0, lift = 0.0, gear = 0.0, panels = 0.0, flaps = [0.0, 0.0], skin_temp = 290.0})
	var exists := {throttle = true, lift = m.engine_points(&"lift").size() > 0, gear = m.has_group(&"gear"), panels = m.has_group(&"panels"),
		flap_left = m.has_group(&"flap_left"), flap_right = m.has_group(&"flap_right")}
	for k in read:
		was[k] = 0.0
	for frame in 1200:
		if frame % 4 == 0 and randf() > 0.33:
			if randf() < 0.3:
				for k in ["throttle", "lift", "gear", "panels"]:
					target[k] = [0.0, 1.0, randf()].pick_random()
				target.flap_left = randf_range(-1.0, 1.0)
				target.flap_right = randf_range(-1.0, 1.0)
			m.apply_visible({mode = 0, throttle = target.throttle, lift = target.lift, gear = target.gear, panels = target.panels,
				flaps = [target.flap_left * flap[0], target.flap_right * flap[1]], skin_temp = 290.0})
		_run(m, 0.0001, 1.0 / 60)
		for k in read:
			if exists[k]:
				var now: float = read[k].call()
				var past: bool = (now - was[k]) * (target[k] - now) >= -1e-5
				_ok(past, "%s overshoots: %.4f to %.4f, aiming for %.4f" % [k, was[k], now, target[k]])
				_ok(absf(now - was[k]) < 0.35, "%s jumps" % k)
				was[k] = now
	m.apply_visible({mode = 0, throttle = target.throttle, lift = target.lift, gear = target.gear, panels = target.panels,
		flaps = [target.flap_left * flap[0], target.flap_right * flap[1]], skin_temp = 290.0})
	_run(m, 5.0)
	for k in read:
		if exists[k]:
			_ok(absf(read[k].call() - target[k]) < 1e-4, "%s never arrives" % k)
	_ok(not m.is_processing(), "still working with nothing moving")


func _covers(m: ShipModel) -> void:
	if not m.has_group(&"lift"):
		return
	m.apply_visible({lift = 0.0})
	_ok(m.group_value(&"lift") == 0.0, "lift covers start open")
	m.apply_visible({lift = 0.4})
	_run(m, 2.0)
	_ok(m.group_value(&"lift") == 1.0, "lift covers shut with the engines running")
	m.apply_visible({lift = 0.0})
	_run(m, 5.0)
	_ok(m.group_value(&"lift") == 0.0, "lift covers stay open")
	m.lift_armed = true
	_run(m, 2.0)
	_ok(m.group_value(&"lift") == 1.0, "lift covers shut with the engines armed")


func _engines(m: ShipModel) -> void:
	var heard := {}
	m.engine_level_changed.connect(func(kind: StringName, level: float) -> void: heard[kind] = level)
	for e: Dictionary in _json.engines:
		var p := m.find_child(e.name, false, false) as EnginePoint
		if _ok(p != null and p in m.engine_points(e.kind), "%s has no engine point" % e.name):
			_ok((-p.basis.z).dot(_v(e.fires)) > 0.999 and p.position.is_equal_approx(_v(e.pos)), "%s points the wrong way" % e.name)
			m.set_engine_level(e.kind, 0.7)
			_ok(heard.get(StringName(e.kind)) == 0.7 and m.engine_level(e.kind) == 0.7, "%s level is not told" % e.kind)


func _lamps(m: ShipModel) -> void:
	for n: Node3D in m.find_children("lamps_alarm", "Node3D", true, false):
		_ok(not n.visible, "alarm strips glow on a quiet ship")
		m.set_lights(&"alarm", true)
		_ok(n.visible, "alarm strips stay dark in an alarm")
		m.set_lights(&"alarm", false)
	for mi: MeshInstance3D in m.find_children("*", "MeshInstance3D", true, false):
		for s in mi.mesh.get_surface_count():
			var mat := mi.mesh.surface_get_material(s) as BaseMaterial3D
			if mat and mat.resource_name in ShipFiles.BELLY:
				_ok(mat.normal_scale < 0.2, "the belly's relief is strong enough to shine in stripes")
	# a ship without power is red inside, not black
	m.set_lights(&"alarm", true)
	for r in m.data.rooms:
		_ok(m._lamps.any(func(l: Light3D) -> bool:
			return l.visible and l.light_color.r > 2.0 * l.light_color.g and AABB(r.min, r.max - r.min).grow(0.3).has_point(l.position)), "no red lamp in the %s" % r.name)
	for f in m._lamp_faces:
		_ok(f.get_shader_parameter(&"dead") == 1.0, "a lamp far from any light stays lit in a dead ship")
	m.set_lights(&"alarm", false)
	for l: Dictionary in _json.lamps:
		var n := m.find_child(l.name, false, false) as Light3D
		if _ok(n != null, "%s has no lamp" % l.name):
			_ok(n.distance_fade_enabled, "%s never fades" % l.name)
			for on: bool in [true, false]:
				m.set_lights(l.group, on)
				_ok(n.visible == on, "%s does not switch" % l.name)


## Only rooms in sight are lit, everything a person sees is, and few lamps reach any one spot.
func _sight(m: ShipModel) -> void:
	m.set_aboard(true)
	var rooms := m.data.rooms
	var spots := 0
	var reached := 0
	for r in rooms:
		for i in 27:
			var at: Vector3 = r.min + (r.max - r.min) * (Vector3(i % 3, i / 3 % 3, i / 9) * 0.45 + Vector3.ONE * 0.05)
			m.see_rooms_from(at)
			spots += 1
			for l: Dictionary in _json.lamps:
				var n := m.find_child(l.name, false, false) as Light3D
				if n.light_cull_mask != ShipModel.INSIDE_LAYER or l.group == "alarm":
					continue
				if m.data.room_at(n.position) == r.name:
					_ok(n.visible, "%s is dark with someone in the %s" % [l.name, r.name])
				reached += int(n.visible and n.position.distance_to(at) < l.range)
	var mean := float(reached) / maxi(spots, 1)
	_ok(mean < 8.0, "%.1f lamps reach the usual spot, which is slow: shorten them" % mean)
	for d in m.data.doors:
		var from: Dictionary = m.data.room(d.joins[0])
		var to: Dictionary = m.data.room(d.joins[1])
		if from.is_empty() or to.is_empty():
			continue
		m.set_group(d.group, 0.05)
		m.see_rooms_from((from.min + from.max) / 2)
		for l: Dictionary in _json.lamps:
			var n := m.find_child(l.name, false, false) as Light3D
			if l.group != "alarm" and m.data.room_at(n.position) == to.name:
				_ok(n.visible, "%s is dark through the open %s" % [l.name, d.name])
		m.set_group(d.group, 0.0)
	m.see_rooms_from(Vector3(0, 500, 0))
	for l: Dictionary in _json.lamps:
		_ok((m.find_child(l.name, false, false) as Light3D).visible == (m._lights_on[StringName(l.group)]), "%s is wrong seen from outside" % l.name)


## A line can slip between two long triangles that share an edge, so lines a hair to either side of it must show the room too.
func _surely(room: int, patch_room: Array, whole: TriangleMesh, faces: PackedVector3Array, ends: Array, thin: Array, at: Vector3, way: Vector3) -> bool:
	var again := 0
	for j in 8:
		var near := _first(whole, faces, ends, thin, at + Vector3(randf() - 0.5, randf() - 0.5, randf() - 0.5) * 0.006, way)
		again += int(near.patch >= 0 and patch_room[near.patch] == room)
	return again >= 5


## Rooms out of sight are not drawn. Looks round from a grid of standing and crouching points, doors shut, open and mixed,
## and follows each line of sight through the whole model: whatever it meets first must be drawn.
const MOST_TRIS := 320000
const MOST_TRIS_OPEN := 370000                   # with doors open, looking the length of the ship or both ways through the lobby
const MOST_SURFACES := 200
const MOST_LOOKS := 6000                         # points, further apart on the largest ships, which would take half an hour
const TALL := 0.767                              # tangent of half the height of the view

func _hidden_rooms(m: ShipModel) -> void:
	if m._room_parts.is_empty():
		_ok(m.find_children("room_*", "", true, false).is_empty(), "comes apart by rooms, but nothing says so")
		return
	seed(7)                                            # the same lines and views each time
	m.set_aboard(true)
	var room_of := {}
	for r in m._room_parts.size():
		for g: MeshInstance3D in m._room_parts[r]:
			_ok(not room_of.has(g), "%s is in two rooms" % g.name)
			room_of[g] = r
	var around := Vector2i.ZERO                        # most drawn from one point, looking every way at once
	var around_at := ""
	var view := {}                                     # and in one view, by how the doors stand
	var view_at := {}
	_loads.clear()
	var one := PackedByteArray()
	one.resize(m._room_parts.size())
	one[0] = 1
	m._draw_rooms(one)
	for g: MeshInstance3D in room_of:
		var shade := g.get_node_or_null(^"Shade") as MeshInstance3D
		var shown := g.layers != 0 and g.cast_shadow != GeometryInstance3D.SHADOW_CASTING_SETTING_SHADOWS_ONLY
		_ok(shown == (room_of[g] == 0), "%s is drawn %s its room" % [g.name, "without" if shown else "not even with"])
		_ok(shade.is_visible_in_tree() and shade.layers == ShipModel.INSIDE_LAYER if shade else g.cast_shadow != GeometryInstance3D.SHADOW_CASTING_SETTING_OFF, "%s lost its shadow" % g.name)
	m._draw_rooms(PackedByteArray())
	for g: MeshInstance3D in m._rooms.find_children("*", "MeshInstance3D", true, false):
		if g.name == &"Shade":
			continue                                   # only lamps see it
		var load_ := Vector2i(0, g.mesh.get_surface_count())
		for s in load_.y:
			load_.x += (g.mesh as ArrayMesh).surface_get_array_index_len(s) / 3
		_loads[g] = [_in_ship(m, g) * g.get_aabb(), load_]
	var looks := 0
	var hidden := 0
	var floors := 0.0
	for r in m.data.rooms:
		floors += (r.max.x - r.min.x) * (r.max.z - r.min.z)
	var apart := maxf(0.6, sqrt(floors * 6 / MOST_LOOKS))   # metres; two heights, and three ways the doors stand
	for doors: String in _sights:
		seed(7)                                        # and the same whether the others are looked at or not
		view[doors] = Vector2i.ZERO
		for i in m.data.doors.size():
			var d := m.data.doors[i]
			var inner: bool = "outside" not in d.joins
			m.set_group(d.group, 1.0 if doors == "open" else 0.02 + 0.5 * (i % 3) if doors == "mixed" and inner and i % 2 else 0.0)
		var faces := PackedVector3Array()
		var ends := PackedInt32Array()                 # first corner after each patch of one part
		var patch_room: Array[int] = []
		var thin: Array[bool] = []                     # seen from both sides
		for g: MeshInstance3D in m.find_children("*", "MeshInstance3D", true, false):
			if not g.visible:
				continue
			var top: Node = g
			while top.get_parent() != m:
				top = top.get_parent()
			if top.name not in [&"Inside", &"Outside0"]:
				continue
			var at := _in_ship(m, g)
			for s in g.mesh.get_surface_count():
				var mat := g.mesh.surface_get_material(s)
				if mat.resource_name in ShipFiles.GLASS or mat.resource_name.begins_with("print_"):
					continue
				var a := g.mesh.surface_get_arrays(s)
				var v: PackedVector3Array = at * (a[Mesh.ARRAY_VERTEX] as PackedVector3Array)
				var from := faces.size()
				faces.resize(from + a[Mesh.ARRAY_INDEX].size())
				for k: int in a[Mesh.ARRAY_INDEX]:
					faces[from] = v[k]
					from += 1
				ends.append(faces.size())
				patch_room.append(room_of.get(g, -1))
				thin.append(mat is BaseMaterial3D and mat.cull_mode == BaseMaterial3D.CULL_DISABLED)
		for f in range(0, faces.size(), 3):              # where a front lies on a back, the front is met first
			var lift := (faces[f + 2] - faces[f]).cross(faces[f + 1] - faces[f]).normalized() * 0.0001
			for k in 3:
				faces[f + k] += lift
		var whole := TriangleMesh.new()
		whole.create_from_faces(faces)
		for r in m.data.rooms:
			var holes: Array = m._plan._holes[m.data.rooms.find(r)]
			var n := Vector3i(((r.max - r.min) / apart).ceil())
			for i in n.x * n.z * 2:
				var at := Vector3(r.min.x + (i % n.x + 0.5) * (r.max.x - r.min.x) / n.x, r.min.y + (1.65 if i % 2 else 0.6),
						r.min.z + (i / n.x % n.z + 0.5) * (r.max.z - r.min.z) / n.z)
				m.draw_rooms_from(at)
				var drawn := m._drawn
				var backs := 0
				var bad := []
				var seen := {}                          # room: the directions that show it, and where
				for k in 160:
					var way := Vector3(randfn(0, 1), randfn(0, 1), randfn(0, 1)).normalized()
					if k % 2 and not holes.is_empty():      # half of them through the ways out
						var hole: ShipRooms.Hole = holes.pick_random()
						var c := hole.open if hole.shut.is_empty() or k % 4 == 1 else hole.shut
						way = (c[0] + (c[1] - c[0]) * randf() + (c[3] - c[0]) * randf() - at).normalized()
					var met := _first(whole, faces, ends, thin, at, way)
					backs += int(met.back)
					if met.patch < 0 or patch_room[met.patch] < 0:
						continue
					seen.get_or_add(patch_room[met.patch], []).append([way, met.at])
					if drawn[patch_room[met.patch]] == 0:
						if _surely(patch_room[met.patch], patch_room, whole, faces, ends, thin, at, way):
							bad.append([m.data.rooms[patch_room[met.patch]].name, met.at])
				if backs > 24:                          # inside a cupboard or behind the lining, where nobody's eyes are
					continue
				looks += 1
				hidden += drawn.count(0)
				_ok(bad.is_empty(), "with doors %s, from %s in the %s the %s is missing" % [doors, at, r.name, bad[0] if bad else ""])
				var here := _drawn_in(m, room_of, drawn, [])
				var name_: String = "%s, doors %s" % [r.name, doors]
				if here.x > around.x:
					around = here
					around_at = name_
				var wide := 1.0 + 2 * ShipModel.VIEW_EDGE
				for turn in 24:                           # eight ways round, each looking down, level and up
					var eye := Transform3D(Basis.from_euler(Vector3(0.6 * (turn / 8 - 1), TAU * (turn % 8) / 8, 0)), at)
					var corners: Array = [[-1, 1], [1, 1], [1, -1], [-1, -1]].map(func(c: Array) -> Vector3:
						return eye * Vector3(c[0] * TALL * wide * 16 / 9, c[1] * TALL * wide, -1))
					m.draw_rooms_from(at, PackedVector3Array(corners))
					for room: int in seen:
						if m._drawn[room] == 1 or drawn[room] == 0:
							continue                      # only rooms left out of this view can be missing from it
						for s: Array in seen[room]:
							var ahead: Vector3 = s[0] * eye.basis
							if ahead.z < 0.0 and absf(ahead.y / ahead.z) < TALL and absf(ahead.x / ahead.z) < TALL * 16 / 9:
								_ok(not _surely(room, patch_room, whole, faces, ends, thin, at, s[0]), "with doors %s, from %s in the %s the %s is missing at the edge of the view, at %s" % [doors, at, r.name, m.data.rooms[room].name, s[1]])
					here = _drawn_in(m, room_of, m._drawn, _edges(eye))
					if here.x > view[doors].x:
						view_at[doors] = "%s %s" % [r.name, at.snappedf(0.1)]
					view[doors] = view[doors].max(here)
	print("  %s: %d points, %.1f of %d rooms hidden on average; most in the rooms in sight %d triangles, %d surfaces (%s)" % [
			_ship, looks, float(hidden) / maxi(looks, 1), m.data.rooms.size(), around.x, around.y, around_at])
	for doors: String in view:
		var most: Vector2i = view[doors]
		print("    in one view, doors %s: %d triangles (%s), %d surfaces" % [doors, most.x, view_at.get(doors, ""), most.y])
		var limit: int = MOST_TRIS if doors == "shut" else MOST_TRIS_OPEN
		_ok(most.x <= limit, "%d triangles in one view (%s, doors %s), at most %d" % [most.x, view_at.get(doors, ""), doors, limit])
		_ok(most.y <= MOST_SURFACES, "%d surfaces in one view with doors %s, at most %d" % [most.y, doors, MOST_SURFACES])
	_ok(looks > 20, "nowhere to look from")


## The first face a line meets that is drawn from that side. patch: its place in `ends`, or -1. back: met the back of a face first.
func _first(whole: TriangleMesh, faces: PackedVector3Array, ends: PackedInt32Array, thin: Array[bool], from: Vector3, way: Vector3) -> Dictionary:
	var back := false
	for hop in 12:
		var hit := whole.intersect_ray(from, way)
		if hit.is_empty():
			break
		var f: int = hit.face_index * 3
		var p := ends.bsearch(f, false)
		if thin[p] or (faces[f + 2] - faces[f]).cross(faces[f + 1] - faces[f]).dot(way) < 0.0:
			return {patch = p, back = back, at = hit.position}
		back = back or hop == 0
		from = hit.position + way * 0.00005
	return {patch = -1, back = back, at = from}


## Planes of the usual view, 75 degrees tall on a wide screen, facing out.
func _edges(eye: Transform3D) -> Array:
	return [Vector3(0, 1, TALL), Vector3(0, -1, TALL), Vector3(1, 0, TALL * 16 / 9), Vector3(-1, 0, TALL * 16 / 9)].map(func(n: Vector3) -> Plane:
		return Plane(eye.basis * n.normalized(), eye.origin))


## Triangles and surfaces of the inside that are drawn, leaving out parts wholly beyond one of the planes.
func _drawn_in(m: ShipModel, room_of: Dictionary, drawn: PackedByteArray, planes: Array) -> Vector2i:
	var out := Vector2i.ZERO
	for g: MeshInstance3D in _loads:
		if room_of.has(g) and drawn[room_of[g]] == 0:
			continue
		var box: AABB = _loads[g][0]
		var inside := true
		for p: Plane in planes:
			if p.distance_to(box.get_support(-p.normal)) >= 0.0:
				inside = false
				break
		if inside:
			out += _loads[g][1]
	return out


## Rooms have a soft light of their own, which would keep them bright in a ship without power.
func _soft_light(m: ShipModel, dark: bool) -> void:
	for p: ReflectionProbe in m.find_children("Probe_*", "ReflectionProbe", true, false):
		_ok((p.ambient_color_energy < 0.25 * float(p.get_meta(&"soft"))) == dark, "%s has soft light %.2f with its lamps %s" % [p.name, p.ambient_color_energy, "out" if dark else "on"])


## Lamps go out one after another from the tail, and all come back.
func _dimmed(m: ShipModel) -> void:
	for g in m.light_groups():
		m.set_lights(g, true)
	var order: Array = _json.lamps.map(func(l: Dictionary) -> Light3D: return m.find_child(l.name, false, false))
	order.sort_custom(func(a: Light3D, b: Light3D) -> bool: return a.position.z > b.position.z)
	var full: Array = order.map(func(l: Light3D) -> float: return l.light_energy)
	var was := order.size()
	for i in 41:
		m.apply_visible({dimmed = i / 40.0}, 0.0)
		var lit := 0
		for k in order.size():
			lit += int(order[k].visible)
			if k > 0 and order[k - 1].visible:
				_ok(order[k].visible, "%s goes out before %s behind it" % [order[k].name, order[k - 1].name])
		_ok(lit <= was, "lamps come back as the Wick takes them")
		_ok(i > 0 or lit == order.size(), "lamps are out with nothing taking them")
		was = lit
	_ok(was == 0, "%d lamps still lit at the end" % was)
	_soft_light(m, true)
	m.apply_visible({dimmed = 0.0}, 0.0)
	_soft_light(m, false)
	m.set_lights(&"cabin", false)
	_soft_light(m, true)
	m.set_lights(&"cabin", true)
	_soft_light(m, false)
	for k in order.size():
		_ok(order[k].visible and is_equal_approx(order[k].light_energy, full[k]), "%s does not come back" % order[k].name)


func _screens(m: ShipModel) -> void:
	for s: Dictionary in _json.screens:
		var mat := m.screen_material(s.name)
		if not _ok(mat != null, "%s has no screen" % s.name):
			continue
		var used := false
		for n in _nodes(m, s.part):
			if n is MeshInstance3D:
				for i in n.mesh.get_surface_count():
					used = used or n.get_surface_override_material(i) == mat
		_ok(used, "%s: part %s has no 'screen' surface" % [s.name, s.part])
		var pic := GradientTexture2D.new()
		m.set_screen_texture(s.name, pic)
		_ok(mat.albedo_texture == pic, "%s does not take a picture" % s.name)


## At any distance something is drawn, and never more than two levels.
func _draw_ranges(m: ShipModel) -> void:
	for aboard: bool in [false, true]:
		m.set_aboard(aboard)
		var places: Array[float] = [0.0, 9000.0]
		for g: GeometryInstance3D in m.find_children("*", "GeometryInstance3D", true, false):
			for edge: float in [g.visibility_range_begin, g.visibility_range_end]:
				if edge > 0.0 and edge * 0.99 not in places:
					places.append_array([edge * 0.99, edge * 1.01])
		for metres in places:
			var drawn := 0
			for i in ShipFiles.load_ship(_ship).outside.size():
				var n := m.find_child("Outside%d" % i, false, false) as Node3D
				var g: GeometryInstance3D = n.find_children("*", "GeometryInstance3D", true, false)[0]
				if n.visible and g.layers != 0 and metres >= g.visibility_range_begin and (g.visibility_range_end == 0.0 or metres < g.visibility_range_end):
					drawn += 1
			_ok(drawn >= 1 and drawn <= 2 and (not aboard or drawn == 1), "%d levels drawn at %d m" % [drawn, metres])


## Folded wheels are not drawn where doors shut them in, and are back as soon as the doors open.
func _folded(m: ShipModel) -> void:
	var was := m.group_value("gear")
	var legs := m._parts.filter(func(p: ShipModel.Part) -> bool: return p.behind != null)
	if _ship == "tern":
		_ok(legs.size() == 6, "the Tern folds in three legs and their braces")
	for up: float in [0.0, 0.05, 1.0, 0.0]:
		m.set_group("gear", up)
		_ok(legs.all(func(p: ShipModel.Part) -> bool: return p.nodes.all(func(n: Node3D) -> bool: return n.visible == (up > 0.0))), "legs show wrongly at %.2f" % up)
	m.set_group("gear", was)


## Far off, one level casts the shadow, and it is the plainest. Aboard each level casts its own, and so it does at Ultra for the Sun.
func _far_shadows(m: ShipModel) -> void:
	var casts := func(level: int) -> bool:
		return m._levels[level].find_children("*", "GeometryInstance3D", true, false).any(func(g: GeometryInstance3D) -> bool:
			return not g in m._shades and g.cast_shadow != GeometryInstance3D.SHADOW_CASTING_SETTING_OFF)
	var shades := func() -> bool: return not m._shades.is_empty() and m._shades.all(func(s: MeshInstance3D) -> bool: return s.visible)
	var near_shades := func() -> bool: return m._shades.slice(0, m._near_shades).all(func(s: MeshInstance3D) -> bool: return s.visible)
	m.set_quality(2, 2, 2)
	m.set_aboard(false)
	_ok(shades.call() and casts.call(0) and not casts.call(1), "far off the plain outside casts the shadow")
	m.set_quality(3, 2, 2)
	_ok(not shades.call() and casts.call(1), "at Ultra each outside casts its own shadow")
	_ok(near_shades.call(), "at Ultra a place's lamps still have the plain one")
	m.set_quality(2, 2, 2)
	m.set_aboard(true)
	_ok(not shades.call() and not casts.call(1) and near_shades.call(), "aboard a place's lamps take the plain shadow, and there is no other")
	m.set_aboard(false)
	var near := m._levels[0].find_children("*", "GeometryInstance3D", true, false)
	_ok(near.all(func(g: GeometryInstance3D) -> bool: return g.layers & (ShipModel.DETAIL_LAYER | ShipModel.OUTSIDE_LAYER) == ShipModel.DETAIL_LAYER), "a place's lamps take the plain shadow near by")
	m.set_quality(3, 2, 2)
	for level: Node3D in m._levels:
		var parts := level.find_children("*", "GeometryInstance3D", true, false).filter(func(g: GeometryInstance3D) -> bool: return not g in m._shades)
		_ok(parts.all(func(g: GeometryInstance3D) -> bool: return g.layers & ShipModel.OUTSIDE_LAYER == 0), "and at Ultra no lamp draws the exact ones, near or far")
	m.set_quality(2, 2, 2)
	m.set_aboard(false)


## Small fittings of a room behind a shut door are not drawn, and shadows are not switched off and on in between.
func _out_of_sight(m: ShipModel) -> void:
	m.set_quality(2, 2, 2)
	m.set_aboard(true)
	for r: Dictionary in _json.rooms:
		m.see_rooms_from(m.data.room(r.name).min.lerp(m.data.room(r.name).max, 0.5))
		for k in m.data.rooms.size():
			var part := m.find_child("small_" + String(m.data.rooms[k].name), true, false) as Node3D
			if part and m._room_parts.is_empty():     # _rooms_drawn looks at the rest
				_ok(part.visible == (m._in_sight[k] == 1), "%s seen from %s" % [part.name, r.name])
	var before := m._lamps.map(func(l: Light3D) -> bool: return l.shadow_enabled)
	m.set_lamp_shadows(1, 1)
	_ok(m._lamps.map(func(l: Light3D) -> bool: return l.shadow_enabled) == before, "asking again changes no shadows")
	for i in m._lamps.size():
		_ok(m.data.lamps[i].group != ShipModel.BLINKING or not m._lamps[i].shadow_enabled, "%s draws its shadow with each blink" % m._lamps[i].name)
	for l in m._lamps:
		_ok(l.shadow_caster_mask & ShipModel.INSIDE_LAYER == l.light_cull_mask & ShipModel.INSIDE_LAYER, "%s draws shadows of what it lights" % l.name)
	m.set_aboard(false)
	for n: Node3D in m.find_children("small_*", "GeometryInstance3D", true, false):
		_ok(n.visible, "%s is back for someone outside" % n.name)


## The Meridian's bridge and the Patience's lift shaft were dark: their lamps were taken for lamps on the hull.
func _lamps_light_rooms(m: ShipModel) -> void:
	for i in m.data.lamps.size():
		var d := m.data.lamps[i]
		if d.group == "cabin" and not String(d.name).ends_with("_button"):
			_ok(m._lamps[i].light_cull_mask == ShipModel.INSIDE_LAYER, "%s does not light the rooms" % d.name)
		if d.name == "light_cockpit" and m._lamp_room[i] >= 0:
			_ok(String(m.data.rooms[m._lamp_room[i]].name) == "cockpit", "light_cockpit belongs to another room")
		elif d.name == "light_cockpit":
			_ok(false, "light_cockpit belongs to no room")


## Plain panels in the rooms show wear, and no glass, lamp, screen or print does.
func _worn_rooms(m: ShipModel) -> void:
	# The cockpits of the black ships were black.
	for dark: String in ShipModel.SOFTER:
		_ok(DirAccess.dir_exists_absolute("res://assets/ships/" + dark), "there is no ship called " + dark)
	if m._all_rooms:
		_ok(m._all_rooms.ambient_color_energy >= ShipModel.ROOM_SOFT * ShipModel.SOFTER.get(m.data.name, 1.0) - 0.001, "the rooms are darker than they should be")
	if m._rooms == null:
		return
	for over: Texture2D in [ShipFiles.GRAIN, load(PlaceMaterials.DIR + "tex/wear_a.png")]:
		var covers := over.get_image()
		if covers.is_compressed():
			covers.decompress()
		_ok(absf(covers.get_pixel(9, 9).a - (1.0 - 1.0 / PlaceMaterials.UNDER)) < 0.02, "the joints between panels are hidden under %s" % over.resource_path)
	var worn := 0
	for g: MeshInstance3D in m._rooms.find_children("*", "MeshInstance3D", true, false):
		for i in g.mesh.get_surface_count():
			var k := g.mesh.surface_get_material(i) as BaseMaterial3D
			if k and k.detail_albedo and k.detail_albedo.resource_path.ends_with("wear_a.png"):
				worn += 1
				_ok(not k.emission_enabled and k.transparency == BaseMaterial3D.TRANSPARENCY_DISABLED, "%s shows wear" % k.resource_name)
	_ok((worn > 0) == (m.data.name not in ShipFiles.SPOTLESS), "the rooms are %s" % ("dirty" if worn else "all flat colours"))


## A landed ship darkens the ground under her. In flight, with the gear up, there is no patch.
func _on_the_ground(m: ShipModel) -> void:
	if not m._movers.has(&"gear"):
		return
	var d := m._ground_shade
	_ok(d != null, "no ground_shade.png or no row in ground_shades.json: run art/ships/ground_shade.py")
	if d == null:
		return
	var box: AABB = m.data.box
	_ok(d.size.x > box.size.x and d.size.z > box.size.z, "the dark patch is smaller than the ship")
	m.apply_visible({"gear": 1.0}, 0.0)
	_ok(d.visible and d.modulate.a > 0.5, "a landed ship leaves the ground under her bright")
	m.apply_visible({"gear": 0.0}, 0.0)
	_ok(not d.visible, "the dark patch flies along with the gear up")


## Half a millimetre of a doorway round a corner let everything beyond it be drawn.
func _slivers() -> void:
	var near := PackedVector3Array([Vector3(-0.5, 0, -1), Vector3(0.5, 0, -1), Vector3(0.5, 2, -1), Vector3(-0.5, 2, -1)])
	for wide: float in [0.0005, 0.3]:             # of the far doorway, in sight past the edge of the near one
		var x := 1.0 - wide
		var far := PackedVector3Array([Vector3(x, 0, -2), Vector3(x + 1.0, 0, -2), Vector3(x + 1.0, 2, -2), Vector3(x, 2, -2)])
		_ok(ShipRooms._through(Vector3(0, 1, 0), near, far).is_empty() == (wide < 0.01), "a doorway %s m wide past a corner" % wide)


## Reflections see the rooms with their lamps, from a place where nothing is in the way. Under way they see plain boxes,
## because Godot takes them again whenever the ship has moved.
func _mirrors(m: ShipModel) -> void:
	if _json.rooms.is_empty():
		return
	m.set_quality(2, 2, 2)
	m.set_aboard(true)
	var all := m._probes + [m._all_rooms]
	var sees := func(layer: int) -> bool: return all.all(func(p: ReflectionProbe) -> bool: return p.cull_mask == layer)
	_ok(m._probes.size() == m.data.rooms.size(), "rooms without reflections of their own on High")
	for i in m._lamps.size():
		_ok(m._lamp_room[i] < 0 or m._lamps[i].layers & ShipModel.INSIDE_LAYER != 0, "the mirrors leave out lamp %d" % i)
	_ok(all.all(func(p: ReflectionProbe) -> bool: return AABB(-p.size * 0.5, p.size).has_point(p.origin_offset)), "a reflection taken from outside its room")
	for i in ShipModel.STILL + 1:
		m._look_round()
	_ok(sees.call(ShipModel.REAL_ROOMS), "a ship at rest has no real reflections")
	m.position.z -= 1.0
	m.force_update_transform()
	_ok(sees.call(ShipModel.STAND_IN_LAYER), "a flying ship draws all her rooms again for the mirrors")
	for i in ShipModel.STILL + 1:
		m._look_round()
	_ok(sees.call(ShipModel.REAL_ROOMS), "no real reflections after a flight")
	m._soften()
	for p: ReflectionProbe in m._probes:          # without it a mirror is far darker than the room it shows
		var fill := p.get_node_or_null(^"Fill") as OmniLight3D
		_ok(fill != null and is_equal_approx(fill.light_energy, p.ambient_color_energy * ShipModel.FILL), "%s has no soft light in its picture" % p.name)
		_ok(fill == null or fill.layers & 0xFFFFF == 0, "a camera can see the soft light meant for %s" % p.name)
	m.set_aboard(false)
	_ok(m._all_rooms.cull_mask == ShipModel.STAND_IN_LAYER, "a ship seen from outside draws her rooms for mirrors nobody sees")
	_ok(m.find_children("StandIn_*", "MeshInstance3D", true, false).all(func(s: MeshInstance3D) -> bool: return s.layers & 0xFFFFF == 0), "a camera can see the plain boxes")
	m.position.z += 1.0


func _quality(m: ShipModel) -> void:
	root.add_child(m)
	var camera := Camera3D.new()
	m.add_child(camera)
	camera.make_current()
	_out_of_sight(m)
	_far_shadows(m)
	_folded(m)
	_mirrors(m)
	_on_the_ground(m)
	_worn_rooms(m)
	_lamps_light_rooms(m)
	var last_small := -1.0
	var far: Array[Array] = []
	for q in 4:
		m.set_quality(q, q, q)
		for aboard: bool in [false, true]:
			_draw_ranges(m)
			m.set_aboard(aboard)
			var cabin := 0
			var panels := 0
			for l: Dictionary in _json.lamps:
				var n := m.find_child(l.name, false, false) as Light3D
				var panel := n.get_node_or_null(^"Panel") as AreaLight3D
				_ok(panel == null or (aboard and q == 3), "%s is a panel at level %d" % [l.name, q])
				if panel:
					panels += 1
					_ok(not n.shadow_enabled and n.light_specular == 0.0, "%s is a point and a panel at once" % l.name)
					_ok(n.light_energy == 0.0 or panel.light_energy > n.light_energy, "%s's panel does not follow its lamp" % l.name)
				else:
					_ok(n.light_specular == 0.5, "%s shines in nothing" % l.name)
				if n.light_cull_mask == ShipModel.INSIDE_LAYER and (n.shadow_enabled or (panel and panel.shadow_enabled)):
					cabin += 1
					_ok(n.visible, "a dark lamp casts shadows")
			_ok(cabin == 0 or (aboard and q >= 2), "%d cabin lamps cast shadows at level %d" % [cabin, q])
			if q >= 2 and aboard and not _json.rooms.is_empty():
				_ok(cabin > 0, "no cabin shadows at the top level")
				_ok(q < 3 or panels > 0, "no long lamps at the top level")
			var probes := 0
			for n in m.get_children():
				probes += int(n is ReflectionProbe and not n.is_queued_for_deletion())
			_ok(probes == (_json.rooms.size() if q >= 2 and aboard else 0) + int(not _json.rooms.is_empty()), "%d reflection probes at level %d" % [probes, q])
		# small fittings reach further at each level, 0 meaning any distance
		for n: GeometryInstance3D in m.find_children("small_*", "GeometryInstance3D", true, false):
			var reach := INF if n.visibility_range_end == 0.0 else n.visibility_range_end
			_ok(reach > n.get_aabb().size.length() * 0.5, "%s vanishes while you are in the room" % n.name)
			if n.name == m.find_children("small_*", "GeometryInstance3D", true, false)[0].name:
				_ok(reach >= last_small, "%s shows from less far at level %d" % [n.name, q])
				last_small = reach
		# seeing a ship first is an advantage, so nothing about the far models or outside lamps may change
		m.set_aboard(false)
		var now: Array = []
		for i in range(1, ShipFiles.load_ship(_ship).outside.size()):
			var g: GeometryInstance3D = m.find_child("Outside%d" % i, false, false).find_children("*", "GeometryInstance3D", true, false)[0]
			now.append(g.visibility_range_end)
		for l: Dictionary in _json.lamps:
			now.append((m.find_child(l.name, false, false) as Light3D).distance_fade_begin)
		far.append(now)
		_ok(far[0] == now, "the ship is seen from another distance at level %d" % q)


func _own_hull(m: ShipModel) -> void:
	var skip := ShipModel.OWN_HULL_LAYER | ShipModel.INSIDE_LAYER
	var before := {}
	var outside: Array[Node] = []
	for i in ShipFiles.load_ship(_ship).outside.size():
		outside.append_array(m.find_child("Outside%d" % i, false, false).find_children("*", "GeometryInstance3D", true, false))
	for g: GeometryInstance3D in outside:
		before[g] = g.layers
		_ok(g.layers & (ShipModel.OUTSIDE_LAYER | ShipModel.DETAIL_LAYER | ShipModel.SHADE_LAYER) != 0, "%s is not with the rest of the world" % g.name)
	m.set_aboard(true)
	for g: GeometryInstance3D in m.find_children("*", "GeometryInstance3D", true, false):
		_ok(g.layers & 0xFFFFF & ~skip == 0 or g in m._shades, "%s shows in a camera that leaves out its own ship" % g.name)
	_ok(m._near_shades > 0 and m._shades.slice(0, m._near_shades).all(func(s: GeometryInstance3D) -> bool: return s.is_visible_in_tree() and s.layers == ShipModel.SHADE_LAYER), "a hangar's lamps have no plain hull to draw the shadow of while you are aboard")
	for g: GeometryInstance3D in outside:
		if not m._levels[0].is_ancestor_of(g):  # the plainer outsides only hold the plain shadows now
			_ok(g.layers == 0 or not g.is_visible_in_tree() or g in m._shades, "%s is drawn twice aboard" % g.name)
			continue
		_ok(g.layers & ShipModel.INSIDE_LAYER == before[g] & ShipModel.INSIDE_LAYER, "%s lost its indoor side" % g.name)
		for l: Dictionary in _json.lamps:
			var n := m.find_child(l.name, false, false) as Light3D
			if n.light_cull_mask != ShipModel.INSIDE_LAYER:
				_ok(n.light_cull_mask & g.layers != 0 or g in m._shades, "%s misses %s while aboard" % [n.name, g.name])
	m.set_aboard(false)
	for g: GeometryInstance3D in outside:
		_ok(g.layers == before[g], "%s does not go back" % g.name)


## Panels, covers and hatches have a back: once open they are seen from behind. The Mastiff's were only rods in the air.
func _backs(m: ShipModel) -> void:
	for root in m._levels:
		for mi: MeshInstance3D in root.find_children("*", "MeshInstance3D", true, false):
			for i in mi.mesh.get_surface_count():
				var of := mi.mesh.surface_get_material(i) as BaseMaterial3D
				if of and mi.name != &"Shade" and of.resource_name not in ShipFiles.GLASS and not PrintPaper.is_print(of.resource_name):
					_ok(of.cull_mode == BaseMaterial3D.CULL_DISABLED, "%s/%s is not there from behind" % [mi.name, of.resource_name])


func _print(m: ShipModel) -> void:
	for mi: MeshInstance3D in m.find_children("*", "MeshInstance3D", true, false):
		for i in mi.mesh.get_surface_count():
			var mat := mi.mesh.surface_get_material(i) as BaseMaterial3D
			if mat and mat.resource_name.begins_with("print_"):
				_ok(mat == PrintPaper.material(mat.resource_name), "paper on %s has its own material" % mi.name)
				_ok(mat.albedo_texture != null, "paper on %s is blank" % mi.name)
				if mat.resource_name != PrintPaper.SHADOW:
					_ok(mat.albedo_texture is CompressedTexture2D and (mat.albedo_texture as Texture2D).get_image().has_mipmaps(), "%s has no mipmaps" % mat.resource_name)
					_ok(mat.albedo_texture.get_image().is_compressed(), "%s fills the graphics card: import it as VRAM Compressed" % mat.resource_name)


## The same sum as throat.gdshader: the inside of every main engine glows, and nothing beside or far behind it does.
func _nozzles(m: ShipModel) -> void:
	var deep: Dictionary[int, bool] = {}
	for mi: MeshInstance3D in m.find_children("*", "MeshInstance3D", true, false):
		for i in mi.mesh.get_surface_count():
			var mat := mi.get_surface_override_material(i) as ShaderMaterial
			if mat == null or not mat in m._throats:
				continue
			var mouths: PackedVector4Array = mat.get_shader_parameter(&"mouths")
			var fires: PackedVector4Array = mat.get_shader_parameter(&"fires")
			for e in mouths.size():
				if m.data.engines[e].kind != "main":
					continue
				_ok(fires[e].w < 1.2, "the wall beside %s glows" % m.data.engines[e].name)
				for v: Vector3 in mi.mesh.surface_get_arrays(i)[Mesh.ARRAY_VERTEX]:
					var from := (Vector3(mouths[e].x, mouths[e].y, mouths[e].z) - v) / mouths[e].w
					var way := Vector3(fires[e].x, fires[e].y, fires[e].z)
					var up := from.dot(way)
					if up > 1.28 and up < 3.8 and (from - way * up).length() < fires[e].w * (1.0 - 0.13 * minf(up, 2.0)):
						deep[e] = true
						break
	for e in mini(m.data.engines.size(), ShipModel.MAX_ENGINES):
		_ok(m.data.engines[e].kind != "main" or deep.has(e), "%s does not glow" % m.data.engines[e].name)


func _heat(m: ShipModel) -> void:
	for mi: MeshInstance3D in m.find_children("*", "MeshInstance3D", true, false):
		if mi in m._shades:  # never seen, only its shadow
			continue
		for i in mi.mesh.get_surface_count():
			var raw := mi.mesh.surface_get_material(i) as BaseMaterial3D
			if raw and (raw.resource_name.begins_with("tile") or (raw.resource_name == "paint" and raw.emission_texture)):
				var mat := mi.get_surface_override_material(i) as BaseMaterial3D
				if not _ok(mat != null, "tiles on %s cannot glow" % mi.name):
					continue
				# multiplying by a map that is not there gives black
				_ok((mat.emission_texture != null) == (mat.emission_operator == BaseMaterial3D.EMISSION_OP_MULTIPLY), "tiles on %s mix their glow wrongly" % mi.name)
				m.apply_visible({skin_temp = 650.0}, 0.0)
				_ok(mat.emission_energy_multiplier == 0.0, "tiles glow when cool")
				m.apply_visible({skin_temp = 1100.0}, 0.0)
				var dull := mat.emission_energy_multiplier
				m.apply_visible({skin_temp = 1500.0}, 0.0)
				_ok(dull > 0.0 and mat.emission_energy_multiplier > dull, "tiles do not glow when hot")


func _rooms(m: ShipModel) -> void:
	for r: Dictionary in _json.rooms:
		_ok(m.data.room_at((_v(r.min) + _v(r.max)) / 2) == r.name, "the middle of %s is not in it" % r.name)
	_ok(m.data.room_at(Vector3(0, 1000, 0)) == "", "far away is in a room")


func _no_leaks(_m: ShipModel) -> void:
	var objects := Performance.get_monitor(Performance.OBJECT_COUNT)
	var orphans := Performance.get_monitor(Performance.OBJECT_ORPHAN_NODE_COUNT)
	for i in 5:
		var m := ShipModel.create(_ship)
		root.add_child(m)
		m.set_lights(&"nav", true)
		for g in _groups():
			m.move_group(g, 1.0, 1.0)
		_run(m, 0.3)
		m.free()
	_ok(Performance.get_monitor(Performance.OBJECT_ORPHAN_NODE_COUNT) <= orphans, "nodes left behind")
	_ok(Performance.get_monitor(Performance.OBJECT_COUNT) <= objects, "%d objects left behind" % (Performance.get_monitor(Performance.OBJECT_COUNT) - objects))
