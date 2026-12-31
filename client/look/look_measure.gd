class_name LookMeasure
extends Node
## Finds out what each part of the picture costs on this computer, for the view on screen now.
## Press F9 in the game. It takes about 40 seconds: it turns one thing off at a time, times the graphics card,
## then tries the four presets, and adds a table to look-cost.txt beside the game.
## It holds the graphics card's name, the place and the numbers, and nothing about the player.

signal finished(report: String)

const FILE := "look-cost.txt"

## Frames left out after each change, because times arrive late and for effects that build up over time, and frames then timed.
var settle := 30
var timed := 40
var write_file := true
## Says where the player is, such as "Corrin Ring".
var place := func() -> String: return ""

var _look: Look
var _busy := false
var _was: Array = []  # [object, property, value], to put back
var _hold: Array = []  # [object, property, value], set again each frame, after Look


func _init(look: Look) -> void:
	_look = look
	process_priority = 1000


func _unhandled_key_input(event: InputEvent) -> void:
	if event is InputEventKey and event.pressed and not event.echo and event.keycode == KEY_F9:
		run()


## What to turn off, by name: [object, property, value] for each thing to set.
func parts() -> Dictionary:
	var env := _look._env
	var sun := _look._sun
	var out := {
		"corner shadows": [[env, "ssao_enabled", false]],
		"light between near surfaces": [[env, "ssil_enabled", false]],
		"mirrored scene": [[env, "ssr_enabled", false]],
		"light round the room": [[env, "sdfgi_enabled", false]],
		"light in the air": [[env, "volumetric_fog_enabled", false]],
		"glow": [[env, "glow_enabled", false]],
		"grain and corners": [[_look._lens, "visible", false]],
		"thin contact shadows": [[sun, "shadow_contact_shadows_allow", false]],
		"soft edges of the Sun's shadows": [[sun, "light_angular_distance", 0.0]],
		"blending of the Sun's shadow steps": [[sun, "directional_shadow_blend_splits", false]],
		"all the Sun's shadows": [[sun, "shadow_enabled", false]],
		"haze": [[_look.world.get_node("Haze"), "visible", false]],
	}
	var shadows := []
	var lamps := []
	var smoke := []
	for l: Light3D in get_tree().root.find_children("*", "Light3D", true, false):
		if not l is DirectionalLight3D and l.is_visible_in_tree():
			lamps.append([l, "visible", false])
			if l.shadow_enabled:
				shadows.append([l, "shadow_enabled", false])
	for p: GeometryInstance3D in get_tree().root.find_children("*", "GPUParticles3D", true, false):
		smoke.append([p, "visible", false])
	out["shadows of %d lamps" % shadows.size()] = shadows
	out["all %d lamps" % lamps.size()] = lamps
	out["smoke and dust"] = smoke
	return out


func run() -> void:
	if _busy:
		return
	_busy = true
	var view := get_viewport().get_viewport_rid()
	RenderingServer.viewport_set_measure_render_time(view, true)
	var sync := DisplayServer.window_get_vsync_mode()
	DisplayServer.window_set_vsync_mode(DisplayServer.VSYNC_DISABLED)  # or the card slows its clock and seems slower
	var opts := UiSettings.shared()
	var kept := {"graphics": opts.get_value("graphics")}
	for key: String in Quality.PRESETS:
		kept[key] = opts.get_value(key)
	if kept["graphics"] == "auto":  # or a slow view would lower the preset half way
		opts.set_value("graphics", Quality.shared().preset())

	var whole: float = await _time()
	var lines: Array[String] = ["", "%s, %s, %dx%d, graphics %s" % [RenderingServer.get_video_adapter_name(), place.call(),
		get_viewport().get_visible_rect().size.x, get_viewport().get_visible_rect().size.y, Quality.shared().preset()],
		"%7.2f ms  the whole picture" % whole, "            " + _counts()]
	var all := parts()
	for what: String in all:
		_turn_off(all[what])
		var without: float = await _time()
		_put_back()
		# Compared with the whole picture just before and just after, because a warming card drifts.
		var after: float = await _time()
		lines.append("%7.2f ms  %s" % [(whole + after) * 0.5 - without, what])
		whole = after
	lines.append("%7.2f ms  the whole picture again" % whole)
	for level in Quality.LEVELS:
		opts.set_value("graphics", level)
		lines.append("%7.2f ms  preset %s, %s" % [await _time(), level, _counts()])

	for key: String in Quality.PRESETS:
		opts.set_value(key, kept[key])
	opts.set_value("graphics", kept["graphics"])
	DisplayServer.window_set_vsync_mode(sync)
	var report := "\n".join(lines)
	print(report)
	if write_file:
		_write(report)
	_busy = false
	finished.emit(report)


func _counts() -> String:
	var got := ViewCount.of(get_viewport())
	return "%d draws, %.2f million triangles, %d lamps, %d with shadows, %d MB of video memory" % [got["draws"], got["triangles"] / 1e6, got["lamps"], got["shadow lamps"], got["video MB"]]


func _process(_dt: float) -> void:
	for h: Array in _hold:
		if is_instance_valid(h[0]):
			h[0].set(h[1], h[2])


func _turn_off(what: Array) -> void:
	for w: Array in what:
		_was.append([w[0], w[1], w[0].get(w[1])])
	_hold = what


func _put_back() -> void:
	_hold = []
	for w: Array in _was:
		if is_instance_valid(w[0]):
			w[0].set(w[1], w[2])
	_was.clear()


func _time() -> float:
	for i in settle:
		await get_tree().process_frame
	var view := get_viewport().get_viewport_rid()
	var ms: PackedFloat64Array = []
	for i in timed:
		await get_tree().process_frame
		ms.append(RenderingServer.viewport_get_measured_render_time_gpu(view))
	ms.sort()
	return ms[timed / 2]  # the middle one, so a single slow frame does not count


func _write(report: String) -> void:
	var file: FileAccess
	for path: String in [OS.get_executable_path().get_base_dir().path_join(FILE), "user://" + FILE]:
		if path.begins_with("user") or not OS.has_feature("editor"):
			file = FileAccess.open(path, FileAccess.READ_WRITE if FileAccess.file_exists(path) else FileAccess.WRITE)
		if file:
			file.seek_end()
			file.store_line(report)
			return
	push_warning("could not write " + FILE)
