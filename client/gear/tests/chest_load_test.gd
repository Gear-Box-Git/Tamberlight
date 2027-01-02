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
	_check(made.get_child_count() == 4, "one thing to a loop: %d" % made.get_child_count())
	for loop: Node3D in made.get_children():
		var meshes := loop.find_children("*", "MeshInstance3D", true, false)
		_check(meshes.size() >= 2, "%s shows as something in a pouch" % loop.name)
	made.free()
	var fewer := ChestLoad.make("dray", "light", loops.slice(1))
	_check(fewer.get_child_count() == 3 and str(fewer.get_child(0).name) == "loop0_mag_dray_courier", "what is used up is gone, and the rest move along")
	fewer.free()
	var over := ChestLoad.make("dray", "light", range(20).map(func(_i: int) -> String: return "dressing"))
	_check(over.get_child_count() == 8, "never more than there are loops")
	over.free()
	print("chest load: %d wrong" % _wrong)
	quit(1 if _wrong else 0)


func _check(ok: bool, what: String) -> void:
	if not ok:
		_wrong += 1
		printerr("FAIL " + what)
