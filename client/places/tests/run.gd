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
	print("FAILED: %d" % failed if failed else "all passed, %d people" % people)
	quit(1 if failed else 0)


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
