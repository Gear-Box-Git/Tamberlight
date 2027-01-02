## godot --headless --path client -s res://gear/tests/suit_collar_test.gd
## The open neck of a suit on every body: a soft seal from the ring to the neck with no gap at either end, only while
## the helmet is off, and a lamp that is held by the ring whether the helmet is on or not.
extends SceneTree

## Measured to the nearest corner of a mesh, and those are up to 2 cm apart.
const GAP := 0.016

var _wrong := 0


func _initialize() -> void:
	await process_frame
	for body: String in BodyFit.PEOPLE:
		_body(body)
	_stand()
	print("suit collar: %d wrong" % _wrong)
	quit(1 if _wrong else 0)


func _check(ok: bool, what: String) -> void:
	if not ok:
		_wrong += 1
		printerr("FAIL " + what)


func _body(body: String) -> void:
	var rig := PersonRig.new()
	root.add_child(rig)
	_check(rig.set_look("res://assets/character/%s.glb" % body, "res://assets/character/suit_dray_%s.glb" % body, false), body + ": no such person")
	var collar := SuitCollar.wear(rig)
	_check(SuitCollar.wear(rig) == collar, body + ": a second collar")
	var bones := rig.get_skeleton()
	var ring := _vertices(bones.get_node("ring_neck"))
	var neck := _vertices(bones.get_node("suit_skin"))
	neck.append_array(ring)
	var seal := _vertices(collar.seal)
	_check(seal.size() > 300, body + ": no seal")
	var rows := SuitCollar.ROWS + 1
	for i in SuitCollar.STEPS:
		_check(_off(seal[i * rows], ring) < GAP, "%s: the seal is %.3f m off the ring at step %d" % [body, _off(seal[i * rows], ring), i])
		_check(_off(seal[i * rows + rows - 3], neck) < GAP * 1.75, "%s: the seal is %.3f m off the neck at step %d" % [body, _off(seal[i * rows + rows - 3], neck), i])
	# Held by the ring, pointing ahead, helmet or no helmet.
	var hold := collar.lamp.get_child(0) as Node3D
	var at := bones.get_bone_global_rest(bones.find_bone("spine_03")) * hold.position
	_check(_off(at, ring) < 0.004, "%s: the lamp at %s is off the ring" % [body, at])
	_check(collar.seal.visible and collar.lamp.visible, body + ": helmet off, and no seal or no lamp")
	var ahead := collar.lamp.beam()
	_check((-ahead.basis.z).angle_to(Vector3.FORWARD) < 0.2, "%s: the lamp points to %s" % [body, -ahead.basis.z])
	rig.set_helmet(true)
	collar.step()
	_check(not collar.seal.visible and collar.lamp.visible, body + ": helmet on, and the seal shows or the lamp is gone")
	_check(collar.lamp.beam().is_equal_approx(ahead), body + ": the helmet moves the lamp")
	rig.set_helmet(false)
	# Everyday clothes hide the ring. Nothing stays in the air.
	rig.set_covered(PackedStringArray(["ring_neck"]))
	collar.step()
	_check(not collar.seal.visible and not collar.lamp.visible, body + ": the suit is off and its collar is not")
	rig.set_covered(PackedStringArray())
	rig.light_layer = 4
	collar.step()
	_check(collar.seal.layers == 4 and collar.seal.visible, body + ": not lit like its wearer")
	# Somebody else's body from here on.
	var other := "body_f" if body != "body_f" else "body_m"
	rig.set_look("res://assets/character/%s.glb" % other, "res://assets/character/suit_dray_%s.glb" % other, false)
	collar.step()
	_check(is_instance_valid(collar.lamp) and rig.get_skeleton().is_ancestor_of(collar.lamp) and rig.get_skeleton().is_ancestor_of(collar.seal), body + ": a new body has no collar")
	collar.lamp.shine(true)
	_check(collar.lamp.lit, body + ": the lamp stays dark")
	rig.free()


## A suit in a shop window has the lamp too.
func _stand() -> void:
	var suit := (load("res://assets/character/suit_dray_body_m_lod1.glb") as PackedScene).instantiate()
	root.add_child(suit)
	_check(SuitCollar.lamp_on(suit.find_children("*", "Skeleton3D", true, false)[0]) != null, "no lamp on an empty suit")
	suit.free()


static func _vertices(m: MeshInstance3D) -> PackedVector3Array:
	var out := PackedVector3Array()
	for s in m.mesh.get_surface_count():
		out.append_array(m.mesh.surface_get_arrays(s)[Mesh.ARRAY_VERTEX])
	return out


static func _off(p: Vector3, all: PackedVector3Array) -> float:
	var best := INF
	for q in all:
		best = minf(best, p.distance_squared_to(q))
	return sqrt(best)
