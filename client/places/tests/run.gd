extends SceneTree
## Checks the rounds people walk in every place: godot --headless --path client -s res://places/tests/run.gd
## No jumps, no sudden turns, and a speed that matches how they move, or feet would slide.

const DT := 1.0 / 30.0
var failed := 0


func _initialize() -> void:
	var people := 0
	for file in DirAccess.get_files_at(Place.DIR):
		if not file.ends_with(".json"):
			continue
		var data: Variant = JSON.parse_string(FileAccess.get_file_as_string(Place.DIR + file))
		if data is Dictionary:
			for r: Dictionary in data.get("residents", []):
				people += 1
				_round(file, r)
	check(people > 0, "found people")
	await process_frame
	_ring()
	_shades()
	_glows()
	_floods()
	_drifting()
	print("FAILED: %d" % failed if failed else "all passed, %d people" % people)
	quit(1 if failed else 0)


## Only hangars that can be seen are drawn, and those always are.
func _ring() -> void:
	var ring := CorrinRing.new()
	root.add_child(ring)
	var shown := func(eye: Vector3) -> Array:
		ring.look_from(eye)
		return ring.hangars.map(func(h: Place) -> bool: return h._inside_shown)
	for i in 4:
		var h := ring.hangars[i]
		var only := [0, 1, 2, 3].map(func(k: int) -> bool: return k == i)
		# The floor, the flat, the lift by the gallery, a high corner and the doorway.
		for at: Vector3 in [Vector3(0, 1.7, 0), Vector3(27, 1.7, 20), Vector3(26, 5, 3), Vector3(-21, 17, 32), Vector3(0, 5, -32.9)]:
			check(shown.call(h.to_global(at)) == only, "from %s in hangar %d only that hangar is drawn" % [at, i + 1])
			check(ring.rim.visible, "the wheel is still there for the windows")
		check(ring.rim.find_children("*", "GeometryInstance3D", true, false).all(func(g: Node) -> bool: return h._lamps.all(func(l: Array) -> bool: return not h._indoors(l[0].position) or l[0].shadow_caster_mask & g.layers == 0)), "the hangar's lamps leave the wheel out")
		for at: Vector3 in [Vector3(0, 5, -40), Vector3(60, 40, -300)]:
			check(shown.call(h.to_global(at))[i], "hangar %d can be seen from %s before its door" % [i + 1, at])
			check(ring.hub.visible, "the hub is drawn for someone outside")
		check(not shown.call(h.to_global(Vector3(0, 10, 200)))[i], "hangar %d is not drawn from behind it" % (i + 1))
		for way: Vector3 in [Vector3.FORWARD, Vector3.RIGHT]:
			check(h.lets_in(h.global_basis * way) and not h.lets_in(h.global_basis * -way), "sunlight gets into hangar %d by its door or the flat's window alone" % (i + 1))
		var furniture := h.find_children("*", "MultiMeshInstance3D", true, false).filter(func(n: Node) -> bool: return n.layers == Place.SHUT_LAYER)
		check(furniture.size() >= 6 and furniture.all(func(n: Node) -> bool: return h.to_local(n.global_position).x > 14.0), "the flat's furniture has its own layer")
		check(h._lamps.all(func(l: Array) -> bool: return not l[1] or l[0].shadow_caster_mask & Place.SHUT_LAYER == 0), "the hangar's lamps leave the flat's furniture out")
		check(h._lamps.all(func(l: Array) -> bool: return l[0].light_cull_mask & (ShipModel.INSIDE_LAYER | Place.OWN_HEAD_LAYER) == 0), "somebody aboard a ship does not make the hangar's lamps draw their shadows again")
		check(h.find_children("*", "MeshInstance3D", true, false).all(func(n: Node) -> bool: return n.layers != Place.SHUT_LAYER), "the flat's walls keep those lamps out")
		h.show_inside(false)
		check(h.find_children("*", "GeometryInstance3D", true, false).any(func(n: Node) -> bool: return n.is_visible_in_tree() and n.layers == Place.HULL_LAYER), "its outside stays")
		check(h.get_children().all(func(n: Node) -> bool: return not n is Light3D or not n.visible or not h._indoors(n.position)), "its lamps are out")
		h.show_inside(true)
		check(h.get_children().all(func(n: Node) -> bool: return not n is Light3D or n.visible), "its lamps come back")
	ring.free()


## Things made of several materials cast their shadow from one plain mesh of the same shape.
func _shades() -> void:
	var kit := Place.meshes("canyon")
	var made := 0
	for name: String in kit:
		var mesh: Mesh = kit[name]
		var plain := PlaceShades.of(mesh)
		if plain == null:
			continue
		made += 1
		check(plain.get_surface_count() <= 2 and plain.get_surface_count() < mesh.get_surface_count(), "%s has a plainer shadow" % name)
		for side in plain.get_surface_count():
			var points: PackedVector3Array = plain.surface_get_arrays(side)[Mesh.ARRAY_VERTEX]
			var once := {}
			for at in points:
				once[at] = true
			check(once.size() > points.size() * 0.9, "%s's shadow has each point once" % name)
		check(mesh.get_aabb().grow(0.01).encloses(plain.get_aabb()), "%s has a shadow of its own shape" % name)
		var n := MeshInstance3D.new()
		n.mesh = mesh
		n.layers = Place.HULL_LAYER
		var s := PlaceShades.use(n)
		check(s.layers == n.layers and s.cast_shadow == GeometryInstance3D.SHADOW_CASTING_SETTING_SHADOWS_ONLY and n.cast_shadow == GeometryInstance3D.SHADOW_CASTING_SETTING_OFF, "%s casts one shadow" % name)
		check(PlaceShades.use(n) == null, "%s is not given another" % name)
		n.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		n.free()
	check(made >= 20, "the canyon kit was imported with plain shadows, %d of them" % made)
	# A model without this is drawn as before, only at more cost, so nobody would notice.
	for dir: String in ["places", "ships"]:
		for file in _files("res://assets/%s/" % dir):
			if file.ends_with(".glb.import"):
				check(FileAccess.get_file_as_string(file).contains('import_script/path="res://places/shade_import.gd"'), "%s: set import_script/path as the others have it" % file)


## Godot leaves small panes out of far buildings, so a city went dark at night. Soft points of light take over before that.
func _glows() -> void:
	var lit := 0
	var spec: Dictionary = JSON.parse_string(FileAccess.get_file_as_string("res://assets/places/materials.json"))
	for file in ["canyon", "vantry_kit", "stackhouse_kit", "corrin_rim_parts", "harrow", "ostrell"]:
		var kit := Place.meshes(file)
		for name: String in kit:
			var mesh: ArrayMesh = kit[name]
			var fades: Array = mesh.get_meta(PlaceGlow.FADES, [])
			check(fades.is_empty() == not mesh.has_meta(PlaceGlow.KEY), "%s: lamps fade only where points take over" % name)
			for i in mesh.get_surface_count():
				var m := mesh.surface_get_material(i) as StandardMaterial3D
				if m == null:
					continue
				check((m.distance_fade_mode != BaseMaterial3D.DISTANCE_FADE_DISABLED) == (i in fades), "%s: %s fades if it should" % [name, m.resource_name])
				if spec.get(m.resource_name, {}).get("emit", 0.0) >= PlaceGlow.BRIGHT and i not in fades:
					var most := 0.0
					for l in PlaceGlow.lights_of(mesh.surface_get_arrays(i)):
						most = maxf(most, (l.half as Vector3)[(l.half as Vector3).max_axis_index()] * 2.0)
					check(most > PlaceGlow.LARGEST or most == 0.0, "%s: the small lamps of %s do not go out" % [name, m.resource_name])
			if fades:
				lit += 1
				var area := 0.0
				for i: int in fades:
					for l in PlaceGlow.lights_of(mesh.surface_get_arrays(i)):
						area += l.area
				var of: Mesh = mesh.get_meta(PlaceGlow.KEY)
				var more: PackedVector2Array = of.surface_get_arrays(0)[Mesh.ARRAY_TEX_UV2]
				var given := 0.0
				for i in range(0, more.size(), 4):
					given += more[i].x if more[i].y != 2.0 else 0.0
				check(absf(given - area) < 0.01 * area, "%s gives as much light from far off, %.2f of %.2f" % [name, given, area])
	check(lit >= 20, "many things have lights, %d" % lit)
	# A pane is about a pixel over the size that is left out when the points are in, whatever the screen.
	for tall: float in [504.0, 1080.0, 2160.0]:
		for fov: float in [20.0, 60.0, 90.0]:
			for off: float in [0.5, 1.0, 2.0, 4.0]:
				var far := PlaceGlow.handover(tall, fov, off)
				var pixels := PlaceGlow.LOST / far * tall / (2.0 * tan(deg_to_rad(fov) * 0.5))
				check(pixels >= maxf(off, 1.0) * 1.2, "%d high, %d degrees, %.1f off: panes are still there, %.1f pixels" % [tall, fov, off, pixels])
	var town := Place.new()
	town.place = "vantry"
	root.add_child(town)
	var points := town.find_children("*", "GeometryInstance3D", true, false).filter(func(n: GeometryInstance3D) -> bool: return n.material_override == PlaceGlow.material())
	check(points.size() > 0 and points.size() < 100, "Vantry's points of light take few draws, %d" % points.size())
	var sum := 0.0
	for n: GeometryInstance3D in points:
		var copies := n as MultiMeshInstance3D
		var mesh: Mesh = copies.multimesh.mesh if copies else (n as MeshInstance3D).mesh
		sum += mesh.get_meta(PlaceGlow.AIR).area * (copies.multimesh.instance_count if copies else 1) if mesh.has_meta(PlaceGlow.AIR) else 0.0
	var far_light := PlaceGlow.from_space(town)
	check(far_light != null and far_light.mesh.get_surface_count() == 1, "from space Vantry is one patch of light")
	if far_light:
		var all := 0.0
		var each: PackedVector2Array = far_light.mesh.surface_get_arrays(0)[Mesh.ARRAY_TEX_UV2]
		for i in range(0, each.size(), 4):
			all += each[i].x
		check(absf(all - sum) < 0.05 * sum, "with the light of all its windows, %.0f of %.0f" % [all, sum])
		far_light.free()
	town.free()


func _files(under: String) -> PackedStringArray:
	var out := PackedStringArray()
	for f in DirAccess.get_files_at(under):
		out.append(under + f)
	for d in DirAccess.get_directories_at(under):
		out.append_array(_files(under + d + "/"))
	return out


func check(ok: bool, what: String) -> void:
	if not ok:
		print("FAIL  ", what)
		failed += 1


func _round(file: String, r: Dictionary) -> void:
	var who := "%s %s" % [file, r.stops[0]]
	var p := Residents.plan(r)
	var step := 0.0
	var turn := 0.0
	var slide := 0.0
	var before := Residents.pose(p, 0.0)
	for i in range(1, ceili(p.lap / DT) + 2):  # past the end, to try the join
		var now := Residents.pose(p, i * DT)
		step = maxf(step, before.at.distance_to(now.at))
		turn = maxf(turn, absf(angle_difference(before.yaw, now.yaw)))
		slide = maxf(slide, ((now.at - before.at) / DT - (now.vel + before.vel) * 0.5).length())
		before = now
	check(step < (r.speed + 0.05) * DT, "%s jumps %.2f m" % [who, step])
	check(turn < 6.0 * DT, "%s turns %.0f degrees at once" % [who, rad_to_deg(turn)])
	check(slide < 0.6, "%s slides at %.2f m/s" % [who, slide])


## At night the two big lamps over a pad give what stands on it a shadow. By day they would only be a cost.
func _floods() -> void:
	var p := Place.new()
	p.place = "vantry"
	root.add_child(p)
	var casting := func(level: int, dark: float) -> Array:
		p.set_quality(level, level, level)
		p.set_night(dark)
		p._choose_shadows(Vector3(-10.0, 1.7, 0.0))
		return p._lamps.filter(func(l: Array) -> bool: return p._is_flood(l[0]) and l[0].shadow_enabled).map(func(l: Array) -> Vector3: return l[0].position)
	check(p._lamps.filter(func(l: Array) -> bool: return p._is_flood(l[0])).size() == 8, "Vantry has 8 floodlights")
	for level in 4:
		check(casting.call(level, 0.0).is_empty(), "no floodlight draws shadows by day at level %d" % level)
		check(casting.call(level, 1.0).size() == Place.FLOOD_SHADOWS[level], "%d floodlights draw shadows at night at level %d" % [Place.FLOOD_SHADOWS[level], level])
	check(casting.call(2, 1.0).all(func(at: Vector3) -> bool: return absf(at.z) < 30.0), "they are the lamps of the pad the eye is on")
	p.free()


func _drifting() -> void:
	var p := Place.new()
	p.place = "vantry"
	root.add_child(p)
	var drawn := func() -> bool: return p._reflections.all(func(r: ReflectionProbe) -> bool: return r.cull_mask != 0)
	var drift := func(frames: int, eye: Vector3) -> void:
		for i in frames:
			p.position.x += 1.0
			p.run_to(0.0, p.to_global(eye))
	check(not p._reflections.is_empty(), "Vantry has reflections")
	drift.call(1, Vector3(0, 900, 3000))
	check(drawn.call(), "one jump leaves a place's reflections alone")
	drift.call(20, Vector3(0, 2, 0))
	check(drawn.call(), "nor does anything change for somebody standing there")
	drift.call(20, Vector3(0, 900, 3000))
	check(not drawn.call(), "a place drifting by far off does not draw its reflections again every frame")
	for i in 20:
		p.run_to(0.0, p.to_global(Vector3(0, 900, 3000)))
	check(drawn.call(), "at rest it has them again")
	p.free()
