extends SceneTree
## godot --headless --path client -s res://engineering/tests/run.gd
## The service hatch and its eight units: the files are whole and light, and everything that moves has room to.

const FILES := ["hatch", "unit_reactor", "unit_cooler", "unit_shield", "unit_long_drive", "unit_air_plant", "unit_scanner", "unit_engines", "unit_tanks"]
const HATCH_NODES := ["frame", "cover", "lamp", "mouth", "seat", "handle", "fuse_1", "fuse_2", "fuse_3", "fuse_4", "fuse_5", "fuse_6", "fuse_7", "fuse_8"]
const UNIT_NODES := ["hand_left", "hand_right", "patch", "plate_kind", "plate_size", "plate_maker"]

var _bad := 0
var _checks := 0


func _initialize() -> void:
	_run.call_deferred()
	# A script error stops _run half way, so never wait for ever.
	create_timer(60.0).timeout.connect(func() -> void:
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
