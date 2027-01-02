## godot --headless --path client -s res://gear/tests/work_gauge_test.gd
## The gauge says what to do at every heat of every ore, and its advice is right.
extends SceneTree

var failed := 0


func _initialize() -> void:
	_run.call_deferred()


func expect(what: Variant, wanted: Variant, where := "") -> void:
	if what != wanted:
		failed += 1
		printerr("FAIL %s got %s, wanted %s" % [where, what, wanted])


func _run() -> void:
	var game := root.get_node("/root/Game")
	for at: Array in [["candle_hill", "seam_1"], ["burrow_prospect", "seam_1"], ["harrow_pithead", "seam_1"], ["harrow_ice_rig", "seam_1"], ["windfall", "seam_1"]]:
		_ore(SeamRock.USUAL.merged(game.seam(at[0], at[1]), true))
	var known := {"tested": "lampstone", "drilled": 0.0, "gone": false, "left": 2, "hands": 2}
	var s := WorkGauge.seam(known, SeamRock.USUAL, 0.5, "Cutter", 1)
	expect([s["about"], s["done"], s["known"]], ["2 crates in it, 2 of you at work", -1.0, true])
	expect(WorkGauge.seam(known.merged({"drilled": 0.5}, true), SeamRock.USUAL, 0.8, "Drill", 1)["done"], 0.5)
	# What it wants shows only once it is tested, and nothing but the time once it is empty.
	s = WorkGauge.seam(known.merged({"tested": null}, true), SeamRock.USUAL, 0.8, "Cutter", 1)
	expect([s["known"], s["ends"]], [false, -1.0])
	s = WorkGauge.seam(known.merged({"gone": true}, true), SeamRock.USUAL, 0.0, "Drill", 3)
	expect([s["say"][0], s.has("heat")], ["Back in 3 min", false])
	# No promise of what the server will not give.
	for no: String in ["scorched", "held"]:
		expect(WorkGauge.seam(known.merged({no: true}, true), SeamRock.USUAL, 0.86, "Drill", 1)["say"][0].begins_with("Crack it"), true, no)
	var source := FileAccess.get_file_as_string("res://../crates/tl-core/src/msg.rs").get_slice("pub enum Broke {", 1).get_slice("}", 0)
	for line in source.split("\n"):
		var how := line.strip_edges().trim_suffix(",")
		if how != "" and not how.begins_with("//"):
			expect(WorkGauge.broke(how, SeamRock.USUAL, 0.3).size(), 3)
	expect(WorkGauge.broke("Shattered", SeamRock.USUAL, 0.99)[0] != WorkGauge.broke("Shattered", SeamRock.USUAL, 0.3)[0], true)
	# Progress runs forwards, and a new piece of work starts from nothing.
	var gauge := WorkGauge.new()
	root.add_child(gauge)
	for i in 40:
		gauge.put({"title": "Cutting", "done": 0.5}, 0.05)
	expect(gauge._done, 0.5)
	gauge.put({"title": "Cutting", "done": 0.05}, 0.05)
	expect(gauge._done, 0.05)
	for i in 10:
		gauge.put({}, 0.05)
	expect(gauge.visible, false)
	print("work gauge: %d failed" % failed)
	quit(1 if failed else 0)


## From cold to ruined: it never says to go on past the end, and it says all of it in turn.
func _ore(lode: Dictionary) -> void:
	var state := {"tested": "x", "drilled": 0.0, "gone": false, "left": 1, "hands": 1}
	var heard := []
	for i in 101:
		var heat: float = lode["bursts"] * i / 100.0
		var say: String = WorkGauge.seam(state, lode, heat, "Cutter", 1)["say"][0]
		if say not in heard:
			heard.append(say)
		var drill: Array = WorkGauge.seam(state, lode, heat, "Drill", 1)["say"]
		expect(drill[1] in ["good", "best"], heat >= lode["low"] and heat <= lode["high"], "%s at %.2f: %s" % [lode["name"], heat, drill])
	expect(heard, ["Keep warming it", "Hot enough to crack", "Now for a clean break", "Stop, or it is ruined"], lode["name"])
