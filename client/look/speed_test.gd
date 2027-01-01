class_name SpeedTest
extends Node3D
## F5, or Y on a controller, on the title screen. Flies the camera through the fixed views of SpeedViews, times each for a few seconds and
## writes speed-test.txt beside the game, then goes back to the title. The same views every time, so two
## computers, or two versions of the game, can be compared. It holds nothing about the player.

const FILE := "speed-test.txt"
const SCENE := "res://look/speed_test.tscn"
const SHOW := ["hangar", "cockpit", "hold", "outside_ring", "ships_22", "pad", "street", "street_full", "city"]
const HEAD := "%-14s %7s %8s %8s %8s %8s %8s %7s %10s %6s %8s" % ["view", "fps", "slow_fps", "worst_ms", "gpu_ms", "cpu_ms", "code_ms", "draws", "triangles", "lamps", "video_MB"]

signal finished(report: String)

## Whether it was started with a controller in hand, for the words.
static var pad := false

## Seconds before the timing starts, for lamps' shadows and rooms to settle, and then timed.
var settle := 1.5
var timed := 4.0
var views: Array = SHOW
var write_file := true
var back := true  ## to the title when done

var _stage := SpeedViews.new()
var _cam := Camera3D.new()
var _world: Node3D
var _words := Label.new()
var _clock := 0.0
var _home := Transform3D()
var _began := 0
var _code := 0.0
var _live := false
var _now := ""  # the view on screen
var _sync := DisplayServer.window_get_vsync_mode()


## F5 starts it wherever nobody is playing, as it always has. A controller's Y only on the title screen.
static func asked(event: InputEvent, screen: String) -> bool:
	if event is InputEventKey:
		return event.pressed and not event.echo and event.keycode == KEY_F5
	return screen == "title" and event is InputEventJoypadButton and event.pressed and event.button_index == JOY_BUTTON_Y \
			and (Input.is_joy_known(event.device) or event.has_meta("pad"))


static func stops_with() -> String:
	return "B" if pad else "Esc"


func _ready() -> void:
	process_priority = -1000
	_world = load("res://world/world.tscn").instantiate()
	add_child(_world)
	add_child(_stage)
	FrameLog.begin(get_tree()).place = _where
	_cam.near = 0.05
	_cam.far = 1_000_000.0
	_cam.keep_aspect = Camera3D.KEEP_WIDTH
	add_child(_cam)
	_cam.make_current()
	Quality.shared().apply_to(get_viewport())
	for arg in OS.get_cmdline_user_args():  # --speed-test=hangar,hold does those views and quits
		if arg.begins_with("--speed-test"):
			if arg.contains("="):
				views = Array(arg.get_slice("=", 1).split(","))
			finished.connect(func(_r: String) -> void: get_tree().quit())
	var look := Look.new()
	look.world = _world
	add_child(look)
	var last := Last.new()
	last.process_priority = 1000
	last.test = self
	add_child(last)
	var over := CanvasLayer.new()
	over.layer = 50
	_words.position = Vector2(40, 30)
	_words.add_theme_font_size_override("font_size", 26)
	_words.add_theme_color_override("font_outline_color", Color.BLACK)
	_words.add_theme_constant_override("outline_size", 8)
	over.add_child(_words)
	add_child(over)
	_run()


## For the log, which outlives this scene. Not a lambda: one of those can count as valid when its scene is gone, as soon
## as something else lies where that was in memory.
func _where() -> String:
	return "speed test\t%s\t" % _now


## Timed after everything else in the frame, so the difference is what the game's own code took.
class Last:
	extends Node
	var test: SpeedTest

	func _process(_dt: float) -> void:
		test._code += (Time.get_ticks_usec() - test._began) / 1000.0


func _process(dt: float) -> void:
	_began = Time.get_ticks_usec()
	if not _live:
		return
	_clock += dt
	# A slow look from side to side, because a still picture hides what comes into view.
	_cam.global_transform = _home * Transform3D(Basis(Vector3.UP, sin(_clock * 0.9) * 0.2))
	_stage.run(_clock, dt, _cam.global_position)
	_world.global_position = _cam.global_position
	_world.callv("set_view", _stage.where(_cam.global_position) + [_clock])


func _unhandled_input(event: InputEvent) -> void:
	if event.is_action_pressed("ui_cancel"):
		_leave()


func _run() -> void:
	var view := get_viewport().get_viewport_rid()
	RenderingServer.viewport_set_measure_render_time(view, true)
	var version := OS.get_executable_path().get_base_dir().path_join("version.txt")
	var lines: Array[String] = ["", "Speed test, %s, %s, %s, %dx%d, graphics %s" % [FileAccess.get_file_as_string(version).strip_edges() if FileAccess.file_exists(version) else "from source",
		RenderingServer.get_video_adapter_name(), OS.get_processor_name(), get_window().size.x, get_window().size.y, Quality.shared().preset()], HEAD]
	for i in views.size():
		var name: String = views[i]
		_live = false
		_now = name
		_words.text = "Speed test, %d of %d. Getting the next view ready. %s stops it." % [i + 1, views.size(), stops_with()]
		await get_tree().process_frame
		await get_tree().process_frame
		if not is_inside_tree():
			return
		_stage.build(name)
		_stage.show_view(name, _cam)
		_home = _cam.global_transform
		_clock = 0.0
		_live = true
		await _wait_for_ground()
		DisplayServer.window_set_vsync_mode(DisplayServer.VSYNC_DISABLED)  # or no view would show more than the screen can
		_words.text = "Speed test, %d of %d. Please leave the controls alone. %s stops it." % [i + 1, views.size(), stops_with()]
		var line: String = await _time(name, view)
		DisplayServer.window_set_vsync_mode(_sync)
		if line == "":
			return
		lines.append(line)
	var report := "\n".join(lines)
	print(report)
	if write_file:
		_write(report)
	finished.emit(report)
	_words.text = report.strip_edges() + "\n\nSaved in %s. Press %s for the title." % [FILE, stops_with()]
	_words.add_theme_font_override("font", _even())
	_words.add_theme_font_size_override("font_size", 18)


func _even() -> Font:
	var f := SystemFont.new()
	f.font_names = ["Consolas", "Courier New", "monospace"]
	return f


func _wait_for_ground() -> void:
	var quiet := 0
	while quiet < 3 and is_inside_tree():
		await get_tree().process_frame
		quiet = quiet + 1 if _world.surroundings.unfinished == 0 else 0


## One line of the table. Empty if the player has left.
func _time(name: String, view: RID) -> String:
	var until := Time.get_ticks_usec() + int(settle * 1e6)
	while Time.get_ticks_usec() < until:
		await get_tree().process_frame
		if not is_inside_tree():
			return ""
	var ms: PackedFloat64Array = []
	var gpu := 0.0
	var cpu := 0.0
	var most := {"draws": 0, "triangles": 0, "video MB": 0}
	_code = 0.0
	var last := Time.get_ticks_usec()
	until = last + int(timed * 1e6)
	while last < until or ms.size() < 3:
		await get_tree().process_frame
		if not is_inside_tree():
			return ""
		var now := Time.get_ticks_usec()
		ms.append((now - last) / 1000.0)
		last = now
		gpu += RenderingServer.viewport_get_measured_render_time_gpu(view)
		cpu += RenderingServer.viewport_get_measured_render_time_cpu(view)
		var seen := ViewCount.cheap(get_viewport())
		for k: String in most:
			most[k] = maxi(most[k], seen[k])
	var n := ms.size()
	var sum := 0.0
	for m in ms:
		sum += m
	ms.sort()
	var slow := 0.0
	var tail := ms.slice(n - maxi(1, n / 100))
	for m in tail:
		slow += m / tail.size()
	return "%-14s %7.1f %8.1f %8.1f %8.2f %8.2f %8.2f %7d %10d %6d %8d" % [name, 1000.0 * n / sum, 1000.0 / slow, ms[n - 1], gpu / n, cpu / n, _code / n,
		most["draws"], most["triangles"], ViewCount.lamps(get_viewport())["lamps"], most["video MB"]]


func _exit_tree() -> void:
	DisplayServer.window_set_vsync_mode(_sync)


func _leave() -> void:
	if back:
		get_tree().change_scene_to_file.call_deferred("res://boot/boot.tscn")


func _write(report: String) -> void:
	var beside := OS.get_executable_path().get_base_dir().path_join(FILE)
	var file: FileAccess
	for path: String in [beside, "user://" + FILE]:
		if path.begins_with("user") or not OS.has_feature("editor"):
			file = FileAccess.open(path, FileAccess.READ_WRITE if FileAccess.file_exists(path) else FileAccess.WRITE)
		if file:
			file.seek_end()
			file.store_line(report)
			return
	push_warning("could not write " + FILE)
