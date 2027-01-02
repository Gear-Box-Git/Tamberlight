## Runs every gear test, each in a Godot of its own because each one is a whole main loop. Import the project first.
##   godot --headless --path client -s res://gear/tests/run.gd
extends SceneTree


func _initialize() -> void:
	var failed := 0
	var ran := 0
	for file in DirAccess.get_files_at("res://gear/tests"):
		if not file.ends_with("_test.gd"):
			continue
		ran += 1
		var said: Array = []
		# People and the moves of a gun's pieces need even frames, so that a busy machine does not look like a jump.
		var even: Array = ["--fixed-fps", "60"] if file in ["gun_handling_test.gd", "gun_model_test.gd"] else []
		var code := OS.execute(OS.get_executable_path(), even + ["--headless", "--path", ProjectSettings.globalize_path("res://"), "-s", "res://gear/tests/" + file], said, true)
		print("%s\n%s" % [file, "".join(said).strip_edges()])
		# A broken script stops a test early, and Godot still ends well.
		if code != 0 or "SCRIPT ERROR" in "".join(said):
			failed += 1
			printerr("FAIL %s ended with %d" % [file, code])
	print("gear: %d tests, %d failed" % [ran, failed])
	quit(1 if failed or ran < 3 else 0)
