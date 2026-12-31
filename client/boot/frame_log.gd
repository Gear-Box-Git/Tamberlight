class_name FrameLog
extends Node
## Writes how fast the game draws to frame-rate.txt, beside the game, one line every ten seconds.
## It holds the computer's parts and the numbers below, and nothing about the player.
## quality is one digit from 0 (Low) to 3 (Ultra) for each of Quality.PARTS, in order.

const EVERY := 10.0
const FILE := "frame-rate.txt"

## Says where the player is, in the last three columns.
var place: Callable
var _file: FileAccess
var _frames: PackedFloat64Array = []
var _spent := 0.0
var _last := 0
var _gpu := 0.0
var _cpu := 0.0


func _ready() -> void:
	process_mode = PROCESS_MODE_ALWAYS
	var beside := OS.get_executable_path().get_base_dir()
	if not OS.has_feature("editor"):
		_file = FileAccess.open(beside.path_join(FILE), FileAccess.WRITE)
	if _file == null: # a folder we may not write to, or the project itself
		_file = FileAccess.open("user://" + FILE, FileAccess.WRITE)
	if _file == null:
		push_warning("no frame rate log: " + error_string(FileAccess.get_open_error()))
		queue_free()
		return
	RenderingServer.viewport_set_measure_render_time(get_viewport().get_viewport_rid(), true)
	var version := FileAccess.get_file_as_string(beside.path_join("version.txt")).strip_edges() if FileAccess.file_exists(beside.path_join("version.txt")) else "from source"
	var gib := float(OS.get_memory_info()["physical"]) / pow(2, 30)
	for line: String in [
		"Tamberlight " + version,
		"Graphics card: %s (%s), %s" % [RenderingServer.get_video_adapter_name(), RenderingServer.get_video_adapter_vendor(), RenderingServer.get_video_adapter_api_version()],
		"Processor: %s, %d threads. Memory: %.0f GB" % [OS.get_processor_name(), OS.get_processor_count(), gib],
		"System: %s %s" % [OS.get_name(), OS.get_version()],
		"",
		"at_s\tfps\tslowest_1%_fps\tworst_ms\tgpu_ms\tcpu_ms\tvideo_MB\tdraws\tsize\tvsync\tquality\tplace\tview\tposition"]:
		_file.store_line(line)
	_file.flush()


func _process(_dt: float) -> void:
	# Measured here because the engine's own delta is smoothed and capped.
	var now := Time.get_ticks_usec()
	if _last == 0:
		_last = now
		return
	var ms := (now - _last) / 1000.0
	_last = now
	_frames.append(ms)
	_spent += ms / 1000.0
	var view := get_viewport().get_viewport_rid()
	_gpu += RenderingServer.viewport_get_measured_render_time_gpu(view)
	_cpu += RenderingServer.viewport_get_measured_render_time_cpu(view)
	if _spent >= EVERY:
		_write()


func _exit_tree() -> void:
	if _file != null and _spent > 1.0:
		_write()


func _write() -> void:
	var n := _frames.size()
	_frames.sort()
	var slow := _frames.slice(n - maxi(1, n / 100))
	var slow_ms := 0.0
	for ms in slow:
		slow_ms += ms / slow.size()
	var info := RenderingServer.get_rendering_info
	var size := Vector2(get_window().size) * get_viewport().scaling_3d_scale
	_file.store_line("%d\t%.1f\t%.1f\t%.1f\t%.2f\t%.2f\t%d\t%d\t%dx%d\t%s\t%s\t%s" % [
		Time.get_ticks_msec() / 1000, n / _spent, 1000.0 / slow_ms, _frames[n - 1], _gpu / n, _cpu / n,
		info.call(RenderingServer.RENDERING_INFO_VIDEO_MEM_USED) / 1048576, info.call(RenderingServer.RENDERING_INFO_TOTAL_DRAW_CALLS_IN_FRAME),
		size.x, size.y, "on" if DisplayServer.window_get_vsync_mode() != DisplayServer.VSYNC_DISABLED else "off",
		"".join(Quality.PARTS.map(func(p: String) -> String: return str(Quality.level(p)))), place.call()])
	_file.flush()
	_frames.clear()
	_spent = 0.0
	_gpu = 0.0
	_cpu = 0.0
