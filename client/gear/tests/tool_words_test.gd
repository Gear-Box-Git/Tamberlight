## godot --headless --path client -s res://gear/tests/tool_words_test.gd
## Every refusal and every kind of reading has words, and a beam ends where its crate is.
extends SceneTree

var failed := 0


func _initialize() -> void:
	_run.call_deferred()


func expect(what: Variant, wanted: Variant) -> void:
	if what != wanted:
		failed += 1
		printerr("FAIL got %s, wanted %s" % [what, wanted])


func lines(r: Dictionary) -> Array:
	return ToolWords.reading(r)["lines"].map(func(l: Array) -> String: return l[0])


func _run() -> void:
	var source := FileAccess.get_file_as_string("res://../crates/tl-core/src/tool.rs")
	var all := source.get_slice("pub enum ToolNo {", 1).get_slice("}", 0)
	for line in all.split("\n"):
		var name := line.strip_edges().trim_suffix(",")
		if name != "" and not name.begins_with("//"):
			expect(ToolWords.NO.has(name), true)
	var crate := {"type": "Crate", "good": "cold_medicine", "kg": 40.0, "condition": 1.0, "strapped": true, "whose": {"type": "YourJob", "value": "First delivery"}}
	expect(ToolWords.reading(crate)["title"], "Cold medicine")
	expect(lines(crate), [UiWords.weight(40.0), "For your job: First delivery", "In good condition", "Strapped down"])
	# The same words for every job of somebody else, whatever it carries.
	expect(lines(crate.merged({"whose": "AJob", "strapped": false}, true))[1], "Cargo of somebody's job")
	expect(lines(crate.merged({"whose": {"type": "Player", "value": "Bob"}}, true))[1], "Belongs to Bob")
	var person := {"type": "Person", "name": "Bob", "you": false, "worst": ["LeftLeg", 0.4], "bleeding": true, "torn": true, "life": "Down"}
	expect(lines(person), ["Cannot stand", "Bleeding", "Left leg at 40%", "The suit is torn"])
	expect(lines(person.merged({"worst": null, "bleeding": false, "torn": false, "life": "Up"}, true)), ["Not hurt"])
	expect(lines(person.merged({"life": "Dead"}, true)), ["Dead"])
	expect(lines({"type": "Ship", "name": "Tern", "hull": 1.0, "holes": 0, "flaps_jammed": false, "tiles_gone": false}), ["Hull at 100%", "Nothing wrong with it"])
	expect(lines({"type": "Ship", "name": "Tern", "hull": 0.5, "holes": 2, "flaps_jammed": true, "tiles_gone": true}), ["Hull at 50%", "2 holes in the hull", "A flap is jammed", "Heat tiles are missing"])
	expect(lines({"type": "Part", "name": "LongDrive", "health": 0.7, "dead_fuses": 1, "patched": true, "spent": false}), ["Works at 70%", "1 dead fuse", "Patched. A dock can mend it fully"])
	expect(lines({"type": "Rock", "value": {"heat": 0.1, "tested": null, "drilled": 0.0, "ready": false, "gone": false}}), ["Not tested yet. The drill does that"])
	# A name here would load before there is a Game.
	var tools: GDScript = load("res://gear/tool_root.gd")
	for to: Vector3 in [Vector3(1, 2, 3), Vector3(2, 0, 0), Vector3(0, -3, 0), Vector3(0.0, 0.0, 0.0)]:
		var line: Transform3D = tools.between(Vector3.ZERO, to)
		expect((line * Vector3(0, 0.5, 0)).distance_to(to) < 0.002 and (line * Vector3(0, -0.5, 0)).length() < 0.002, true)
		expect(absf(line.basis.x.length() - 1.0) < 0.01 and absf(line.basis.x.dot(line.basis.y)) < 0.01, true)
	print("tool words: %d failed" % failed)
	quit(1 if failed else 0)
