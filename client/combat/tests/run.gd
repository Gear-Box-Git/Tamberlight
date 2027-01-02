extends SceneTree
## godot --headless --path client -s res://combat/tests/run.gd
## Fire in the rooms of a ship, and marks that must not paint smoke.

var wrong := 0
var seen := 0


func ok(right: bool, what: String) -> void:
	seen += 1
	if not right:
		wrong += 1
		printerr("not so: ", what)


func _initialize() -> void:
	_fires()
	_marks()
	print("combat: %d checks, %d wrong" % [seen, wrong])
	quit(1 if wrong else 0)


func _room(fire: float) -> Dictionary:
	return {"at": Vector3(0, 1, 0), "half": Vector3(2, 1, 4), "fire": fire}


func _fires() -> void:
	var f := CombatFires.new()
	f.show_rooms([_room(0.5), _room(0.0)], Transform3D.IDENTITY, 0.0)
	ok(f._flames.visible_instance_count > 0, "a burning room shows flames")
	ok(f._lights[0].visible and not f._lights[1].visible, "and one light, with none for the room that does not burn")
	ok(f.flame_of(1) == null and f.flame_of(7) == null, "no smoke rises where nothing burns")
	for n in 20:
		var top: Vector3 = f.flame_of(0)
		ok(top.y > 0.0 and top.y < 2.0 and absf(top.x) < 2.0 and absf(top.z) < 4.0, "smoke starts at a flame, inside the room")
	# A fire that grows or dies has no flame that is there or gone all at once.
	var before := 0.0
	for step in 200:
		f.show_rooms([_room(0.03 + step * 0.004)], Transform3D.IDENTITY, 0.0)
		var all := 0.0
		for n in f._flames.visible_instance_count:
			all += f._flames.get_instance_color(n).g
		ok(step == 0 or all >= before - 0.01 and all - before < 0.25, "flames come in little by little")
		before = all
	# The old light took a new strength every picture, which flashes.
	var most := 0.0
	for n in 600:
		most = maxf(most, absf(CombatFires.waver(n / 60.0, 0).x - CombatFires.waver((n + 1) / 60.0, 0).x))
		ok(CombatFires.waver(n / 60.0, 2).abs() <= Vector3.ONE * 1.001, "the light shakes within bounds")
	ok(most < 0.25, "and never jumps between two pictures")
	f.put_out()
	ok(f._flames.visible_instance_count == 0 and not f._lights[0].visible and f.flame_of(0) == null, "put out, nothing is left")
	f.free()


## A scorch mark reaches into the ship, and once painted green hull and ribs on every puff of smoke in the hold.
func _marks() -> void:
	var air := CombatSparks.new()
	root.add_child(air)

	for b: Node in air.get_children():
		ok((b as VisualInstance3D).layers == VfxKit.AIR_LAYER, "smoke and sparks are on their own layer")
	air.free()
	ok(VfxKit.SOLID & VfxKit.AIR_LAYER == 0 and CombatScars.OUTSIDE & VfxKit.AIR_LAYER == 0, "which marks leave out")
	var mark := CombatScars.soot()
	ok(mark.cull_mask & VfxKit.AIR_LAYER == 0, "soot too")
	mark.free()
	for path in _scripts("res://"):
		var text := FileAccess.get_file_as_string(path)
		var at := text.find("Decal.new()")
		while at >= 0:
			var end := text.find("\nfunc ", at)
			ok(text.substr(at, (end if end > 0 else text.length()) - at).contains(".cull_mask = "), "%s says what its decal paints" % path)
			at = text.find("Decal.new()", at + 1)


func _scripts(folder: String) -> PackedStringArray:
	var out := PackedStringArray()
	for d in DirAccess.get_directories_at(folder):
		if not d.begins_with(".") and d != "tests":
			out.append_array(_scripts(folder.path_join(d)))
	for f in DirAccess.get_files_at(folder):
		if f.ends_with(".gd"):
			out.append(folder.path_join(f))
	return out
