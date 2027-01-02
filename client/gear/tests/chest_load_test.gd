## godot --headless --path client -s res://gear/tests/chest_load_test.gd
## What hangs on a chest plate: a place for every loop on every plate, on its front, and only what is said to be there.
extends SceneTree

var _wrong := 0


func _initialize() -> void:
	await process_frame
	for maker: String in ["ostrell", "harrow", "dray", "reefwright", "calloway"]:
		for weight: String in ["light", "medium", "heavy"]:
			var places := ChestLoad.mounts(maker, weight)
			_check(places.size() == ChestLoad.PLACES[weight], "%s %s has %d places" % [maker, weight, places.size()])
			for i in places.size():
				var at := places[i]
				_check(at.z < -0.12 and at.z > -0.3 and absf(at.x) < 0.17, "%s %s: loop %d is on the front of the plate, not at %s" % [maker, weight, i, at])
				for j in i:
					_check(absf(at.x - places[j].x) > 0.03 or absf(at.y - places[j].y) > 0.07, "%s %s: loops %d and %d lie over each other" % [maker, weight, i, j])
	var loops := ["mag:ostrell_p9", "mag:dray_courier", "ostrell_frag", "dressing"]
	var made := ChestLoad.make("dray", "light", loops)
	_check(_loops(made).size() == 4, "one thing to a loop: %d" % _loops(made).size())
	_drawn(made)
	made.free()
	var fewer := ChestLoad.make("dray", "light", loops.slice(1))
	_check(_loops(fewer).size() == 3 and str(_loops(fewer)[0].name) == "loop0_mag_dray_courier", "what is used up is gone, and the rest move along")
	fewer.free()
	var over := ChestLoad.make("dray", "light", range(20).map(func(_i: int) -> String: return "dressing"))
	_check(_loops(over).size() == 8, "never more than there are loops")
	over.free()
	print("chest load: %d wrong" % _wrong)
	quit(1 if _wrong else 0)


func _loops(made: Node3D) -> Array:
	return made.get_children().filter(func(n: Node) -> bool: return str(n.name).begins_with("loop"))


## Near by it is pouches with something in them, in our own materials (a model that is not dressed shows its wear
## masks as green and blue), and from far away plain blocks.
func _drawn(made: Node3D) -> void:
	var near := made.get_node_or_null("near") as MeshInstance3D
	var far := made.get_node_or_null("far") as MeshInstance3D
	_check(near != null and far != null, "drawn near and far")
	if near == null or far == null:
		return
	for mesh: MeshInstance3D in [near, far]:
		for i in mesh.mesh.get_surface_count():
			_check(mesh.get_active_material(i) is ShaderMaterial, "%s: surface %d wears one of our materials" % [mesh.name, i])
	_check(near.mesh.get_faces().size() / 3 > 2000 and far.mesh.get_faces().size() / 3 < 200, "sewn pouches near and blocks far: %d and %d triangles" % [near.mesh.get_faces().size() / 3, far.mesh.get_faces().size() / 3])
	_check(is_equal_approx(near.visibility_range_end, far.visibility_range_begin), "one takes over where the other ends")


func _check(ok: bool, what: String) -> void:
	if not ok:
		_wrong += 1
		printerr("FAIL " + what)
