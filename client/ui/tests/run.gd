extends SceneTree
## godot --headless --path client -s res://ui/tests/run.gd [-- name]
## Exits 1 if anything fails, or if a test file does not load.

## A script error stops a test half way without failing it, so errors are counted too.
class Errors:
	extends Logger
	var seen: Array[String] = []
	func _log_error(_function: String, file: String, line: int, code: String, rationale: String, _notify: bool, type: int, _trace: Array[ScriptBacktrace]) -> void:
		if type != ERROR_TYPE_WARNING:
			seen.append("%s:%d %s %s" % [file, line, code, rationale])


func _initialize() -> void:
	_run.call_deferred()


func _run() -> void:
	# Tests must never touch the player's own settings.
	UiSettings.shared().path = "user://test_settings.cfg"
	UiBindings.shared().path = "user://test_settings.cfg"
	OS.low_processor_usage_mode_sleep_usec = 1 # with no window every frame would rest, which takes longer than the tests
	var errors := Errors.new()
	OS.add_logger(errors)
	var only := OS.get_cmdline_user_args()
	var ran := 0
	var bad := 0
	for f in DirAccess.get_files_at("res://ui/tests"):
		if not f.begins_with("test_") or not f.ends_with(".gd"):
			continue
		var script: GDScript = load("res://ui/tests/" + f)
		if script == null or not script.can_instantiate():
			printerr("FAIL %s does not load" % f)
			bad += 1
			continue
		for m in script.get_script_method_list():
			var name: String = m["name"]
			if not name.begins_with("test_") or (not only.is_empty() and not (name in only or f.trim_suffix(".gd") in only)):
				continue
			UiSettings.shared().reset()
			for d in UiBindings.DEVICES:
				UiBindings.shared().reset(d)
			var t: UiTest = script.new()
			t.tree = self
			var began := Time.get_ticks_msec()
			await t.call(name)
			if OS.has_environment("TIMES"): print("%6.1f s  %s" % [(Time.get_ticks_msec() - began) / 1000.0, name])
			await process_frame
			ran += 1
			t.failures.append_array(errors.seen)
			errors.seen.clear()
			for why in t.failures:
				printerr("FAIL %s.%s  %s" % [f, name, why])
			bad += 1 if not t.failures.is_empty() else 0
	print("%d interface tests, %d failed" % [ran, bad])
	quit(1 if bad > 0 or ran == 0 else 0)
