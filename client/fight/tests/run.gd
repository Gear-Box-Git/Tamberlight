extends "res://fight/tests/play.gd"
## Starts the server beside the client, and plays the first half of play.gd on it: the gun, the
## lockers, and something thrown. build.py --smoke runs this.
##   godot --headless --path client -s res://fight/tests/run.gd

var _server := {}


func _initialize() -> void:
	var exe := ProjectSettings.globalize_path("res://bin/tamberlight-server") + (".exe" if OS.get_name() == "Windows" else "")
	var save := OS.get_user_data_dir().path_join("fight_test_%d" % OS.get_process_id())
	var data := ProjectSettings.globalize_path("res://").path_join("../data")
	_server = OS.execute_with_pipe(exe, ["--port", "0", "--bind", "127.0.0.1", "--save", save, "--start", "lodgings", "--preview", "fight", "--data", data, "--with-parent"])
	var said: String = _server["stdio"].get_line() if not _server.is_empty() else ""
	if not said.begins_with("LISTENING port="):
		printerr("FAIL the server did not start: ", said)
		quit(1)
		return
	address = "127.0.0.1:" + said.get_slice("port=", 1).get_slice(" ", 0)
	_run.call_deferred()


func _done() -> void:
	OS.kill(_server["pid"])
