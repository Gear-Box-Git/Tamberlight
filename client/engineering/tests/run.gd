extends SceneTree
## godot --headless --path client -s res://engineering/tests/run.gd
## The service hatch and its eight units: the files are whole and light, and everything that moves has room to.
## Then how EngineeringRoot puts them in a ship, and what Hands offers at them.

const FILES := ["hatch", "unit_reactor", "unit_cooler", "unit_shield", "unit_long_drive", "unit_air_plant", "unit_scanner", "unit_engines", "unit_tanks"]
const HATCH_NODES := ["frame", "cover", "lamp", "mouth", "seat", "handle", "fuse_1", "fuse_2", "fuse_3", "fuse_4", "fuse_5", "fuse_6", "fuse_7", "fuse_8"]
const UNIT_NODES := ["hand_left", "hand_right", "patch", "plate_kind", "plate_size", "plate_maker"]

var _bad := 0
var _checks := 0


func _initialize() -> void:
	_run.call_deferred()
	# A script error stops _run half way, so never wait for ever.
	create_timer(240.0).timeout.connect(func() -> void:
		printerr("FAIL: the test did not finish")
		quit(1))


func ok(cond: bool, what: String) -> void:
	_checks += 1
	if not cond:
		_bad += 1
		printerr("FAIL: ", what)


func _run() -> void:
	_files()
	_hatch()
	_units()
	_looks()
	_blocks()
	await process_frame # what names Game can only be loaded once that is there
	_root()
	_carry()
	_prompts()
	for ship in RealBays.ships():
		_fleet(ship)
	print("engineering: %d checks, %d failed" % [_checks, _bad])
	quit(1 if _bad else 0)


## Every triangle below a node as corners in the space of `top`. Words hung on afterwards count too.
func _corners(top: Node3D, from: Node3D) -> PackedVector3Array:
	var out := PackedVector3Array()
	var all := from.find_children("*", "MeshInstance3D", true, false)
	if from is MeshInstance3D:
		all.append(from)
	for m: MeshInstance3D in all:
		var t := Transform3D()
		var n: Node3D = m
		while n != top:
			t = n.transform * t
			n = n.get_parent() as Node3D
		for v in m.mesh.get_faces():
			out.append(t * v)
	return out


func _files() -> void:
	for file: String in FILES:
		var packed := load("res://assets/units/%s.glb" % file) as PackedScene
		ok(packed != null, file + " loads")
		if packed == null:
			continue
		var made := packed.instantiate() as Node3D
		for what: String in HATCH_NODES if file == "hatch" else UNIT_NODES:
			ok(made.find_child(what, true, false) != null, "%s has %s" % [file, what])
		var triangles := _corners(made, made).size() / 3
		ok(triangles <= (900 if file == "hatch" else 1600), "%s is light enough, with %d triangles" % [file, triangles])
		print("%s: %d triangles" % [file, triangles])
		made.free()


func _part(made: Node3D, what: String) -> Node3D:
	return made.find_child(what, true, false) as Node3D


func _hatch() -> void:
	var hatch := UnitLook.hatch()
	var most := Vector3(-9, -9, -9)
	var least := Vector3(9, 9, 9)
	for v in _corners(hatch, hatch):
		most = most.max(v)
		least = least.min(v)
	ok(least.z >= -0.0005 and most.z <= 0.09, "a shut hatch keeps between the wall and 9 cm, to %.4f" % most.z)
	ok(most.x <= 0.3005 and least.x >= -0.3005 and most.y <= 0.2255 and least.y >= -0.2255, "and is 0.60 by 0.45, from %s to %s" % [least, most])
	for v in _corners(hatch, _part(hatch, "frame")):
		if v.z > 0.07 + 0.0001 and v.distance_to(Vector3(0.235, 0.201, v.z)) > 0.02:
			ok(false, "the frame is no more than 7 cm proud: %s" % v)
			break
	# The opening is empty all the way down to the mouth: nothing of the frame or the fuses in it.
	var seat := UnitLook.seat(hatch)
	var solid := _corners(hatch, _part(hatch, "frame"))
	for i in 8:
		solid.append_array(_corners(hatch, _part(hatch, "fuse_%d" % (i + 1))))
	var clear := true
	for ix in 13:
		for iy in 11:
			var at := seat + Vector3(lerpf(-0.232, 0.232, ix / 12.0), lerpf(-0.172, 0.172, iy / 10.0), 0)
			for t in range(0, solid.size(), 3):
				if Geometry3D.segment_intersects_triangle(at + Vector3(0, 0, 0.5), at + Vector3(0, 0, 0.006), solid[t], solid[t + 1], solid[t + 2]) != null:
					clear = false
	ok(clear, "the opening is clear down to the mouth")
	# Wide open, the cover stands clear of everything that slides out, and of the hands on it.
	UnitLook.set_open(hatch, 1.0)
	var nearest := 9.0
	for v in _corners(hatch, _part(hatch, "cover")):
		nearest = minf(nearest, seat.x - 0.230 - v.x)
	ok(nearest > 0.004, "the open cover leaves the unit's path by %.1f mm" % (nearest * 1000))
	var mouth := _corners(hatch, _part(hatch, "mouth"))
	ok(mouth.size() == 6 and absf(mouth[0].z - 0.005) < 0.001, "the mouth is one flat piece just off the wall")
	hatch.free()


func _units() -> void:
	for kind: String in UnitLook.KINDS:
		var hatch := UnitLook.hatch()
		var unit := UnitLook.unit(kind, "Dray", 2)
		hatch.add_child(unit)
		UnitLook.set_state(unit, 0.2, true)
		UnitLook.slide(hatch, unit)
		var seat := UnitLook.seat(hatch)
		ok(unit.position.is_equal_approx(seat), kind + " sits in its seat")
		var most := Vector3(-9, -9, -9)
		var least := Vector3(9, 9, 9)
		for v in _corners(unit, unit):
			most = most.max(v)
			least = least.min(v)
		ok(most.x <= 0.2315 and least.x >= -0.2315 and most.y <= 0.1715 and least.y >= -0.1705, "%s goes through the opening without touching: %s to %s" % [kind, least, most])
		ok(least.z >= -0.3705 and least.z < -0.36, "%s reaches the contacts and no further: %.4f" % [kind, least.z])
		ok(absf(least.y + 0.17) < 0.001, kind + " stands on its own underside")
		# The cover shuts over it and swings past it.
		var inner := 9.0
		for v in _corners(hatch, _part(hatch, "cover")):
			if absf(v.x - seat.x) < 0.23:
				inner = minf(inner, v.z)
		ok(most.z < inner - 0.001, "%s is under the shut cover: %.4f of %.4f" % [kind, most.z, inner])
		for hand: String in ["hand_left", "hand_right"]:
			var at := _part(unit, hand).position
			ok(signf(at.x) == (-1.0 if hand == "hand_left" else 1.0) and at.z > 0.045, "%s: %s is on its own side, out in front" % [kind, hand])
			# Fingers go round the bar: 30 mm free behind it, in the middle of the grip.
			var behind := 9.0
			var faces := _corners(unit, unit)
			for t in range(0, faces.size(), 3):
				var met: Variant = Geometry3D.segment_intersects_triangle(at - Vector3(0, 0, 0.012), at - Vector3(0, 0, 0.2), faces[t], faces[t + 1], faces[t + 2])
				if met != null:
					behind = minf(behind, at.z - 0.0085 - (met as Vector3).z)
			ok(behind > 0.030 and behind < 1.0, "%s: room for fingers behind %s, %.1f mm" % [kind, hand, behind * 1000])
		hatch.free()


func _looks() -> void:
	var fronts := {}
	for maker: String in UnitLook.MAKERS:
		for kind: String in UnitLook.KINDS:
			var unit := UnitLook.unit(kind, maker, 0)
			for m: MeshInstance3D in unit.find_children("*", "MeshInstance3D", true, false):
				if m.material_override:
					continue
				for s in m.mesh.get_surface_count():
					var look := m.get_surface_override_material(s)
					ok(look != null, "%s %s: %s has a look" % [maker, kind, m.mesh.surface_get_material(s).resource_name])
					if m.mesh.surface_get_material(s).resource_name == "paint_main":
						fronts[look] = true
			unit.free()
	ok(fronts.size() == UnitLook.MAKERS.size(), "seven makers, seven paints, shared between their units: %d" % fronts.size())
	var a := UnitLook.unit("LongDrive", "Harrow", 1)
	var b := UnitLook.unit("LongDrive", "Harrow", 1)
	var body_a := a.find_children("*", "MeshInstance3D", true, false)[0] as MeshInstance3D
	var body_b := b.find_children("*", "MeshInstance3D", true, false)[0] as MeshInstance3D
	ok(body_a.mesh == body_b.mesh and body_a.get_surface_override_material(0) == body_b.get_surface_override_material(0), "two alike share mesh and looks")
	ok(not _part(a, "patch").visible and body_a.material_overlay == null, "a new unit is clean and whole")
	UnitLook.set_state(a, 0.2, true)
	ok(_part(a, "patch").visible and body_a.material_overlay != null and body_b.material_overlay == null, "a hurt one is patched and sooty, and its twin is not")
	UnitLook.set_state(a, 0.0, true)
	ok(body_a.get_surface_override_material(0) != body_b.get_surface_override_material(0), "a wrecked one is burnt")
	UnitLook.set_state(a, 1.0, false)
	ok(not _part(a, "patch").visible and body_a.material_overlay == null and body_a.get_surface_override_material(0) == body_b.get_surface_override_material(0), "and mended it is as new")
	a.free()
	b.free()
	var hatch := UnitLook.hatch("Ostrell")
	var looks := func(i: int) -> Array:
		var f := _part(hatch, "fuse_%d" % i) as MeshInstance3D
		return range(f.mesh.get_surface_count()).map(func(s: int) -> Material: return f.get_surface_override_material(s))
	ok(looks.call(1) == looks.call(8), "good fuses look alike")
	UnitLook.set_fuse(hatch, 3, false)
	ok(looks.call(3) != looks.call(2), "a dead fuse looks dead")
	UnitLook.set_fuse(hatch, 3, true)
	ok(looks.call(3) == looks.call(2), "and a new one good")
	var seen := {}
	for state: String in ["good", "attention", "danger", "off"]:
		UnitLook.set_lamp(hatch, state)
		seen[(_part(hatch, "lamp") as MeshInstance3D).get_surface_override_material(0)] = true
	ok(seen.size() == 4, "four lamps")
	hatch.free()


## Housings are drawn from outside: every triangle turns its front the way its corners face.
func _blocks() -> void:
	var made := UnitLook.housing("Dray", 0.6, 0.45, 0.3, 0.5)
	ok(made.get_child_count() == 4, "a deep one on a foot is a box, a flange, a post and its plate")
	var most := Vector3(-9, -9, -9)
	var least := Vector3(9, 9, 9)
	for m: MeshInstance3D in made.get_children():
		var part := m.mesh.surface_get_arrays(0)
		var at: PackedVector3Array = part[Mesh.ARRAY_VERTEX]
		var out: PackedVector3Array = part[Mesh.ARRAY_NORMAL]
		var all: PackedInt32Array = part[Mesh.ARRAY_INDEX]
		var bad := 0
		for t in range(0, all.size(), 3):
			var flat := (at[all[t + 2]] - at[all[t]]).cross(at[all[t + 1]] - at[all[t]])
			if flat.length() > 1e-9 and flat.dot(out[all[t]] + out[all[t + 1]] + out[all[t + 2]]) <= 0.0:
				bad += 1
		ok(bad == 0, "%d triangles of a housing are inside out" % bad)
		for v in at:
			most = most.max(m.transform * v)
			least = least.min(m.transform * v)
	ok(absf(least.y + 0.225 + 0.5) < 0.005 and most.y < 0.226, "the foot goes down to the deck: %.3f" % least.y)
	ok(absf(least.z + 0.3) < 0.005 and most.z < 0.001, "and the box goes back: %.3f" % least.z)
	made.free()


func _stage(ship: String) -> Node3D:
	var stage := RealBays.Stage.new()
	root.add_child(stage)
	var model := ShipModel.create(ship)
	stage.add_child(model)
	model.set_aboard(true)
	stage.ships[7] = model
	var all: Node3D = load("res://engineering/engineering_root.gd").new(null, stage)
	stage.add_child(all)
	all.set_process(false)
	stage.set_meta(&"all", all)
	return stage


func _of(c: Dictionary, kind: String) -> Dictionary:
	return c.bays.filter(func(b: Dictionary) -> bool: return b.kind == kind)[0]


func _fuse_good(bay: Object, i: int) -> bool:
	var f := _part(bay.hatch, "fuse_%d" % i) as MeshInstance3D
	return range(f.mesh.get_surface_count()).all(func(s: int) -> bool:
		var what := f.mesh.surface_get_material(s).resource_name
		return what == "fuse_cap" or f.get_surface_override_material(s) == UnitLook._fuse(what, true))


func _root() -> void:
	var stage := _stage("stoat")
	var all: Node3D = stage.get_meta(&"all")
	var c := RealBays.state("stoat")
	_of(c, "Cooler").fuses = 0b11111011
	_of(c, "Scanner").open = true
	all.show_state(c)
	ok(all.bays.size() == 8, "a hatch for each bay")
	var cooler: Object = all.bays["Cooler"]
	var hatch: Dictionary = _of(c, "Cooler").hatch
	ok(cooler.place.position.is_equal_approx(hatch.at) and cooler.place.basis.z.is_equal_approx(hatch.faces) and cooler.place.basis.y.is_equal_approx(Vector3.UP), "it lies where the ship says, facing out and upright")
	ok(is_equal_approx(cooler.hatch.scale.x, hatch.wide / 0.6), "as wide as that")
	ok(cooler.hatch.get_meta(&"maker") == "Ostrell", "in her own maker's paint")
	ok(all.bays["Scanner"].open == 1.0, "one that is open when we come aboard is open at once")
	ok(_fuse_good(cooler, 1) and _fuse_good(cooler, 2) and not _fuse_good(cooler, 3) and _fuse_good(cooler, 4), "its third fuse has blown")
	ok(cooler.lamp == "attention" and all.bays["Shield"].lamp == "good", "and its lamp says so")
	for g: GeometryInstance3D in cooler.place.find_children("*", "GeometryInstance3D", true, false):
		if g.layers != ShipModel.INSIDE_LAYER:
			ok(false, "%s is not lit by the rooms" % g.name)
	ok(not cooler.unit.visible and not _part(cooler.hatch, "fuse_1").visible, "what a shut cover hides is not drawn")
	# It swings in half a second, and then nothing moves.
	var again := c.duplicate(true)
	_of(again, "Cooler").open = true
	all.show_state(again)
	all.step(0.25)
	ok(absf(cooler.open - 0.5) < 0.01 and cooler.unit.visible, "half way after a quarter of a second: %.2f" % cooler.open)
	all.step(0.3)
	ok(cooler.open == 1.0 and is_equal_approx(_part(cooler.hatch, "cover").rotation_degrees.y, -UnitLook.OPEN), "wide open after half")
	ok(all._moving.is_empty(), "and nothing is on its way any more")
	# Home, its back is left out: many walls are thinner than it is deep.
	ok(_corners(cooler.unit, _part(cooler.unit, "body")).size() > 300 and _deepest(cooler.unit) > -0.05, "nothing sticks out behind the wall: %.2f" % _deepest(cooler.unit))
	# Pulling it.
	again = again.duplicate(true)
	again.doing = {"text": "Pull out the cooler", "left": 3.0}
	all.show_state(again)
	all.step(1.0)
	ok(is_equal_approx(cooler.out, all.LOOSENED), "bolts first")
	again = again.duplicate(true)
	again.doing.left = 0.4
	all.show_state(again)
	all.step(0.3)
	ok(cooler.out > 0.3 and cooler.out < 0.8 and _deepest(cooler.unit) < -0.36, "then it slides, whole: %.2f" % cooler.out)
	again = again.duplicate(true)
	again.doing = null
	_of(again, "Cooler").out = true
	again.loose.append(RealBays.loose(1, "Cooler", "Ostrell", 1, Vector3(0.5, -0.9, 1.9)))
	all.show_state(again)
	ok(not all.loose[1].node.visible, "not seen twice while it does")
	all.step(1.0)
	ok(not cooler.unit.visible and all.loose[1].node.visible, "the bay is empty, and the unit lies on the deck")
	ok(cooler.lamp == "danger", "an empty bay is red")
	var low := 9.0
	for v in _corners(all.loose[1].node, all.loose[1].node):
		low = minf(low, (all.loose[1].node.transform * v).y)
	ok(absf(low + 0.9) < 0.005, "on the deck and not in it: %.3f" % low)
	# Another maker's is put in.
	again = again.duplicate(true)
	again.loose.clear()
	_of(again, "Cooler").out = false
	_of(again, "Cooler").part = RealBays.part("Harrow", 1)
	_of(again, "Cooler").health = 0.5
	all.show_state(again)
	ok(all.loose.is_empty() and cooler.unit.get_meta(&"maker") == "Harrow" and cooler.out == 1.0, "the new one starts outside")
	all.step(1.0)
	ok(cooler.out == 0.0 and cooler.unit.position.is_equal_approx(UnitLook.seat(cooler.hatch)) and cooler.unit.get_meta(&"soot") == 1, "and slides home as worn as it is")
	all.show_state({})
	ok(all.bays.is_empty() and stage.units.is_empty(), "nothing is left when we go ashore")
	stage.free()


func _deepest(unit: Node3D) -> float:
	var body := _part(unit, "body") as MeshInstance3D
	var least := 9.0
	for v in body.mesh.get_faces(): # only corners that a triangle uses
		least = minf(least, v.z)
	return least


func _carry() -> void:
	var stage := _stage("stoat")
	var all: Node3D = stage.get_meta(&"all")
	var rig := Node3D.new()
	stage.add_child(rig)
	rig.rotation.y = 1.0
	stage.people[3] = rig
	var c := RealBays.state("stoat")
	_of(c, "Cooler").out = true
	c.loose.append(RealBays.loose(1, "Cooler", "Ostrell", 1, Vector3(0.5, -0.9, 1.9), 3, true))
	c.loose.append(RealBays.loose(2, "Tanks", "Harrow", 4, Vector3(-0.5, -0.9, 1.9)))
	all.show_state(c)
	var node: Node3D = stage.units.get(c.loose[0].carry)
	ok(node != null and node.get_parent() == rig and node.visible, "what somebody holds is in their hands")
	for side: String in ["left", "right"]:
		var hand := UnitLook.hand(node, side)
		ok(signf(hand.origin.x) == (-1.0 if side == "left" else 1.0) and absf(hand.origin.y - 0.98) < 0.05 and hand.origin.z < -0.15 and hand.origin.z > -0.35, "the %s one on its bar, before the belt: %s" % [side, hand.origin])
		ok((-hand.basis.y).x * hand.origin.x < 0.0 and hand.basis.is_equal_approx(hand.basis.orthonormalized()), "palms inwards")
	ok(all.loose[2].node.scale.x > 1.5, "a big one is drawn big")
	# Put down, it keeps facing as it was carried.
	var again := c.duplicate(true)
	again.loose[0].held = null
	again.loose[0].mine = false
	all.show_state(again)
	node = all.loose[1].node
	ok(stage.units.is_empty() and node.get_parent() != rig and absf(angle_difference(node.rotation.y, 1.0)) < 0.01, "and then lies on the deck, its handles to them")
	stage.ships[7].set_aboard(false)
	all.ui = load("res://ui/ui_root.gd").new()
	all._process(0.01)
	ok(all._root == null or not all._root.visible, "nothing is drawn of it from outside")
	all.ui.free()
	stage.free()


func _prompts() -> void:
	var stage := _stage("stoat")
	var hands: RefCounted = load("res://boot/hands.gd").new(stage)
	var c := RealBays.state("stoat")
	c.merge({"role": "", "repairs": [{"at": Vector3(1, -0.9, 2), "reach": 1.6, "near": true, "text": "Swap a fuse for the cooler", "order": {"type": "FixHere"}}]})
	var act := func(text: String) -> Dictionary: return {"text": text, "order": {"type": "Order", "value": text}}
	_of(c, "Cooler").acts = [act.call("Open the cooler hatch")]
	_of(c, "Shield").acts = [act.call("Pull out the shield generator"), act.call("Shut the shield generator hatch")]
	var me := {"id": 3, "context": "foot", "combat": c, "pose": {"frame": {"type": "Interior", "value": 7}, "pos": [0.0, -0.9, 2.0], "rot": [0.0, 0.0, 0.0, 1.0]},
		"person": {"stance": "Stand", "carrying": null, "look_yaw": 0.0}}
	var feet := Vector3(0, -0.9, 2)
	var eye := func(kind: String) -> Transform3D: return Transform3D(Basis(), feet + Vector3(0, 1.6, 0)).looking_at(_of(c, kind).hatch.at)
	var texts := func(out: Array) -> Array: return out.map(func(p: Dictionary) -> String: return p.action + ": " + p.text)
	var only := func(key: String) -> Callable: return func(a: String) -> bool: return a == key
	var seen: Array = texts.call(hands.look(me, 7, feet, eye.call("Cooler")))
	ok(seen == ["use: Open the cooler hatch"], "the hatch looked at: %s" % [seen])
	seen = texts.call(hands.look(me, 7, feet, eye.call("Shield")))
	ok(seen == ["use: Pull out the shield generator", "bay_other: Shut the shield generator hatch"], "turned round, the other one: %s" % [seen])
	ok(hands.press(me, 7, only.call("bay_other")) == {"order": _of(c, "Shield").acts[1].order}, "the second button does the second thing")
	ok(hands.press(me, 7, only.call("use")) == {"order": _of(c, "Shield").acts[0].order}, "and the first the first")
	# Of two close together the one in the middle of the view wins.
	_of(c, "Tanks").hatch.at = _of(c, "Cooler").hatch.at + Vector3(0, 0.25, 0)
	_of(c, "Tanks").acts = [act.call("Open the tanks hatch")]
	ok(hands.look(me, 7, feet, eye.call("Tanks"))[0].text == "Open the tanks hatch" and hands.look(me, 7, feet, eye.call("Cooler"))[0].text == "Open the cooler hatch", "the best aimed of two")
	# Not at a hatch: as it was before there were any.
	var away := Transform3D(Basis(), feet + Vector3(0, 1.6, 0)).looking_at(Vector3(1.1, 0.7, 2.0))
	_of(c, "Tanks").acts = []
	ok(hands.look(me, 7, feet, away)[0].text == "Swap a fuse for the cooler", "looking elsewhere, what needs mending: %s" % [hands.use])
	# While at work nothing is offered at bays.
	c.doing = {"text": "Open the cooler hatch", "left": 0.5}
	ok(hands.look(me, 7, feet, eye.call("Cooler")).is_empty(), "nothing while at work: %s" % [hands.use])
	c.doing = null
	# Units at the feet. What needs mending beside one does not hide it.
	c.loose = [RealBays.loose(1, "Cooler", "Harrow", 1, Vector3(0, -0.9, 1.0))]
	var down := Transform3D(Basis(), feet + Vector3(0, 1.6, 0)).looking_at(Vector3(0, -0.9, 1.0))
	ok(hands.look(me, 7, feet, down)[0].text == "Pick up the cooler" and hands.press(me, 7, only.call("use")) == {"order": c.loose[0].order}, "a unit at the feet: %s" % [hands.use])
	c.repairs = []
	c.loose[0].part.heavy = true
	ok(hands.use != {} and not hands.look(me, 7, feet, down).any(func(p: Dictionary) -> bool: return p.text.begins_with("Pick up")), "a heavy one is for the crane")
	c.loose[0].part.heavy = false
	# One in the hands.
	c.loose[0].held = 3
	c.carried = {"id": 1, "name": "Cooler", "kind": "Cooler"}
	me.person.carrying = c.loose[0].carry
	_of(c, "Cooler").acts = [act.call("Fit the cooler"), act.call("Shut the cooler hatch")]
	seen = texts.call(hands.look(me, 7, feet, eye.call("Cooler")))
	ok(seen == ["use: Fit the cooler", "bay_other: Shut the cooler hatch", "put_down: Put down"], "with it in the hands: %s" % [seen])
	seen = texts.call(hands.look(me, 7, feet, down))
	ok("put_down: Put down" in seen and not seen.any(func(s: String) -> bool: return s.begins_with("strap")), "it is put down and not strapped: %s" % [seen])
	var put: Dictionary = hands.press(me, 7, only.call("put_down"))
	ok(put.order.type == "Order" and put.order.value.type == "PutDown" and (put.order.value.value as Vector3).is_equal_approx(Vector3(0, -0.9, 1.1)), "0.9 m in front of the feet, in the ship's axes: %s" % put)
	ok(hands.press(me, 7, only.call("strap")).is_empty(), "no strap")
	# The same with a crate is as it always was.
	c.carried = null
	me.person.carrying = 99
	seen = texts.call(hands.look(me, 7, feet, eye.call("Cooler")))
	ok(seen.slice(0, 2) == ["strap: Strap it down", "put_down: Put down"] and hands.press(me, 7, only.call("put_down")).type == "Place", "a crate: %s" % [seen])
	stage.free()


## All eight hatches of a real ship.
func _fleet(ship: String) -> void:
	var stage := _stage(ship)
	var all: Node3D = stage.get_meta(&"all")
	var c := RealBays.state(ship)
	all.show_state(c)
	ok(all.bays.size() == 8, "%s has eight hatches: %d" % [ship, all.bays.size()])
	for b: Dictionary in c.bays:
		var bay: Object = all.bays.get(b.kind)
		if bay == null:
			continue
		ok(bay.unit != null and bay.hatch.get_meta(&"maker") != "" and absf(bay.place.basis.determinant() - 1.0) < 0.01, "%s %s is whole" % [ship, b.kind])
		ok(bay.place.has_node("housing") == (b.hatch.deep > 0.0) and (b.hatch.foot == 0.0 or b.hatch.deep > 0.0), "%s %s has its housing" % [ship, b.kind])
	stage.free()
