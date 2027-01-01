class_name FrameLog
extends Node
## Writes how fast the game draws to frame-rate.txt, beside the game, one line every ten seconds.
## It holds the computer's parts and the numbers below, and nothing about the player.
## quality is one digit from 0 (Low) to 3 (Ultra) for each of Quality.PARTS, in order.
## A frame that takes longer than FREEZE gets a line of its own at once, starting with "freeze": how long, how many
## shaders were made in it, how much graphics memory and how many nodes it added, and what the game was doing.

const EVERY := 10.0
const FILE := "frame-rate.txt"

## Milliseconds.
const FREEZE := 50.0
## No more lines than this about freezes, on a computer where everything freezes.
const MOST_FREEZES := 400
const MADE := [RenderingServer.RENDERING_INFO_PIPELINE_COMPILATIONS_CANVAS, RenderingServer.RENDERING_INFO_PIPELINE_COMPILATIONS_MESH,
	RenderingServer.RENDERING_INFO_PIPELINE_COMPILATIONS_SURFACE, RenderingServer.RENDERING_INFO_PIPELINE_COMPILATIONS_DRAW,
	RenderingServer.RENDERING_INFO_PIPELINE_COMPILATIONS_SPECIALIZATION]

static var shared: FrameLog
static var _doing: Array = []  # [what, when it began, microseconds], since the last frame

## Says where the player is, in the last three columns. A method, never a lambda: one of those counts as valid when its maker has gone.
var place := Callable()
var freezes := 0
var _file: FileAccess
var _frames: PackedFloat64Array = []
var _spent := 0.0
var _last := 0
var _gpu := 0.0
var _cpu := 0.0
var _script := 0.0
var _began := 0
var _made := PackedInt32Array([0, 0, 0, 0, 0])  # shaders made up to the last frame, by kind
var _shaders := 0  # the same, all together
var _shaders_before := 0  # made up to the last line
var _video := 0
var _nodes := 0


## The log lasts from the first scene to the end of the game, whichever scenes come and go.
static func begin(tree: SceneTree) -> FrameLog:
	if shared == null:
		shared = FrameLog.new()
		tree.root.add_child.call_deferred(shared)
	return shared


## Names the slow work that starts now, so that a freeze can be told by what caused it.
static func doing(what: String) -> void:
	_doing.append([what, Time.get_ticks_usec()])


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
	# From before the first node's turn to after the last one's: all the scripts and Game, but no drawing.
	var first := Turn.new()
	first.process_priority = -1_000_000
	first.now = func() -> void: _began = Time.get_ticks_usec()
	add_child(first)
	var last := Turn.new()
	last.process_priority = 1_000_000
	last.now = func() -> void: _script += (Time.get_ticks_usec() - _began) / 1000.0
	add_child(last)
	RenderingServer.viewport_set_measure_render_time(get_viewport().get_viewport_rid(), true)
	var version := FileAccess.get_file_as_string(beside.path_join("version.txt")).strip_edges() if FileAccess.file_exists(beside.path_join("version.txt")) else "from source"
	var gib := float(OS.get_memory_info()["physical"]) / pow(2, 30)
	for line: String in [
		"Tamberlight " + version,
		"Graphics card: %s (%s), %s" % [RenderingServer.get_video_adapter_name(), RenderingServer.get_video_adapter_vendor(), RenderingServer.get_video_adapter_api_version()],
		"Processor: %s, %d threads. Memory: %.0f GB" % [OS.get_processor_name(), OS.get_processor_count(), gib],
		"System: %s %s" % [OS.get_name(), OS.get_version()],
		"",
		"at_s\tfps\tslowest_1%_fps\tworst_ms\tgpu_ms\tcpu_ms\tvideo_MB\tdraws\tsize\tvsync\tquality\tplace\tview\tposition\ttriangles\tshadow_draws\tshaders\tscript_ms\tnodes\tmemory_MB\tgame_ms\tgame_worst_ms\tcorrections\tworst_off_m\tlate_keys\tsnapshots"]:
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
	var made := shaders_made()
	var sum := made[0] + made[1] + made[2] + made[3] + made[4]
	var info := RenderingServer.get_rendering_info
	var video: int = info.call(RenderingServer.RENDERING_INFO_VIDEO_MEM_USED)
	var nodes := get_tree().get_node_count()
	if ms > FREEZE and freezes < MOST_FREEZES:
		freezes += 1
		_file.store_line("freeze\t%.1f s\t%.0f ms\t%d shaders (%s)\t%+d MB\t%+d nodes\t%s\t%s" % [now / 1e6, ms, sum - _shaders, " ".join(range(5).map(func(i: int) -> String: return str(made[i] - _made[i]))),
			(video - _video) / 1048576, nodes - _nodes, _what(now), _place()])
		_file.flush()
	_doing.clear()
	_made = made
	_shaders = sum
	_video = video
	_nodes = nodes
	_spent += ms / 1000.0
	var view := get_viewport().get_viewport_rid()
	_gpu += RenderingServer.viewport_get_measured_render_time_gpu(view)
	_cpu += RenderingServer.viewport_get_measured_render_time_cpu(view)
	if _spent >= EVERY:
		_write()


## By kind, as in MADE. The third kind is made while a thing is being drawn for the first time, and holds the frame up.
static func shaders_made() -> PackedInt32Array:
	var out := PackedInt32Array()
	for kind: int in MADE:
		out.append(RenderingServer.get_rendering_info(kind))
	return out


func _place() -> String:
	if place.is_null():
		return "loading\t\t"
	return place.call() if place.is_valid() else "between scenes\t\t"


## Each thing done since the last frame that took 5 ms or more, and how long.
static func _what(now: int) -> String:
	var out: Array[String] = []
	for i in _doing.size():
		var end: int = _doing[i + 1][1] if i + 1 < _doing.size() else now
		if end - _doing[i][1] >= 5000:
			out.append("%s %.0f" % [_doing[i][0], (end - _doing[i][1]) / 1000.0])
	return ", ".join(out) if out else "drawing"


## What Game itself took, and how often the server put the player somewhere else than the picture had them.
func _health() -> String:
	var game := get_node_or_null("/root/Game")
	if game == null or not game.has_method("take_health"): # no Rust library, as in some tests
		return "\t\t\t\t\t"
	var h: Dictionary = game.call("take_health")
	return "%.2f\t%.2f\t%d\t%.3f\t%d\t%d" % [h["ms"], h["worst_ms"], h["corrections"], h["worst_off"], h["late"], h["snapshots"]]


class Turn:
	extends Node
	var now: Callable

	func _process(_dt: float) -> void:
		now.call()


func _exit_tree() -> void:
	if _file != null and _spent > 1.0:
		place = Callable()  # the scene has gone by now
		_write()


func _write() -> void:
	var n := _frames.size()
	_frames.sort()
	var slow := _frames.slice(n - maxi(1, n / 100))
	var slow_ms := 0.0
	for ms in slow:
		slow_ms += ms / slow.size()
	var info := RenderingServer.get_rendering_info
	var seen := ViewCount.cheap(get_viewport())
	var size := Vector2(get_window().size) * get_viewport().scaling_3d_scale
	_file.store_line("%d\t%.1f\t%.1f\t%.1f\t%.2f\t%.2f\t%d\t%d\t%dx%d\t%s\t%s\t%s\t%d\t%d\t%d\t%.2f\t%d\t%d\t%s" % [
		Time.get_ticks_msec() / 1000, n / _spent, 1000.0 / slow_ms, _frames[n - 1], _gpu / n, _cpu / n,
		info.call(RenderingServer.RENDERING_INFO_VIDEO_MEM_USED) / 1048576, info.call(RenderingServer.RENDERING_INFO_TOTAL_DRAW_CALLS_IN_FRAME),
		size.x, size.y, "on" if DisplayServer.window_get_vsync_mode() != DisplayServer.VSYNC_DISABLED else "off",
		"".join(Quality.PARTS.map(func(p: String) -> String: return str(Quality.level(p)))), _place(),
		seen["triangles"], seen["shadow draws"], _shaders - _shaders_before, _script / n, _nodes,
		OS.get_static_memory_usage() / 1048576, _health()])
	_shaders_before = _shaders
	_file.flush()
	_frames.clear()
	_spent = 0.0
	_gpu = 0.0
	_cpu = 0.0
	_script = 0.0
