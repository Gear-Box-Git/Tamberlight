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
	var rounds: Dictionary = JSON.parse_string(FileAccess.get_file_as_string(Place.ROUNDS))
	for of: String in rounds:
		check(FileAccess.file_exists(Place.DIR + of + ".json"), "there is a place %s to walk in" % of)
		check(Place._read(of).residents.size() > 0, "%s has people" % of)
		for r: Dictionary in rounds[of]:
			people += 1
			_round(of, r)
	check(people > 0, "found people")
	_manners()
	await process_frame
	_ring()
	_hall()
	_hills()
	await _wreck()
	await _left_half_built()
	await _left_at_once()
	_numbers()
	_vantry()
	_stations()
	_shades()
	_crowd()
	_glows()
	_tram()
	_taxis()
	await _unseen()
	_floods()
	_guides()
	_drifting()
	_fill()
	_lifts()
	_noses()
	_suits()
	print("FAILED: %d" % failed if failed else "all passed, %d people" % people)
	quit(1 if failed else 0)


## Hears errors on every thread. One from another thread stops nothing, and would not be noticed.
class Faults extends Logger:
	var heard := PackedStringArray()
	func _log_error(_f: String, _file: String, _line: int, code: String, why: String, _e: bool, _type: int, _traces: Array[ScriptBacktrace]) -> void:
		heard.append(why if why else code)


## Places that go again before another thread has come to read their files leave it nothing to trip over.
func _left_at_once() -> void:
	var ears := Faults.new()
	OS.add_logger(ears)
	for i in 60:
		var p := Place.new()
		p.place = "burrow"
		p.slowly = true
		root.add_child(p)
		p.free()
	for i in 20:
		await process_frame
		OS.delay_msec(50)
	OS.remove_logger(ears)
	check(ears.heard.is_empty(), "a place that goes at once troubles nobody: %d times, %s" % [ears.heard.size(), ears.heard.slice(0, 1)])


## Every car, door and gate that the rules move is there to be drawn, and no car moves with its doors open.
func _tram() -> void:
	var town := Place.new()
	town.place = "vantry"
	root.add_child(town)
	var tram := Tram.new()
	town.add_child(tram)
	var nodes := tram.find_children("*", "MeshInstance3D", true, false)
	check(nodes.size() == 6 * 3 + 4 * 2 and nodes.all(func(n: MeshInstance3D) -> bool: return n.mesh != null), "every car, door, number and gate is drawn: %d" % nodes.size())
	for t in 1020:
		var cars := TramLine.cars(t * 0.5)
		var doors := TramLine.doors(t * 0.5)
		var next := TramLine.cars(t * 0.5 + 0.1)
		for i in cars.size():
			check(doors[i] == 0.0 or cars[i].origin.distance_to(next[i].origin) < 0.001, "car %d moves with open doors at %.1f" % [i + 1, t * 0.5])
	town.queue_free()


func _taxis() -> void:
	var town := Place.new()
	town.place = "vantry"
	root.add_child(town)
	var taxis := Taxis.new()
	town.add_child(taxis)
	var nodes := taxis.find_children("*", "MeshInstance3D", true, false)
	check(nodes.size() == 3 * 3 + 4 and nodes.all(func(n: MeshInstance3D) -> bool: return n.mesh != null), "every cab, door, glow and gate is drawn: %d" % nodes.size())
	check(taxis.find_children("*", "AudioStreamPlayer3D", true, false).size() == 3, "every cab can be heard")
	var at := Transform3D(Basis(Vector3.UP, 1.0), Vector3(10, 150, 20))
	for c: Dictionary in [{"open": 0.0, "flies": true}, {"open": 1.0, "flies": false}]:
		var cab := {"at": at, "door": c.open, "flies": c.flies}
		taxis.show_all({"cabs": [cab, cab, cab], "gates": PackedFloat32Array([c.open, 0, 0, 0])}, Vector3.ZERO, 0.1)
		check(taxis.get_node("cab_1").transform.is_equal_approx(at) and taxis.get_node("cab_1/glow").visible == c.flies, "a cab is drawn where it is, and blows only as it flies")
		check((taxis.get_node("cab_1/door").position.length() > 1.0) == (c.open > 0.5), "its door is where it should be")
	var gates := [1, 2].map(func(n: int) -> float: return taxis.get_node("gate_%d" % n).position.distance_to(Place._v(taxis.data.bays[n - 1].gate)))
	check(gates[0] > 1.5 and gates[1] < 0.1, "one gate is open and the next shut")
	for n in 4:
		check(town.point_open("taxi_call_%d" % (n + 1)) == 0.0, "stand %d has a post to call a taxi" % (n + 1))
	town.queue_free()


## Whoever flies off while a place is being built takes it away, and no part of it may stay behind.
func _left_half_built() -> void:
	var before := Performance.get_monitor(Performance.OBJECT_ORPHAN_NODE_COUNT)
	var left := 0.0
	var wait := 0
	var through := false
	while not through and wait < 400:  # a few frames later each time, until both of its models are ready
		Place._kits.erase("burrow_kit")
		Place._kits.erase("burrow_hollow")
		var p := Place.new()
		p.place = "burrow_hollow"
		p.slowly = true
		p.patience = -1
		root.add_child(p)
		while not p.data.has("name"):  # its file is read
			await process_frame
		for i in wait:
			await process_frame
		through = Place._kits.has("burrow_kit") and Place._kits.has("burrow_hollow")
		p.free()
		left = maxf(left, Performance.get_monitor(Performance.OBJECT_ORPHAN_NODE_COUNT) - before)
		wait += 7
	check(through and wait > 2, "left it as late as %d frames in" % wait)
	check(left <= 0.0, "a place left half built leaves nothing behind, not %d parts" % left)


## The tower's voice, its words and the panels call each pad what is painted on it, counted from 1.
## The paint itself is held to the pads' names by art/places/test_pad_numbers.py.
func _numbers() -> void:
	var tower := FileAccess.get_file_as_string("res://../data/dialogue/tower.ron")
	var link := UiGameLink.new()
	for town: Array in [[5, "corrin", 26], [7, "vantry", 22], [56, "port", 12]]:
		for pad: int in town[2]:
			var n := str(pad + 1)
			var line := {"type": "Cleared", "pad": pad}
			var clip := AudioDirector.tower_line(town[0], line)
			check(clip == "tower_%s_cleared_%s" % [town[1], n] and SoundBank.shared().has("voice/" + clip), "%s says pad %s, not %s" % [town[1], n, clip])
			check(UiWords.tower(town[0], line).to_lower().contains("pad %s." % n), "%s writes pad %s" % [town[1], n])
			check(str(link._landing({"state": "cleared", "pad": pad}).pad) == n, "the landing panel shows pad %s" % n)
	check(tower.contains("Pad {pad}.") and tower.contains("clear for pad {pad}.") and tower.contains("cleared for pad {pad}."), "and the clips are read from the same words")
	link.free()
	var ring := CorrinRing.new()
	root.add_child(ring)
	check(ring.hangars.size() == CorrinRing.BAYS, "all of Corrin's bays stand")
	for i in ring.hangars.size():
		var h := ring.hangars[i]
		var shown := range(1, CorrinRing.BAYS + 1).filter(func(n: int) -> bool: return h._groups.has("home_%d" % n) and h._groups["home_%d" % n].visible and h._groups["home_%d" % n].get_child_count() == 2)
		check(shown == [i + 1], "hangar %d is painted %s" % [i + 1, shown])
		var origin: Dictionary = ring.hub.data.spawns.filter(func(s: Dictionary) -> bool: return s.name.ends_with("_origin_%d" % (i + 1)))[0]
		check(h.position.is_equal_approx(Place._v(origin.at)), "and stands where the tower's pad %d is" % (i + 1))
	ring.free()


## Vantry's pits stand where its file marks them, each painted with its number, and only what can be seen is drawn.
func _vantry() -> void:
	var port := VantryPort.new()
	root.add_child(port)
	check(port.pits.size() == 18, "all of Vantry's pits stand, not %d" % port.pits.size())
	for i in port.pits.size():
		var h := port.pits[i]
		var n := i + 5  # after the four open pads
		var shown := range(1, Bays.NUMBERS + 1).filter(func(k: int) -> bool: return h._groups.has("home_%d" % k) and h._groups["home_%d" % k].visible and h._groups["home_%d" % k].get_child_count() > 0)
		check(shown == [n], "hangar %d is painted %s" % [n, shown])
		check(h.place == ("pit_medium" if n <= 10 else "pit_small"), "hangar %d is a %s" % [n, h.place])
		for at: Vector3 in [Vector3(0, 1.7, 0), Vector3(0, 1.7, 17), Vector3(8, 7, -9)]:
			port.look_from(h.to_global(at))
			check(port.pits.filter(func(p: Place) -> bool: return p._inside_shown) == [h], "from %s in hangar %d only it is drawn" % [at, n])
			check(not port.hall._inside_shown, "and not the hall")
	var pit := port.pits[0]
	port.look_from(pit.to_global(Vector3(0, 80, 0)))
	check(not pit._inside_shown, "under a shut roof there is nothing to see from the air")
	pit.set_point("door_main_1", 1.0, 0.0)
	port.look_from(pit.to_global(Vector3(0, 80, 0)))
	check(pit._inside_shown and pit._reflections.all(func(p: Node3D) -> bool: return p.visible), "through an open one there is")
	check(port.pits.filter(func(p: Place) -> bool: return p._inside_shown).size() == 1, "and only through that one")
	port.look_from(Vector3(57, 1.7, -55))
	check(port.hall._inside_shown and port.pits.all(func(p: Place) -> bool: return not p._inside_shown and p._reflections.all(func(r: Node3D) -> bool: return not r.visible)), "in the hall, only the hall")
	port.look_from(Vector3(29, 1.7, 1.5))
	check(port.hall._inside_shown, "and it is there from the street")
	port.look_from(Vector3(0, 2000, 0))
	check(not port.hall._inside_shown, "but not from high up")
	port.queue_free()


## Every station with hangars on it draws them, each painted with its number, and only the rooms that can be seen.
func _stations() -> void:
	for file: String in ["harrow_refinery", "ostrell_bastion", "stackhouse", "lantern_drum_two", "reefwright_shell", "odd_lot", "burrow"]:
		var port := StationPort.new(file, Place._read(file).spawns)
		port.slowly = false
		root.add_child(port.hub)
		port.stand()
		check(port.bays.size() == 11, "%s has its hangars, not %d" % [file, port.bays.size()])
		for i in port.bays.size():
			var h := port.bays[i]
			var n := i + 2  # after the open pad
			var shown := range(1, Bays.NUMBERS + 1).filter(func(k: int) -> bool: return h._groups.has("home_%d" % k) and h._groups["home_%d" % k].visible and h._groups["home_%d" % k].get_child_count() > 0)
			check(shown == [n], "hangar %d of %s is painted %s" % [n, file, shown])
			check(port.piece(h.place, h.global_position + Vector3(0.1, 0, 0)) == h, "the server's hangar %d of %s is that one" % [n, file])
			port.look_from(h.to_global(Vector3(0, 1.7, 0)))
			check(port.bays.filter(func(p: Place) -> bool: return p._inside_shown) == [h], "in hangar %d of %s only it is drawn" % [n, file])
			check(not port.hub._inside_shown and port.hub.visible, "and the rooms of %s are not" % file)
			port.look_from(h.to_global(Vector3(0, 5, Bays.room_of(h).position.z - 20.0)))
			check(h._inside_shown and port.hub._inside_shown, "hangar %d of %s can be seen from before its door" % [n, file])
			port.look_from(h.to_global(Vector3(0, 5, -600)))
			check(not h._inside_shown, "but not from far off while that is shut")
		port.hub.free()
	# An outpost with pits instead: from the air they show through an open roof, and only then.
	var yard := StationPort.new("burrow", [{"name": "pitsmall_origin_2", "at": [400, 0, 0], "yaw": 0.0}, {"name": "pitmedium_origin_3", "at": [480, 0, 0], "yaw": 90.0}])
	yard.slowly = false
	root.add_child(yard.hub)
	yard.stand()
	for h in yard.bays:
		for open: float in [0.0, 1.0]:
			h.set_point("door_main_1", open, 0.0)
			yard.look_from(h.to_global(Vector3(0, 60, 0)))
			check(yard.bays.filter(func(p: Place) -> bool: return p._inside_shown) == ([h] if open else []), "%s from above with its roof at %d" % [h.place, open])
		h.set_point("door_main_1", 0.0, 0.0)
	yard.hub.free()


## Of many people only the nearest few cast shadows, and what never cast one never does.
func _crowd() -> void:
	var rigs: Array[Node3D] = []
	for i in 30:
		var rig := Node3D.new()
		for part: String in ["coat", "eyes"]:
			var m := MeshInstance3D.new()
			m.name = part
			m.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_ON if part == "coat" else GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
			rig.add_child(m)
		root.add_child(rig)
		rig.position.x = i
		rigs.append(rig)
	var crowd := CrowdShadows.new()
	for eye: float in [0.0, 29.0, 500.0, 0.0]:
		for i in 40:
			crowd.run(rigs, Vector3(eye, 0, 0), 2)
		var casting := rigs.filter(func(r: Node3D) -> bool: return r.get_node("coat").cast_shadow == GeometryInstance3D.SHADOW_CASTING_SETTING_ON)
		check(casting.size() == (0 if eye > 100.0 else CrowdShadows.MOST[2]), "from %d only the nearest few cast shadows" % eye)
		check(casting.all(func(r: Node3D) -> bool: return absf(r.position.x - eye) < 6.0), "and they are the nearest")
		check(rigs.all(func(r: Node3D) -> bool: return r.get_node("eyes").cast_shadow == GeometryInstance3D.SHADOW_CASTING_SETTING_OFF), "eyes never do")
	crowd.run(rigs.slice(0, 1), Vector3.ZERO, 0)
	check(rigs[0].get_node("coat").cast_shadow == GeometryInstance3D.SHADOW_CASTING_SETTING_OFF, "nobody does with shadows off")
	for r in rigs:
		r.queue_free()


## The arrivals hall turns with the wheel, and is drawn alone from inside.
func _hall() -> void:
	var ring := CorrinRing.new()
	root.add_child(ring)
	for seconds: float in [0.0, 7.0, 22.5]:
		ring.set_time(seconds)
		for at: Vector3 in [Vector3(0, 1.7, 0), Vector3(12.9, 1.7, -4.5), Vector3(12, 11, 44), Vector3(-9.5, 7, -47)]:
			ring.look_from(ring.hall.to_global(at))
			check(ring.hall._inside_shown and not ring.hub.visible, "from %s in the hall it is drawn, and the hub is not" % at)
			check(ring.hangars.all(func(h: Place) -> bool: return not h._inside_shown), "no hangar is drawn from the hall")
			check(ring.hall._reflections.all(func(p: Node3D) -> bool: return p.visible), "the hall mirrors itself")
		ring.look_from(ring.hall.to_global(Vector3(-60, 10, 0)))
		check(ring.hall._inside_shown and ring.hub.visible, "its rooms can be seen through the windows from outside")
		check(not ring.hall._reflections.any(func(p: Node3D) -> bool: return p.visible), "but are not mirrored anew at every turn")
		ring.look_from(ring.hall.to_global(Vector3(-600, 10, 0)))
		check(not ring.hall._inside_shown, "and not from far away")
	check(not ring.hall.lets_in(Vector3.UP) and not ring.hall.lets_in(Vector3.LEFT), "the Sun does not sweep the hall")
	var who := ring.hall.residents
	var up := who.tilt(Vector3(0, 224.0 - 224.0 * cos(0.2), 224.0 * sin(0.2))).y
	check(up.is_equal_approx(Vector3(0, cos(0.2), -sin(0.2))), "people stand towards the axle")
	ring.queue_free()


## Only hangars that can be seen are drawn, and those always are.
func _ring() -> void:
	var ring := CorrinRing.new()
	root.add_child(ring)
	var shown := func(eye: Vector3) -> Array:
		ring.look_from(eye)
		return ring.hangars.map(func(h: Place) -> bool: return h._inside_shown)
	# One of each kind of bay, and each ring of them: inside, at the lift, and before the door.
	for i: int in [4, 7, 8, 15, 16, 23, 24, 25]:
		var h := ring.hangars[i]
		var room := CorrinRing.room_of(h)
		var back := room.end.z - 3.5
		for at: Vector3 in [Vector3(0, 1.7, 0), Vector3(0, 1.7, back), Vector3(room.position.x + 2.0, room.end.y - 5.0, back - 4.0), Vector3(0, 5, room.position.z + 1.0)]:
			check(shown.call(h.to_global(at)) == range(CorrinRing.BAYS).map(func(k: int) -> bool: return k == i), "from %s in bay %d only that bay is drawn" % [at, i + 1])
		check(shown.call(h.to_global(Vector3(0, 5, room.position.z - 20.0)))[i], "bay %d can be seen from before its door" % (i + 1))
		var far := h.to_global(Vector3(0, 30, -500.0))
		check(not shown.call(far)[i], "bay %d's rooms are left out far off while its door is shut" % (i + 1))
		h.set_point("door_main_1", 0.5, 0.0)
		check(shown.call(far)[i], "bay %d's rooms show far off once its door opens" % (i + 1))
		h.set_point("door_main_1", 0.0, 0.0)
		for n: MeshInstance3D in h.find_children("door_main_*", "MeshInstance3D", true, false):
			var plain := n.get_node_or_null("Far") as MeshInstance3D
			check(plain and plain.mesh.get_surface_count() <= 2 and plain.visibility_range_begin == n.visibility_range_end, "%s of bay %d is one piece far off" % [n.name, i + 1])
			check(plain and plain.mesh.get_aabb().is_equal_approx(n.mesh.get_aabb()), "and of the same shape")
		check(not shown.call(h.to_global(Vector3(0, 10, room.end.z + 150.0)))[i], "bay %d is not drawn from behind it" % (i + 1))
		check(h._lamps.all(func(l: Array) -> bool: return absf(ring.to_local(l[0].global_position).y) - Place._reach(l[0]) > 20.0 or ring.to_local(l[0].global_position).length() + Place._reach(l[0]) < 200.0), "bay %d's lamps end before the arrivals hall" % (i + 1))
		h.show_inside(false)
		check(h.find_children("*", "GeometryInstance3D", true, false).any(func(n: Node) -> bool: return n.is_visible_in_tree() and n.layers == Place.HULL_LAYER), "bay %d's outside stays" % (i + 1))
		check(h.get_children().all(func(n: Node) -> bool: return not n is Light3D or not n.visible or not h._indoors(n.position)), "bay %d's lamps are out" % (i + 1))
		h.show_inside(true)
	for i in 4:
		var h := ring.hangars[i]
		var only := range(CorrinRing.BAYS).map(func(k: int) -> bool: return k == i)
		# The floor, the flat, the lift by the gallery, a high corner and the doorway.
		for at: Vector3 in [Vector3(0, 1.7, 0), Vector3(27, 1.7, 20), Vector3(26, 5, 3), Vector3(-21, 17, 32), Vector3(0, 5, -32.9), Vector3(0, 1.7, 34.5)]:
			check(shown.call(h.to_global(at)) == only, "from %s in hangar %d only that hangar is drawn" % [at, i + 1])
			check(ring.rim.visible, "the wheel is still there for the windows")
		check(not ring.hall._inside_shown, "nor the arrivals hall")
		check(ring.rim.find_children("*", "GeometryInstance3D", true, false).all(func(g: Node) -> bool: return ring.hall.is_ancestor_of(g) or h._lamps.all(func(l: Array) -> bool: return not h._indoors(l[0].position) or l[0].shadow_caster_mask & g.layers == 0)), "the hangar's lamps leave the wheel out")
		for at: Vector3 in [Vector3(0, 5, -40), Vector3(60, 40, -300)]:
			check(shown.call(h.to_global(at))[i], "hangar %d can be seen from %s before its door" % [i + 1, at])
			check(ring.hub.visible, "the hub is drawn for someone outside")
		check(not shown.call(h.to_global(Vector3(0, 10, 200)))[i], "hangar %d is not drawn from behind it" % (i + 1))
		for way: Vector3 in [Vector3.FORWARD, Vector3.RIGHT]:
			check(h.lets_in(h.global_basis * way) and not h.lets_in(h.global_basis * -way), "sunlight gets into hangar %d by its door or the flat's window alone" % (i + 1))
		var furniture := h.find_children("*", "MultiMeshInstance3D", true, false).filter(func(n: Node) -> bool: return n.layers == Place.SHUT_LAYER)
		check(furniture.size() >= 6 and furniture.all(func(n: Node) -> bool: return h.to_local(n.global_position).x > 14.0), "the flat's furniture has its own layer")
		check(h._lamps.all(func(l: Array) -> bool: return l[0].global_position.distance_to(ring.global_position) + Place._reach(l[0]) < 200.0), "the hangar's lamps end before the arrivals hall")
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


## The wreck of the Patience is drawn by a ship's model, and its doors stayed shut on screen when they were open.
func _wreck() -> void:
	var p := Place.new()
	p.place = "the_patience"
	root.add_child(p)
	if not p.is_built:
		await p.finished
	for door: String in ["door_hangar_stair", "door_fuel_stair", "door_magazine_stair", "door_engine_deck"]:
		var shut := p.hull.find_child(door, true, false)
		check(shut != null, "the wreck draws %s" % door)
		var was: Transform3D = shut.transform
		p.set_point(door, 1.0, 0.0)
		check(p.point_open(door) == 1.0 and shut.transform != was, "%s is drawn open when it is" % door)
	p.free()


## A hill has no uv of its own: laid on flat, its texture would be one smear, or torn where the side changes.
func _hills() -> void:
	var spec: Dictionary = JSON.parse_string(FileAccess.get_file_as_string("res://assets/places/materials.json"))
	for name: String in spec:
		check(PlaceMaterials.get_material(name).uv1_triplanar == spec[name].get("wrap", false), "%s wraps if it should" % name)


## Godot leaves small panes out of far buildings, so a city went dark at night. Soft points of light take over before that.
## The furniture of a hangar was drawn from outside however far off it was.
func _unseen() -> void:
	var hangar := Place.new()
	hangar.place = "corrin_hangar"
	root.add_child(hangar)
	while not hangar.is_built:
		await process_frame
	for name: String in ["dressing", "flat_room"]:
		check((hangar.find_child(name, true, false) as GeometryInstance3D).visibility_range_end == Place.INDOOR_SEEN, "%s is not drawn from far off" % name)
	check((hangar.find_child("shell", true, false) as GeometryInstance3D).visibility_range_end == 0.0, "but the walls that an open door shows are")
	hangar.free()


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
	# From far off every lit room was a cold white square, several times as bright as the room is from nearby.
	for name: String in spec:
		if spec[name].has("glow"):
			var picture := (load("res://assets/places/tex/%s_a.jpg" % spec[name].glow) as Texture2D).get_image()
			if picture.is_compressed():
				picture.decompress()
			var sum := Color(0, 0, 0)
			for y in range(4, picture.get_height(), 8):
				for x in range(4, picture.get_width(), 8):
					sum += picture.get_pixel(x, y).srgb_to_linear()
			sum /= (picture.get_height() / 8) * (picture.get_width() / 8)
			var told := Color(spec[name].get("mean", "#FFFFFF") as String).srgb_to_linear()
			check(absf(told.r - sum.r) + absf(told.g - sum.g) + absf(told.b - sum.b) < 0.05, "%s looks from far off as it does from nearby: %s, %s" % [name, told, sum])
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
	var waiting := points.filter(func(n: GeometryInstance3D) -> bool: return n.visibility_range_begin > 0.0)
	check(waiting.size() > 5, "points of light that do not show yet are not drawn, %d of %d" % [waiting.size(), points.size()])
	for n: GeometryInstance3D in waiting:
		check(n.visibility_range_begin + n.get_aabb().size.length() * 0.5 <= PlaceGlow._far * PlaceGlow.FROM + 0.01, "%s is drawn in time" % n.get_parent().name)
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


## Two who stand face to face talk in turn, and everybody has something to do.
func _manners() -> void:
	var at: Array[Transform3D] = [
		Transform3D(Basis.IDENTITY, Vector3.ZERO), Transform3D(Basis(Vector3.UP, PI), Vector3(0, 0, -1.3)),  # face to face
		Transform3D(Basis.IDENTITY, Vector3(1.0, 0, 0)), Transform3D(Basis(Vector3.UP, PI), Vector3(1, 0, -4)),  # side by side with them, and too far off
	]
	check(Manners.pairs(at) == PackedInt32Array([1, 0, -1, -1]), "only the two face to face talk: %s" % Manners.pairs(at))
	for busy: int in [Manners.Doing.WAIT, Manners.Doing.READ, Manners.Doing.DRINK]:
		var spoke := [0, 0]
		for t in 600:
			var a := Manners.talk(7, true, busy, t)
			var b := Manners.talk(7, false, busy, t)
			var says := [a, b].map(func(d: int) -> bool: return d in [Manners.Doing.SPEAK, Manners.Doing.TOAST])
			check(not (says[0] and says[1]), "only one speaks at a time")
			check((busy == Manners.Doing.DRINK) == (a in [Manners.Doing.DRINK, Manners.Doing.TOAST]), "a mug stays in the hand")
			for k in 2:
				spoke[k] += int(says[k])
		check(spoke.min() > 120 and spoke.max() < 480, "both get to speak: %s" % [spoke])
	for who in 2:  # the two at the ends of a stop: busy in the middle, hands empty before they go
		var p := Residents.plan({"stops": [[who, 0, 0, 12, 0], [5, 0, 0, 12, 90]], "speed": 1.3})
		for s: Dictionary in p.steps:
			if s.kind == "stand":
				check(Residents.pose(p, s.start + s.seconds - 0.5 - p.phase).doing == Manners.Doing.WAIT, "hands are empty before they set off")
	check(Residents.pose(Residents.plan({"stops": [[0, 0, 0, 0, 0]], "speed": 1.0}), 3.0).doing == Manners.Doing.READ, "somebody who never walks has work")


## The lights a tower says to follow: one for each lamp, the ring last, and light that runs the way the ship has to go.
func _guides() -> void:
	for leaving: bool in [false, true]:
		var way := {"body": 7, "leaving": leaving, "rows": PackedVector3Array(), "edge": PackedVector3Array([Vector3(3, 0, 0), Vector3(-3, 0, 0)])}
		for i in 6:
			way.rows.append_array([Vector3(-10, 0, -40 * i), Vector3(10, 0, -40 * i)])
		var g := GuideLamps.new()
		g.change(1, way)
		var mm: MultiMesh = (g.hung.get_node("Lights") as MultiMeshInstance3D).multimesh
		check(mm.instance_count == 14 and g.hung.get_node("Flying").multimesh.instance_count == 12 and g.hung.get_node("Lying").multimesh.instance_count == 2, "every lamp has a light")
		var pad_end := GuideLamps.turn_of(0, 6, leaving)
		var far_end := GuideLamps.turn_of(5, 6, leaving)
		check(pad_end < far_end if leaving else pad_end > far_end, "light runs %s" % ("out" if leaving else "in"))
		var old := g.hung
		g.change(0, {})
		check(g.hung == null and old.is_queued_for_deletion(), "and they go out")
		g.free()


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


## Walls and floors show wear on High and Ultra. It lies still in the world, so nothing that moves may have it.
func _wear() -> void:
	var p := Place.new()
	p.place = "corrin_hangar"
	root.add_child(p)
	var worn := func(n: MeshInstance3D) -> bool:
		return range(n.mesh.get_surface_count()).any(func(i: int) -> bool: return n.get_active_material(i) is StandardMaterial3D and n.get_active_material(i).detail_enabled)
	var own: Array = p.find_children("*", "MeshInstance3D", true, false).filter(func(n: Node) -> bool: return n.mesh and p.data.has("how") and Place.meshes(p.place).has(String(n.name)))
	p.set_quality(2, 2, 2)
	check(own.any(func(n: Node) -> bool: return worn.call(n) and not p._is_mover(n.name)), "walls show wear on High")
	check(own.all(func(n: Node) -> bool: return not p._is_mover(n.name) or not worn.call(n)), "no wear slides over a door")
	# Laid on thick, the wear hid every bump and joint below it: walls were smoother on High than on Low.
	var flat: Array[String] = []
	for name: String in PlaceMaterials._worn:
		var m: StandardMaterial3D = PlaceMaterials._worn[name]
		var covers := m.detail_albedo.get_image()
		if covers.is_compressed():
			covers.decompress()
		if absf(m.normal_scale * (1.0 - covers.get_pixel(9, 9).a) - PlaceMaterials.get_material(name).normal_scale) > 0.02:
			flat.append(name)
	check(flat.is_empty(), "wear leaves the bumps below it as they were made: %s" % [flat])
	for name: String in PlaceMaterials.COARSE + PlaceMaterials.COARSE_ROCK:
		check(PlaceMaterials.worn(name).detail_normal != null, "%s has a grain up close" % name)
	# The arrivals hall's white vault looked stained.
	var darkest := func(name: String) -> float:
		var over: Image = PlaceMaterials.worn(name).detail_albedo.get_image()
		if over.is_compressed():
			over.decompress()
		var least := 1.0
		for y in range(0, over.get_height(), 8):
			for x in range(0, over.get_width(), 8):
				least = minf(least, over.get_pixel(x, y).get_luminance())
		return least
	for name: String in PlaceMaterials.CLEAN:
		check(darkest.call(name) > darkest.call("concrete") + 0.1, "%s is cleaner than a workshop" % name)
	p.set_quality(1, 1, 1)
	check(not own.any(worn), "no wear on Medium")
	check(PlaceMaterials._worn.keys().all(func(n: String) -> bool: return is_equal_approx(PlaceMaterials._worn[n].normal_scale, PlaceMaterials.get_material(n).normal_scale)), "without wear the bumps are as made")
	p.set_quality(2, 2, 2)
	check(own.any(worn), "wear comes back")
	p.free()


## The car of Ostrell's tall lift was black between its floors.
func _lift_cars() -> void:
	var sod: Mesh = Place.meshes("lantern")["lg_lawn"]
	var grass := range(sod.get_surface_count()).map(func(i: int) -> String: return sod.surface_get_material(i).resource_name)
	check("turf" in grass, "a lawn has grass under its blades: %s" % [grass])
	var p := Place.new()
	p.place = "ostrell_bastion"
	root.add_child(p)
	var lamp: OmniLight3D = p.get_node_or_null("lift_command/CarLamp")
	check(lamp != null, "a lift car has a lamp")
	var low := lamp.global_position.y
	p.set_point("lift_command", 0.5, 0.0)
	check(lamp.global_position.y > low + 20.0, "which rides with it: from %.1f to %.1f m" % [low, lamp.global_position.y])
	check(p.get_node_or_null("door_lift_low/CarLamp") == null, "and its doors have none")
	p.free()


## No room is so dark that its corners are black, and light rooms stay as they were made.
## Rooms nobody had marked as rooms were lit by the sky through their walls, or black.
func _unlit_rooms() -> void:
	for row: Array in [["burrow_old_four", "bed_1", true], ["hale_prison", "cook_1", true], ["harrow_garage", "bay_1", true],
			["harrow_pithead", "bed_1", true], ["odd_lot", "seat_lookout", true], ["burrow_old_four", "term_fuel", false],
			["second_crop", "job_tend_1", false]]:
		var data := Place._read(row[0])
		var spot: Dictionary = data.points.filter(func(p: Dictionary) -> bool: return p.name == row[1])[0]
		var at := Place._v(spot.at) + Vector3.UP * UnlitRooms.EYE
		var lit: bool = data.probes.any(func(p: Dictionary) -> bool: return p.interior and AABB(Place._v(p.at) - Place._v(p.size) * 0.5, Place._v(p.size)).grow(0.4).has_point(at))
		check(lit == row[2], "%s of %s %s the even light of a room" % [row[1], row[0], "has no" if row[2] else "has"])


func _fill() -> void:
	_wear()
	_lift_cars()
	_unlit_rooms()
	var grey := Color("#8A9096")
	var bright := grey.srgb_to_linear().get_luminance()
	check(Place.fill(grey, 0.2) * bright > 0.15, "a dark room gets some even light")
	check(Place.fill(grey, 0.2) < Place.fill(grey, 0.4), "darker rooms stay darker")
	check(is_equal_approx(Place.fill(grey, 2.0), 2.0), "a light room is left alone")
	var footing: Mesh = Place.meshes("stack_halfway").footing
	var earth := range(footing.get_surface_count()).map(func(i: int) -> String: return footing.surface_get_material(i).resource_name)
	check("rock" not in earth and ("bank" in earth or earth.any(func(n: String) -> bool: return n.begins_with("blown_"))), "the earth round a footing is the moon's own ground, not %s" % [earth])


## The server moves a lift at a steady pace and carries its riders with it, and holds it until the doors at its landings
## have shut. Drawn any other way, their feet part from its floor.
func _lifts() -> void:
	for name: String in ["ostrell_bastion", "stackhouse", "odd_lot"]:
		var p := Place.new()
		p.place = name
		root.add_child(p)
		var doors := p.points().filter(func(q: Dictionary) -> bool: return q.moves and q.name.begins_with("door_lift"))
		var held := 0
		for lift: Dictionary in p.points().filter(func(q: Dictionary) -> bool: return q.moves and q.kind == "lift"):
			var car: Node3D = p.get_node(NodePath(lift.name))
			var low := Place._v(lift.origin)
			var travel := Place._v(lift.travel)
			for open: float in [0.21, 0.5, 0.79, 0.0]:
				p.set_point(lift.name, open, 0.0)
				var off := car.position.distance_to(low + travel * open)
				check(off < 0.01, "%s: %s is drawn %.2f m from where its riders stand" % [name, lift.name, off])
			var landings: Array = p._movers[lift.name].landings
			held += landings.size()
			if landings.is_empty():
				continue
			# Somebody sends it off with a landing door open: the server tells the lift first and the door after.
			var door: String = landings[0]
			p.set_point(door, 1.0, 0.0)
			p.set_point(lift.name, 1.0)
			p.set_point(door, 0.0)
			var waited := 0.0
			var early := 0.0
			while p.point_open(door) > 0.0 and waited < 10.0:
				p._advance(DT)
				waited += DT
				if p.point_open(door) > 0.0:
					early = maxf(early, car.position.distance_to(low))
			check(early < 0.01, "%s: %s goes %.2f m before %s has shut" % [name, lift.name, early, door])
			p._advance(DT * 3.0)
			check(p.point_open(lift.name) > 0.0, "%s: %s leaves once %s has shut" % [name, lift.name, door])
			# Told the same again on the way, it does not start over.
			var was := p.point_open(lift.name)
			p.set_point(lift.name, 1.0)
			p._advance(DT)
			check(absf(p.point_open(lift.name) - was - DT / lift.seconds) < 0.0001, "%s: %s keeps its pace when told twice" % [name, lift.name])
		check(held == doors.size() and held > 0, "%s: every landing door has its lift" % name)
		p.free()


## The small craft of Vantry go nose first (ANI-003). Their models point along +X.
func _noses() -> void:
	var model: Node3D = (load(Place.DIR + "vantry.glb") as PackedScene).instantiate()
	var traffic: Dictionary = JSON.parse_string(FileAccess.get_file_as_string(Traffic.FILE))
	for c: Dictionary in traffic.craft:
		var home := Transform3D(Basis(Vector3.UP, deg_to_rad(c.yaw)), Place._v(c.at)).affine_inverse()
		var glass := _middle(model.find_child(c.node, true, false), "window_warm", home)
		check(glass.x > 1.0, "%s has its windscreen in front, at +X: %s" % [c.node, glass])
		var path := PackedVector3Array()
		for at: Array in traffic.paths[int(c.path)]:
			path.append(Place._v(at))
		var worst := 1.0
		for i in 2000:
			var now := Traffic.at(path, i / 2000.0)
			var way := Traffic.at(path, (i + 0.1) / 2000.0).origin - now.origin
			worst = minf(worst, now.basis.x.dot(Vector3(way.x, 0, way.z).normalized()))
		check(worst > cos(deg_to_rad(3.0)), "%s flies %.0f degrees off its nose" % [c.node, rad_to_deg(acos(worst))])
	model.free()


## The middle of one material's faces, by area, in a frame `home` takes the mesh into.
func _middle(n: Node, material: String, home: Transform3D) -> Vector3:
	var mesh: Mesh = (n as MeshInstance3D).mesh
	var sum := Vector3.ZERO
	var area := 0.0
	for s in mesh.get_surface_count():
		if mesh.surface_get_material(s).resource_name != material:
			continue
		var arrays := mesh.surface_get_arrays(s)
		var points: PackedVector3Array = arrays[Mesh.ARRAY_VERTEX]
		var ids: PackedInt32Array = arrays[Mesh.ARRAY_INDEX]
		for i in range(0, ids.size(), 3):
			var a := points[ids[i]]
			var b := points[ids[i + 1]]
			var c := points[ids[i + 2]]
			var size := (b - a).cross(c - a).length()
			sum += (a + b + c) / 3.0 * size
			area += size
	return home * (sum / area) if area > 0.0 else Vector3.ZERO


## Suits on display are the ones that people wear, dressed piece by piece while somebody is near, and never baked into
## the building as shapes of their own.
func _suits() -> void:
	# One of each kind, whatever the shops hold today.
	var kinds: Array = []
	for maker: String in ["dray_light", "harrow_medium", "ostrell_medium", "reefwright_medium"]:
		kinds.append({"kind": maker, "at": [kinds.size(), 0.0, 0.0], "yaw": 0.0, "near": kinds.size() == 0, "body": "m"})
	_display("a shop of our own", Place._read("corrin_hall").merged({"suits": kinds}, true))
	for file in DirAccess.get_files_at(Place.DIR):
		if not file.ends_with(".json"):
			continue
		var data: Variant = JSON.parse_string(FileAccess.get_file_as_string(Place.DIR + file))
		if data is Dictionary and data.has("suits"):
			_display(file.get_basename(), data)


func _display(of: String, data: Dictionary) -> void:
	var p := Place.new()
	p.data = data
	var stands := SuitStands.new(p)
	root.add_child(stands)
	stands.look_from(Vector3(0, 5000, 0))
	check(stands.get_child_count() == 0, "nobody near %s, and its suits are dressed" % of)
	for s: Dictionary in data.suits:
		var at := Vector3(s.at[0], s.at[1], s.at[2])
		for i in 120:
			stands.look_from(at + Vector3.UP)
	check(stands.count() == data.suits.size(), "%d of %d suits at %s are dressed" % [stands.count(), data.suits.size(), of])
	for suit in stands.get_children():
		for slot in ArmourModel.SLOTS:
			check(suit.find_children(slot + "_*", "BoneAttachment3D", true, false).size() > 0, "a suit at %s has no %s" % [of, slot])
		check(suit.process_mode == Node.PROCESS_MODE_DISABLED, "a suit at %s never comes to rest" % of)
	stands.look_from(Vector3(0, 5000, 0))
	check(stands.count() == 0, "the suits at %s stay when everybody has gone" % of)
	stands.free()
	p.free()
