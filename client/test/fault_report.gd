class_name FaultReport
extends Node
## Saves a picture of what is on screen with where it is, for telling us about a fault.
## They go in "Tamberlight faults" among the player's pictures. Nothing is sent anywhere, and nothing
## about the player is written.

const FOLDER := "Tamberlight faults"

## Where they go. Tests change it.
static var folder := OS.get_system_dir(OS.SYSTEM_DIR_PICTURES).path_join(FOLDER)

var ui: UiRoot
var _where: Callable


func _init(from: UiRoot, where: Callable) -> void:
	ui = from
	_where = where
	process_mode = PROCESS_MODE_ALWAYS


func _process(_dt: float) -> void:
	if ui.state.connected and Input.is_action_just_pressed("report"):
		save()


## Returns the picture's path, or "" if it could not be written.
func save() -> String:
	var name := Time.get_datetime_string_from_system().replace(":", "-").replace("T", " ")
	var picture := get_viewport().get_texture().get_image()
	DirAccess.make_dir_recursive_absolute(folder)
	var stem := folder.path_join(name)
	var file := FileAccess.open(stem + ".txt", FileAccess.WRITE)
	if picture == null or file == null or picture.save_png(stem + ".png") != OK:
		ui.state.notice.emit("The picture could not be saved in %s" % folder, "danger")
		return ""
	for line in lines():
		file.store_line(line)
	file.close()
	ui.state.notice.emit("Saved in your pictures, in the folder %s" % FOLDER, "good")
	return stem + ".png"


func lines() -> Array[String]:
	var beside := OS.get_executable_path().get_base_dir().path_join("version.txt")
	var out: Array[String] = [
		"Version: " + (FileAccess.get_file_as_string(beside).strip_edges() if FileAccess.file_exists(beside) else "from source"),
		"Place, view, frame and position: " + str(_where.call()).replace("\t", " | "),
		"World: " + ("test" if ui.state.testing else "single player" if ui.state.solo else "multiplayer"),
		"Graphics: %s, %s" % [RenderingServer.get_video_adapter_name(), Quality.shared().preset()],
	]
	if ui.state.context == "pilot":
		out.append("Ship: " + JSON.stringify(ui.state.ship))
	else:
		out.append("On foot: " + JSON.stringify(ui.state.person))
	return out
